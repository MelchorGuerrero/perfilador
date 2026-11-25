# archivo: tests/test_color.py
import io

import pytest
from PIL import Image, ImageCms

from conftest import ADOBE
from perfilador import color, rutas


def test_srgb_incluido():
    assert color.espacio("srgb") == "RGB"
    assert "sRGB" in color.descripcion("srgb")


def test_espacio_de_icc_importados(icc_adobe, icc_fogra):
    assert color.espacio(icc_adobe) == "RGB"
    assert color.espacio(icc_fogra) == "CMYK"
    assert color.listar_icc() == sorted([icc_adobe, icc_fogra])


def test_icc_inexistente():
    with pytest.raises(color.ColorError):
        color.cargar_icc("nada.icc")


def test_importar_icc_copia_y_evita_choques(tmp_path):
    nombre = color.importar_icc(ADOBE)
    assert nombre == "AdobeRGB1998.icc"
    assert color.importar_icc(ADOBE) == "AdobeRGB1998.icc"  # mismo contenido: reutiliza
    otro = tmp_path / "AdobeRGB1998.icc"
    otro.write_bytes(color.perfil_srgb().tobytes())
    assert color.importar_icc(otro) == "AdobeRGB1998-2.icc"
    assert (rutas.icc_dir() / "AdobeRGB1998-2.icc").is_file()


def test_importar_rechaza_no_icc(tmp_path):
    malo = tmp_path / "x.icc"
    malo.write_bytes(b"no soy un icc")
    with pytest.raises(color.ColorError):
        color.importar_icc(malo)
    with pytest.raises(color.ColorError):
        color.importar_icc(tmp_path / "x.txt")


def test_rojo_srgb_a_adobe(icc_adobe):
    img = Image.new("RGB", (2, 2), (255, 0, 0))
    out = color.convertir(img, color.perfil_srgb(), icc_adobe, "relativo", False)
    t = ImageCms.buildTransform(color.perfil_srgb(), ImageCms.ImageCmsProfile(str(ADOBE)),
                                "RGB", "RGB",
                                renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC)
    esperado = ImageCms.applyTransform(img, t).getpixel((0, 0))
    assert out.getpixel((0, 0)) == esperado
    assert esperado != (255, 0, 0)


def test_destino_cmyk_da_modo_cmyk(icc_fogra):
    out = color.convertir(Image.new("RGB", (2, 2), (255, 0, 0)), color.perfil_srgb(),
                          icc_fogra, "perceptual", True)
    assert out.mode == "CMYK"


def test_alfa_se_conserva_en_rgb(icc_adobe):
    img = Image.new("RGBA", (2, 2), (255, 0, 0, 100))
    out = color.convertir(img, color.perfil_srgb(), icc_adobe, "perceptual", True)
    assert out.mode == "RGBA" and out.getpixel((0, 0))[3] == 100


def test_perfil_de_imagen():
    img = Image.new("RGB", (2, 2))
    assert color.perfil_de_imagen(img) is color.perfil_srgb()
    buf = io.BytesIO()
    img.save(buf, "PNG", icc_profile=ADOBE.read_bytes())
    buf.seek(0)
    p = color.perfil_de_imagen(Image.open(buf))
    assert "Adobe" in ImageCms.getProfileDescription(p)


def test_relleno_en_srgb_no_cambia():
    assert color.relleno_en("#FF8000", color.perfil_srgb()) == (255, 128, 0)
