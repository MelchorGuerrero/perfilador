# archivo: tests/test_rutas.py
from pathlib import Path

from perfilador import rutas


def test_raiz_usa_variable_de_entorno(home):
    assert rutas.raiz() == home
    assert home.is_dir()


def test_subcarpetas_se_crean(home):
    assert rutas.perfiles_dir() == home / "perfiles"
    assert rutas.icc_dir() == home / "icc"
    assert (home / "perfiles").is_dir() and (home / "icc").is_dir()


def test_raiz_por_plataforma(monkeypatch, tmp_path):
    monkeypatch.delenv("PERFILADOR_HOME")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(rutas.sys, "platform", "darwin")
    assert rutas.raiz() == tmp_path / "Library" / "Application Support" / "Perfilador"
    monkeypatch.setattr(rutas.sys, "platform", "linux")
    assert rutas.raiz() == tmp_path / ".config" / "perfilador"
