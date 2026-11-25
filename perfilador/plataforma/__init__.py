# archivo: perfilador/plataforma/__init__.py
"""Integración con el sistema operativo: menú de clic derecho y notificaciones.

`actual()` devuelve la capa del sistema en uso (`mac`: Finder; `linux`: Nemo). Todas
exponen los nombres de INTERFAZ. PERFILADOR_PLATAFORMA=mac|linux la fuerza (tests).
"""
import importlib
import os
import sys
from types import ModuleType

PLATAFORMAS = ("mac", "linux")
INTERFAZ = ("NOMBRE_MENU", "sincronizar", "quitar", "notificar", "abrir_carpeta",
            "ejecutable", "desinstalar")


def nombre() -> str:
    forzada = os.environ.get("PERFILADOR_PLATAFORMA")
    if forzada in PLATAFORMAS:
        return forzada
    return "mac" if sys.platform == "darwin" else "linux"


def actual() -> ModuleType:
    return importlib.import_module(f"perfilador.plataforma.{nombre()}")
