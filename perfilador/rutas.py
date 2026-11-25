# archivo: perfilador/rutas.py
"""Dónde viven los datos de Perfilador."""
import os
import sys
from pathlib import Path


def raiz() -> Path:
    """Carpeta de datos. PERFILADOR_HOME la sobrescribe (tests)."""
    env = os.environ.get("PERFILADOR_HOME")
    if env:
        base = Path(env)
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "Perfilador"
    else:
        base = Path.home() / ".config" / "perfilador"
    base.mkdir(parents=True, exist_ok=True)
    return base


def perfiles_dir() -> Path:
    d = raiz() / "perfiles"
    d.mkdir(parents=True, exist_ok=True)
    return d


def icc_dir() -> Path:
    d = raiz() / "icc"
    d.mkdir(parents=True, exist_ok=True)
    return d
