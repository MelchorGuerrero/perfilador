# archivo: tests/test_gui_formulario.py
import pytest

from conftest import FOGRA
from perfilador.gui.formulario import FormularioPerfil
from perfilador.perfiles import Perfil


@pytest.fixture
def form(qtbot):
    f = FormularioPerfil()
    qtbot.addWidget(f)
    return f


def test_ida_y_vuelta(form, icc_adobe):
    form.recargar_icc()
    p = Perfil("cliente1", carpeta_salida="entrega", mostrar_en_finder=False, formato="png",
               ancho=20, alto=None, unidad="cm", no_ampliar=True, encuadre="limitar",
               ancla="abajo-der", relleno="#112233", dpi=300, icc=icc_adobe, intento="relativo",
               punto_negro=False, calidad=70, compresion_png=9, compresion_tiff="zip",
               metadatos="quitar_todo", autor="Yo", copyright="© Yo")
    form.set_perfil(p)
    assert form.perfil() == p


def test_cambio_emite_senal(form, qtbot):
    with qtbot.waitSignal(form.cambiado, timeout=1000):
        form.dpi.setValue(300)


def test_set_perfil_no_emite(form, qtbot):
    with qtbot.assertNotEmitted(form.cambiado):
        form.set_perfil(Perfil("otro", dpi=150))


def test_campos_dependientes_del_formato(form):
    form.set_perfil(Perfil("p", formato="jpeg"))
    f = form._f_formato
    assert f.isRowVisible(1) and not f.isRowVisible(2) and not f.isRowVisible(3)
    form.set_perfil(Perfil("p", formato="png"))
    assert not f.isRowVisible(1) and f.isRowVisible(2)
    form.set_perfil(Perfil("p", formato="tiff"))
    assert f.isRowVisible(3)


def test_campos_dependientes_del_encuadre(form):
    f = form._f_encuadre
    form.set_perfil(Perfil("p", encuadre="recortar"))
    assert f.isRowVisible(1) and not f.isRowVisible(2)
    form.set_perfil(Perfil("p", encuadre="encajar"))
    assert not f.isRowVisible(1) and f.isRowVisible(2)
    form.set_perfil(Perfil("p", encuadre="limitar"))
    assert not f.isRowVisible(1) and not f.isRowVisible(2)


def test_ancho_vacio_es_none(form):
    form.ancho.setText("")
    assert form.perfil().ancho is None


def test_mostrar_errores(form):
    form.mostrar_errores({"dpi": "Debe ser un entero mayor que 0"})
    assert form.errores["dpi"].text() == "Debe ser un entero mayor que 0"
    assert not form.errores["dpi"].isHidden()
    form.mostrar_errores({})
    assert form.errores["dpi"].isHidden()


def test_importar_icc(form, monkeypatch):
    monkeypatch.setattr(form, "_pedir_archivo_icc", lambda: FOGRA)
    form.boton_importar_icc.click()
    assert form.perfil().icc == "FOGRA39L_coated.icc"
    assert "CMYK" in form.info_icc.text()


def test_icc_desaparecido_se_conserva(form):
    form.set_perfil(Perfil("p", icc="borrado.icc"))
    assert form.perfil().icc == "borrado.icc"


def test_texto_de_la_casilla_del_menu(form):
    assert form.mostrar_en_finder.text() == "Mostrar en el menú de clic derecho"


def _todo_origen():
    return Perfil("p", formato="origen", encuadre="origen", dpi="origen", icc="origen",
                  ancho=None, alto=None)


def test_ida_y_vuelta_origen(form):
    form.set_perfil(_todo_origen())
    assert form.perfil() == _todo_origen()
    form.dpi_origen.setChecked(False)
    form.dpi.setValue(150)
    assert form.perfil().dpi == 150


def test_dpi_origen_desactiva_el_numero(form):
    form.set_perfil(Perfil("p", dpi="origen"))
    assert form.dpi_origen.isChecked() and not form.dpi.isEnabled()
    form.set_perfil(Perfil("p", dpi=300))
    assert not form.dpi_origen.isChecked() and form.dpi.isEnabled()


def test_formato_origen_muestra_todas_las_compresiones(form):
    form.set_perfil(Perfil("p", formato="origen"))
    f = form._f_formato
    assert f.isRowVisible(1) and f.isRowVisible(2) and f.isRowVisible(3)


def test_encuadre_origen_oculta_tamano_y_relleno(form):
    form.set_perfil(Perfil("p", encuadre="origen", ancho=None, alto=None))
    assert not form._f_formato.isRowVisible(form._fila_tamano)
    assert not form._f_formato.isRowVisible(form._fila_no_ampliar)
    assert not form._f_encuadre.isRowVisible(1) and not form._f_encuadre.isRowVisible(2)
    form.set_perfil(Perfil("p"))
    assert form._f_formato.isRowVisible(form._fila_tamano)


def test_icc_origen_oculta_intento(form):
    form.set_perfil(Perfil("p", icc="origen"))
    assert form.icc.currentData() == "origen"
    assert not form._f_color.isRowVisible(2) and not form._f_color.isRowVisible(3)
    form.set_perfil(Perfil("p"))
    assert form._f_color.isRowVisible(2)


