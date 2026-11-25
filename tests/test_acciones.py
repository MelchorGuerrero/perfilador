# archivo: tests/test_acciones.py
import plistlib

from perfilador.lote import Resumen
from perfilador.mac import acciones, sistema
from perfilador.perfiles import Perfil


def _leer(wf, archivo):
    with open(wf / "Contents" / archivo, "rb") as f:
        return plistlib.load(f)


def test_sincronizar_crea_acciones(tmp_path, monkeypatch):
    monkeypatch.setenv("PERFILADOR_EXEC", "/Apps/Perfilador.app/Contents/MacOS/perfilador")
    creadas = acciones.sincronizar([Perfil("cliente1"), Perfil("oculto", mostrar_en_finder=False)])
    nombres = sorted(p.name for p in creadas)
    assert nombres == ["Perfilador - cliente1.workflow", "Perfilador….workflow"]
    wf = tmp_path / "Services" / "Perfilador - cliente1.workflow"
    info = _leer(wf, "Info.plist")
    assert info["NSServices"][0]["NSMenuItem"]["default"] == "Perfilador: cliente1"
    doc = _leer(wf, "document.wflow")
    cmd = doc["actions"][0]["action"]["ActionParameters"]["COMMAND_STRING"]
    assert cmd == ('/Apps/Perfilador.app/Contents/MacOS/perfilador procesar --gui '
                   '--perfil cliente1 "$@"')
    assert doc["workflowMetaData"]["workflowTypeIdentifier"] == "com.apple.Automator.servicesMenu"


def test_nombre_con_espacios_se_entrecomilla():
    assert "--perfil 'cliente 1'" in acciones.comando("cliente 1")


def test_sincronizar_borra_las_que_sobran_y_respeta_ajenas(tmp_path):
    servicios = tmp_path / "Services"
    acciones.sincronizar([Perfil("a"), Perfil("b")])
    (servicios / "Otra cosa.workflow").mkdir()
    acciones.sincronizar([Perfil("b")])
    assert sorted(p.name for p in servicios.iterdir()) == [
        "Otra cosa.workflow", "Perfilador - b.workflow", "Perfilador….workflow"]


def test_quitar(tmp_path):
    acciones.sincronizar([Perfil("a")])
    acciones.quitar()
    assert list((tmp_path / "Services").iterdir()) == []


def test_sin_carpeta_de_servicios_no_hace_nada(monkeypatch):
    monkeypatch.delenv("PERFILADOR_SERVICES_DIR")
    monkeypatch.setattr(acciones.sys, "platform", "linux")
    assert acciones.sincronizar([Perfil("a")]) == []


def test_texto_resumen():
    r = Resumen(total=50, correctas=48, errores=[("a", "x"), ("b", "y")])
    assert sistema.texto_resumen(r, "cliente1") == "48 imágenes → cliente1 (2 errores)"
    assert sistema.texto_resumen(Resumen(total=1, correctas=1), "c") == "1 imagen → c"


def test_notificar_fuera_de_mac_no_hace_nada(monkeypatch):
    monkeypatch.setattr(sistema.sys, "platform", "linux")
    monkeypatch.setattr(sistema.subprocess, "run", lambda *a, **k: 1 / 0)
    sistema.notificar("t", "m")
