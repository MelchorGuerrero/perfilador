# archivo: tests/test_imagen.py
import io
from pathlib import Path

import pytest
from PIL import Image, ImageCms

from conftest import ADOBE, FOGRA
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


@pytest.mark.parametrize("modo", ["conservar", "quitar_gps"])
@pytest.mark.parametrize("formato,extension", [("jpeg", "jpg"), ("png", "png"),
                                               ("tiff", "tif")])
def test_dpi_actualiza_resolucion_exif_original(tmp_path, modo, formato, extension):
    exif = Image.Exif()
    exif[0x010F] = "Canon"
    exif[0x011A], exif[0x011B], exif[0x0128] = 72.0, 72.0, 2
    src = foto(tmp_path / "original.jpg", exif=exif, dpi=(72, 72))
    perfil = Perfil("p", formato=formato, dpi=300, metadatos=modo)
    salida = _abrir(imagen.procesar_imagen(perfil, src, tmp_path / f"salida.{extension}"))
    assert tuple(round(v) for v in salida.info["dpi"]) == (300, 300)
    assert (salida.getexif()[0x011A], salida.getexif()[0x011B],
            salida.getexif()[0x0128]) == (300, 300, 2)
    assert salida.getexif()[0x010F] == "Canon"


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


# --- «Igual al origen» ---

@pytest.mark.parametrize("nombre,esperado", [
    ("a.jpg", "jpeg"), ("a.JPEG", "jpeg"), ("a.png", "png"), ("a.tif", "tiff"),
    ("a.tiff", "tiff"), ("a.webp", "webp"), ("a.heic", "heic"), ("a.heif", "heic"),
    ("a.nef", "tiff"), ("a.dng", "tiff"), ("a.bmp", "png"), ("a.gif", "png"),
])
def test_formato_salida_igual_al_origen(nombre, esperado):
    assert imagen.formato_salida(Perfil("p", formato="origen"), Path(nombre)) == esperado


def test_formato_salida_fijo():
    assert imagen.formato_salida(Perfil("p", formato="webp"), Path("a.png")) == "webp"


def test_formato_origen_con_icc_cmyk_sin_soporte_pasa_a_tiff(icc_fogra):
    p = Perfil("p", formato="origen", icc=icc_fogra)
    assert imagen.formato_salida(p, Path("a.png")) == "tiff"
    assert imagen.formato_salida(p, Path("a.jpg")) == "jpeg"


def test_formato_origen_escribe_el_mismo_formato(tmp_path):
    for nombre, pil in (("a.png", "PNG"), ("b.jpg", "JPEG"), ("c.tif", "TIFF"),
                        ("d.webp", "WEBP")):
        src = foto(tmp_path / nombre)
        p = Perfil("p", formato="origen")
        ext = imagen.EXTENSION[imagen.formato_salida(p, src)]
        out = imagen.procesar_imagen(p, src, tmp_path / "o" / f"x{ext}")
        assert _abrir(out).format == pil


def test_encuadre_origen_no_cambia_los_pixeles(tmp_path):
    src = tmp_path / "ruido.png"
    original = Image.effect_noise((123, 77), 80).convert("RGB")
    original.save(src)
    p = Perfil("p", formato="png", encuadre="origen", ancho=None, alto=None)
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.png"))
    assert out.size == (123, 77)
    assert out.tobytes() == original.tobytes()


def test_dpi_origen_copia_el_del_original(tmp_path):
    src = foto(tmp_path / "a.jpg", dpi=(240, 240))
    out = _abrir(imagen.procesar_imagen(Perfil("p", dpi="origen"), src, tmp_path / "o.jpg"))
    assert tuple(round(v) for v in out.info["dpi"]) == (240, 240)


def test_dpi_origen_sin_dpi_no_escribe_dpi(tmp_path):
    src = foto(tmp_path / "a.png")
    out = _abrir(imagen.procesar_imagen(Perfil("p", formato="png", dpi="origen"), src,
                                        tmp_path / "o.png"))
    assert "dpi" not in out.info


