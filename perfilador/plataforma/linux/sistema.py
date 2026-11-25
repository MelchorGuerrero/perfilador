# archivo: perfilador/plataforma/linux/sistema.py
"""Linux: notificaciones con notify-send y abrir carpetas con xdg-open."""
import subprocess
from pathlib import Path


def notificar(titulo: str, mensaje: str) -> None:
    """Notificación del escritorio. Si falla, no pasa nada."""
    try:
        subprocess.run(["notify-send", "-a", "Perfilador", "--", titulo, mensaje],
                       check=False, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


def abrir_carpeta(ruta: Path) -> None:
    try:
        subprocess.Popen(["xdg-open", str(ruta)])
    except (OSError, subprocess.SubprocessError):
        pass
