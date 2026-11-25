# archivo: tests/test_cli.py
import json
import sys

import pytest

from imagenes import foto
from perfilador import cli, perfiles, plataforma
from perfilador.perfiles import Perfil


def _lineas(capsys):
    return [json.loads(l) for l in capsys.readouterr().out.splitlines()]


def test_procesar_ok(tmp_path, capsys):
    perfiles.guardar(Perfil("cliente1", ancho=20, alto=20))
    a = foto(tmp_path / "F" / "a.png")
    assert cli.main(["procesar", "--perfil", "cliente1", str(a)]) == 0
    lineas = _lineas(capsys)
    assert lineas[0] == {"hecho": 1, "total": 1, "archivo": str(a)}
    assert lineas[-1]["resumen"]["correctas"] == 1
    assert lineas[-1]["resumen"]["carpetas"] == [str(tmp_path / "F" / "cliente1")]


def test_procesar_con_errores_sale_1(tmp_path, capsys):
    perfiles.guardar(Perfil("cliente1"))
    malo = tmp_path / "malo.jpg"
    malo.write_bytes(b"x")
    assert cli.main(["procesar", "--perfil", "cliente1", str(malo)]) == 1
    assert _lineas(capsys)[-1]["resumen"]["errores"][0]["archivo"] == str(malo)


def test_perfil_inexistente_sale_2(tmp_path, capsys):
    assert cli.main(["procesar", "--perfil", "nada", str(tmp_path)]) == 2
    assert "nada" in capsys.readouterr().err


def test_perfil_invalido_sale_2(tmp_path):
    (tmp_path / "home" / "perfiles").mkdir(parents=True, exist_ok=True)
    (tmp_path / "home" / "perfiles" / "x.json").write_text('{"nombre": "x", "dpi": 0}')
    assert cli.main(["procesar", "--perfil", "x", str(tmp_path)]) == 2


def test_argumentos_invalidos_sale_2():
    assert cli.main(["procesar"]) == 2


def test_listar(capsys):
    perfiles.guardar(Perfil("b"))
    perfiles.guardar(Perfil("a"))
    assert cli.main(["perfiles"]) == 0
    assert capsys.readouterr().out.split() == ["a", "b"]


def test_perfil_con_guion_inicial_se_parsea(tmp_path, capsys):
    assert cli.main(["procesar", "--perfil=-x", str(tmp_path)]) == 2
    err = capsys.readouterr().err
    assert "expected one argument" not in err
    assert "-x" in err


def test_gui_notifica_error_de_perfil(tmp_path, monkeypatch):
    from perfilador import plataforma
    avisos = []
    monkeypatch.setattr(plataforma.actual(), "notificar", lambda t, m: avisos.append((t, m)))
    assert cli.main(["procesar", "--gui", "--perfil", "nada", str(tmp_path)]) == 2
    assert len(avisos) == 1 and avisos[0][0] == "Perfilador" and "nada" in avisos[0][1]


def test_sin_gui_no_notifica(tmp_path, monkeypatch):
    from perfilador import plataforma
    avisos = []
    monkeypatch.setattr(plataforma.actual(), "notificar", lambda t, m: avisos.append(m))
    assert cli.main(["procesar", "--perfil", "nada", str(tmp_path)]) == 2
    assert avisos == []


def test_ruta_gui_llama_procesar_con_gui(tmp_path, monkeypatch):
    from perfilador.gui import app
    perfiles.guardar(Perfil("X"))
    llamadas = []
    monkeypatch.setattr(app, "procesar_con_gui",
                        lambda p, r: llamadas.append((p.nombre, r)) or 7)
    assert cli.main(["procesar", "--gui", "--perfil", "X", str(tmp_path)]) == 7
    assert llamadas == [("X", [tmp_path])]


def test_ruta_elegir(tmp_path, monkeypatch):
    from perfilador.gui import app
    monkeypatch.setattr(app, "elegir_y_procesar", lambda r: 5 if r == [tmp_path] else 99)
    assert cli.main(["elegir", str(tmp_path)]) == 5


@pytest.mark.parametrize("argv", [["editor"], []])
def test_ruta_editor(monkeypatch, argv):
    from perfilador.gui import app
    monkeypatch.setattr(app, "abrir_editor", lambda: 4)
    assert cli.main(argv) == 4


def test_help_sale_0(capsys):
    assert cli.main(["--help"]) == 0


def _carpeta_acciones(home):
    return home.parent / "xdg-data" / "nemo" / "actions"


def test_acciones_instalar_crea_cliente1(home, capsys):
    assert cli.main(["acciones", "instalar"]) == 0
    assert perfiles.listar() == ["cliente1"]
    carpeta = _carpeta_acciones(home)
    assert (carpeta / "perfilador-cliente1.nemo_action").is_file()
    assert (carpeta / "perfilador-elegir.nemo_action").is_file()
    assert f"2 acciones de Nemo instaladas en {carpeta}" in capsys.readouterr().out


def test_acciones_instalar_respeta_los_perfiles(home):
    perfiles.guardar(Perfil("web"))
    assert cli.main(["acciones", "instalar"]) == 0
    assert perfiles.listar() == ["web"]
    assert (_carpeta_acciones(home) / "perfilador-web.nemo_action").is_file()


def test_acciones_quitar(home, capsys):
    cli.main(["acciones", "instalar"])
    assert cli.main(["acciones", "quitar"]) == 0
    assert not list(_carpeta_acciones(home).glob("perfilador-*"))
    assert not (home.parent / "xdg-config" / "nemo" / "actions-tree.json").exists()
    assert "Acciones de Nemo quitadas" in capsys.readouterr().out


def test_acciones_oserror(monkeypatch, capsys):
    def roto(_):
        raise OSError("sin permiso")

    monkeypatch.setattr(plataforma.actual(), "sincronizar", roto)
    assert cli.main(["acciones", "instalar"]) == 1
    assert "sin permiso" in capsys.readouterr().err


def test_acciones_sin_subaccion_es_error_de_uso():
    assert cli.main(["acciones"]) == 2
    assert cli.main(["acciones", "otra"]) == 2


def test_acciones_instalar_fuera_de_aplicaciones(monkeypatch, capsys):
    monkeypatch.setenv("PERFILADOR_PLATAFORMA", "mac")
    monkeypatch.delenv("PERFILADOR_EXEC", raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable",
                        "/Volumes/Perfilador/Perfilador.app/Contents/MacOS/perfilador")
    assert cli.main(["acciones", "instalar"]) == cli.SALIDA_ERRORES
    assert "Mueve Perfilador.app a la carpeta Aplicaciones" in capsys.readouterr().err
