# archivo: tests/test_gui_previa.py
from imagenes import foto
from perfilador.gui.previa import PanelPrevia
from perfilador.perfiles import Perfil


def test_previa_muestra_medidas(qtbot, tmp_path):
    panel = PanelPrevia()
    qtbot.addWidget(panel)
    panel.set_imagen(foto(tmp_path / "a.jpg", (3000, 2000)))
    panel.set_perfil(Perfil("p", encuadre="recortar", ancho=1000, alto=1000))
    qtbot.waitUntil(lambda: "px" in panel.info.text(), timeout=5000)
    assert panel.info.text().startswith("1000×1000 px · RGB")
    assert not panel.original.pixmap().isNull() and not panel.resultado.pixmap().isNull()


def test_previa_con_perfil_invalido(qtbot, tmp_path):
    panel = PanelPrevia()
    qtbot.addWidget(panel)
    panel.set_imagen(foto(tmp_path / "a.jpg"))
    panel.set_perfil(Perfil("p", dpi=0))
    qtbot.waitUntil(lambda: "Corrige" in panel.info.text(), timeout=2000)


def test_previa_imagen_danada(qtbot, tmp_path):
    malo = tmp_path / "malo.jpg"
    malo.write_bytes(b"x")
    panel = PanelPrevia()
    qtbot.addWidget(panel)
    panel.set_imagen(malo)
    panel.set_perfil(Perfil("p"))
    qtbot.waitUntil(lambda: "No se pudo" in panel.info.text(), timeout=5000)
