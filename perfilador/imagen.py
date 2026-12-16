# archivo: perfilador/imagen.py
"""Procesar una imagen según un perfil (pipeline de la especificación §3)."""
import contextlib
import dataclasses
import io
import os
import re
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageCms, ImageOps
from pillow_heif import register_heif_opener

from perfilador import color, geometria, metadatos
from perfilador.perfiles import FORMATOS_CMYK, ORIGEN, Perfil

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
# Formato «igual al origen» según la extensión; RAW → TIFF y lo demás (BMP, GIF) → PNG.
_FORMATO_DE_EXT = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png", ".tif": "tiff",
                   ".tiff": "tiff", ".webp": "webp", ".heic": "heic", ".heif": "heic",
                   **{e: "tiff" for e in EXT_RAW}}
# Modos que cada formato escribe tal cual cuando se conserva el espacio de color del original.
_MODOS = {"jpeg": {"RGB", "L", "CMYK"}, "png": {"RGB", "RGBA", "L", "LA"},
          "tiff": {"RGB", "RGBA", "L", "LA", "CMYK"}, "webp": {"RGB", "RGBA"},
          "heic": {"RGB", "RGBA"}}
DPI_SIN_DATO = 72   # para convertir cm/pulgadas con DPI «origen» si el original no lo indica


class ImagenError(Exception):
    pass


@dataclass
class Abierta:
    imagen: Image.Image          # RGB o RGBA, ya orientada (también L, LA o CMYK si se conserva)
    perfil_origen: object        # ImageCmsProfile RGB (o del modo conservado)
    exif: Image.Exif
    info: dict
    icc_origen: bytes | None = None   # perfil incrustado válido y acorde al modo, si lo hay
    dpi: int | None = None            # DPI horizontal del original, si lo indica


def formato_salida(perfil: Perfil, origen: Path) -> str:
    """Formato concreto en que se escribe `origen` con este perfil."""
    if perfil.formato != ORIGEN:
        return perfil.formato
    fmt = _FORMATO_DE_EXT.get(Path(origen).suffix.lower(), "png")
    if fmt in FORMATOS_CMYK or perfil.icc in (ORIGEN, color.SRGB):
        return fmt
    try:
        cmyk = color.espacio(perfil.icc) == "CMYK"
    except color.ColorError:
        return fmt   # el ICC que falta da error al procesar esa imagen, no al planificar
    return "tiff" if cmyk else fmt


def _concreto(perfil: Perfil, origen: Path) -> Perfil:
    return dataclasses.replace(perfil, formato=formato_salida(perfil, origen))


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


def _conservar_modo(img: Image.Image) -> Image.Image:
    """Normaliza sin salir del espacio del original: RGB(A), L(A) o CMYK."""
    if img.mode in ("RGB", "RGBA", "L", "LA", "CMYK"):
        return img
    if img.mode.startswith("I;16"):
        return img.point(lambda v: v / 256).convert("L")
    if img.mode in ("1", "I", "F"):
        return img.convert("L")
    tiene_alfa = img.mode in ("PA",) or (img.mode == "P" and "transparency" in img.info)
    return img.convert("RGBA" if tiene_alfa else "RGB")


def _icc_valido(datos: bytes | None, modo: str):
    """(bytes, ImageCmsProfile) del ICC incrustado si es legible y acorde al modo."""
    if not datos:
        return None, None
    try:
        perfil = ImageCms.ImageCmsProfile(io.BytesIO(datos))
    except (OSError, ImageCms.PyCMSError):
        return None, None
    esperado = {"L": "GRAY", "LA": "GRAY", "CMYK": "CMYK"}.get(modo, "RGB")
    if perfil.profile.xcolor_space.strip() != esperado:
        return None, None
    return datos, perfil


def _dpi(info: dict) -> int | None:
    dpi = info.get("dpi")
    try:
        valor = round(float(dpi[0]))
    except (TypeError, ValueError, IndexError):
        return None
    return valor if valor > 0 else None


def abrir(ruta: Path, conservar_modo: bool = False) -> Abierta:
    """Abre y orienta. Sin `conservar_modo` todo pasa a RGB/RGBA; con él, CMYK y gris
    se mantienen con su perfil (para el ICC «igual al origen»)."""
    ruta = Path(ruta)
    with contextlib.ExitStack() as pila:   # cierra el archivo (GIF y TIFF lo dejan abierto)
        try:
            if ruta.suffix.lower() in EXT_RAW:
                img = _abrir_raw(ruta)
            else:
                img = pila.enter_context(Image.open(ruta))
                img.load()
        except Exception as e:  # noqa: BLE001 - cualquier fallo de lectura es un error de imagen
            raise ImagenError(f"No se pudo abrir: {e}") from e
        info = dict(img.info)
        img = ImageOps.exif_transpose(img)
        exif = img.getexif()
    if conservar_modo:
        img = _conservar_modo(img)
        datos, perfil = _icc_valido(info.get("icc_profile"), img.mode)
        if perfil is None and img.mode in ("RGB", "RGBA"):
            perfil = color.perfil_srgb()
        return Abierta(img, perfil, exif, info, datos, _dpi(info))
    img, conserva = _a_rgb(img)
    origen = color.perfil_de_imagen(img) if conserva else color.perfil_srgb()
    return Abierta(img, origen, exif, info, dpi=_dpi(info))


