# archivo: tests/test_plataforma.py
import importlib

import pytest

from perfilador import plataforma


def test_variable_fuerza_la_capa(monkeypatch):
    monkeypatch.setenv("PERFILADOR_PLATAFORMA", "mac")
    monkeypatch.setattr(plataforma.sys, "platform", "linux")
    assert plataforma.nombre() == "mac"
    assert plataforma.actual().NOMBRE_MENU == "Finder"


def test_sin_variable_segun_el_sistema(monkeypatch):
    monkeypatch.delenv("PERFILADOR_PLATAFORMA", raising=False)
    monkeypatch.setattr(plataforma.sys, "platform", "darwin")
    assert plataforma.nombre() == "mac"
    monkeypatch.setattr(plataforma.sys, "platform", "linux")
    assert plataforma.nombre() == "linux"


def test_valor_desconocido_se_ignora(monkeypatch):
    monkeypatch.setenv("PERFILADOR_PLATAFORMA", "windows")
    monkeypatch.setattr(plataforma.sys, "platform", "darwin")
    assert plataforma.nombre() == "mac"


@pytest.mark.parametrize("capa", ["mac", "linux"])
def test_la_capa_expone_la_interfaz(capa):
    modulo = importlib.import_module(f"perfilador.plataforma.{capa}")
    for nombre in plataforma.INTERFAZ:
        assert hasattr(modulo, nombre), nombre


def test_nombre_menu_de_cada_capa():
    assert importlib.import_module("perfilador.plataforma.mac").NOMBRE_MENU == "Finder"
    assert importlib.import_module("perfilador.plataforma.linux").NOMBRE_MENU == "Nemo"
