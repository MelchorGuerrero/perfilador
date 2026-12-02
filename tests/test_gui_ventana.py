# archivo: tests/test_gui_ventana.py
import json

import pytest

from perfilador import perfiles
from perfilador.gui.ventana import MARCA, VentanaPrincipal
from perfilador.perfiles import Perfil


def _acciones(home):
    return home.parent / "xdg-data" / "nemo" / "actions"


def _nombres(v):
    return [v.lista.item(i).text() for i in range(v.lista.count())]


def _sin_dialogos(v, monkeypatch):
    """Ningún test puede abrir un diálogo modal real (colgaría la suite)."""
    monkeypatch.setattr(v, "_preguntar_descartar", lambda: "descartar")
    monkeypatch.setattr(v, "_avisar", lambda texto: None)


@pytest.fixture
def ventana(qtbot, monkeypatch):
    perfiles.guardar(Perfil("a"))
    perfiles.guardar(Perfil("b"))
    v = VentanaPrincipal()
    _sin_dialogos(v, monkeypatch)
    qtbot.addWidget(v)
    return v


def test_sin_perfiles_crea_cliente1(qtbot, monkeypatch):
    v = VentanaPrincipal()
    _sin_dialogos(v, monkeypatch)
    qtbot.addWidget(v)
    assert _nombres(v) == ["cliente1"]


def test_carga_el_primero(ventana):
    assert ventana.formulario.perfil().nombre == "a"
    assert not ventana.boton_guardar.isEnabled()


def test_editar_marca_y_guardar(ventana, home):
    ventana.formulario.dpi.setValue(300)
    assert _nombres(ventana)[0] == MARCA + "a"
    assert ventana.boton_guardar.isEnabled()
    ventana.boton_guardar.click()
    assert perfiles.cargar("a").dpi == 300
    assert _nombres(ventana) == ["a", "b"]
    assert (_acciones(home) / "perfilador-a.nemo_action").is_file()


def test_errores_bloquean_guardar(ventana):
    ventana.formulario.relleno.setText("rojo")
    assert not ventana.boton_guardar.isEnabled()
    assert ventana.formulario.errores["relleno"].text()


def test_nombre_repetido_es_error(ventana):
    ventana.formulario.nombre.setText("b")
    assert "nombre" in ventana.errores_actuales()
    assert not ventana.boton_guardar.isEnabled()


def test_renombrar_al_guardar(ventana, home):
    ventana.formulario.nombre.setText("cliente1")
    ventana.guardar()
    assert perfiles.listar() == ["b", "cliente1"]
    assert not (_acciones(home) / "perfilador-a.nemo_action").exists()
    assert (_acciones(home) / "perfilador-cliente1.nemo_action").is_file()


def test_cambiar_de_perfil_con_cambios(ventana, monkeypatch):
    ventana.formulario.dpi.setValue(300)
    monkeypatch.setattr(ventana, "_preguntar_descartar", lambda: "cancelar")
    ventana.lista.setCurrentRow(1)
    assert ventana.formulario.perfil().nombre == "a"
    monkeypatch.setattr(ventana, "_preguntar_descartar", lambda: "descartar")
    ventana.lista.setCurrentRow(1)
    assert ventana.formulario.perfil().nombre == "b"
    assert perfiles.cargar("a").dpi == 72
    assert _nombres(ventana) == ["a", "b"]


def test_cambiar_de_perfil_guardando(ventana, monkeypatch):
    ventana.formulario.dpi.setValue(300)
    monkeypatch.setattr(ventana, "_preguntar_descartar", lambda: "guardar")
    ventana.lista.setCurrentRow(1)
    assert perfiles.cargar("a").dpi == 300
    assert ventana.formulario.perfil().nombre == "b"


def test_nuevo_y_duplicar(ventana):
    ventana.nuevo()
    assert "perfil nuevo" in perfiles.listar()
    assert ventana.formulario.perfil().nombre == "perfil nuevo"
    ventana.duplicar()
    assert ventana.formulario.perfil().nombre == "perfil nuevo copia"


