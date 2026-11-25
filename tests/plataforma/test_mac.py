# archivo: tests/plataforma/test_mac.py
import plistlib
import sys

import pytest

from perfilador.plataforma.mac import acciones, sistema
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
                   '--perfil=cliente1 "$@"')
    assert doc["workflowMetaData"]["workflowTypeIdentifier"] == "com.apple.Automator.servicesMenu"


def test_nombre_con_espacios_se_entrecomilla():
    assert "--perfil='cliente 1'" in acciones.comando("cliente 1")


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


def test_notificar_fuera_de_mac_no_hace_nada(monkeypatch):
    monkeypatch.setattr(sistema.sys, "platform", "linux")
    monkeypatch.setattr(sistema.subprocess, "run", lambda *a, **k: 1 / 0)
    sistema.notificar("t", "m")


def test_info_plist_lleva_marca(tmp_path):
    wf = acciones.sincronizar([Perfil("a")])[0]
    assert _leer(wf, "Info.plist")["PerfiladorGenerado"] is True


def test_workflow_ajeno_con_mismo_prefijo_sobrevive(tmp_path):
    servicios = tmp_path / "Services"
    ajeno = servicios / "Perfilador - x.workflow"
    (ajeno / "Contents").mkdir(parents=True)
    with open(ajeno / "Contents" / "Info.plist", "wb") as f:
        plistlib.dump({"NSServices": []}, f)
    acciones.sincronizar([Perfil("a")])
    assert ajeno.is_dir()
    acciones.quitar()
    assert ajeno.is_dir()


def test_enlace_simbolico_no_rompe_ni_se_sigue(tmp_path):
    servicios = tmp_path / "Services"
    servicios.mkdir()
    destino = tmp_path / "destino"
    destino.mkdir()
    (destino / "dato.txt").write_text("x")
    enlace = servicios / "Perfilador - y.workflow"
    enlace.symlink_to(destino, target_is_directory=True)
    acciones.sincronizar([Perfil("a")])
    acciones.quitar()
    assert enlace.is_symlink()
    assert (destino / "dato.txt").exists()


def test_notificar_tolera_fallos(monkeypatch):
    import subprocess
    monkeypatch.setattr(sistema.sys, "platform", "darwin")
    for exc in (FileNotFoundError(), subprocess.TimeoutExpired("osascript", 5)):
        def falla(*a, _e=exc, **k):
            raise _e
        monkeypatch.setattr(sistema.subprocess, "run", falla)
        sistema.notificar("t", "m")


def test_abrir_carpeta_tolera_fallos(monkeypatch, tmp_path):
    def falla(*a, **k):
        raise FileNotFoundError()
    monkeypatch.setattr(sistema.subprocess, "Popen", falla)
    sistema.abrir_carpeta(tmp_path)


def test_comando_con_comilla_simple_ida_y_vuelta(monkeypatch):
    import shlex
    monkeypatch.setenv("PERFILADOR_EXEC", "/x/perfilador")
    partes = shlex.split(acciones.comando("o'brien"))
    assert partes[0] == "/x/perfilador"
    assert [p for p in partes if p.startswith("--perfil=")] == ["--perfil=o'brien"]


def test_comando_nombre_con_guion_inicial(monkeypatch):
    import shlex
    monkeypatch.setenv("PERFILADOR_EXEC", "/x/perfilador")
    assert "--perfil=-web" in shlex.split(acciones.comando("-web"))


def test_ejecutable_orden(monkeypatch):
    monkeypatch.delenv("PERFILADOR_EXEC", raising=False)
    assert acciones.ejecutable() == acciones.EJECUTABLE_POR_DEFECTO
    monkeypatch.setattr(acciones.sys, "frozen", True, raising=False)
    monkeypatch.setattr(acciones.sys, "executable", "/App/Contents/MacOS/perfilador")
    assert acciones.ejecutable() == "/App/Contents/MacOS/perfilador"
    monkeypatch.setenv("PERFILADOR_EXEC", "/otro")
    assert acciones.ejecutable() == "/otro"


APP = "/Applications/Perfilador.app/Contents/MacOS/perfilador"


@pytest.fixture
def congelada(monkeypatch, tmp_path):
    """Simula la app empaquetada: sys.frozen y un HOME propio. Devuelve una función que
    fija sys.executable."""
    monkeypatch.delenv("PERFILADOR_EXEC", raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "casa"))

    def poner(ruta: str) -> None:
        monkeypatch.setattr(sys, "executable", ruta)
    return poner


@pytest.mark.parametrize("ruta", [
    APP, "{casa}/Applications/Perfilador.app/Contents/MacOS/perfilador"])
def test_congelada_en_aplicaciones_instala(congelada, tmp_path, ruta):
    congelada(ruta.format(casa=tmp_path / "casa"))
    assert len(acciones.sincronizar([Perfil("cliente1")])) == 2


@pytest.mark.parametrize("ruta", [
    "/Volumes/Perfilador/Perfilador.app/Contents/MacOS/perfilador",
    "/private/var/folders/xy/T/AppTranslocation/ABCD/d/Perfilador.app/Contents/MacOS/perfilador",
    "/Applications-falsa/Perfilador.app/Contents/MacOS/perfilador",
])
def test_congelada_fuera_de_aplicaciones_no_instala(congelada, tmp_path, ruta):
    congelada(ruta)
    with pytest.raises(acciones.FueraDeAplicaciones, match="Mueve Perfilador.app"):
        acciones.sincronizar([Perfil("cliente1")])
    assert not (tmp_path / "Services").exists()


def test_sin_congelar_no_se_comprueba(monkeypatch):
    monkeypatch.delenv("PERFILADOR_EXEC", raising=False)
    monkeypatch.setattr(sys, "executable", "/Volumes/x/bin/python")
    assert len(acciones.sincronizar([Perfil("a")])) == 2


def test_perfilador_exec_desactiva_la_comprobacion(congelada, monkeypatch):
    congelada("/Volumes/Perfilador/Perfilador.app/Contents/MacOS/perfilador")
    monkeypatch.setenv("PERFILADOR_EXEC", "/tmp/perfilador")
    assert len(acciones.sincronizar([Perfil("a")])) == 2


def test_fuera_de_aplicaciones_es_oserror():
    # Los llamadores (editor y CLI) ya capturan OSError y muestran el mensaje.
    assert issubclass(acciones.FueraDeAplicaciones, OSError)
