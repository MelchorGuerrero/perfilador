# archivo: perfilador/metadatos.py
"""EXIF y XMP de salida según el perfil."""
from PIL import Image

GPS_IFD = 0x8825
ORIENTACION = 0x0112
AUTOR = 0x013B
COPYRIGHT = 0x8298
RESOLUCION_X = 0x011A
RESOLUCION_Y = 0x011B
UNIDAD_RESOLUCION = 0x0128


def preparar_exif(original: Image.Exif, modo: str, autor: str | None,
                  copyright: str | None, dpi: int | None = None) -> bytes | None:
    """Bytes EXIF a escribir, o None si no hay nada que escribir."""
    if modo == "quitar_todo":
        exif = Image.Exif()
    else:
        exif = Image.Exif()
        exif.load(original.tobytes())   # copia normalizada: las sub-IFD quedan como etiquetas
        if modo == "quitar_gps" and GPS_IFD in exif:
            del exif[GPS_IFD]
        if ORIENTACION in exif:
            exif[ORIENTACION] = 1   # los píxeles ya van girados
        if dpi:
            exif[RESOLUCION_X] = float(dpi)
            exif[RESOLUCION_Y] = float(dpi)
            exif[UNIDAD_RESOLUCION] = 2  # pulgadas
    # EXIF «ASCII» no admite tildes ni ©: se escribe UTF-8, como hacen exiftool y macOS.
    if autor:
        exif[AUTOR] = autor.encode("utf-8")
    if copyright:
        exif[COPYRIGHT] = copyright.encode("utf-8")
    return exif.tobytes() if len(exif) else None


def preparar_xmp(info: dict, modo: str) -> bytes | None:
    """El XMP solo se conserva con «conservar» (puede llevar GPS)."""
    if modo != "conservar":
        return None
    xmp = info.get("xmp")
    if isinstance(xmp, str):
        xmp = xmp.encode("utf-8")
    return xmp or None


def texto_exif(valor) -> str:
    """Lee una etiqueta de texto escrita como UTF-8 (Pillow la entrega como latin-1)."""
    if isinstance(valor, bytes):
        return valor.decode("utf-8", "replace")
    try:
        return valor.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return valor