def test_borrar(ventana, monkeypatch):
    monkeypatch.setattr(ventana, "_confirmar", lambda texto: False)
    ventana.borrar()
    assert perfiles.listar() == ["a", "b"]
    monkeypatch.setattr(ventana, "_confirmar", lambda texto: True)
    ventana.borrar()
    assert perfiles.listar() == ["b"]
    assert ventana.formulario.perfil().nombre == "b"


def test_exportar_e_importar(ventana, monkeypatch, tmp_path):
    destino = tmp_path / "a.json"
    monkeypatch.setattr(ventana, "_pedir_ruta_exportar", lambda sugerido: destino)
    ventana.exportar()
    assert json.loads(destino.read_text())["nombre"] == "a"
    monkeypatch.setattr(ventana, "_pedir_ruta_importar", lambda: destino)
    monkeypatch.setattr(ventana, "_preguntar_reemplazo", lambda nombre: "renombrar")
    ventana.importar()
    assert perfiles.listar() == ["a", "a 2", "b"]
    assert ventana.formulario.perfil().nombre == "a 2"


def test_importar_cancelado(ventana, monkeypatch, tmp_path):
    destino = tmp_path / "a.json"
    perfiles.exportar("a", destino)
    monkeypatch.setattr(ventana, "_pedir_ruta_importar", lambda: destino)
    monkeypatch.setattr(ventana, "_preguntar_reemplazo", lambda nombre: "cancelar")
    ventana.importar()
    assert perfiles.listar() == ["a", "b"]


def test_cerrar_con_cambios_pregunta(ventana, monkeypatch):
    ventana.show()
    ventana.formulario.dpi.setValue(300)
    monkeypatch.setattr(ventana, "_preguntar_descartar", lambda: "cancelar")
    assert not ventana.close()
    monkeypatch.setattr(ventana, "_preguntar_descartar", lambda: "descartar")
    assert ventana.close()


def _contar_preguntas(v, monkeypatch, decision="descartar"):
    n = []
    monkeypatch.setattr(v, "_preguntar_descartar", lambda: (n.append(1), decision)[1])
    return n


def test_nuevo_pregunta_una_sola_vez(ventana, monkeypatch):
    ventana.formulario.dpi.setValue(300)
    n = _contar_preguntas(ventana, monkeypatch)
    ventana.nuevo()
    assert len(n) == 1
    assert ventana.formulario.perfil().nombre == "perfil nuevo"


def test_duplicar_pregunta_una_sola_vez(ventana, monkeypatch):
    ventana.formulario.dpi.setValue(300)
    n = _contar_preguntas(ventana, monkeypatch)
    ventana.duplicar()
    assert len(n) == 1
    assert ventana.formulario.perfil().nombre == "a copia"


def test_importar_pregunta_una_sola_vez(ventana, monkeypatch, tmp_path):
    destino = tmp_path / "a.json"
    perfiles.exportar("a", destino)
    ventana.formulario.dpi.setValue(300)
    n = _contar_preguntas(ventana, monkeypatch)
    monkeypatch.setattr(ventana, "_pedir_ruta_importar", lambda: destino)
    monkeypatch.setattr(ventana, "_preguntar_reemplazo", lambda nombre: "renombrar")
    ventana.importar()
    assert len(n) == 1
    assert ventana.formulario.perfil().nombre == "a 2"


def test_importar_selector_cancelado_no_pregunta(ventana, monkeypatch):
    ventana.formulario.dpi.setValue(300)
    n = _contar_preguntas(ventana, monkeypatch)
    monkeypatch.setattr(ventana, "_pedir_ruta_importar", lambda: None)
    ventana.importar()
    assert n == []
    assert ventana.sucio()


