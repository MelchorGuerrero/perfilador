# archivo: tests/test_gui_dialogos.py
from perfilador.gui.dialogos import DialogoElegirPerfil, VentanaProgreso


def test_ventana_progreso_cancelar(qtbot):
    v = VentanaProgreso("x")
    qtbot.addWidget(v)
    v.show()
    v.actualizar(1, 10, "a.jpg")
    assert v.etiqueta.text() == "1 de 10 · a.jpg"
    v.boton_cancelar.click()
    assert v.cancelado
    v.terminar("listo", None)
    assert v.boton_cerrar.isVisible() and not v.boton_abrir.isVisible()


def test_dialogo_elegir(qtbot):
    d = DialogoElegirPerfil(["a", "b"])
    qtbot.addWidget(d)
    assert d.elegido() == "a"
    d.lista.setCurrentRow(1)
    assert d.elegido() == "b"
    vacio = DialogoElegirPerfil([])
    qtbot.addWidget(vacio)
    assert not vacio.boton_procesar.isEnabled() and vacio.elegido() is None
