# archivo: perfilador/plataforma/linux/arbol.py
"""Submenú «Perfilador» dentro del diseño del menú de Nemo (actions-tree.json).

Nemo muestra al final del menú, sueltas, las acciones que el JSON no menciona; si el
JSON está dañado, las muestra todas sueltas. Por eso basta con gestionar un único nodo
propio y dejar el resto del archivo tal cual.
"""
import json
import os
import shutil
import stat
from pathlib import Path

PREFIJO = "perfilador-"
UUID_SUBMENU = "perfilador-submenu"
ETIQUETA = "Perfilador"
ICONO = "image-x-generic"
SUFIJO_COPIA = ".antes-de-perfilador"


def _accion(uuid: str) -> dict:
    return {"uuid": uuid, "type": "action", "user-label": None, "user-icon": None,
            "accelerator": None}


def submenu(archivos: list[str]) -> dict:
    """Nodo submenú con una acción por archivo .nemo_action, en ese orden."""
    return {"uuid": UUID_SUBMENU, "type": "submenu", "user-label": ETIQUETA,
            "user-icon": ICONO, "accelerator": None,
            "children": [_accion(a) for a in archivos]}


def _es_propio(nodo, propios) -> bool:
    """Nuestro: el submenú propio, o una acción cuyo archivo escribimos o borramos."""
    if not isinstance(nodo, dict) or not isinstance(nodo.get("uuid"), str):
        return False
    return nodo["uuid"] == UUID_SUBMENU or (
        nodo.get("type") != "submenu" and nodo["uuid"] in propios)


def _quitar_propios(nodos: list, propios) -> tuple[list, int] | None:
    """Quita en sitio lo propio a cualquier profundidad. Devuelve (lista, posición)
    donde estaba el submenú propio, o None si no estaba."""
    sitio = None
    i = 0
    while i < len(nodos):
        nodo = nodos[i]
        if _es_propio(nodo, propios):
            if nodo["uuid"] == UUID_SUBMENU and sitio is None:
                sitio = (nodos, i)
            del nodos[i]
            continue
        if isinstance(nodo, dict) and isinstance(nodo.get("children"), list):
            interior = _quitar_propios(nodo["children"], propios)
            if sitio is None:
                sitio = interior
        i += 1
    return sitio


def leer(ruta: Path) -> dict | None:
    """{} si no existe; None si está dañado (o no se puede leer); si no, su contenido."""
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None
    if not isinstance(datos, dict) or not isinstance(datos.get("toplevel"), list):
        return None
    return datos


def _escribir(ruta: Path, datos: dict) -> None:
    """Escritura atómica. Si `ruta` es un enlace se escribe su destino real, y se
    conservan los permisos del archivo anterior."""
    destino = ruta.resolve() if ruta.is_symlink() else ruta
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".tmp")
    try:
        tmp.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n",
                       encoding="utf-8")
        try:
            os.chmod(tmp, stat.S_IMODE(os.stat(destino).st_mode))
        except FileNotFoundError:
            pass
        tmp.replace(destino)
    finally:
        tmp.unlink(missing_ok=True)


def _tiene_ajeno(datos: dict, propios) -> bool:
    copia = json.loads(json.dumps(datos))
    _quitar_propios(copia["toplevel"], propios)
    return copia != {"toplevel": []}


def actualizar(ruta: Path, archivos: list[str], propios=frozenset()) -> bool:
    """Deja el submenú propio con `archivos` (nombres .nemo_action, en orden), en el
    sitio donde estaba o al final. Sin archivos, solo quita lo propio. `propios`: nombres de las acciones nuestras
    (cualquier otro nodo, aunque se llame perfilador-*, es del usuario).
    Devuelve False, sin tocar nada, si el JSON existente está dañado."""
    datos = leer(ruta)
    if datos is None:
        return False
    if not datos:
        if not archivos:
            return True
        datos = {"toplevel": []}
    else:
        copia = ruta.with_name(ruta.name + SUFIJO_COPIA)
        if not copia.exists() and _tiene_ajeno(datos, propios):
            shutil.copy2(ruta, copia)
    sitio = _quitar_propios(datos["toplevel"], propios)
    if archivos:
        lista, i = sitio if sitio is not None else (datos["toplevel"],
                                                    len(datos["toplevel"]))
        lista.insert(i, submenu(archivos))
    _escribir(ruta, datos)
    return True


def limpiar(ruta: Path, propios=frozenset()) -> None:
    """Quita lo propio (submenú y acciones en `propios`). Si solo queda {"toplevel": []}, borra el archivo (para Nemo es
    lo mismo que no tenerlo). Un JSON dañado o ausente no se toca."""
    datos = leer(ruta)
    if not datos:
        return
    antes = json.dumps(datos)
    _quitar_propios(datos["toplevel"], propios)
    if datos == {"toplevel": []}:
        ruta.unlink()
    elif json.dumps(datos) != antes:
        _escribir(ruta, datos)