def test_perfil_danado_mantiene_seleccion(ventana):
    from perfilador import rutas
    (rutas.perfiles_dir() / "zz.json").write_text("{no es json")
    ventana._recargar_lista(elegir="a")
    ventana.lista.setCurrentRow(ventana.lista.count() - 1)
    assert ventana.lista.currentItem().text() == "a"
    assert ventana.formulario.perfil().nombre == "a"


def test_borrar_el_ultimo_sincroniza_el_recreado(qtbot, monkeypatch, home):
    perfiles.guardar(Perfil("solo"))
    v = VentanaPrincipal()
    _sin_dialogos(v, monkeypatch)
    qtbot.addWidget(v)
    monkeypatch.setattr(v, "_confirmar", lambda texto: True)
    v.borrar()
    assert perfiles.listar() == ["cliente1"]
    assert (_acciones(home) / "perfilador-cliente1.nemo_action").is_file()
    assert not (_acciones(home) / "perfilador-solo.nemo_action").exists()


def test_cerrar_guardando_con_errores_avisa(ventana, monkeypatch):
    ventana.show()
    ventana.formulario.relleno.setText("rojo")
    avisos = []
    monkeypatch.setattr(ventana, "_preguntar_descartar", lambda: "guardar")
    monkeypatch.setattr(ventana, "_avisar", lambda t: avisos.append(t))
    assert not ventana.close()
    assert len(avisos) == 1


def test_duplicar_tras_guardar_con_renombre(ventana, monkeypatch):
    ventana.formulario.nombre.setText("z")
    ventana.formulario.dpi.setValue(300)
    monkeypatch.setattr(ventana, "_preguntar_descartar", lambda: "guardar")
    ventana.duplicar()
    assert perfiles.listar() == ["b", "z", "z copia"]
    assert ventana.formulario.perfil().nombre == "z copia"


def test_importar_invalido_deja_estado_coherente(ventana, monkeypatch, tmp_path):
    destino = tmp_path / "a.json"
    perfiles.exportar("a", destino)
    def falla(p):
        raise perfiles.PerfilError("no se pudo guardar")

    monkeypatch.setattr(perfiles, "guardar", falla)
    avisos = []
    monkeypatch.setattr(ventana, "_avisar", lambda t: avisos.append(t))
    monkeypatch.setattr(ventana, "_pedir_ruta_importar", lambda: destino)
    monkeypatch.setattr(ventana, "_preguntar_reemplazo", lambda nombre: "renombrar")
    ventana.formulario.dpi.setValue(300)
    ventana.importar()
    assert len(avisos) == 1
    assert ventana.formulario.perfil().nombre == \
        ventana.lista.currentItem().text().removeprefix(MARCA)
    assert ventana.formulario.dpi.value() == 72   # el formulario se recargó del disco
    assert not ventana.sucio()


def test_duplicar_con_json_invalido_avisa_y_conserva_estado(ventana, monkeypatch):
    import json
    from perfilador import rutas
    ruta = rutas.perfiles_dir() / "a.json"
    d = json.loads(ruta.read_text())
    d["dpi"] = 0
    ruta.write_text(json.dumps(d))
    avisos = []
    monkeypatch.setattr(ventana, "_avisar", avisos.append)
    ventana.duplicar()
    assert len(avisos) == 1
    assert ventana._actual == "a" and ventana._guardado is not None
    assert ventana.formulario.perfil().nombre == "a"


def test_sincronizar_acciones_oserror_no_impide_guardar(ventana, monkeypatch):
    from perfilador.gui import ventana as modulo
    avisos = []
    monkeypatch.setattr(ventana, "_avisar", avisos.append)

    def roto(_):
        raise OSError("sin permiso")

    monkeypatch.setattr(modulo.plataforma.actual(), "sincronizar", roto)
    ventana.formulario.dpi.setValue(300)
    assert ventana.guardar() is True
    assert perfiles.cargar("a").dpi == 300
    assert len(avisos) == 1 and "sin permiso" in avisos[0]


