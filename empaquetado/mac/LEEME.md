# Empaquetado para macOS

`Perfilador.app` (Apple Silicon, firma ad hoc) en un `.dmg`. Diseño:
`docs/superpowers/specs/2026-11-25-fase2-mac-design.md`.

## Por CI (lo normal)

Cada push a `main` (o «Run workflow» en la pestaña Actions) ejecuta `.github/workflows/mac.yml`
en `macos-latest` (arm64): tests, `construir.sh`, `humo.sh` y sube el `.dmg` como artefacto
`Perfilador-mac-arm64` (30 días). Para bajarlo:

    gh run download --name Perfilador-mac-arm64

## En un Mac

    PYTHON=python3.12 empaquetado/mac/construir.sh
    PYTHON=.venv/bin/python empaquetado/mac/humo.sh dist/Perfilador.app

## Piezas

- `perfilador.spec` — receta de PyInstaller; el ejecutable interno es `perfilador`.
- `entrada.py` — punto de entrada (`perfilador.cli:main`).
- `icono.py` — SVG → `.iconset`; `iconutil` lo pasa a `.icns`.
- `construir.sh` — venv limpio, icono, PyInstaller, `codesign -s -`, `hdiutil`.
- `humo.sh` — en HOME temporal: firma, `acciones instalar` + `plutil -lint`, lote de 12
  imágenes JPEG/PNG/HEIC con varios procesos.
- `LEEME-dmg.txt` — va dentro del `.dmg`.
- `COMPROBAR.md` — lo que solo se puede comprobar a mano en un Mac.