def test_dpi_origen_con_cm_usa_el_dpi_del_original(tmp_path):
    src = foto(tmp_path / "a.jpg", (3000, 2000), dpi=(254, 254))
    p = Perfil("p", encuadre="recortar", ancho=10, alto=10, unidad="cm", dpi="origen")
    assert _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.jpg")).size == (1000, 1000)


def test_dpi_origen_con_cm_sin_dpi_usa_72(tmp_path):
    src = foto(tmp_path / "a.png", (3000, 2000))
    p = Perfil("p", encuadre="recortar", ancho=2.54, alto=2.54, unidad="in", dpi="origen")
    assert _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.jpg")).size == (183, 183)


def test_icc_origen_no_convierte_y_conserva_el_perfil(tmp_path):
    src = foto(tmp_path / "a.png", (20, 20), color=(255, 0, 0),
               icc_profile=ADOBE.read_bytes())
    p = Perfil("p", formato="png", icc="origen", ancho=20, alto=20)
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.png"))
    assert out.info["icc_profile"] == ADOBE.read_bytes()
    assert out.getpixel((10, 10)) == (255, 0, 0)


def test_icc_origen_sin_perfil_no_incrusta_nada(tmp_path):
    src = foto(tmp_path / "a.png", (20, 20))
    out = _abrir(imagen.procesar_imagen(Perfil("p", formato="png", icc="origen"), src,
                                        tmp_path / "o.png"))
    assert "icc_profile" not in out.info


def test_icc_origen_conserva_cmyk(tmp_path):
    src = foto(tmp_path / "a.jpg", (40, 40), modo="CMYK", color=(0, 100, 200, 10),
               icc_profile=FOGRA.read_bytes())
    p = Perfil("p", formato="origen", icc="origen", encuadre="origen", ancho=None, alto=None)
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.jpg"))
    assert out.format == "JPEG" and out.mode == "CMYK"
    assert out.info["icc_profile"] == FOGRA.read_bytes()


def test_icc_origen_conserva_gris(tmp_path):
    src = foto(tmp_path / "a.png", (20, 20), modo="L", color=100)
    out = _abrir(imagen.procesar_imagen(Perfil("p", formato="origen", icc="origen"), src,
                                        tmp_path / "o.png"))
    assert out.mode == "L"


def test_icc_origen_cmyk_a_png_pasa_a_srgb(tmp_path):
    src = foto(tmp_path / "a.tif", (20, 20), modo="CMYK", color=(0, 0, 0, 0),
               icc_profile=FOGRA.read_bytes())
    out = _abrir(imagen.procesar_imagen(Perfil("p", formato="png", icc="origen"), src,
                                        tmp_path / "o.png"))
    assert out.mode == "RGB"
    assert ImageCms.getProfileDescription(
        ImageCms.ImageCmsProfile(io.BytesIO(out.info["icc_profile"]))).strip() == "sRGB built-in"
    assert min(out.getpixel((10, 10))) > 230


def test_icc_origen_gris_a_webp_pasa_a_rgb(tmp_path):
    src = foto(tmp_path / "a.png", (20, 20), modo="L", color=100)
    out = _abrir(imagen.procesar_imagen(Perfil("p", formato="webp", icc="origen"), src,
                                        tmp_path / "o.webp"))
    assert out.mode == "RGB"


def test_icc_origen_encajar_cmyk_rellena_en_cmyk(tmp_path):
    src = foto(tmp_path / "a.tif", (300, 100), modo="CMYK", color=(0, 0, 0, 255),
               icc_profile=FOGRA.read_bytes())
    p = Perfil("p", formato="origen", icc="origen", encuadre="encajar", ancho=300, alto=300,
               relleno="#FFFFFF")
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.tif"))
    assert out.mode == "CMYK" and out.size == (300, 300)
    assert max(out.getpixel((150, 10))) < 10
    assert out.getpixel((150, 150))[3] > 240


