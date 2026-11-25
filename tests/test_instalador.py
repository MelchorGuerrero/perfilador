# archivo: tests/test_instalador.py
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LINUX = REPO / "empaquetado" / "linux"
INSTALAR = LINUX / "instalar.sh"
DESINSTALAR = LINUX / "desinstalar.sh"
DESKTOP = LINUX / "perfilador.desktop"

pytestmark = pytest.mark.skipif(sys.platform == "darwin",
                                reason="instalador de Linux (bash y rutas XDG de Linux)")


def _entorno(casa: Path) -> dict:
    """Entorno limpio con HOME en `casa`: sin las redirecciones de conftest."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("PERFILADOR_") and k not in ("XDG_DATA_HOME", "XDG_CONFIG_HOME")}
    env["HOME"] = str(casa)
    return env


def _correr(script: Path, casa: Path, *args: str, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(script), *args], env=kw.pop("env", _entorno(casa)),
                          capture_output=True, text=True, timeout=kw.pop("timeout", 60))


@pytest.mark.parametrize("script", [INSTALAR, DESINSTALAR])
def test_scripts_ejecutables_y_sin_errores_de_sintaxis(script):
    assert os.access(script, os.X_OK)
    assert subprocess.run(["bash", "-n", str(script)]).returncode == 0


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="sin shellcheck")
@pytest.mark.parametrize("script", [INSTALAR, DESINSTALAR])
def test_shellcheck(script):
    r = subprocess.run(["shellcheck", str(script)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


@pytest.mark.skipif(shutil.which("desktop-file-validate") is None,
                    reason="sin desktop-file-validate")
def test_desktop_valido(tmp_path):
    f = tmp_path / "perfilador.desktop"
    f.write_text(DESKTOP.read_text(encoding="utf-8").replace(
        "@EXEC@", "/home/x/.local/bin/perfilador"), encoding="utf-8")
    r = subprocess.run(["desktop-file-validate", str(f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


ICONO = LINUX / "perfilador.svg"


def test_icono_es_un_svg_escalable_y_autocontenido():
    raiz = ET.parse(ICONO).getroot()
    assert raiz.tag == "{http://www.w3.org/2000/svg}svg"
    assert raiz.get("viewBox") == "0 0 140 140"
    assert raiz.get("width") is None and raiz.get("height") is None
    etiquetas = {e.tag.rsplit("}", 1)[-1] for e in raiz.iter()}
    assert not etiquetas & {"image", "script", "foreignObject", "text"}
    assert ICONO.stat().st_size < 8_000


def test_desktop_usa_el_icono_propio():
    assert "\nIcon=perfilador\n" in DESKTOP.read_text(encoding="utf-8")


def test_instalar_copia_el_icono_al_tema_hicolor():
    codigo = INSTALAR.read_text(encoding="utf-8")
    assert "icons/hicolor/scalable/apps" in codigo
    assert "perfilador.svg" in codigo


@pytest.mark.parametrize("script", [INSTALAR, DESINSTALAR])
def test_scripts_refrescan_la_cache_de_iconos(script):
    # Sin esto, una icon-theme.cache previa hace que GTK no vea el icono nuevo.
    assert "gtk-update-icon-cache -q -f -t" in script.read_text(encoding="utf-8")


def test_desinstalar_quita_el_icono(tmp_path):
    casa = tmp_path / "casa"
    _instalacion_simulada(casa)
    icono = casa / ".local" / "share" / "icons" / "hicolor" / "scalable" / "apps" / "perfilador.svg"
    icono.parent.mkdir(parents=True)
    icono.write_text("<svg/>")
    assert _correr(DESINSTALAR, casa).returncode == 0
    assert not icono.exists()


def _instalacion_simulada(casa: Path) -> Path:
    """Lo que deja instalar.sh, con un `perfilador` falso que apunta sus argumentos."""
    datos = casa / ".local" / "share"
    venv_bin = datos / "perfilador" / "venv" / "bin"
    venv_bin.mkdir(parents=True)
    registro = casa / "registro.txt"
    falso = venv_bin / "perfilador"
    falso.write_text(f'#!/bin/sh\necho "$@" >> "{registro}"\n', encoding="utf-8")
    falso.chmod(0o755)
    (casa / ".local" / "bin").mkdir(parents=True)
    (casa / ".local" / "bin" / "perfilador").symlink_to(falso)
    (datos / "applications").mkdir(parents=True)
    (datos / "applications" / "perfilador.desktop").write_text("[Desktop Entry]\n")
    perfiles_dir = casa / ".config" / "perfilador" / "perfiles"
    perfiles_dir.mkdir(parents=True)
    (perfiles_dir / "cliente1.json").write_text("{}")
    return registro


def test_desinstalar_quita_todo_menos_los_perfiles(tmp_path):
    casa = tmp_path / "casa"
    registro = _instalacion_simulada(casa)
    r = _correr(DESINSTALAR, casa)
    assert r.returncode == 0, r.stderr
    assert registro.read_text().splitlines() == ["acciones quitar"]
    orden = casa / ".local" / "bin" / "perfilador"
    assert not orden.exists() and not orden.is_symlink()
    assert not (casa / ".local" / "share" / "applications" / "perfilador.desktop").exists()
    assert not (casa / ".local" / "share" / "perfilador").exists()
    assert (casa / ".config" / "perfilador" / "perfiles" / "cliente1.json").exists()


def test_desinstalar_borrar_perfiles(tmp_path):
    casa = tmp_path / "casa"
    _instalacion_simulada(casa)
    assert _correr(DESINSTALAR, casa, "--borrar-perfiles").returncode == 0
    assert not (casa / ".config" / "perfilador").exists()


def test_desinstalar_sin_orden_quita_las_acciones_marcadas(tmp_path):
    casa = tmp_path / "casa"
    acciones = casa / ".local" / "share" / "nemo" / "actions"
    acciones.mkdir(parents=True)
    propia = acciones / "perfilador-a.nemo_action"
    propia.write_text("[Nemo Action]\nX-Perfilador=1\n")
    ajena = acciones / "perfilador-b.nemo_action"
    ajena.write_text("[Nemo Action]\nName=otra\n")
    melguns = acciones / "melguns.nemo_action"
    melguns.write_text("[Nemo Action]\n")
    r = _correr(DESINSTALAR, casa)
    assert r.returncode == 0, r.stderr
    assert not propia.exists() and ajena.exists() and melguns.exists()


def test_desinstalar_no_borra_una_orden_que_no_es_enlace(tmp_path):
    casa = tmp_path / "casa"
    orden = casa / ".local" / "bin" / "perfilador"
    orden.parent.mkdir(parents=True)
    orden.write_text("#!/bin/sh\nexit 0\n")
    orden.chmod(0o755)
    assert _correr(DESINSTALAR, casa).returncode == 0
    assert orden.exists()


def test_desinstalar_opcion_desconocida(tmp_path):
    assert _correr(DESINSTALAR, tmp_path, "--nada").returncode == 2


def test_instalar_sin_python_valido_avisa(tmp_path):
    env = _entorno(tmp_path)
    env["PERFILADOR_PYTHON"] = str(tmp_path / "no-existe")
    r = _correr(INSTALAR, tmp_path, env=env)
    assert r.returncode == 1
    assert "python3" in r.stderr
    assert not (tmp_path / ".local").exists()


def test_instalar_que_falla_restaura_la_instalacion_anterior(tmp_path):
    casa = tmp_path / "casa"
    marca = casa / ".local" / "share" / "perfilador" / "venv" / "bin" / "perfilador"
    marca.parent.mkdir(parents=True)
    marca.write_text("anterior")
    falso = tmp_path / "python-falso"
    falso.write_text('#!/bin/bash\ncase "$1" in -c) exit 0;; -V) echo Python 3.12;; -m) exit 1;; esac\n',
                     encoding="utf-8")
    falso.chmod(0o755)
    env = _entorno(casa)
    env["PERFILADOR_PYTHON"] = str(falso)
    r = _correr(INSTALAR, casa, env=env)
    assert r.returncode == 1, r.stdout + r.stderr
    assert marca.read_text() == "anterior"
    assert not (marca.parents[2] / "venv.anterior").exists()


def test_desinstalar_no_toca_un_enlace_ajeno(tmp_path):
    casa = tmp_path / "casa"
    registro = tmp_path / "registro.txt"
    ajeno = tmp_path / "otra-herramienta"
    ajeno.write_text(f'#!/bin/sh\necho "$@" >> "{registro}"\n', encoding="utf-8")
    ajeno.chmod(0o755)
    orden = casa / ".local" / "bin" / "perfilador"
    orden.parent.mkdir(parents=True)
    orden.symlink_to(ajeno)
    assert _correr(DESINSTALAR, casa).returncode == 0
    assert not registro.exists()
    assert orden.is_symlink()


@pytest.mark.instalador
@pytest.mark.skipif(os.environ.get("PERFILADOR_PROBAR_INSTALADOR") != "1",
                    reason="solo con PERFILADOR_PROBAR_INSTALADOR=1 (descarga dependencias)")
def test_instalar_y_desinstalar_de_verdad(tmp_path):
    casa = tmp_path / "casa"
    casa.mkdir()
    env = _entorno(casa)
    env["PIP_CACHE_DIR"] = str(Path.home() / ".cache" / "pip")
    r = _correr(INSTALAR, casa, env=env, timeout=1800)
    assert r.returncode == 0, r.stdout + r.stderr
    orden = casa / ".local" / "bin" / "perfilador"
    venv_orden = casa / ".local" / "share" / "perfilador" / "venv" / "bin" / "perfilador"
    assert orden.is_symlink() and orden.resolve() == venv_orden.resolve()
    accion = casa / ".local" / "share" / "nemo" / "actions" / "perfilador-cliente1.nemo_action"
    assert f"Exec={orden} procesar --gui --perfil=cliente1 %F" in accion.read_text()
    arbol = json.loads((casa / ".config" / "nemo" / "actions-tree.json").read_text())
    assert arbol["toplevel"][0]["uuid"] == "perfilador-submenu"
    desktop = casa / ".local" / "share" / "applications" / "perfilador.desktop"
    assert f'Exec="{orden}" editor' in desktop.read_text()
    icono = casa / ".local" / "share" / "icons" / "hicolor" / "scalable" / "apps" / "perfilador.svg"
    assert icono.read_bytes() == ICONO.read_bytes()
    if shutil.which("desktop-file-validate"):
        assert subprocess.run(["desktop-file-validate", str(desktop)]).returncode == 0
    perfil = casa / ".config" / "perfilador" / "perfiles" / "cliente1.json"
    assert perfil.exists()
    r = _correr(DESINSTALAR, casa, env=env)
    assert r.returncode == 0, r.stderr
    assert not accion.exists()
    assert not (casa / ".config" / "nemo" / "actions-tree.json").exists()
    assert not (casa / ".local" / "share" / "perfilador").exists()
    assert not desktop.exists() and not orden.is_symlink() and not icono.exists()
    assert perfil.exists()


def test_instalar_no_pisa_una_orden_que_no_es_enlace(tmp_path):
    casa = tmp_path / "casa"
    orden = casa / ".local" / "bin" / "perfilador"
    orden.parent.mkdir(parents=True)
    orden.write_text("#!/bin/sh\necho mio\n")
    py = tmp_path / "python-falso"
    py.write_text("#!/bin/sh\nexit 0\n")
    py.chmod(0o755)
    env = _entorno(casa)
    env["PERFILADOR_PYTHON"] = str(py)
    r = _correr(INSTALAR, casa, env=env)
    assert r.returncode == 1
    assert "no es un enlace de Perfilador" in r.stderr
    assert orden.read_text() == "#!/bin/sh\necho mio\n"
    assert not (casa / ".local" / "share" / "perfilador").exists()
