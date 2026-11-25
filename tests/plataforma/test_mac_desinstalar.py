# archivo: tests/plataforma/test_mac_desinstalar.py
import importlib
import sys
from pathlib import Path

import pytest

from perfilador import perfiles, plataforma, rutas
from perfilador.perfiles import Perfil
from perfilador.plataforma.mac import acciones, desinstalacion


@pytest.fixture
def app(monkeypatch, tmp_path):
    """Una Perfilador.app falsa en ~/Applications (HOME temporal) ejecutándose empaquetada."""
    casa = tmp_path / "casa"
    monkeypatch.setenv("HOME", str(casa))
    monkeypatch.delenv("PERFILADOR_EXEC", raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)

    def crear(carpeta: Path, nombre: str = "Perfilador.app") -> Path:
        bundle = carpeta / nombre
        exe = bundle / "Contents" / "MacOS" / "perfilador"
        exe.parent.mkdir(parents=True)
        exe.write_text("binario")
        monkeypatch.setattr(sys, "executable", str(exe))
        return bundle
    crear.casa = casa
    return crear


def _servicios(tmp_path):
    return tmp_path / "Services"


def test_quita_acciones_borra_la_app_y_conserva_perfiles(app, tmp_path):
    bundle = app(app.casa / "Applications")
    perfiles.guardar(Perfil("web"))
    acciones.sincronizar([Perfil("web")])
    assert list(_servicios(tmp_path).iterdir())

    hecho = desinstalacion.desinstalar(borrar_perfiles=False)

    assert not list(_servicios(tmp_path).iterdir())
    assert not bundle.exists()
    assert perfiles.listar() == ["web"]
    assert hecho == ["Acciones rápidas quitadas.", "Perfilador.app borrada."]


def test_borrar_perfiles(app, home):
    app(app.casa / "Applications")
    perfiles.guardar(Perfil("web"))
    hecho = desinstalacion.desinstalar(borrar_perfiles=True)
    assert not home.exists()
    assert "Perfiles borrados." in hecho


def test_respeta_las_acciones_ajenas(app, tmp_path):
    app(app.casa / "Applications")
    ajena = _servicios(tmp_path) / "Otra cosa.workflow"
    ajena.mkdir(parents=True)
    desinstalacion.desinstalar(borrar_perfiles=False)
    assert ajena.is_dir()


@pytest.mark.parametrize("carpeta", ["/Volumes/Perfilador", "/private/var/AppTranslocation/X/d"])
def test_fuera_de_aplicaciones_no_borra_la_app(app, tmp_path, carpeta):
    # La ruta falsa se crea dentro de tmp_path, pero sys.executable apunta a la de verdad
    # simulada: solo cuenta la ruta, nunca se toca nada fuera de tmp_path.
    bundle = app(tmp_path / "otra")
    sys.executable = carpeta + "/Perfilador.app/Contents/MacOS/perfilador"
    hecho = desinstalacion.desinstalar(borrar_perfiles=False)
    assert bundle.exists()
    assert hecho[-1] == ("Perfilador.app no se ha borrado porque no está en Aplicaciones: "
                         "arrástrala a la Papelera.")


def test_nunca_borra_una_carpeta_con_otro_nombre(app):
    bundle = app(app.casa / "Applications", nombre="Otra.app")
    desinstalacion.desinstalar(borrar_perfiles=False)
    assert bundle.exists()


def test_sin_empaquetar_no_borra_nada_mas_que_acciones(app, monkeypatch):
    bundle = app(app.casa / "Applications")
    monkeypatch.setattr(sys, "frozen", False)
    hecho = desinstalacion.desinstalar(borrar_perfiles=False)
    assert bundle.exists()
    assert hecho[0] == "Acciones rápidas quitadas."


def test_bundle_propio_exige_contents_macos(app):
    app(app.casa / "Applications")
    sys.executable = str(app.casa / "Applications" / "Perfilador.app" / "perfilador")
    assert desinstalacion.bundle_propio() is None


def test_error_de_disco_se_propaga_como_oserror(app, monkeypatch):
    app(app.casa / "Applications")

    def roto(ruta):
        raise PermissionError("sin permiso")
    monkeypatch.setattr(desinstalacion.shutil, "rmtree", roto)
    with pytest.raises(OSError, match="sin permiso"):
        desinstalacion.desinstalar(borrar_perfiles=False)


def test_en_aplicaciones():
    assert acciones.en_aplicaciones(Path("/Applications/Perfilador.app/Contents/MacOS/x"))
    assert not acciones.en_aplicaciones(Path("/Applications-falsa/Perfilador.app"))
    assert not acciones.en_aplicaciones(Path("/Volumes/P/Perfilador.app"))


def test_la_capa_linux_no_ofrece_desinstalar():
    assert "desinstalar" in plataforma.INTERFAZ
    assert importlib.import_module("perfilador.plataforma.linux").desinstalar is None
    assert importlib.import_module("perfilador.plataforma.mac").desinstalar is (
        desinstalacion.desinstalar)


def test_rutas_raiz_es_la_que_se_borra(app, home):
    app(app.casa / "Applications")
    assert rutas.raiz() == home