def test_icc_origen_rgba_a_jpeg_se_aplana(tmp_path):
    src = foto(tmp_path / "a.png", (10, 10), modo="RGBA", color=(0, 0, 0, 0))
    out = _abrir(imagen.procesar_imagen(Perfil("p", icc="origen", relleno="#00FF00"), src,
                                        tmp_path / "o.jpg"))
    assert out.mode == "RGB" and out.getpixel((5, 5))[1] > 240


def test_vista_previa_todo_origen(tmp_path):
    src = foto(tmp_path / "a.tif", (300, 200), modo="CMYK", color=(0, 0, 0, 0))
    p = Perfil("p", formato="origen", encuadre="origen", dpi="origen", icc="origen",
               ancho=None, alto=None)
    v = imagen.vista_previa(p, src, lado=150)
    assert v.tamano == (300, 200) and v.modo == "CMYK" and v.marco is None
    assert v.resultado.mode == "RGB"


def test_icc_origen_gris_con_alfa_a_webp_conserva_alfa(tmp_path):
    src = foto(tmp_path / "a.png", (20, 20), modo="LA", color=(10, 0))
    out = _abrir(imagen.procesar_imagen(Perfil("p", formato="webp", icc="origen"), src,
                                        tmp_path / "o.webp"))
    assert out.mode == "RGBA" and out.getpixel((10, 10))[3] == 0


def test_recortar_sin_escalar_conserva_la_resolucion(tmp_path):
    src = tmp_path / "ruido.png"
    original = Image.effect_noise((300, 200), 80).convert("RGB")
    original.save(src)
    p = Perfil("p", formato="png", encuadre="recortar_sin_escalar", ancho=100, alto=100)
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.png"))
    assert out.size == (100, 100)
    assert out.tobytes() == original.crop((100, 50, 200, 150)).tobytes()


# --- Extraer el perfil ICC de una imagen ---

@pytest.mark.parametrize("descripcion,nombre", [
    ("Display P3", "Display P3.icc"),
    ("Mi perfil: v2/b\\c", "Mi perfil- v2-b-c.icc"),
    ("  ..raro\n", "raro.icc"),
    ("", "perfil.icc"),
    ("x" * 100, "x" * 60 + ".icc"),
])
def test_nombre_de_icc(descripcion, nombre):
    assert imagen.nombre_de_icc(descripcion) == nombre


def test_importar_icc_de_imagen(tmp_path):
    from perfilador import color, rutas
    src = foto(tmp_path / "a.jpg", icc_profile=ADOBE.read_bytes())
    nombre = imagen.importar_icc_de(src)
    assert nombre == "Compatible with Adobe RGB (1998).icc"
    assert (rutas.icc_dir() / nombre).read_bytes() == ADOBE.read_bytes()
    assert imagen.importar_icc_de(src) == nombre      # el mismo perfil se reutiliza
    assert color.listar_icc() == [nombre]


def test_importar_icc_cmyk_de_tiff(tmp_path):
    from perfilador import color
    src = foto(tmp_path / "a.tif", modo="CMYK", color=(0, 0, 0, 0),
               icc_profile=FOGRA.read_bytes())
    nombre = imagen.importar_icc_de(src)
    assert nombre == "FOGRA39L Coated.icc" and color.espacio(nombre) == "CMYK"


def test_importar_icc_de_imagen_sin_perfil(tmp_path):
    with pytest.raises(imagen.ImagenError, match="no tiene perfil ICC"):
        imagen.importar_icc_de(foto(tmp_path / "a.png"))


def test_importar_icc_de_raw(tmp_path):
    raw = tmp_path / "a.nef"
    raw.write_bytes(b"raw")
    with pytest.raises(imagen.ImagenError, match="no tiene perfil ICC"):
        imagen.importar_icc_de(raw)


def test_importar_icc_de_archivo_danado(tmp_path):
    malo = tmp_path / "malo.jpg"
    malo.write_bytes(b"no es una imagen")
    with pytest.raises(imagen.ImagenError):
        imagen.importar_icc_de(malo)
