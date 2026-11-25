# archivo: tests/imagenes.py
"""Fábrica de imágenes de prueba."""
from pathlib import Path

from PIL import Image


def foto(ruta: Path, tamano=(300, 200), modo="RGB", color=(200, 30, 30), exif=None,
         **guardar) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new(modo, tamano, color)
    if exif is not None:
        guardar["exif"] = exif.tobytes()
    img.save(ruta, **guardar)
    return ruta


def exif_con_gps(orientacion=1) -> Image.Exif:
    ex = Image.Exif()
    ex[0x010F] = "Canon"
    ex[0x0112] = orientacion
    gps = ex.get_ifd(0x8825)
    gps[1] = "S"
    gps[2] = (33.0, 27.0, 0.0)
    return ex
