# archivo: perfilador/plataforma/linux/__init__.py
"""Linux (Nemo, Linux Mint/Cinnamon): acciones .nemo_action y notify-send."""
from perfilador.plataforma.linux.acciones import ejecutable, quitar, sincronizar
from perfilador.plataforma.linux.sistema import abrir_carpeta, notificar

NOMBRE_MENU = "Nemo"
# En Linux se desinstala con empaquetado/linux/desinstalar.sh; el editor no ofrece la opción.
desinstalar = None

__all__ = ["NOMBRE_MENU", "sincronizar", "quitar", "notificar", "abrir_carpeta",
           "ejecutable", "desinstalar"]