def dpi_efectivo(perfil: Perfil, a: Abierta | None) -> int | None:
    """DPI que se escribe: el del perfil o, con «origen», el del original (o ninguno)."""
    if perfil.dpi != ORIGEN:
        return perfil.dpi
    return a.dpi if a else None


def plan_para(perfil: Perfil, tamano: tuple[int, int], dpi: int | None = None) -> geometria.Plan:
    if perfil.encuadre == ORIGEN:
        return geometria.Plan(tuple(tamano), None, None, None, 1.0)
    dpi = dpi or DPI_SIN_DATO
    return geometria.planificar(
        tamano,
        geometria.a_px(perfil.ancho, perfil.unidad, dpi),
        geometria.a_px(perfil.alto, perfil.unidad, dpi),
        perfil.encuadre, perfil.ancla, perfil.no_ampliar)


def _aplanar(img: Image.Image, relleno) -> Image.Image:
    base = img.mode[:-1]   # RGBA → RGB, LA → L
    fondo = Image.new(base, img.size, relleno)
    fondo.paste(img.convert(base), mask=img.getchannel("A"))
    return fondo


def _geometria(img: Image.Image, plan: geometria.Plan, relleno) -> Image.Image:
    if img.size != plan.escala_a:
        img = img.resize(plan.escala_a, Image.Resampling.LANCZOS)
    if plan.recorte:
        img = img.crop(plan.recorte)
    if plan.lienzo:
        lleno = relleno + (255,) if img.mode in ("RGBA", "LA") else relleno
        lienzo = Image.new(img.mode, plan.lienzo, lleno)
        lienzo.paste(img, plan.pegar_en)
        img = lienzo
    return img


def _transformar_conservando(perfil: Perfil, a: Abierta) -> tuple[Image.Image, bytes | None]:
    """ICC «igual al origen»: sin conversión de color salvo que el formato no admita el modo."""
    img = a.imagen
    plan = plan_para(perfil, img.size, dpi_efectivo(perfil, a))
    relleno = color.relleno_en_modo(perfil.relleno, a.icc_origen, img.mode)
    img = _geometria(img, plan, relleno)
    admitidos = _MODOS[perfil.formato]
    if img.mode in ("RGBA", "LA") and img.mode not in admitidos and "RGBA" not in admitidos:
        img = _aplanar(img, relleno)
    if img.mode in admitidos:
        return img, a.icc_origen
    # El formato no admite el modo (CMYK o gris): se pasa a sRGB.
    alfa = img.getchannel("A") if img.mode == "LA" else None
    base = img.convert("L") if alfa is not None else img
    rgb = color.a_srgb(base, a.icc_origen)
    if alfa is not None and "RGBA" in admitidos:
        rgb.putalpha(alfa)
    return rgb, color.bytes_icc(color.SRGB)


def transformar(perfil: Perfil, a: Abierta) -> tuple[Image.Image, bytes | None]:
    """Pasos 2–4: encuadre/tamaño, transparencia y color. Devuelve la imagen y el ICC
    que se incrusta. `perfil.formato` debe ser concreto (no «origen»)."""
    if perfil.icc == ORIGEN:
        return _transformar_conservando(perfil, a)
    img = a.imagen
    plan = plan_para(perfil, img.size, dpi_efectivo(perfil, a))
    relleno = color.relleno_en(perfil.relleno, a.perfil_origen)
    img = _geometria(img, plan, relleno)
    destino_cmyk = color.espacio(perfil.icc) == "CMYK"
    if img.mode == "RGBA" and (perfil.formato not in _CON_ALFA or destino_cmyk):
        img = _aplanar(img, relleno)
    img = color.convertir(img, a.perfil_origen, perfil.icc, perfil.intento, perfil.punto_negro)
    return img, color.bytes_icc(perfil.icc)


def _opciones(perfil: Perfil) -> dict:
    if perfil.formato in ("jpeg", "webp", "heic"):
        return {"quality": perfil.calidad}
    if perfil.formato == "png":
        return {"compress_level": perfil.compresion_png}
    return {"compression": _TIFF[perfil.compresion_tiff]}


