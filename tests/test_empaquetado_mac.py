# archivo: tests/test_empaquetado_mac.py
import importlib.util
import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MAC = REPO / "empaquetado" / "mac"
SVG = REPO / "empaquetado" / "linux" / "perfilador.svg"


def _cargar(nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, MAC / f"{nombre}.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_icono_nombres_son_los_de_iconutil():
    icono = _cargar("icono")
    assert icono.nombres() == {
        "icon_16x16.png": 16, "icon_16x16@2x.png": 32,
        "icon_32x32.png": 32, "icon_32x32@2x.png": 64,
        "icon_128x128.png": 128, "icon_128x128@2x.png": 256,
        "icon_256x256.png": 256, "icon_256x256@2x.png": 512,
        "icon_512x512.png": 512, "icon_512x512@2x.png": 1024,
    }


def test_icono_genera_el_iconset_completo(tmp_path, qapp):
    from PySide6.QtGui import QImage
    icono = _cargar("icono")
    escritos = icono.generar(SVG, tmp_path / "perfilador.iconset")
    assert sorted(p.name for p in escritos) == sorted(icono.nombres())
    for p in escritos:
        img = QImage(str(p))
        lado = icono.nombres()[p.name]
        assert (img.width(), img.height()) == (lado, lado)
    grande = QImage(str(tmp_path / "perfilador.iconset" / "icon_512x512@2x.png"))
    assert any(grande.pixelColor(x, y).alpha() > 0
               for x in range(0, 1024, 32) for y in range(0, 1024, 32))


SCRIPTS = [MAC / "construir.sh", MAC / "humo.sh"]


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_scripts_ejecutables_y_sin_errores_de_sintaxis(script):
    assert os.access(script, os.X_OK)
    subprocess.run(["bash", "-n", str(script)], check=True)


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="sin shellcheck")
@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_shellcheck(script):
    r = subprocess.run(["shellcheck", str(script)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


@pytest.mark.skipif(sys.platform == "darwin", reason="comprueba la negativa fuera de macOS")
def test_construir_se_niega_fuera_de_macos():
    r = subprocess.run(["bash", str(MAC / "construir.sh")], capture_output=True, text=True,
                       timeout=30)
    assert r.returncode == 1
    assert "solo funciona en macOS" in r.stderr


def test_receta_usa_el_ejecutable_que_esperan_las_acciones():
    from perfilador.plataforma.mac import acciones
    texto = (MAC / "perfilador.spec").read_text(encoding="utf-8")
    compile(texto, "perfilador.spec", "exec")
    assert acciones.EJECUTABLE_POR_DEFECTO == (
        "/Applications/Perfilador.app/Contents/MacOS/perfilador")
    for trozo in ('name="perfilador"', 'name="Perfilador.app"', 'target_arch="arm64"',
                  'bundle_identifier="com.perfilador.app"', '"LSMinimumSystemVersion": "12.0"'):
        assert trozo in texto


def test_entrada_llama_a_main(monkeypatch):
    llamadas = []
    monkeypatch.setattr("perfilador.cli.main", lambda: llamadas.append(1) or 0)
    with pytest.raises(SystemExit) as salida:
        runpy.run_path(str(MAC / "entrada.py"), run_name="__main__")
    assert salida.value.code == 0
    assert llamadas == [1]


def test_leeme_del_dmg_explica_la_primera_apertura():
    texto = (MAC / "LEEME-dmg.txt").read_text(encoding="utf-8")
    assert "Aplicaciones" in texto and "Abrir" in texto


WORKFLOW = REPO / ".github" / "workflows" / "mac.yml"


def test_workflow_prueba_construye_y_publica():
    texto = WORKFLOW.read_text(encoding="utf-8")
    for trozo in ("runs-on: macos-latest", "python-version: \"3.12\"",
                  "python -m pytest -q -W error -rs",
                  "bash empaquetado/mac/construir.sh",
                  "bash empaquetado/mac/humo.sh dist/Perfilador.app",
                  "actions/upload-artifact", "dist/Perfilador-*-arm64.dmg"):
        assert trozo in texto
    # orden: tests → construir → humo → publicar
    posiciones = [texto.index(t) for t in ("pytest", "construir.sh", "humo.sh",
                                           "upload-artifact")]
    assert posiciones == sorted(posiciones)
