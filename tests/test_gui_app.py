# archivo: tests/test_gui_app.py
from imagenes import foto
from perfilador.gui import app
from perfilador.perfiles import Perfil

P = Perfil("cliente1", ancho=20, alto=20)


def test_lote_pequeno_solo_notifica(tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(app.sistema, "notificar", lambda t, m: avisos.append(m))
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(3)]
    assert app.procesar_con_gui(P, rutas) == 0
    assert avisos == ["3 imágenes → cliente1"]


def test_lote_grande_con_progreso(qtbot, tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(app.sistema, "notificar", lambda t, m: avisos.append(m))
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(12)]
    ventana, trabajo = app.iniciar_con_progreso(P, rutas)
    qtbot.addWidget(ventana)
    qtbot.waitUntil(lambda: ventana.boton_cerrar.isVisible(), timeout=60000)
    trabajo.wait()
    assert trabajo.resumen.correctas == 12
    assert ventana.barra.value() == 12
    assert ventana.carpeta == tmp_path / "F" / "cliente1"
    assert avisos == ["12 imágenes → cliente1"]


def test_error_inesperado_igual_termina(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(app.sistema, "notificar", lambda t, m: None)

    def roto(*a, **k):
        raise RuntimeError("pool roto")

    monkeypatch.setattr(app.lote, "procesar", roto)
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(12)]
    ventana, trabajo = app.iniciar_con_progreso(P, rutas)
    qtbot.addWidget(ventana)
    qtbot.waitUntil(lambda: ventana.boton_cerrar.isVisible(), timeout=60000)
    trabajo.wait()
    assert trabajo.resumen.errores
    assert app._codigo(trabajo.resumen) == 1
