# archivo: tests/test_perfiles.py
import json

import pytest

from perfilador import color, perfiles, rutas
from perfilador.perfiles import Perfil, PerfilError


def test_perfil_por_defecto_es_valido():
    assert perfiles.validar(Perfil("cliente1")) == {}


def test_nombre_salida():
    assert Perfil("cliente1").nombre_salida == "cliente1"
    assert Perfil("cliente1", carpeta_salida="entrega").nombre_salida == "entrega"


@pytest.mark.parametrize("nombre", ["", " a", ".oculto", "-web", "a/b", "a:b", "x" * 65])
def test_nombres_invalidos(nombre):
    assert "nombre" in perfiles.validar(Perfil(nombre))


@pytest.mark.parametrize("cambios,campo", [
    ({"encuadre": "recortar", "alto": None}, "alto"),
    ({"encuadre": "encajar", "ancho": None}, "ancho"),
    ({"encuadre": "recortar_sin_escalar", "alto": None}, "alto"),
    ({"encuadre": "limitar", "ancho": None, "alto": None}, "ancho"),
    ({"ancho": 0}, "ancho"),
    ({"relleno": "blanco"}, "relleno"),
    ({"dpi": 0}, "dpi"),
    ({"calidad": 101}, "calidad"),
    ({"compresion_png": 10}, "compresion_png"),
    ({"formato": "gif"}, "formato"),
    ({"icc": "nada.icc"}, "icc"),
    ({"ancla": "medio"}, "ancla"),
])
def test_reglas(cambios, campo):
    assert campo in perfiles.validar(Perfil("p", **cambios))


def test_limitar_con_un_solo_lado_es_valido():
    assert perfiles.validar(Perfil("p", encuadre="limitar", ancho=None, alto=500)) == {}


def test_cmyk_solo_jpeg_o_tiff(icc_fogra):
    assert perfiles.validar(Perfil("p", icc=icc_fogra, formato="jpeg")) == {}
    assert perfiles.validar(Perfil("p", icc=icc_fogra, formato="tiff")) == {}
    for f in ("png", "webp", "heic"):
        assert "icc" in perfiles.validar(Perfil("p", icc=icc_fogra, formato=f))


def test_guardar_y_cargar():
    p = Perfil("cliente1", formato="png", ancho=20, alto=25, unidad="cm", dpi=300,
               autor="Yo", copyright="© Yo")
    perfiles.guardar(p)
    assert (rutas.perfiles_dir() / "cliente1.json").is_file()
    assert perfiles.cargar("cliente1") == p
    assert perfiles.listar() == ["cliente1"]


def test_guardar_rechaza_invalido():
    with pytest.raises(PerfilError) as e:
        perfiles.guardar(Perfil("p", dpi=0))
    assert "dpi" in e.value.errores


def test_version_futura_rechazada():
    (rutas.perfiles_dir() / "x.json").write_text(json.dumps({"nombre": "x", "version": 99}))
    with pytest.raises(PerfilError):
        perfiles.cargar("x")


def test_version_antigua_y_claves_desconocidas():
    (rutas.perfiles_dir() / "x.json").write_text(
        json.dumps({"nombre": "x", "formato": "png", "campo_viejo": 1}))
    p = perfiles.cargar("x")
    assert p.formato == "png" and p.version == perfiles.VERSION


def test_cargar_todos_omite_danados():
    perfiles.guardar(Perfil("bueno"))
    (rutas.perfiles_dir() / "malo.json").write_text("{no json")
    assert [p.nombre for p in perfiles.cargar_todos()] == ["bueno"]


def test_renombrar_borrar_duplicar():
    perfiles.guardar(Perfil("a"))
    perfiles.renombrar("a", "b")
    assert perfiles.listar() == ["b"]
    copia = perfiles.duplicar("b")
    assert copia.nombre == "b copia"
    assert perfiles.duplicar("b").nombre == "b copia 2"
    perfiles.borrar("b")
    assert perfiles.listar() == ["b copia", "b copia 2"]


