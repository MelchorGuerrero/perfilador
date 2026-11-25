# archivo: perfilador/plataforma/mac/sistema.py
"""macOS: notificaciones con osascript y abrir carpetas con open."""
import subprocess
import sys
from pathlib import Path


def _applescript_texto(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def notificar(titulo: str, mensaje: str) -> None:
    """Notificación del sistema. En macOS usa osascript; en otras plataformas no hace nada."""
    if sys.platform != "darwin":
        return
    script = (f"display notification {_applescript_texto(mensaje)} "
              f"with title {_applescript_texto(titulo)}")
    try:
        subprocess.run(["osascript", "-e", script], check=False, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


def abrir_carpeta(ruta: Path) -> None:
    try:
        subprocess.Popen(["open", str(ruta)])
    except (OSError, subprocess.SubprocessError):
        pass
