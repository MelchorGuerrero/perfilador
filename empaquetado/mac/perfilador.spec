# archivo: empaquetado/mac/perfilador.spec
# Receta de PyInstaller para Perfilador.app. La ejecuta construir.sh en macOS.
# El ejecutable interno se llama «perfilador»: las Acciones rápidas usan
# /Applications/Perfilador.app/Contents/MacOS/perfilador.
import os
import tomllib
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

MAC = Path(SPECPATH)
RAIZ = MAC.parent.parent
with open(RAIZ / "pyproject.toml", "rb") as f:
    VERSION = tomllib.load(f)["project"]["version"]

a = Analysis(
    [str(MAC / "entrada.py")],
    pathex=[str(RAIZ)],
    # plataforma.actual() importa la capa con importlib: PyInstaller no la ve sola.
    hiddenimports=collect_submodules("perfilador"),
    excludes=["tkinter", "PySide6.QtSvg", "PySide6.QtNetwork", "PySide6.QtQml",
              "PySide6.QtQuick", "PySide6.QtOpenGL"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="perfilador",
    console=False,
    target_arch="arm64",
    codesign_identity=None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="perfilador")
app = BUNDLE(
    coll,
    name="Perfilador.app",
    icon=os.environ.get("PERFILADOR_ICNS"),
    bundle_identifier="com.perfilador.app",
    version=VERSION,
    info_plist={
        "CFBundleName": "Perfilador",
        "CFBundleDisplayName": "Perfilador",
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
    },
)
