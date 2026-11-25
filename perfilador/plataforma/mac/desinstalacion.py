# archivo: perfilador/plataforma/mac/desinstalacion.py
"""Desinstalar Perfilador desde la propia app: acciones, perfiles (opcional) y Perfilador.app.

La app se borra de forma definitiva (no va a la Papelera: en macOS eso exige controlar Finder).
Solo se borra la carpeta de la app en ejecución, y solo si se llama Perfilador.app y está en
Aplicaciones.
"""
import shutil
import sys
from pathlib import Path

from perfilador import rutas
from perfilador.plataforma.mac import acciones

NOMBRE_APP = "Perfilador.app"


def bundle_propio() -> Path | None:
    """La Perfilador.app en ejecución si se puede borrar sin riesgo; si no, None."""
    if not getattr(sys, "frozen", False):
        return None
    exe = Path(sys.executable)
    if exe.parent.name != "MacOS" or exe.parent.parent.name != "Contents":
        return None
    app = exe.parents[2]
    if app.name != NOMBRE_APP or not acciones.en_aplicaciones(app):
        return None
    return app


def desinstalar(borrar_perfiles: bool) -> list[str]:
    """Quita las acciones, los perfiles si se pide y la app. Devuelve qué se hizo, en líneas
    para el usuario. Un fallo de disco sale como OSError a mitad de camino."""
    hecho = []
    acciones.quitar()
    hecho.append("Acciones rápidas quitadas.")
    if borrar_perfiles:
        shutil.rmtree(rutas.raiz())
        hecho.append("Perfiles borrados.")
    app = bundle_propio()
    if app is not None:
        shutil.rmtree(app)
        hecho.append(f"{NOMBRE_APP} borrada.")
    elif getattr(sys, "frozen", False):
        hecho.append(f"{NOMBRE_APP} no se ha borrado porque no está en Aplicaciones: "
                     "arrástrala a la Papelera.")
    return hecho
