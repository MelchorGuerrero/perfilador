#!/usr/bin/env bash
# archivo: empaquetado/linux/instalar.sh
# Instala Perfilador para el usuario actual, sin sudo: entorno propio, orden
# «perfilador», entrada en el menú de aplicaciones y acciones de Nemo.
# Volver a ejecutarlo actualiza la instalación; los perfiles se conservan.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DATOS="${XDG_DATA_HOME:-$HOME/.local/share}"
BASE="$DATOS/perfilador"
VENV="$BASE/venv"
BIN_DIR="$HOME/.local/bin"
ORDEN="$BIN_DIR/perfilador"
APPS="$DATOS/applications"
PY="${PERFILADOR_PYTHON:-/usr/bin/python3}"

falta() {
  echo "instalar.sh: $1" >&2
  exit 1
}

[[ -x "$PY" ]] || falta "no encuentro $PY. Instálalo con: sudo apt install python3 python3-venv"
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' \
  || falta "Perfilador necesita Python 3.12 o superior ($PY es $("$PY" -V 2>&1))."

if [[ -e "$ORDEN" && ! -L "$ORDEN" ]]; then
  falta "$ORDEN ya existe y no es un enlace de Perfilador; muévelo o bórralo y vuelve a ejecutar"
fi

echo "→ Creando el entorno en $VENV"
mkdir -p "$BASE"
rm -rf "$VENV.anterior"
[[ -d "$VENV" ]] && mv "$VENV" "$VENV.anterior"

# Si algo falla, se quita el entorno a medias y se recupera el anterior.
restaurar() {
  rm -rf "$VENV"
  [[ -d "$VENV.anterior" ]] && mv "$VENV.anterior" "$VENV"
  return 0
}

if ! "$PY" -m venv "$VENV"; then
  restaurar
  falta "no se pudo crear el entorno de python3. Instala el módulo venv con: sudo apt install python3-venv"
fi

echo "→ Instalando Perfilador y sus dependencias (puede tardar unos minutos)"
if ! "$VENV/bin/python" -m pip install --quiet "$REPO"; then
  restaurar
  falta "falló la instalación de las dependencias (¿sin conexión?). Se conserva la instalación anterior."
fi
rm -rf "$VENV.anterior"

echo "→ Orden: $ORDEN"
mkdir -p "$BIN_DIR"
ln -sfn "$VENV/bin/perfilador" "$ORDEN"

echo "→ Menú de aplicaciones: $APPS/perfilador.desktop"
mkdir -p "$APPS"
plantilla="$(cat "$REPO/empaquetado/linux/perfilador.desktop")"
printf '%s\n' "${plantilla//@EXEC@/"$ORDEN"}" > "$APPS/perfilador.desktop"

ICONOS="$DATOS/icons/hicolor/scalable/apps"
echo "→ Icono: $ICONOS/perfilador.svg"
mkdir -p "$ICONOS"
cp "$REPO/empaquetado/linux/perfilador.svg" "$ICONOS/perfilador.svg"
# Una icon-theme.cache previa (de otras apps) haría que GTK no viera el icono nuevo.
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -f -t "$DATOS/icons/hicolor" || true
fi

echo "→ Acciones de Nemo"
"$ORDEN" acciones instalar

cat <<EOF

Perfilador instalado.
  Editor de perfiles: menú de aplicaciones → Gráficos → Perfilador (o la orden «perfilador»).
  En Nemo: clic derecho sobre imágenes o carpetas → Perfilador ▸ <perfil>.
  Tus perfiles están en $HOME/.config/perfilador/ y se conservan al reinstalar o desinstalar.
  Para desinstalar: $REPO/empaquetado/linux/desinstalar.sh
EOF
case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "Aviso: $BIN_DIR no está en el PATH; abre una sesión nueva para usar la orden «perfilador»." ;;
esac
