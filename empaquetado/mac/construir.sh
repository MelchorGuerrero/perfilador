#!/usr/bin/env bash
# archivo: empaquetado/mac/construir.sh
# Construye dist/Perfilador.app y dist/Perfilador-<versión>-arm64.dmg. Solo en macOS.
# Variable opcional PYTHON: el intérprete (3.12+, arm64) con el que crear el venv.
set -euo pipefail

if [[ "$(uname -s)" != Darwin ]]; then
  echo "construir.sh: solo funciona en macOS" >&2
  exit 1
fi

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MAC="$RAIZ/empaquetado/mac"
TRABAJO="$RAIZ/build/mac"
DIST="$RAIZ/dist"
PY="${PYTHON:-python3}"

rm -rf "$TRABAJO" "$DIST/Perfilador.app" "$DIST/perfilador"
mkdir -p "$TRABAJO" "$DIST"

echo "== entorno de construcción"
"$PY" -m venv "$TRABAJO/venv"
V="$TRABAJO/venv/bin"
"$V/python" -m pip install --quiet --upgrade pip
"$V/python" -m pip install --quiet "$RAIZ" "pyinstaller>=6.10"

echo "== icono"
"$V/python" "$MAC/icono.py" "$RAIZ/empaquetado/linux/perfilador.svg" "$TRABAJO/perfilador.iconset"
iconutil -c icns "$TRABAJO/perfilador.iconset" -o "$TRABAJO/perfilador.icns"

echo "== PyInstaller"
PERFILADOR_ICNS="$TRABAJO/perfilador.icns" "$V/pyinstaller" --noconfirm --clean \
  --distpath "$DIST" --workpath "$TRABAJO/pyinstaller" "$MAC/perfilador.spec"
APP="$DIST/Perfilador.app"

echo "== firma ad hoc"
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"

echo "== dmg"
VERSION="$("$V/python" -c 'import sys, tomllib; print(tomllib.load(open(sys.argv[1], "rb"))["project"]["version"])' "$RAIZ/pyproject.toml")"
CONTENIDO="$TRABAJO/dmg"
mkdir -p "$CONTENIDO"
ditto "$APP" "$CONTENIDO/Perfilador.app"
ln -s /Applications "$CONTENIDO/Aplicaciones"
cp "$MAC/LEEME-dmg.txt" "$CONTENIDO/LEEME.txt"
DMG="$DIST/Perfilador-$VERSION-arm64.dmg"
rm -f "$DMG"
hdiutil create -volname Perfilador -srcfolder "$CONTENIDO" -format UDZO -ov "$DMG"
echo "Listo: $DMG"
