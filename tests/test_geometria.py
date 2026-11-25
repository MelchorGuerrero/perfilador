# archivo: tests/test_geometria.py
import pytest

from perfilador.geometria import a_px, marco_en_origen, planificar, tamano_final


def test_unidades():
    assert a_px(1080, "px", 72) == 1080
    assert a_px(2.54, "cm", 300) == 300
    assert a_px(20, "cm", 300) == 2362
    assert a_px(2, "in", 150) == 300
    assert a_px(None, "px", 72) is None


def test_recortar_centrado_horizontal():
    p = planificar((3000, 2000), 1000, 1000, "recortar")
    assert p.escala_a == (1500, 1000)
    assert p.recorte == (250, 0, 1250, 1000)
    assert p.lienzo is None
    assert tamano_final(p) == (1000, 1000)


@pytest.mark.parametrize("ancla,caja", [
    ("izq", (0, 0, 1000, 1000)),
    ("der", (500, 0, 1500, 1000)),
    ("arriba-izq", (0, 0, 1000, 1000)),
    ("abajo-der", (500, 0, 1500, 1000)),
])
def test_recortar_anclas_horizontales(ancla, caja):
    assert planificar((3000, 2000), 1000, 1000, "recortar", ancla).recorte == caja


@pytest.mark.parametrize("ancla,caja", [
    ("arriba", (0, 0, 1000, 1000)),
    ("centro", (0, 250, 1000, 1250)),
    ("abajo", (0, 500, 1000, 1500)),
])
def test_recortar_anclas_verticales(ancla, caja):
    assert planificar((2000, 3000), 1000, 1000, "recortar", ancla).recorte == caja


def test_recortar_no_ampliar_usa_lienzo():
    p = planificar((400, 300), 1000, 1000, "recortar", no_ampliar=True)
    assert p.escala_a == (400, 300)
    assert p.recorte == (0, 0, 400, 300)
    assert p.lienzo == (1000, 1000) and p.pegar_en == (300, 350)
    assert tamano_final(p) == (1000, 1000)


def test_encajar():
    p = planificar((3000, 2000), 1000, 1000, "encajar")
    assert p.escala_a == (1000, 667)
    assert p.lienzo == (1000, 1000) and p.pegar_en == (0, 166)
    assert p.recorte is None


def test_encajar_no_ampliar():
    p = planificar((300, 200), 1000, 1000, "encajar", no_ampliar=True)
    assert p.escala_a == (300, 200) and p.pegar_en == (350, 400)


def test_limitar_un_lado():
    assert planificar((3000, 2000), 1500, None, "limitar").escala_a == (1500, 1000)
    assert planificar((3000, 2000), None, 500, "limitar").escala_a == (750, 500)


def test_limitar_amplia_salvo_no_ampliar():
    assert planificar((300, 200), 600, 600, "limitar").escala_a == (600, 400)
    assert planificar((300, 200), 600, 600, "limitar", no_ampliar=True).escala_a == (300, 200)


def test_errores():
    with pytest.raises(ValueError):
        planificar((10, 10), None, None, "limitar")
    with pytest.raises(ValueError):
        planificar((10, 10), 5, None, "recortar")
    with pytest.raises(ValueError):
        a_px(1, "mm", 72)


def test_marco_en_origen():
    p = planificar((3000, 2000), 1000, 1000, "recortar")
    assert marco_en_origen(p) == (500, 0, 2500, 2000)
    assert marco_en_origen(planificar((3000, 2000), 1000, 1000, "encajar")) is None


# --- Recortar sin escalar ---

def test_sin_escalar_corta_los_dos_lados():
    p = planificar((3000, 2000), 1000, 1000, "recortar_sin_escalar")
    assert p.escala_a == (3000, 2000) and p.factor == 1.0
    assert p.recorte == (1000, 500, 2000, 1500)
    assert p.lienzo is None and tamano_final(p) == (1000, 1000)


@pytest.mark.parametrize("ancla,caja", [
    ("arriba-izq", (0, 0, 1000, 1000)),
    ("abajo-der", (2000, 1000, 3000, 2000)),
    ("izq", (0, 500, 1000, 1500)),
    ("arriba", (1000, 0, 2000, 1000)),
])
def test_sin_escalar_anclas(ancla, caja):
    assert planificar((3000, 2000), 1000, 1000, "recortar_sin_escalar", ancla).recorte == caja


def test_sin_escalar_foto_menor_que_el_cuadro_se_rellena():
    p = planificar((3000, 800), 1000, 1000, "recortar_sin_escalar")
    assert p.recorte == (1000, 0, 2000, 800)
    assert p.lienzo == (1000, 1000) and p.pegar_en == (0, 100)
    assert tamano_final(p) == (1000, 1000)


def test_sin_escalar_marco_en_origen():
    p = planificar((3000, 2000), 1000, 1000, "recortar_sin_escalar")
    assert marco_en_origen(p) == (1000, 500, 2000, 1500)