def codificar(img: Image.Image, perfil: Perfil, destino, exif: bytes | None,
              xmp: bytes | None, icc: bytes | None, dpi: int | None) -> None:
    """Paso 6 sin la escritura atómica: guarda en una ruta o un BytesIO."""
    img.info = {}
    kwargs = _opciones(perfil)
    if dpi:
        kwargs["dpi"] = (dpi, dpi)
    if icc:
        kwargs["icc_profile"] = icc
    if exif:
        kwargs["exif"] = exif
    if xmp and perfil.formato in _XMP:
        kwargs["xmp"] = xmp
    img.save(destino, _FORMATO_PIL[perfil.formato], **kwargs)


def procesar_imagen(perfil: Perfil, origen: Path, destino: Path) -> Path:
    perfil = _concreto(perfil, origen)
    a = abrir(origen, conservar_modo=perfil.icc == ORIGEN)
    try:
        img, icc = transformar(perfil, a)
    except Exception as e:  # noqa: BLE001
        raise ImagenError(f"No se pudo transformar: {e}") from e
    dpi = dpi_efectivo(perfil, a)
    dpi_exif = dpi if perfil.formato in ("jpeg", "png", "tiff") else None
    exif = metadatos.preparar_exif(a.exif, perfil.metadatos, perfil.autor, perfil.copyright,
                                  dpi_exif)
    xmp = metadatos.preparar_xmp(a.info, perfil.metadatos)
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(f".{destino.name}.{os.getpid()}.tmp")
    try:
        codificar(img, perfil, tmp, exif, xmp, icc, dpi)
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
    modo: str                                     # «RGB», «RGBA», «L», «LA» o «CMYK»
    bytes_estimados: int


def vista_previa(perfil: Perfil, origen: Path, lado: int = 600) -> Previa:
    """Procesa a tamaño real (para medidas y peso exactos) y devuelve miniaturas."""
    perfil = _concreto(perfil, origen)
    a = abrir(origen, conservar_modo=perfil.icc == ORIGEN)
    plan = plan_para(perfil, a.imagen.size, dpi_efectivo(perfil, a))
    img, icc = transformar(perfil, a)
    buf = io.BytesIO()
    codificar(img, perfil, buf, None, None, icc, dpi_efectivo(perfil, a))
    mini = _para_mostrar(a.imagen, a.icc_origen)
    mini.thumbnail((lado, lado))
    f = mini.width / a.imagen.width
    marco = geometria.marco_en_origen(plan)
    if marco:
        marco = tuple(round(v * f) for v in marco)
    res = _para_mostrar(img, icc)
    res.thumbnail((lado, lado))
    return Previa(mini, marco, res, img.size, img.mode, buf.tell())


def _para_mostrar(img: Image.Image, icc: bytes | None) -> Image.Image:
    """RGB para la pantalla; CMYK y gris pasan por su perfil si lo tienen."""
    if img.mode in ("RGB", "RGBA"):
        return img.convert("RGB")
    return color.a_srgb(img.convert(img.mode[0] if img.mode == "LA" else img.mode), icc)


# --- Extraer el perfil ICC incrustado en una imagen ---------------------------------------
_NOMBRE_ICC_INVALIDO = re.compile(r'[/:\\\x00-\x1f]')


def nombre_de_icc(descripcion: str) -> str:
    """Nombre de archivo seguro para la biblioteca a partir de la descripción del perfil."""
    nombre = _NOMBRE_ICC_INVALIDO.sub("-", descripcion.strip()).lstrip(". ")[:60].strip()
    return f"{nombre or 'perfil'}.icc"


def importar_icc_de(ruta: Path) -> str:
    """Copia a la biblioteca el ICC incrustado en una imagen y devuelve su nombre.
    Si ya hay uno idéntico se reutiliza."""
    ruta = Path(ruta)
    sin_perfil = ImagenError("La imagen no tiene perfil ICC incrustado")
    if ruta.suffix.lower() in EXT_RAW:
        raise sin_perfil
    try:
        with Image.open(ruta) as img:
            datos = img.info.get("icc_profile")
    except Exception as e:  # noqa: BLE001 - cualquier fallo de lectura es un error de imagen
        raise ImagenError(f"No se pudo abrir: {e}") from e
    if not datos:
        raise sin_perfil
    try:
        descripcion = ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(datos)))
        return color.instalar_icc_bytes(nombre_de_icc(descripcion), datos)
    except (OSError, ImageCms.PyCMSError, color.ColorError) as e:
        raise ImagenError(f"El perfil ICC incrustado no es válido: {e}") from e
