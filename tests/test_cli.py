# archivo: tests/test_cli.py
import json

from imagenes import foto
from perfilador import cli, perfiles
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
