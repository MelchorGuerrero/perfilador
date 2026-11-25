# archivo: perfilador/mac/sistema.py
"""Notificaciones y abrir carpetas, según la plataforma."""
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
    orden = "open" if sys.platform == "darwin" else "xdg-open"
    try:
        subprocess.Popen([orden, str(ruta)])
    except (OSError, subprocess.SubprocessError):
        pass


def texto_resumen(resumen, perfil_nombre: str) -> str:
    n_ok = resumen.correctas
    texto = f"{n_ok} {'imagen' if n_ok == 1 else 'imágenes'} → {perfil_nombre}"
    if resumen.errores:
        n = len(resumen.errores)
        texto += f" ({n} error{'es' if n != 1 else ''})"
    if resumen.cancelado:
        texto += " · cancelado"
    return texto
