# archivo: empaquetado/mac/entrada.py
"""Punto de entrada de Perfilador.app (PyInstaller)."""
import sys

from perfilador.cli import main

if __name__ == "__main__":
    sys.exit(main())
