# archivo: tests/plataforma/test_linux_arbol.py
import json
import os

import pytest

from perfilador.plataforma.linux import arbol

A = "perfilador-a.nemo_action"
E = "perfilador-elegir.nemo_action"


def _valida_como_nemo(nodos):
    """Mismas reglas que nemo_action_layout_editor.py (validate_node)."""
    for n in nodos:
        assert isinstance(n["uuid"], str) and n["uuid"]
        assert n["type"] in ("action", "submenu", "separator")
        assert n.get("user-label") is None or (isinstance(n["user-label"], str)
                                               and n["user-label"])
        if n["type"] == "submenu":
            assert isinstance(n["children"], list)
            _valida_como_nemo(n["children"])


def _leer(ruta):
    return json.loads(ruta.read_text(encoding="utf-8"))


def _ajeno(uuid, tipo="action"):
    return {"uuid": uuid, "type": tipo, "user-label": None, "user-icon": None,
            "accelerator": None}


def test_submenu_tiene_la_forma_de_nemo():
    nodo = arbol.submenu([A, E])
    assert nodo["uuid"] == "perfilador-submenu"
    assert nodo["type"] == "submenu" and nodo["user-label"] == "Perfilador"
    assert nodo["user-icon"] == "image-x-generic"
    assert [c["uuid"] for c in nodo["children"]] == [A, E]
    _valida_como_nemo([nodo])


def test_sin_archivo_lo_crea(tmp_path):
    ruta = tmp_path / "nemo" / "actions-tree.json"
    assert arbol.actualizar(ruta, [A, E]) is True
    assert _leer(ruta) == {"toplevel": [arbol.submenu([A, E])]}
    assert not ruta.with_name("actions-tree.json.antes-de-perfilador").exists()
    assert not ruta.with_name("actions-tree.json.tmp").exists()