def test_textos_igual_al_origen(form):
    assert form.formato.itemText(0) == "Igual al origen"
    assert form.icc.itemText(0) == "Igual al origen"
    assert form.radios_encuadre["origen"].text() == "Igual al origen"
    assert form.dpi_origen.text() == "Igual al origen"


def test_recortar_sin_escalar_muestra_ancla_y_relleno(form):
    form.set_perfil(Perfil("p", encuadre="recortar_sin_escalar", ancla="abajo"))
    f = form._f_encuadre
    assert f.isRowVisible(1) and f.isRowVisible(2)
    assert not form._f_formato.isRowVisible(form._fila_no_ampliar)
    assert form.radios_encuadre["recortar_sin_escalar"].text() == "Recortar sin escalar"
    assert form.perfil().encuadre == "recortar_sin_escalar"


def test_icc_desde_imagen(form, monkeypatch, tmp_path):
    from conftest import ADOBE
    from imagenes import foto
    src = foto(tmp_path / "a.jpg", icc_profile=ADOBE.read_bytes())
    monkeypatch.setattr(form, "_pedir_imagen_icc", lambda: src)
    assert form.boton_icc_imagen.text() == "Desde imagen…"
    form.boton_icc_imagen.click()
    assert form.perfil().icc == "Compatible with Adobe RGB (1998).icc"


def test_icc_desde_imagen_sin_perfil_avisa(form, monkeypatch, tmp_path):
    from imagenes import foto
    src = foto(tmp_path / "a.png")
    monkeypatch.setattr(form, "_pedir_imagen_icc", lambda: src)
    form.set_perfil(Perfil("p"))
    form.boton_icc_imagen.click()
    assert "no tiene perfil ICC" in form.errores["icc"].text()
    assert not form.errores["icc"].isHidden()
    assert form.perfil().icc == "srgb"


def test_icc_desde_imagen_cancelado(form, monkeypatch):
    monkeypatch.setattr(form, "_pedir_imagen_icc", lambda: None)
    form.boton_icc_imagen.click()
    assert form.perfil().icc == "srgb"


def test_formato_jpeg_se_muestra_como_jpg(form):
    i = form.formato.findData("jpeg")
    assert form.formato.itemText(i) == "JPG"


# --- Ayudas emergentes (tooltips) ---

def _etiqueta(form_layout, campo):
    for fila in range(form_layout.rowCount()):
        item = form_layout.itemAt(fila, form_layout.ItemRole.FieldRole)
        if item is None:
            continue
        caja = item.layout() or item.widget()
        if caja is campo or _contiene(caja, campo):
            return form_layout.itemAt(fila, form_layout.ItemRole.LabelRole).widget()
    raise AssertionError("campo no encontrado")


def _contiene(caja, widget) -> bool:
    from PySide6.QtWidgets import QLayout
    if not isinstance(caja, QLayout):
        return False
    for i in range(caja.count()):
        it = caja.itemAt(i)
        if it.widget() is widget or (it.layout() and _contiene(it.layout(), widget)):
            return True
    return False


def test_campos_dificiles_tienen_ayuda_en_campo_y_etiqueta(form):
    casos = [
        (form._f_color, form.intento), (form._f_color, form.icc),
        (form._f_formato, form.formato), (form._f_formato, form.calidad),
        (form._f_formato, form.compresion_png), (form._f_formato, form.compresion_tiff),
        (form._f_formato, form.ancho), (form._f_formato, form.dpi),
        (form._f_encuadre, form._contenedor_ancla), (form._f_encuadre, form.relleno),
    ]
    for layout, campo in casos:
        assert len(campo.toolTip()) > 20, campo
        assert _etiqueta(layout, campo).toolTip() == campo.toolTip(), campo


def test_casillas_y_modos_tienen_ayuda(form):
    for w in (form.punto_negro, form.no_ampliar, form.dpi_origen, form.mostrar_en_finder,
              form.metadatos, form.carpeta_salida, *form.radios_encuadre.values()):
        assert len(w.toolTip()) > 20, w.text() if hasattr(w, "text") else w


def test_opciones_de_los_desplegables_tienen_ayuda(form):
    from PySide6.QtCore import Qt
    for combo in (form.intento, form.metadatos, form.compresion_tiff, form.formato):
        for i in range(combo.count()):
            assert combo.itemData(i, Qt.ItemDataRole.ToolTipRole), (combo, i)
    assert form.icc.itemData(form.icc.findData("origen"), Qt.ItemDataRole.ToolTipRole)


def test_ayuda_en_texto_enriquecido_para_que_se_ajuste(form):
    assert form.intento.toolTip().startswith("<p>")


def test_ayuda_icc_origen_sobrevive_a_recargar(form, icc_adobe):
    from PySide6.QtCore import Qt
    form.recargar_icc()
    assert form.icc.itemData(form.icc.findData("origen"), Qt.ItemDataRole.ToolTipRole)
