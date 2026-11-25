# archivo: perfilador/imagen.py
"""Procesar una imagen según un perfil (pipeline de la especificación §3)."""
import io
import os
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageCms, ImageOps
from pillow_heif import register_heif_opener

from perfilador import color, geometria, metadatos
from perfilador.perfiles import Perfil

register_heif_opener()
Image.MAX_IMAGE_PIXELS = 300_000_000   # fotos grandes, pero con límite

EXTENSION = {"jpeg": ".jpg", "png": ".png", "tiff": ".tif", "webp": ".webp", "heic": ".heic"}
_FORMATO_PIL = {"jpeg": "JPEG", "png": "PNG", "tiff": "TIFF", "webp": "WEBP", "heic": "HEIF"}
_CON_ALFA = {"png", "tiff", "webp", "heic"}
_TIFF = {"ninguna": None, "lzw": "tiff_lzw", "zip": "tiff_adobe_deflate"}
_XMP = {"jpeg", "webp"}
EXT_RAW = {".cr2", ".cr3", ".nef", ".arw", ".dng", ".raf", ".orf", ".rw2"}
EXT_IMAGEN = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".heic", ".heif",
              ".bmp", ".gif"} | EXT_RAW


class ImagenError(Exception):
    pass


@dataclass
class Abierta:
    imagen: Image.Image          # RGB o RGBA, ya orientada
    perfil_origen: object        # ImageCmsProfile RGB
    exif: Image.Exif
    info: dict


def _abrir_raw(ruta: Path) -> Image.Image:
    import rawpy
    with rawpy.imread(str(ruta)) as raw:
        rgb = raw.postprocess(use_camera_wb=True, output_bps=8,
                              output_color=rawpy.ColorSpace.sRGB)
    return Image.fromarray(rgb)


def _a_rgb(img: Image.Image) -> tuple[Image.Image, bool]:
    """Normaliza a RGB/RGBA. Devuelve (imagen, conserva_perfil_origen)."""
    if img.mode in ("RGB", "RGBA"):
        return img, True
    if img.mode == "CMYK":
        datos = img.info.get("icc_profile")
        if datos:
            try:
                origen = ImageCms.ImageCmsProfile(io.BytesIO(datos))
                t = ImageCms.buildTransform(origen, color.perfil_srgb(), "CMYK", "RGB")
                return ImageCms.applyTransform(img, t), False
            except (OSError, ImageCms.PyCMSError):
                pass
        return img.convert("RGB"), False
    if img.mode.startswith("I;16"):
        img = img.point(lambda v: v / 256).convert("L")
    tiene_alfa = img.mode in ("LA", "PA") or (img.mode == "P" and "transparency" in img.info)
    return img.convert("RGBA" if tiene_alfa else "RGB"), False


def abrir(ruta: Path) -> Abierta:
    ruta = Path(ruta)
    try:
        if ruta.suffix.lower() in EXT_RAW:
            img = _abrir_raw(ruta)
        else:
            img = Image.open(ruta)
            img.load()
    except Exception as e:  # noqa: BLE001 - cualquier fallo de lectura es un error de imagen
        raise ImagenError(f"No se pudo abrir: {e}") from e
    info = dict(img.info)
    img = ImageOps.exif_transpose(img)
    exif = img.getexif()
    img, conserva = _a_rgb(img)
    origen = color.perfil_de_imagen(img) if conserva else color.perfil_srgb()
    return Abierta(img, origen, exif, info)


def plan_para(perfil: Perfil, tamano: tuple[int, int]) -> geometria.Plan:
    return geometria.planificar(
        tamano,
        geometria.a_px(perfil.ancho, perfil.unidad, perfil.dpi),
        geometria.a_px(perfil.alto, perfil.unidad, perfil.dpi),
        perfil.encuadre, perfil.ancla, perfil.no_ampliar)


