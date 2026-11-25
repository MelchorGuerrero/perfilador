# archivo: tests/plataforma/test_linux.py
import hashlib
import json
import re
import shlex
import subprocess
from pathlib import Path

import pytest

from perfilador.perfiles import Perfil
from perfilador.plataforma.linux import acciones, sistema

EXE = "/opt/mi perfilador/bin/perfilador"


@pytest.fixture(autouse=True)
def exe(monkeypatch):
    monkeypatch.setenv("PERFILADOR_EXEC", EXE)


@pytest.fixture
def carpeta(tmp_path):
    return tmp_path / "xdg-data" / "nemo" / "actions"


def _leer(p: Path) -> dict[str, str]:
    lineas = p.read_text(encoding="utf-8").splitlines()
    assert lineas[0] == "[Nemo Action]"
    return dict(linea.split("=", 1) for linea in lineas[1:] if linea)


_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "s": " ", "\\": "\\"}


def _como_glib(valor: str) -> str:
    """Lo que devuelve g_key_file_get_string."""
    return re.sub(r"\\(.)", lambda m: _ESCAPES.get(m.group(1), m.group(0)), valor)


def _expandir(valor: str, rutas: list[str]) -> str:
    """Sustitución de tokens de Nemo con Quote=double (solo %% y %F)."""
    def sub(m):
        if m.group(1) == "%":
            return "%"
        if m.group(1) == "F":
            return " ".join('"' + r.replace("\\", "\\\\").replace('"', '\\"') + '"'
                            for r in rutas)
        return m.group(0)
    return re.sub(r"%(.)", sub, valor)


def _argv(p: Path, rutas: list[str]) -> list[str]:
    return shlex.split(_expandir(_como_glib(_leer(p)["Exec"]), rutas))


def _h(nombre: str) -> str:
    return hashlib.sha1(nombre.encode("utf-8")).hexdigest()[:6]


def test_carpetas_respetan_xdg(tmp_path):
    assert acciones.dir_acciones() == tmp_path / "xdg-data" / "nemo" / "actions"
    assert acciones.archivo_arbol() == tmp_path / "xdg-config" / "nemo" / "actions-tree.json"


def test_carpetas_por_defecto(monkeypatch, tmp_path):
    monkeypatch.delenv("XDG_DATA_HOME")
    monkeypatch.setenv("XDG_CONFIG_HOME", "relativa/no/vale")
    monkeypatch.setenv("HOME", str(tmp_path / "h"))
    assert acciones.dir_acciones() == tmp_path / "h" / ".local" / "share" / "nemo" / "actions"
    assert acciones.archivo_arbol() == tmp_path / "h" / ".config" / "nemo" / "actions-tree.json"


def test_sincronizar_escribe_acciones(carpeta):
    escritas = acciones.sincronizar([Perfil("cliente1"),
                                     Perfil("oculto", mostrar_en_finder=False)])
    assert [p.name for p in escritas] == ["perfilador-cliente1.nemo_action",
                                          "perfilador-elegir.nemo_action"]
    datos = _leer(carpeta / "perfilador-cliente1.nemo_action")
    assert datos["Name"] == "cliente1"
    assert datos["Comment"] == "Transformar con el perfil cliente1"
    assert datos["Active"] == "true" and datos["Selection"] == "notnone"
    assert datos["Quote"] == "double" and datos["Icon-Name"] == "image-x-generic"
    assert datos["X-Perfilador"] == "1"
    assert datos["Extensions"] == acciones.EXTENSIONES
    assert acciones.EXTENSIONES.startswith("dir;") and ";.jpg;" in acciones.EXTENSIONES
    assert acciones.EXTENSIONES.endswith(";")
    assert _argv(carpeta / "perfilador-cliente1.nemo_action", ["/a b/x.jpg"]) == [
        EXE, "procesar", "--gui", "--perfil=cliente1", "/a b/x.jpg"]


def test_accion_elegir(carpeta):
    acciones.sincronizar([])
    p = carpeta / "perfilador-elegir.nemo_action"
    assert _leer(p)["Name"] == "Elegir…"
    assert _argv(p, ["/x/1.jpg", "/x/2.jpg"]) == [EXE, "elegir", "/x/1.jpg", "/x/2.jpg"]


