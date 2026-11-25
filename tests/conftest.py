# archivo: tests/conftest.py
import os
import shutil
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

FIXTURES = Path(__file__).parent / "fixtures"
ADOBE = FIXTURES / "AdobeRGB1998.icc"
FOGRA = FIXTURES / "FOGRA39L_coated.icc"


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Cada test tiene sus propias carpetas de datos, de servicios y XDG:
    nunca se tocan las del usuario."""
    h = tmp_path / "home"
    monkeypatch.setenv("PERFILADOR_HOME", str(h))
    monkeypatch.setenv("PERFILADOR_SERVICES_DIR", str(tmp_path / "Services"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg-data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    monkeypatch.setenv("PERFILADOR_PLATAFORMA", "mac")  # la Task 4 lo cambia a "linux"
    return h


@pytest.fixture
def icc_adobe(home):
    """Instala AdobeRGB1998.icc en la biblioteca y devuelve su nombre."""
    from perfilador import rutas
    shutil.copy(ADOBE, rutas.icc_dir() / ADOBE.name)
    return ADOBE.name


@pytest.fixture
def icc_fogra(home):
    from perfilador import rutas
    shutil.copy(FOGRA, rutas.icc_dir() / FOGRA.name)
    return FOGRA.name