def test_quitar_acciones_oserror_avisa(ventana, monkeypatch):
    from perfilador import plataforma
    avisos = []
    monkeypatch.setattr(ventana, "_avisar", avisos.append)

    def roto():
        raise OSError("sin permiso")

    monkeypatch.setattr(plataforma.actual(), "quitar", roto)
    ventana._quitar_acciones()
    assert len(avisos) == 1 and "sin permiso" in avisos[0]


def test_menu_lleva_el_nombre_del_gestor(ventana):
    menu = ventana.menuBar().actions()[0]
    assert menu.text() == "Nemo"
    textos = [a.text() for a in menu.menu().actions()]
    assert textos == ["Reinstalar acciones de Nemo", "Quitar acciones de Nemo"]


def test_quitar_acciones_desde_el_menu(ventana, home):
    ventana._sincronizar_acciones()   # la fixture no sincroniza al arrancar (ya hay perfiles)
    assert (_acciones(home) / "perfilador-elegir.nemo_action").exists()
    ventana._quitar_acciones()
    assert not list(_acciones(home).glob("perfilador-*"))


def test_vista_previa_se_colapsa_arrastrando(ventana, qtbot):
    ventana.show()
    qtbot.waitExposed(ventana)
    div = ventana.division_vertical
    assert div.isCollapsible(div.indexOf(ventana.previa))
    div.setSizes([div.height() // 2, div.height() // 2])
    assert ventana.previa.height() > 0
    div.setSizes([div.height(), 0])     # equivale a arrastrar el asa hasta el borde
    assert not ventana.previa.isVisible() or ventana.previa.height() == 0
    assert div.sizes()[1] == 0
    div.setSizes([div.height() // 2, div.height() // 2])
    assert ventana.previa.height() > 0


def test_vista_previa_empieza_colapsada_y_se_abre_al_elegir_imagen(ventana, qtbot, tmp_path):
    ventana.show()
    qtbot.waitExposed(ventana)
    div = ventana.division_vertical
    assert div.sizes()[1] == 0
    ventana.previa.set_imagen(tmp_path / "foto.jpg")
    assert div.sizes()[1] > 0


def test_app_empaquetada_sincroniza_en_cada_arranque(qtbot, monkeypatch, home):
    import sys
    perfiles.guardar(Perfil("a"))
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    v = VentanaPrincipal()
    _sin_dialogos(v, monkeypatch)
    qtbot.addWidget(v)
    qtbot.waitUntil(lambda: (_acciones(home) / "perfilador-a.nemo_action").is_file())


def test_sin_empaquetar_no_sincroniza_al_arrancar_si_hay_perfiles(ventana, qtbot, home):
    qtbot.wait(50)
    assert not _acciones(home).exists()


# --- desinstalar (solo la capa Mac lo ofrece) --------------------------------------------
def _textos_menu(v):
    return [a.text() for m in v.menuBar().actions() for a in m.menu().actions()]


def test_en_linux_no_hay_opcion_de_desinstalar(ventana):
    assert "Desinstalar Perfilador…" not in _textos_menu(ventana)


@pytest.fixture
def ventana_mac(qtbot, monkeypatch):
    monkeypatch.setenv("PERFILADOR_PLATAFORMA", "mac")
    perfiles.guardar(Perfil("a"))
    v = VentanaPrincipal()
    _sin_dialogos(v, monkeypatch)
    qtbot.addWidget(v)
    return v


def _capa_mac():
    from perfilador import plataforma
    return plataforma.actual()


def test_en_mac_hay_opcion_de_desinstalar(ventana_mac):
    assert "Desinstalar Perfilador…" in _textos_menu(ventana_mac)


def test_cancelar_desinstalar_no_toca_nada(ventana_mac, monkeypatch):
    llamadas = []
    monkeypatch.setattr(_capa_mac(), "desinstalar", lambda b: llamadas.append(b) or [])
    monkeypatch.setattr(ventana_mac, "_preguntar_desinstalar", lambda: None)
    ventana_mac.desinstalar()
    ventana_mac.show()
    ventana_mac.desinstalar()
    assert llamadas == []
    assert ventana_mac.isVisible()


@pytest.mark.parametrize("borrar", [False, True])
def test_aceptar_desinstala_informa_y_cierra_sin_preguntar(ventana_mac, monkeypatch, qtbot,
                                                           borrar):
    llamadas, informes, preguntas = [], [], []
    monkeypatch.setattr(_capa_mac(), "desinstalar",
                        lambda b: llamadas.append(b) or ["Acciones rápidas quitadas."])
    monkeypatch.setattr(ventana_mac, "_preguntar_desinstalar", lambda: borrar)
    monkeypatch.setattr(ventana_mac, "_informar", informes.append)
    monkeypatch.setattr(ventana_mac, "_preguntar_descartar",
                        lambda: preguntas.append(1) or "guardar")
    ventana_mac.show()
    ventana_mac.formulario.cambiado.emit()          # cambios sin guardar
    ventana_mac.desinstalar()
    assert llamadas == [borrar]
    assert informes == ["Acciones rápidas quitadas."]
    assert preguntas == []                           # no ofrece guardar (recrearía perfiles)
    assert not ventana_mac.isVisible()


def test_error_al_desinstalar_avisa_y_no_cierra(ventana_mac, monkeypatch):
    def roto(b):
        raise PermissionError("sin permiso")
    avisos = []
    monkeypatch.setattr(_capa_mac(), "desinstalar", roto)
    monkeypatch.setattr(ventana_mac, "_preguntar_desinstalar", lambda: False)
    monkeypatch.setattr(ventana_mac, "_avisar", avisos.append)
    ventana_mac.show()
    ventana_mac.desinstalar()
    assert avisos == ["No se pudo terminar la desinstalación: sin permiso"]
    assert ventana_mac.isVisible()


@pytest.mark.parametrize("boton, marcar, esperado", [
    ("Desinstalar", False, False), ("Desinstalar", True, True),
    ("Cancelar", True, None)])
def test_dialogo_de_desinstalar(ventana_mac, monkeypatch, boton, marcar, esperado):
    from PySide6.QtWidgets import QMessageBox

    def exec_falso(caja):
        assert "no va a la Papelera" in caja.informativeText()
        assert caja.defaultButton().text() == "Cancelar"
        assert caja.checkBox().text() == "Borrar también mis perfiles"
        assert not caja.checkBox().isChecked()
        caja.checkBox().setChecked(marcar)
        next(b for b in caja.buttons() if b.text() == boton).click()
        return 0
    monkeypatch.setattr(QMessageBox, "exec", exec_falso)
    assert ventana_mac._preguntar_desinstalar() is esperado


def test_boton_despliega_y_pliega_la_vista_previa(ventana, qtbot):
    # En macOS el asa del divisor no se ve y queda en el borde de la ventana: hace falta
    # una forma de abrir la vista previa que no dependa de arrastrarla.
    ventana.show()
    qtbot.waitExposed(ventana)
    div = ventana.division_vertical
    boton = ventana.boton_previa
    assert boton.isVisible() and not boton.isChecked()
    boton.click()
    assert div.sizes()[1] > 0 and boton.isChecked()
    boton.click()
    assert div.sizes()[1] == 0 and not boton.isChecked()


def test_boton_de_vista_previa_sigue_al_divisor(ventana, qtbot, tmp_path):
    ventana.show()
    qtbot.waitExposed(ventana)
    div = ventana.division_vertical
    ventana.previa.set_imagen(tmp_path / "foto.jpg")
    assert ventana.boton_previa.isChecked()
    div.moveSplitter(div.height(), 1)          # arrastrar el asa hasta el borde
    assert div.sizes()[1] == 0
    assert not ventana.boton_previa.isChecked()