def test_sincronizar_actualiza_el_submenu(tmp_path):
    acciones.sincronizar([Perfil("b"), Perfil("A")])
    datos = json.loads((tmp_path / "xdg-config" / "nemo" / "actions-tree.json").read_text())
    hijos = [h["uuid"] for h in datos["toplevel"][0]["children"]]
    assert hijos == ["perfilador-a.nemo_action", "perfilador-b.nemo_action",
                     "perfilador-elegir.nemo_action"]


NOMBRES_RAROS = ["cliente 1", "o'brien", 'dice "hola"', "50% off", "$HOME", "a`b`",
                 "-web", "ñandú"]


@pytest.mark.parametrize("nombre", NOMBRES_RAROS)
def test_nombres_raros_ida_y_vuelta(carpeta, nombre):
    acciones.sincronizar([Perfil(nombre)])
    p = carpeta / acciones.nombres_archivo([nombre])[nombre]
    assert f"--perfil={nombre}" in _argv(p, ["/x.jpg"])
    assert _expandir(_como_glib(_leer(p)["Name"]), []) == nombre


_GLIB = r'''
import json, re, sys
from gi.repository import GLib
kf = GLib.KeyFile()
kf.load_from_file(sys.argv[1], GLib.KeyFileFlags.NONE)
rutas = sys.argv[2:]
def sub(m):
    if m.group(1) == "%": return "%"
    if m.group(1) == "F":
        return " ".join('"' + r.replace("\\", "\\\\").replace('"', '\\"') + '"' for r in rutas)
    return m.group(0)
ok, argv = GLib.shell_parse_argv(re.sub(r"%(.)", sub, kf.get_string("Nemo Action", "Exec")))
print(json.dumps({"argv": argv, "name": kf.get_string("Nemo Action", "Name")}))
'''