def test_sin_archivo_y_sin_acciones_no_crea_nada(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    assert arbol.actualizar(ruta, []) is True
    assert not ruta.exists()


def test_recrear_el_propio_no_hace_copia(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    arbol.actualizar(ruta, [A, E])
    arbol.actualizar(ruta, [E])
    assert _leer(ruta) == {"toplevel": [arbol.submenu([E])]}
    assert not ruta.with_name("actions-tree.json.antes-de-perfilador").exists()


def test_conserva_lo_ajeno_y_hace_copia(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    original = {"version": 2, "toplevel": [_ajeno("melguns.nemo_action"),
                                            _ajeno("separator", "separator")]}
    texto = json.dumps(original)
    ruta.write_text(texto, encoding="utf-8")
    assert arbol.actualizar(ruta, [A, E]) is True
    datos = _leer(ruta)
    assert datos["version"] == 2
    assert datos["toplevel"][:2] == original["toplevel"]
    assert datos["toplevel"][2] == arbol.submenu([A, E])
    _valida_como_nemo(datos["toplevel"])
    copia = ruta.with_name("actions-tree.json.antes-de-perfilador")
    assert copia.read_text(encoding="utf-8") == texto
    arbol.actualizar(ruta, [E])
    assert copia.read_text(encoding="utf-8") == texto   # la copia no se pisa


def test_respeta_donde_lo_movio_el_usuario(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    viejo = arbol.submenu(["perfilador-viejo.nemo_action"])
    mis_cosas = {"uuid": "Mis cosas", "type": "submenu", "user-label": "Mis cosas",
                 "user-icon": None, "accelerator": None,
                 "children": [_ajeno("x.nemo_action"), viejo, _ajeno("y.nemo_action")]}
    ruta.write_text(json.dumps({"toplevel": [_ajeno("perfilador-suelta.nemo_action"),
                                             mis_cosas]}), encoding="utf-8")
    arbol.actualizar(ruta, [A, E], propios={"perfilador-suelta.nemo_action"})
    datos = _leer(ruta)
    assert len(datos["toplevel"]) == 1          # la suelta propia desaparece
    hijos = datos["toplevel"][0]["children"]
    assert [h["uuid"] for h in hijos] == ["x.nemo_action", "perfilador-submenu",
                                          "y.nemo_action"]
    assert hijos[1] == arbol.submenu([A, E])


def test_sin_acciones_quita_el_submenu(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    ruta.write_text(json.dumps({"toplevel": [_ajeno("m.nemo_action"),
                                             arbol.submenu([A])]}), encoding="utf-8")
    arbol.actualizar(ruta, [])
    assert _leer(ruta) == {"toplevel": [_ajeno("m.nemo_action")]}


def test_json_danado_no_se_toca(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    for texto in ("{roto", "[]", '{"toplevel": 3}', '{"otra": []}'):
        ruta.write_text(texto, encoding="utf-8")
        assert arbol.actualizar(ruta, [A]) is False
        assert ruta.read_text(encoding="utf-8") == texto
        arbol.limpiar(ruta)
        assert ruta.read_text(encoding="utf-8") == texto
    assert not ruta.with_name("actions-tree.json.antes-de-perfilador").exists()


def test_limpiar_borra_el_archivo_si_solo_era_nuestro(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    arbol.actualizar(ruta, [A, E])
    arbol.limpiar(ruta)
    assert not ruta.exists()


def test_limpiar_conserva_lo_ajeno(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    ruta.write_text(json.dumps({"toplevel": [_ajeno("m.nemo_action")], "x": 1}),
                    encoding="utf-8")
    arbol.actualizar(ruta, [A])
    arbol.limpiar(ruta)
    assert _leer(ruta) == {"toplevel": [_ajeno("m.nemo_action")], "x": 1}


def test_limpiar_sin_cambios_no_reescribe(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    texto = '{"toplevel":[{"uuid":"m.nemo_action","type":"action"}]}'
    ruta.write_text(texto, encoding="utf-8")
    arbol.limpiar(ruta)
    assert ruta.read_text(encoding="utf-8") == texto


def test_limpiar_sin_archivo(tmp_path):
    arbol.limpiar(tmp_path / "no-existe.json")


def test_nodo_ajeno_con_prefijo_sobrevive(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    ajeno = _ajeno("perfilador-x.nemo_action")
    ruta.write_text(json.dumps({"toplevel": [ajeno]}), encoding="utf-8")
    assert arbol.actualizar(ruta, [A]) is True
    assert _leer(ruta)["toplevel"] == [ajeno, arbol.submenu([A])]
    assert arbol.actualizar(ruta, []) is True
    assert _leer(ruta)["toplevel"] == [ajeno]
    arbol.limpiar(ruta)
    assert _leer(ruta)["toplevel"] == [ajeno]


def test_propios_se_quitan_a_cualquier_profundidad(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    caja = {"uuid": "caja", "type": "submenu", "user-label": "Caja", "user-icon": None,
            "accelerator": None, "children": [_ajeno("perfilador-p.nemo_action")]}
    ruta.write_text(json.dumps({"toplevel": [caja]}), encoding="utf-8")
    arbol.limpiar(ruta, propios={"perfilador-p.nemo_action"})
    assert _leer(ruta)["toplevel"][0]["children"] == []


def test_enlace_simbolico_se_conserva(tmp_path):
    destino = tmp_path / "dotfiles" / "tree.json"
    destino.parent.mkdir()
    destino.write_text(json.dumps({"toplevel": [_ajeno("m.nemo_action")]}),
                       encoding="utf-8")
    ruta = tmp_path / "nemo" / "actions-tree.json"
    ruta.parent.mkdir()
    ruta.symlink_to(destino)
    assert arbol.actualizar(ruta, [A]) is True
    assert ruta.is_symlink() and ruta.resolve() == destino.resolve()
    assert _leer(destino)["toplevel"][1] == arbol.submenu([A])
    arbol.limpiar(ruta)
    assert ruta.is_symlink()
    assert _leer(destino) == {"toplevel": [_ajeno("m.nemo_action")]}


def test_conserva_los_permisos(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    ruta.write_text(json.dumps({"toplevel": [_ajeno("m.nemo_action")]}),
                    encoding="utf-8")
    ruta.chmod(0o600)
    arbol.actualizar(ruta, [A])
    assert os.stat(ruta).st_mode & 0o777 == 0o600


def test_si_falla_la_escritura_no_deja_tmp(tmp_path, monkeypatch):
    ruta = tmp_path / "actions-tree.json"

    def falla(self, *a, **k):
        raise OSError("disco lleno")
    monkeypatch.setattr(type(ruta), "replace", falla)
    with pytest.raises(OSError):
        arbol.actualizar(ruta, [A])
    assert not ruta.with_name("actions-tree.json.tmp").exists()
