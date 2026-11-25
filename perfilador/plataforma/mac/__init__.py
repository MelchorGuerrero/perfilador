# archivo: perfilador/plataforma/mac/__init__.py
"""macOS: Acciones rápidas de Finder y notificaciones con osascript."""
from perfilador.plataforma.mac.acciones import ejecutable, quitar, sincronizar
from perfilador.plataforma.mac.desinstalacion import desinstalar
from perfilador.plataforma.mac.sistema import abrir_carpeta, notificar

NOMBRE_MENU = "Finder"

__all__ = ["NOMBRE_MENU", "sincronizar", "quitar", "notificar", "abrir_carpeta",
           "ejecutable", "desinstalar"]
