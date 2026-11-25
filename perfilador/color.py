# archivo: perfilador/color.py
"""Perfiles ICC: biblioteca, conversión y color de relleno."""
import functools
import io
from pathlib import Path

from PIL import Image, ImageCms

from perfilador import rutas

SRGB = "srgb"
EXTENSIONES_ICC = {".icc", ".icm"}
_INTENTOS = {
    "perceptual": ImageCms.Intent.PERCEPTUAL,
    "relativo": ImageCms.Intent.RELATIVE_COLORIMETRIC,
}


class ColorError(Exception):
    pass


@functools.cache
def perfil_srgb() -> ImageCms.ImageCmsProfile:
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))


def cargar_icc(nombre: str) -> ImageCms.ImageCmsProfile:
    """«srgb» o el nombre de un archivo dentro de la biblioteca icc/."""
    if nombre == SRGB:
        return perfil_srgb()
    ruta = rutas.icc_dir() / nombre
    if not ruta.is_file():
        raise ColorError(f"No existe el perfil ICC «{nombre}»")
    try:
        return ImageCms.ImageCmsProfile(str(ruta))
    except (OSError, ImageCms.PyCMSError) as e:
        raise ColorError(f"El perfil ICC «{nombre}» no es válido: {e}") from e


def espacio(nombre: str) -> str:
    """Espacio de color del perfil: «RGB», «CMYK», «GRAY»…"""
    return cargar_icc(nombre).profile.xcolor_space.strip()


def descripcion(nombre: str) -> str:
    if nombre == SRGB:
        return "sRGB (incluido)"
    return ImageCms.getProfileDescription(cargar_icc(nombre)).strip() or nombre


def listar_icc() -> list[str]:
    return sorted(p.name for p in rutas.icc_dir().iterdir()
                  if p.suffix.lower() in EXTENSIONES_ICC)


def bytes_icc(nombre: str) -> bytes:
    return cargar_icc(nombre).tobytes()


def instalar_icc_bytes(nombre: str, datos: bytes) -> str:
    """Guarda un ICC en la biblioteca. Si ya existe uno igual se reutiliza;
    si existe uno distinto con ese nombre se usa «nombre-2.icc», «-3»…"""
    try:
        ImageCms.ImageCmsProfile(io.BytesIO(datos))
    except (OSError, ImageCms.PyCMSError) as e:
        raise ColorError(f"«{nombre}» no es un perfil ICC válido") from e
    destino_dir = rutas.icc_dir()
    base = Path(nombre)
    candidato, n = base.name, 1
    while (destino_dir / candidato).exists():
        if (destino_dir / candidato).read_bytes() == datos:
            return candidato
        n += 1
        candidato = f"{base.stem}-{n}{base.suffix}"
    (destino_dir / candidato).write_bytes(datos)
    return candidato


def importar_icc(ruta: Path) -> str:
    """Copia un .icc/.icm a la biblioteca y devuelve el nombre con que quedó."""
    ruta = Path(ruta)
    if ruta.suffix.lower() not in EXTENSIONES_ICC:
        raise ColorError("El archivo debe ser .icc o .icm")
    return instalar_icc_bytes(ruta.name, ruta.read_bytes())


def perfil_de_imagen(img: Image.Image) -> ImageCms.ImageCmsProfile:
    """Perfil RGB incrustado en la imagen, o sRGB si no tiene o no es RGB."""
    datos = img.info.get("icc_profile")
    if datos:
        try:
            p = ImageCms.ImageCmsProfile(io.BytesIO(datos))
            if p.profile.xcolor_space.strip() == "RGB":
                return p
        except (OSError, ImageCms.PyCMSError):
            pass
    return perfil_srgb()


def hex_a_rgb(color: str) -> tuple[int, int, int]:
    c = color.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def relleno_en(color: str, perfil: ImageCms.ImageCmsProfile) -> tuple[int, int, int]:
    """Color #RRGGBB (sRGB) expresado en el espacio RGB `perfil`."""
    px = Image.new("RGB", (1, 1), hex_a_rgb(color))
    t = ImageCms.buildTransform(perfil_srgb(), perfil, "RGB", "RGB")
    return ImageCms.applyTransform(px, t).getpixel((0, 0))


def convertir(img: Image.Image, origen: ImageCms.ImageCmsProfile, destino: str,
              intento: str, punto_negro: bool) -> Image.Image:
    """Convierte una imagen RGB/RGBA al perfil `destino` (nombre de la biblioteca).
    Un destino CMYK devuelve modo CMYK (la imagen ya debe venir sin alfa)."""
    dest = cargar_icc(destino)
    modo_salida = "CMYK" if dest.profile.xcolor_space.strip() == "CMYK" else "RGB"
    alfa = img.getchannel("A") if img.mode == "RGBA" else None
    rgb = img.convert("RGB") if img.mode != "RGB" else img
    flags = ImageCms.Flags.BLACKPOINTCOMPENSATION if punto_negro else ImageCms.Flags.NONE
    t = ImageCms.buildTransform(origen, dest, "RGB", modo_salida,
                                renderingIntent=_INTENTOS[intento], flags=flags)
    out = ImageCms.applyTransform(rgb, t)
    if alfa is not None and modo_salida == "RGB":
        out.putalpha(alfa)
    return out


def _perfil_de_bytes(datos: bytes | None) -> ImageCms.ImageCmsProfile | None:
    if not datos:
        return None
    try:
        return ImageCms.ImageCmsProfile(io.BytesIO(datos))
    except (OSError, ImageCms.PyCMSError):
        return None


def a_srgb(img: Image.Image, icc: bytes | None) -> Image.Image:
    """Convierte una imagen RGB, L o CMYK (sin alfa) a sRGB usando su perfil, si lo tiene."""
    perfil = _perfil_de_bytes(icc)
    if perfil is None:
        return img.convert("RGB")
    t = ImageCms.buildTransform(perfil, perfil_srgb(), img.mode, "RGB")
    return ImageCms.applyTransform(img, t)


def relleno_en_modo(color: str, icc: bytes | None, modo: str) -> tuple[int, ...]:
    """Color #RRGGBB (sRGB) expresado en el modo y el perfil del original (sin alfa)."""
    base = modo[:-1] if modo in ("RGBA", "LA") else modo
    px = Image.new("RGB", (1, 1), hex_a_rgb(color))
    perfil = _perfil_de_bytes(icc)
    if perfil is None:
        valor = px.convert(base).getpixel((0, 0))
    else:
        t = ImageCms.buildTransform(perfil_srgb(), perfil, "RGB", base)
        valor = ImageCms.applyTransform(px, t).getpixel((0, 0))
    return valor if isinstance(valor, tuple) else (valor,)
