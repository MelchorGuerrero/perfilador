#!/usr/bin/env bash
# archivo: empaquetado/mac/humo.sh
# Prueba de humo de Perfilador.app ya construida (macOS). Uso: humo.sh <Perfilador.app>
# Usa un HOME temporal: no toca los perfiles ni las Acciones rápidas del usuario.
# Variable PYTHON: intérprete con Pillow y pillow-heif para crear y revisar imágenes.
set -euo pipefail

APP="${1:?uso: humo.sh <ruta a Perfilador.app>}"
BIN="$APP/Contents/MacOS/perfilador"
PY="${PYTHON:-python3}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

export HOME="$TMP/casa"
export PERFILADOR_HOME="$TMP/datos"
export PERFILADOR_SERVICES_DIR="$TMP/Services"
export PERFILADOR_EXEC="$BIN"
mkdir -p "$HOME"

echo "== firma"
codesign --verify --deep --strict "$APP"

echo "== acciones instalar"
"$BIN" acciones instalar
n=0
for wf in "$PERFILADOR_SERVICES_DIR"/*.workflow; do
  plutil -lint "$wf/Contents/Info.plist" "$wf/Contents/document.wflow"
  n=$((n + 1))
done
if [[ $n -ne 2 ]]; then
  echo "humo: se esperaban 2 acciones y hay $n" >&2
  exit 1
fi

echo "== procesar 12 imágenes (varios procesos)"
mkdir -p "$TMP/fotos"
"$PY" - "$TMP/fotos" <<'PY'
import sys
from pathlib import Path

from PIL import Image
from pillow_heif import register_heif_opener

register_heif_opener()
carpeta = Path(sys.argv[1])
for i in range(12):
    ext = ("jpg", "png", "heic")[i % 3]
    Image.new("RGB", (3000, 2000), (i * 20, 100, 200)).save(carpeta / f"foto{i:02}.{ext}")
PY
"$BIN" procesar --perfil cliente1 "$TMP/fotos"
"$PY" - "$TMP/fotos (cliente1)" <<'PY'
import sys
from pathlib import Path

from PIL import Image

salidas = sorted(Path(sys.argv[1]).glob("*.jpg"))
assert len(salidas) == 12, f"hay {len(salidas)} salidas, se esperaban 12"
for s in salidas:
    with Image.open(s) as im:
        assert im.size == (1620, 1080), f"{s.name}: {im.size}"
print("12 salidas de 1620x1080")
PY
echo "humo: todo bien"