def _hay_glib() -> bool:
    try:
        return subprocess.run(["/usr/bin/python3", "-I", "-c", "from gi.repository import GLib"],
                              capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


@pytest.mark.skipif(not _hay_glib(), reason="sin python3-gi en /usr/bin/python3")
@pytest.mark.parametrize("nombre", NOMBRES_RAROS)
def test_exec_con_glib_de_verdad(carpeta, nombre):
    acciones.sincronizar([Perfil(nombre)])
    p = carpeta / acciones.nombres_archivo([nombre])[nombre]
    ruta = '/tmp/con espacio/y "comillas".jpg'
    r = subprocess.run(["/usr/bin/python3", "-I", "-c", _GLIB, str(p), ruta],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    salida = json.loads(r.stdout)
    assert salida["argv"] == [EXE, "procesar", "--gui", f"--perfil={nombre}", ruta]
    assert salida["name"].replace("%%", "%") == nombre


def test_nombres_archivo():
    nombres = ["Cliente 1", "cliente-1", "web", "Ñandú", "elegir", "!!!"]
    r = acciones.nombres_archivo(nombres)
    assert r["web"] == "perfilador-web.nemo_action"
    assert r["Ñandú"] == "perfilador-and.nemo_action"
    assert r["Cliente 1"] == f"perfilador-cliente-1-{_h('Cliente 1')}.nemo_action"
    assert r["cliente-1"] == f"perfilador-cliente-1-{_h('cliente-1')}.nemo_action"
    assert r["elegir"] == f"perfilador-elegir-{_h('elegir')}.nemo_action"
    assert r["!!!"] == f"perfilador-{_h('!!!')}.nemo_action"
    assert len(set(r.values())) == len(nombres)


def test_sobrantes_se_borran(carpeta):
    acciones.sincronizar([Perfil("a"), Perfil("b")])
    acciones.sincronizar([Perfil("b")])
    assert sorted(p.name for p in carpeta.iterdir()) == [
        "perfilador-b.nemo_action", "perfilador-elegir.nemo_action"]


def test_ajenas_sobreviven(carpeta):
    carpeta.mkdir(parents=True)
    melguns = carpeta / "melguns.nemo_action"
    melguns.write_text("[Nemo Action]\nName=MelGuns\n", encoding="utf-8")
    homonima = carpeta / "perfilador-cliente1.nemo_action"
    homonima.write_text("[Nemo Action]\nName=De otro\n", encoding="utf-8")
    escritas = acciones.sincronizar([Perfil("cliente1")])
    assert [p.name for p in escritas] == ["perfilador-elegir.nemo_action"]
    assert homonima.read_text(encoding="utf-8") == "[Nemo Action]\nName=De otro\n"
    acciones.quitar()
    assert melguns.exists() and homonima.exists()
    assert not (carpeta / "perfilador-elegir.nemo_action").exists()


def test_enlace_simbolico_no_se_sigue(carpeta, tmp_path):
    carpeta.mkdir(parents=True)
    destino = tmp_path / "destino.nemo_action"
    destino.write_text("[Nemo Action]\nX-Perfilador=1\n", encoding="utf-8")
    enlace = carpeta / "perfilador-z.nemo_action"
    enlace.symlink_to(destino)
    acciones.sincronizar([Perfil("a")])
    acciones.quitar()
    assert enlace.is_symlink() and destino.exists()


def test_quitar_lo_deja_todo_limpio(carpeta, tmp_path):
    acciones.sincronizar([Perfil("a")])
    acciones.quitar()
    assert list(carpeta.iterdir()) == []
    assert not (tmp_path / "xdg-config" / "nemo" / "actions-tree.json").exists()


def test_quitar_sin_nada_instalado():
    acciones.quitar()


def test_json_danado_avisa_y_las_acciones_se_escriben(carpeta, tmp_path, capsys):
    arbol_json = tmp_path / "xdg-config" / "nemo" / "actions-tree.json"
    arbol_json.parent.mkdir(parents=True)
    arbol_json.write_text("{roto", encoding="utf-8")
    assert len(acciones.sincronizar([Perfil("a")])) == 2
    assert "no es válido" in capsys.readouterr().err
    assert arbol_json.read_text(encoding="utf-8") == "{roto"


def test_ejecutable_orden(monkeypatch, tmp_path):
    monkeypatch.delenv("PERFILADOR_EXEC")
    casa = tmp_path / "h"
    monkeypatch.setenv("HOME", str(casa))
    venv_bin = tmp_path / "venv" / "bin"
    venv_bin.mkdir(parents=True)
    monkeypatch.setattr(acciones.sys, "executable", str(venv_bin / "python"))
    monkeypatch.setattr(acciones.shutil, "which", lambda n: None)
    instalado = casa / ".local" / "bin" / "perfilador"
    assert acciones.ejecutable() == str(instalado)           # último recurso
    monkeypatch.setattr(acciones.shutil, "which", lambda n: "/usr/bin/perfilador")
    assert acciones.ejecutable() == "/usr/bin/perfilador"
    (venv_bin / "perfilador").write_text("")
    assert acciones.ejecutable() == str(venv_bin / "perfilador")
    instalado.parent.mkdir(parents=True)
    instalado.write_text("")
    assert acciones.ejecutable() == str(instalado)
    monkeypatch.setenv("PERFILADOR_EXEC", "/otro")
    assert acciones.ejecutable() == "/otro"


def test_notificar_usa_notify_send(monkeypatch):
    llamadas = []
    monkeypatch.setattr(sistema.subprocess, "run",
                        lambda args, **k: llamadas.append((args, k)))
    sistema.notificar("Perfilador", "-3 imágenes")
    assert llamadas[0][0] == ["notify-send", "-a", "Perfilador", "--", "Perfilador",
                              "-3 imágenes"]
    assert llamadas[0][1]["timeout"] == 5


def test_notificar_tolera_fallos(monkeypatch):
    for exc in (FileNotFoundError(), subprocess.TimeoutExpired("notify-send", 5)):
        def falla(*a, _e=exc, **k):
            raise _e
        monkeypatch.setattr(sistema.subprocess, "run", falla)
        sistema.notificar("t", "m")


def test_abrir_carpeta_usa_xdg_open_y_tolera_fallos(monkeypatch, tmp_path):
    llamadas = []
    monkeypatch.setattr(sistema.subprocess, "Popen", lambda args, **k: llamadas.append(args))
    sistema.abrir_carpeta(tmp_path)
    assert llamadas == [["xdg-open", str(tmp_path)]]

    def falla(*a, **k):
        raise FileNotFoundError()
    monkeypatch.setattr(sistema.subprocess, "Popen", falla)
    sistema.abrir_carpeta(tmp_path)


EXE_RARO = "/opt/a\\b c%d/perfilador"


def test_ejecutable_con_barra_espacio_y_porcentaje(carpeta, monkeypatch):
    monkeypatch.setenv("PERFILADOR_EXEC", EXE_RARO)
    acciones.sincronizar([Perfil("a")])
    assert _argv(carpeta / "perfilador-a.nemo_action", ["/x.jpg"])[0] == EXE_RARO
    assert _argv(carpeta / "perfilador-elegir.nemo_action", ["/x.jpg"])[0] == EXE_RARO


@pytest.mark.skipif(not _hay_glib(), reason="sin python3-gi en /usr/bin/python3")
def test_ejecutable_raro_con_glib_de_verdad(carpeta, monkeypatch):
    monkeypatch.setenv("PERFILADOR_EXEC", EXE_RARO)
    acciones.sincronizar([Perfil("a")])
    for archivo in ("perfilador-a.nemo_action", "perfilador-elegir.nemo_action"):
        r = subprocess.run(["/usr/bin/python3", "-I", "-c", _GLIB,
                            str(carpeta / archivo), "/x.jpg"],
                           capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, r.stderr
        assert json.loads(r.stdout)["argv"][0] == EXE_RARO


def test_nombres_archivo_unicos_con_colisiones_residuales():
    nombres = ["elegir", f"elegir-{_h('elegir')}", "!!!", _h("!!!")]
    r = acciones.nombres_archivo(nombres)
    assert len(set(r.values())) == len(nombres)
    assert acciones.ARCHIVO_ELEGIR not in r.values()
    assert r["elegir"] == f"perfilador-elegir-{_h('elegir')}.nemo_action"
    assert r["!!!"] == f"perfilador-{_h('!!!')}.nemo_action"


def test_ajena_que_bloquea_avisa(carpeta, capsys):
    carpeta.mkdir(parents=True)
    (carpeta / "perfilador-cliente1.nemo_action").write_text("[Nemo Action]\n", encoding="utf-8")
    acciones.sincronizar([Perfil("cliente1")])
    err = capsys.readouterr().err
    assert "perfilador-cliente1.nemo_action" in err and "de otro programa" in err


def test_nodo_ajeno_perfilador_x_sobrevive_a_sincronizar_y_quitar(carpeta, tmp_path):
    carpeta.mkdir(parents=True)
    (carpeta / "perfilador-x.nemo_action").write_text("[Nemo Action]\nName=X\n",
                                                      encoding="utf-8")
    arbol_json = tmp_path / "xdg-config" / "nemo" / "actions-tree.json"
    arbol_json.parent.mkdir(parents=True)
    nodo = {"uuid": "perfilador-x.nemo_action", "type": "action", "user-label": None,
            "user-icon": None, "accelerator": None}
    arbol_json.write_text(json.dumps({"toplevel": [nodo]}), encoding="utf-8")
    acciones.sincronizar([Perfil("a")])
    assert nodo in json.loads(arbol_json.read_text(encoding="utf-8"))["toplevel"]
    acciones.quitar()
    assert json.loads(arbol_json.read_text(encoding="utf-8"))["toplevel"] == [nodo]


def test_escribir_no_pisa_si_aparece_a_ultima_hora(carpeta):
    carpeta.mkdir(parents=True)
    dest = carpeta / "perfilador-a.nemo_action"
    dest.symlink_to(carpeta / "no-existe")   # enlace colgante: ajeno
    assert acciones._escribir(carpeta, "perfilador-a.nemo_action", "x\n") is None
    assert not list(carpeta.glob("*.tmp")) and not list(carpeta.glob(".*tmp*"))
    ok = acciones._escribir(carpeta, "perfilador-b.nemo_action", "hola\n")
    assert ok.read_text(encoding="utf-8") == "hola\n"
    assert sorted(p.name for p in carpeta.iterdir()) == [
        "perfilador-a.nemo_action", "perfilador-b.nemo_action"]
