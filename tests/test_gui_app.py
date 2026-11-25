# archivo: tests/test_gui_app.py
from imagenes import foto
from perfilador.gui import app
from perfilador.perfiles import Perfil

P = Perfil("cliente1", ancho=20, alto=20)


def test_lote_pequeno_solo_notifica(tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(app.plataforma.actual(), "notificar", lambda t, m: avisos.append(m))
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(3)]
    assert app.procesar_con_gui(P, rutas) == 0
    assert avisos == ["3 imágenes → cliente1"]


def test_lote_grande_con_progreso(qtbot, tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(app.plataforma.actual(), "notificar", lambda t, m: avisos.append(m))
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
    monkeypatch.setattr(app.plataforma.actual(), "notificar", lambda t, m: None)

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


def test_elegir_con_perfil_invalido_notifica_y_sale_2(qtbot, monkeypatch):
    from perfilador import perfiles
    perfiles.guardar(Perfil("x"))
    import json
    from perfilador import rutas
    ruta = rutas.perfiles_dir() / "x.json"
    d = json.loads(ruta.read_text())
    d["dpi"] = 0
    ruta.write_text(json.dumps(d))

    class Falso:
        def __init__(self, nombres):
            pass

        def exec(self):
            return 1

        def elegido(self):
            return "x"

    avisos = []
    monkeypatch.setattr(app, "DialogoElegirPerfil", Falso)
    monkeypatch.setattr(app.plataforma.actual(), "notificar", lambda t, m: avisos.append(m))
    assert app.elegir_y_procesar([]) == 2
    assert len(avisos) == 1