def transformar(perfil: Perfil, a: Abierta) -> Image.Image:
    """Pasos 2–4: encuadre/tamaño, transparencia y color."""
    img = a.imagen
    plan = plan_para(perfil, img.size)
    relleno = color.relleno_en(perfil.relleno, a.perfil_origen)
    if img.size != plan.escala_a:
        img = img.resize(plan.escala_a, Image.Resampling.LANCZOS)
    if plan.recorte:
        img = img.crop(plan.recorte)
    if plan.lienzo:
        lienzo = Image.new(img.mode, plan.lienzo, relleno + ((255,) if img.mode == "RGBA" else ()))
        lienzo.paste(img, plan.pegar_en)
        img = lienzo
    destino_cmyk = color.espacio(perfil.icc) == "CMYK"
    if img.mode == "RGBA" and (perfil.formato not in _CON_ALFA or destino_cmyk):
        fondo = Image.new("RGB", img.size, relleno)
        fondo.paste(img, mask=img.getchannel("A"))
        img = fondo
    return color.convertir(img, a.perfil_origen, perfil.icc, perfil.intento, perfil.punto_negro)


def _opciones(perfil: Perfil) -> dict:
    if perfil.formato in ("jpeg", "webp", "heic"):
        return {"quality": perfil.calidad}
    if perfil.formato == "png":
        return {"compress_level": perfil.compresion_png}
    return {"compression": _TIFF[perfil.compresion_tiff]}


def codificar(img: Image.Image, perfil: Perfil, destino, exif: bytes | None,
              xmp: bytes | None) -> None:
    """Paso 6 sin la escritura atómica: guarda en una ruta o un BytesIO."""
    img.info = {}
    kwargs = {"dpi": (perfil.dpi, perfil.dpi), "icc_profile": color.bytes_icc(perfil.icc),
              **_opciones(perfil)}
    if exif:
        kwargs["exif"] = exif
    if xmp and perfil.formato in _XMP:
        kwargs["xmp"] = xmp
    img.save(destino, _FORMATO_PIL[perfil.formato], **kwargs)


def procesar_imagen(perfil: Perfil, origen: Path, destino: Path) -> Path:
    a = abrir(origen)
    try:
        img = transformar(perfil, a)
    except Exception as e:  # noqa: BLE001
        raise ImagenError(f"No se pudo transformar: {e}") from e
    exif = metadatos.preparar_exif(a.exif, perfil.metadatos, perfil.autor, perfil.copyright)
    xmp = metadatos.preparar_xmp(a.info, perfil.metadatos)
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(f".{destino.name}.{os.getpid()}.tmp")
    try:
        codificar(img, perfil, tmp, exif, xmp)
        os.replace(tmp, destino)
    except Exception as e:  # noqa: BLE001
        tmp.unlink(missing_ok=True)
        raise ImagenError(f"No se pudo guardar: {e}") from e
    return destino


@dataclass
class Previa:
    original: Image.Image                         # miniatura del original (RGB)
    marco: tuple[int, int, int, int] | None       # recorte sobre la miniatura
    resultado: Image.Image                        # miniatura del resultado (RGB para mostrar)
    tamano: tuple[int, int]                       # px reales del resultado
    modo: str                                     # «RGB», «RGBA» o «CMYK»
    bytes_estimados: int


def vista_previa(perfil: Perfil, origen: Path, lado: int = 600) -> Previa:
    """Procesa a tamaño real (para medidas y peso exactos) y devuelve miniaturas."""
    a = abrir(origen)
    plan = plan_para(perfil, a.imagen.size)
    img = transformar(perfil, a)
    buf = io.BytesIO()
    codificar(img, perfil, buf, None, None)
    mini = a.imagen.convert("RGB")
    mini.thumbnail((lado, lado))
    f = mini.width / a.imagen.width
    marco = geometria.marco_en_origen(plan)
    if marco:
        marco = tuple(round(v * f) for v in marco)
    res = img.convert("RGB")
    res.thumbnail((lado, lado))
    return Previa(mini, marco, res, img.size, img.mode, buf.tell())