def test_renombrar_a_existente_falla():
    perfiles.guardar(Perfil("a"))
    perfiles.guardar(Perfil("b"))
    with pytest.raises(PerfilError):
        perfiles.renombrar("a", "b")


def test_exportar_e_importar_con_icc(tmp_path, icc_adobe, monkeypatch):
    perfiles.guardar(Perfil("cliente1", icc=icc_adobe))
    destino = tmp_path / "cliente1.json"
    perfiles.exportar("cliente1", destino)
    assert "icc_embebido" in json.loads(destino.read_text())
    # Otro equipo: biblioteca vacía
    monkeypatch.setenv("PERFILADOR_HOME", str(tmp_path / "otro"))
    p = perfiles.leer_exportado(destino)
    assert p.icc == icc_adobe
    assert color.listar_icc() == [icc_adobe]
    assert perfiles.listar() == []  # leer no guarda


def test_exportar_srgb_sin_icc(tmp_path):
    perfiles.guardar(Perfil("web"))
    destino = tmp_path / "web.json"
    perfiles.exportar("web", destino)
    assert "icc_embebido" not in json.loads(destino.read_text())
    assert perfiles.leer_exportado(destino).icc == "srgb"


# --- Fix round 1: archivos dañados, tipos inválidos, ICC embebido malformado ---

@pytest.mark.parametrize("contenido", [b"\xff\xfe\x00no utf8 \x80", b"[]", b"null", b"3"])
def test_cargar_dañado_lanza_perfilerror_y_cargar_todos_omite(contenido):
    perfiles.guardar(Perfil("bueno"))
    (rutas.perfiles_dir() / "malo.json").write_bytes(contenido)
    with pytest.raises(PerfilError):
        perfiles.cargar("malo")
    assert [p.nombre for p in perfiles.cargar_todos()] == ["bueno"]


@pytest.mark.parametrize("campo,valor", [
    ("calidad", "90"), ("compresion_png", None), ("ancho", "10"), ("alto", "10"),
    ("dpi", "72"), ("dpi", True), ("calidad", True), ("ancho", True),
    ("ancho", float("inf")), ("alto", float("nan")),
    ("formato", 3), ("unidad", None), ("encuadre", []), ("ancla", 1),
    ("relleno", 5), ("icc", None), ("intento", 1), ("compresion_tiff", 1),
    ("metadatos", 1), ("nombre", None), ("carpeta_salida", 3),
    ("mostrar_en_finder", "si"), ("no_ampliar", 1), ("punto_negro", None),
    ("autor", 3), ("copyright", []),
])
def test_tipos_invalidos_dan_error_de_campo(campo, valor):
    perfil = Perfil("p")
    setattr(perfil, campo, valor)
    assert campo in perfiles.validar(perfil)


def _exportado(tmp_path, emb):
    d = perfiles.a_dict(Perfil("x"))
    d["icc_embebido"] = emb
    ruta = tmp_path / "x.json"
    ruta.write_text(json.dumps(d))
    return ruta


@pytest.mark.parametrize("emb", [
    {"nombre": "a.icc"},
    {"nombre": "a.icc", "datos": "@@no base64@@"},
    {"nombre": "a.icc", "datos": "bm8gc295IGljYw=="},
    {"datos": "AAAA"},
    "texto",
])
def test_leer_exportado_icc_malformado(tmp_path, emb):
    with pytest.raises(PerfilError):
        perfiles.leer_exportado(_exportado(tmp_path, emb))


def test_leer_exportado_no_objeto_o_tipos_malos(tmp_path):
    r = tmp_path / "y.json"
    r.write_text("[]")
    with pytest.raises(PerfilError):
        perfiles.leer_exportado(r)
    r.write_text('{"nombre": "x", "dpi": null, "version": "a"}')
    with pytest.raises(PerfilError):
        perfiles.leer_exportado(r)


def test_validar_nombre_guion_mensaje():
    assert perfiles.validar_nombre("-web") == "El nombre no puede empezar con guion"


