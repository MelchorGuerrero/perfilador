# archivo: tests/test_metadatos.py
from PIL import Image

from imagenes import exif_con_gps
from perfilador import metadatos


def _leer(datos: bytes) -> Image.Exif:
    ex = Image.Exif()
    ex.load(datos)
    return ex


def test_conservar_mantiene_gps_y_fija_orientacion():
    ex = _leer(metadatos.preparar_exif(exif_con_gps(6), "conservar", None, None))
    assert 0x8825 in ex and ex[0x0112] == 1 and ex[0x010F] == "Canon"


def test_quitar_gps():
    ex = _leer(metadatos.preparar_exif(exif_con_gps(), "quitar_gps", None, None))
    assert 0x8825 not in ex and ex[0x010F] == "Canon"


def test_quitar_todo_sin_autor_no_escribe_nada():
    assert metadatos.preparar_exif(exif_con_gps(), "quitar_todo", None, None) is None


def test_quitar_todo_con_autor():
    ex = _leer(metadatos.preparar_exif(exif_con_gps(), "quitar_todo", "Yo", "© Yo"))
    assert set(ex) == {0x013B, 0x8298}
    assert metadatos.texto_exif(ex[0x013B]) == "Yo"
    assert metadatos.texto_exif(ex[0x8298]) == "© Yo"


def test_autor_con_tildes():
    ex = _leer(metadatos.preparar_exif(Image.Exif(), "conservar", "José Núñez", None))
    assert metadatos.texto_exif(ex[0x013B]) == "José Núñez"


def test_xmp_solo_al_conservar():
    info = {"xmp": b"<x/>"}
    assert metadatos.preparar_xmp(info, "conservar") == b"<x/>"
    assert metadatos.preparar_xmp(info, "quitar_gps") is None
    assert metadatos.preparar_xmp({"xmp": "<x/>"}, "conservar") == b"<x/>"
