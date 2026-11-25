# archivo: tests/test_imagen.py
import pytest
from PIL import Image, ImageCms

from conftest import ADOBE
from imagenes import exif_con_gps, foto
from perfilador import imagen, metadatos
from perfilador.perfiles import Perfil


def _abrir(ruta):
    img = Image.open(ruta)
    img.load()
    return img


def test_tamano_dpi_y_formato(tmp_path):
    src = foto(tmp_path / "a.jpg", (3000, 2000))
    p = Perfil("p", encuadre="recortar", ancho=10, alto=10, unidad="cm", dpi=300)
    out = imagen.procesar_imagen(p, src, tmp_path / "o" / "a.jpg")
    img = _abrir(out)
    assert img.format == "JPEG" and img.size == (1181, 1181)
    assert tuple(round(v) for v in img.info["dpi"]) == (300, 300)


def test_icc_incrustado_es_el_del_perfil(tmp_path, icc_adobe):
    src = foto(tmp_path / "a.png")
    out = imagen.procesar_imagen(Perfil("p", formato="png", icc=icc_adobe), src,
                                 tmp_path / "a-out.png")
    assert _abrir(out).info["icc_profile"] == ADOBE.read_bytes()


def test_rojo_convertido_a_adobe(tmp_path, icc_adobe):
    src = foto(tmp_path / "rojo.png", (50, 50), color=(255, 0, 0))
    p = Perfil("p", formato="png", icc=icc_adobe, intento="relativo", punto_negro=False,
               encuadre="limitar", ancho=50, alto=50)
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.png"))
    t = ImageCms.buildTransform(ImageCms.createProfile("sRGB"),
                                ImageCms.ImageCmsProfile(str(ADOBE)), "RGB", "RGB",
                                renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC)
    esperado = ImageCms.applyTransform(Image.new("RGB", (1, 1), (255, 0, 0)), t).getpixel((0, 0))
    assert out.getpixel((25, 25)) == esperado


def test_salida_cmyk(tmp_path, icc_fogra):
    src = foto(tmp_path / "a.jpg")
    for fmt, ext in (("jpeg", ".jpg"), ("tiff", ".tif")):
        out = _abrir(imagen.procesar_imagen(Perfil("p", formato=fmt, icc=icc_fogra), src,
                                            tmp_path / f"o{ext}"))
        assert out.mode == "CMYK"


def test_quitar_gps_y_autor(tmp_path):
    src = foto(tmp_path / "a.jpg", exif=exif_con_gps())
    p = Perfil("p", metadatos="quitar_gps", autor="Yo", copyright="© Yo")
    ex = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.jpg")).getexif()
    assert 0x8825 not in ex
    assert metadatos.texto_exif(ex[0x013B]) == "Yo"
    assert metadatos.texto_exif(ex[0x8298]) == "© Yo"
    assert ex[0x010F] == "Canon"


def test_quitar_todo(tmp_path):
    src = foto(tmp_path / "a.jpg", exif=exif_con_gps())
    out = _abrir(imagen.procesar_imagen(Perfil("p", metadatos="quitar_todo"), src,
                                        tmp_path / "o.jpg"))
    assert len(out.getexif()) == 0


def test_orientacion_exif_aplicada(tmp_path):
    src = foto(tmp_path / "a.jpg", (300, 200), exif=exif_con_gps(orientacion=6))
    p = Perfil("p", encuadre="limitar", ancho=1000, alto=1000, no_ampliar=True,
               metadatos="conservar")
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.jpg"))
    assert out.size == (200, 300)
    assert out.getexif().get(0x0112, 1) == 1


def test_transparencia_aplanada_en_jpeg(tmp_path):
    src = foto(tmp_path / "a.png", (10, 10), modo="RGBA", color=(0, 0, 0, 0))
    p = Perfil("p", encuadre="limitar", ancho=10, alto=10, relleno="#00FF00")
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.jpg"))
    assert out.mode == "RGB"
    r, g, b = out.getpixel((5, 5))
    assert g > 240 and r < 15 and b < 15


