#!/usr/bin/env bash
# archivo: empaquetado/linux/desinstalar.sh
# Quita Perfilador del usuario actual. Los perfiles (~/.config/perfilador) se
# conservan salvo con --borrar-perfiles.
set -uo pipefail

DATOS="${XDG_DATA_HOME:-$HOME/.local/share}"
ORDEN="$HOME/.local/bin/perfilador"
PERFILES="$HOME/.config/perfilador"
borrar_perfiles=0

for arg in "$@"; do
  case "$arg" in
    --borrar-perfiles) borrar_perfiles=1 ;;
    -h|--help) echo "uso: desinstalar.sh [--borrar-perfiles]"; exit 0 ;;
    *) echo "desinstalar.sh: opción desconocida: $arg" >&2; exit 2 ;;
  esac
done

quitar_a_mano() {
  local f
  for f in "$DATOS"/nemo/actions/perfilador-*.nemo_action; do
    if [[ -f "$f" && ! -L "$f" ]] && grep -qx 'X-Perfilador=1' "$f"; then
      rm -f "$f"
    fi
  done
}

# Solo es nuestra la orden que instalar.sh creó: un enlace al entorno propio.
es_nuestra=0
if [[ -L "$ORDEN" && "$(readlink "$ORDEN")" == "$DATOS/perfilador/venv/bin/perfilador" ]]; then
  es_nuestra=1
fi

if (( es_nuestra )) && [[ -x "$ORDEN" ]] && "$ORDEN" acciones quitar; then
  :
else
  echo "Aviso: quito las acciones de Nemo a mano (el submenú puede quedar vacío en actions-tree.json)." >&2
  quitar_a_mano
fi

rm -f "$DATOS/applications/perfilador.desktop"
rm -f "$DATOS/icons/hicolor/scalable/apps/perfilador.svg"
if [[ -d "$DATOS/icons/hicolor" ]] && command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -f -t "$DATOS/icons/hicolor" || true
fi
if (( es_nuestra )); then
  rm -f "$ORDEN"
fi
rm -rf "$DATOS/perfilador"

if (( borrar_perfiles )); then
  rm -rf "$PERFILES"
  echo "Perfilador desinstalado, perfiles incluidos."
else
  echo "Perfilador desinstalado. Tus perfiles siguen en $PERFILES"
fi
exit 0