def test_exportar_importar_mismo_home_reutiliza_icc(tmp_path, icc_adobe):
    perfiles.guardar(Perfil("cliente1", icc=icc_adobe))
    destino = tmp_path / "c.json"
    perfiles.exportar("cliente1", destino)
    assert perfiles.leer_exportado(destino).icc == icc_adobe
    assert color.listar_icc() == [icc_adobe]


def test_exportar_icc_faltante_lanza_perfilerror(tmp_path, icc_adobe):
    perfiles.guardar(Perfil("cliente1", icc=icc_adobe))
    (rutas.icc_dir() / icc_adobe).unlink()
    with pytest.raises(PerfilError):
        perfiles.exportar("cliente1", tmp_path / "c.json")


def test_exportar_destino_ilegible_lanza_perfilerror(tmp_path):
    perfiles.guardar(Perfil("web"))
    with pytest.raises(PerfilError):
        perfiles.exportar("web", tmp_path / "no_existe" / "c.json")


def test_importar_icc_embebido_con_nombre_peligroso(tmp_path, icc_adobe):
    perfiles.guardar(Perfil("cliente1", icc=icc_adobe))
    destino = tmp_path / "c.json"
    perfiles.exportar("cliente1", destino)
    d = json.loads(destino.read_text())
    d["icc_embebido"]["nombre"] = ".."
    destino.write_text(json.dumps(d))
    with pytest.raises(PerfilError):
        perfiles.leer_exportado(destino)


# --- «Igual al origen» ---

def _todo_origen(**cambios) -> Perfil:
    return Perfil("p", formato="origen", encuadre="origen", dpi="origen", icc="origen",
                  ancho=None, alto=None, **cambios)


def test_origen_es_valido_en_los_cuatro_campos():
    assert perfiles.validar(_todo_origen()) == {}


def test_encuadre_origen_no_exige_tamano():
    assert perfiles.validar(Perfil("p", encuadre="origen", ancho=None, alto=None)) == {}


def test_formato_origen_admite_icc_cmyk(icc_fogra):
    assert perfiles.validar(Perfil("p", formato="origen", icc=icc_fogra)) == {}


@pytest.mark.parametrize("valor", ["300", "otro", 0, None])
def test_dpi_texto_que_no_es_origen_falla(valor):
    assert "dpi" in perfiles.validar(Perfil("p", dpi=valor))


def test_origen_no_vale_en_otros_campos():
    assert "unidad" in perfiles.validar(Perfil("p", unidad="origen"))
    assert "metadatos" in perfiles.validar(Perfil("p", metadatos="origen"))


def test_guardar_y_cargar_origen():
    perfiles.guardar(_todo_origen())
    d = json.loads((rutas.perfiles_dir() / "p.json").read_text())
    assert d["formato"] == d["encuadre"] == d["dpi"] == d["icc"] == "origen"
    assert d["version"] == perfiles.VERSION
    assert perfiles.cargar("p") == _todo_origen()


def test_perfil_v1_se_carga_en_v2():
    (rutas.perfiles_dir() / "x.json").write_text(json.dumps(
        {"nombre": "x", "formato": "png", "dpi": 300, "version": 1}))
    p = perfiles.cargar("x")
    assert (p.formato, p.dpi, p.version) == ("png", 300, perfiles.VERSION)


def test_exportar_icc_origen_sin_embebido(tmp_path):
    perfiles.guardar(_todo_origen())
    perfiles.exportar("p", tmp_path / "p.json")
    d = json.loads((tmp_path / "p.json").read_text())
    assert "icc_embebido" not in d and d["icc"] == "origen"


def test_recortar_sin_escalar_es_valido():
    assert perfiles.validar(Perfil("p", encuadre="recortar_sin_escalar", ancho=1000,
                                   alto=1000)) == {}


def test_version_3():
    assert perfiles.VERSION == 3


def test_mensaje_cmyk_dice_jpg(icc_fogra):
    assert perfiles.validar(Perfil("p", icc=icc_fogra, formato="png"))["icc"] == \
        "Un perfil CMYK solo se admite con JPG o TIFF"