def test_transparencia_se_conserva_en_png(tmp_path):
    src = foto(tmp_path / "a.png", (10, 10), modo="RGBA", color=(0, 0, 0, 0))
    out = _abrir(imagen.procesar_imagen(Perfil("p", formato="png", ancho=10, alto=10),
                                        src, tmp_path / "o.png"))
    assert out.mode == "RGBA" and out.getpixel((5, 5))[3] == 0


def test_encajar_rellena(tmp_path):
    src = foto(tmp_path / "a.png", (300, 100), color=(0, 0, 0))
    p = Perfil("p", formato="png", encuadre="encajar", ancho=300, alto=300, relleno="#FFFFFF")
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.png"))
    assert out.size == (300, 300)
    assert out.getpixel((150, 10)) == (255, 255, 255) and out.getpixel((150, 150)) == (0, 0, 0)


def test_mas_calidad_mas_peso(tmp_path):
    src = tmp_path / "ruido.png"
    Image.effect_noise((400, 400), 80).convert("RGB").save(src)
    baja = imagen.procesar_imagen(Perfil("p", calidad=20, ancho=400, alto=400), src,
                                  tmp_path / "b.jpg")
    alta = imagen.procesar_imagen(Perfil("p", calidad=95, ancho=400, alto=400), src,
                                  tmp_path / "a.jpg")
    assert alta.stat().st_size > baja.stat().st_size


@pytest.mark.parametrize("fmt", ["png", "tiff", "webp", "heic"])
def test_todos_los_formatos(tmp_path, fmt):
    src = foto(tmp_path / "a.jpg")
    out = imagen.procesar_imagen(Perfil("p", formato=fmt, ancho=100, alto=100), src,
                                 tmp_path / f"o{imagen.EXTENSION[fmt]}")
    assert _abrir(out).size == (100, 67)


@pytest.mark.parametrize("modo,color", [("L", 128), ("P", 3), ("CMYK", (0, 0, 0, 0)),
                                        ("I;16", 40000)])
def test_modos_de_entrada(tmp_path, modo, color):
    ext = ".tif" if modo in ("CMYK", "I;16") else ".png"
    src = foto(tmp_path / f"a{ext}", (20, 20), modo=modo, color=color)
    out = _abrir(imagen.procesar_imagen(Perfil("p", ancho=10, alto=10), src, tmp_path / "o.jpg"))
    assert out.mode == "RGB" and out.size == (10, 10)


def test_imagen_danada(tmp_path):
    malo = tmp_path / "malo.jpg"
    malo.write_bytes(b"no es una imagen")
    with pytest.raises(imagen.ImagenError):
        imagen.procesar_imagen(Perfil("p"), malo, tmp_path / "o.jpg")
    assert list(tmp_path.glob(".*tmp")) == []


def test_raw_usa_rawpy(tmp_path, monkeypatch):
    llamado = {}

    def falso(ruta):
        llamado["ruta"] = ruta
        return Image.new("RGB", (40, 20), (10, 20, 30))

    monkeypatch.setattr(imagen, "_abrir_raw", falso)
    src = tmp_path / "foto.dng"
    src.write_bytes(b"raw")
    out = imagen.procesar_imagen(Perfil("p", ancho=20, alto=20), src, tmp_path / "o.jpg")
    assert llamado["ruta"] == src and _abrir(out).size == (20, 10)


def test_vista_previa(tmp_path):
    src = foto(tmp_path / "a.jpg", (3000, 2000))
    p = Perfil("p", encuadre="recortar", ancho=1000, alto=1000)
    v = imagen.vista_previa(p, src, lado=300)
    assert v.tamano == (1000, 1000) and v.modo == "RGB"
    assert v.original.size == (300, 200)
    assert v.marco == (50, 0, 250, 200)
    assert v.resultado.size == (300, 300)
    assert v.bytes_estimados > 0


def test_encajar_rgba_pinta_el_relleno_opaco(tmp_path):
    src = foto(tmp_path / "a.png", (300, 100), modo="RGBA", color=(0, 0, 0, 0))
    p = Perfil("p", formato="png", encuadre="encajar", ancho=300, alto=300, relleno="#FFFFFF")
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.png"))
    assert out.mode == "RGBA"
    assert out.getpixel((150, 10)) == (255, 255, 255, 255)
    assert out.getpixel((150, 150))[3] == 0
