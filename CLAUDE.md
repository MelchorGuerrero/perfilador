# CLAUDE.md

Perfilador: perfiles de exportación de imágenes (formato, tamaño, DPI, perfil ICC, encuadre,
calidad, metadatos) que se aplican desde el clic derecho del gestor de archivos —
Finder en macOS, Nemo en Linux Mint— o desde la terminal. Todo el proyecto (código,
identificadores, mensajes, commits, documentación) está en **español**.

## Órdenes

```bash
/usr/bin/python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'   # entorno de desarrollo
.venv/bin/python -m pytest -q -W error -rs                            # suite completa (~25 s)
.venv/bin/python -m pytest tests/plataforma/test_linux.py -q          # un archivo
.venv/bin/perfilador procesar --perfil cliente1 foto.jpg Fotos/       # CLI
```

La suite debe quedar verde con `-W error`. Se saltan 5 tests a propósito en Linux: 4 de shellcheck
(si no está instalado) y el de instalación real (solo con `PERFILADOR_PROBAR_INSTALADOR=1`,
descarga dependencias).

## Arquitectura

- **Núcleo común** (`perfilador/`): `perfiles` (modelo `Perfil`, validación, JSON en
  `rutas.perfiles_dir()`), `geometria` (cálculo de tamaño/encuadre, puro), `color` (ICC con
  `ImageCms`), `imagen` (abrir RAW/HEIC/etc., transformar, codificar, vista previa),
  `metadatos`, `lote` (planifica destinos y procesa en `ProcessPoolExecutor` con contexto
  **spawn** — fork desde un proceso con hilos de Qt puede bloquearse), `cli` (argparse:
  `procesar`, `elegir`, `perfiles`, `editor`, `acciones instalar|quitar`; sin suborden abre
  el editor), `gui/` (PySide6: ventana, formulario, vista previa, diálogos).
- **Capa de plataforma** (`perfilador/plataforma/{mac,linux}`): `plataforma.actual()` la
  elige por `sys.platform` o por `PERFILADOR_PLATAFORMA=mac|linux`. Cada capa expone
  exactamente `INTERFAZ = (NOMBRE_MENU, sincronizar, quitar, notificar, abrir_carpeta,
  ejecutable, desinstalar)` (`desinstalar` es `None` en Linux: el editor solo ofrece «Desinstalar
  Perfilador…» si la capa lo tiene). Los llamadores resuelven en el momento (`plataforma.actual().notificar(...)`),
  nunca la importan al cargar el módulo, para que los tests puedan sustituirla.
- **Empaquetado**: `empaquetado/linux/instalar.sh` / `desinstalar.sh` / `perfilador.desktop`;
  `empaquetado/mac/`: `Perfilador.app` con PyInstaller, solo arm64,
  firma ad hoc; se construye en GitHub Actions (`.github/workflows/mac.yml`, `macos-latest`, arm64) porque
  no hay Mac. El ejecutable interno se llama `perfilador` para coincidir con la ruta de las
  Acciones rápidas; no lo renombres. En la app empaquetada, `sincronizar` exige estar en
  Aplicaciones (`FueraDeAplicaciones`).
- Datos del usuario: `~/.config/perfilador/` (Linux, ignora XDG) o
  `~/Library/Application Support/Perfilador/` (macOS). `PERFILADOR_HOME` lo sobrescribe.

Especificaciones y planes: `docs/superpowers/specs/` y `docs/superpowers/plans/`. Si un
cambio contradice una especificación, actualízala.

## Nemo (capa Linux) — detalles que no son obvios

- Cada perfil visible es `~/.local/share/nemo/actions/perfilador-<id>.nemo_action` con la
  línea `X-Perfilador=1`. **Solo se tocan archivos con esa marca**; un archivo ajeno con el
  mismo nombre se respeta y se avisa por stderr. Los nombres son únicos por hash.
- `Exec`: Nemo lo lee con `g_key_file_get_string` (desescapa), sustituye `%%`→`%` y `%F`, y
  lo divide estilo shell sin shell. Por eso: `shlex.quote` → `%`→`%%` → escapes de key-file.
  Hay tests con GLib real; no simplifiques el escapado sin ellos.
- `Extensions` necesita los puntos (`.jpg`) y todos los seleccionados deben coincidir.
- El submenú vive en `~/.config/nemo/actions-tree.json` (nodo `perfilador-submenu`).
  `arbol.py` solo quita ese nodo y las acciones del conjunto `propios` que le pasa
  `acciones.py`; nunca por prefijo. Respeta dónde movió el usuario cada acción, escribe a
  través de enlaces simbólicos y conserva permisos. Si el archivo tenía contenido ajeno se
  guarda `actions-tree.json.antes-de-perfilador` una vez.
- Los `.nemo_action` se escriben de forma atómica (tmp + `os.link`).

## Instalador Linux

Venv propio en `${XDG_DATA_HOME:-~/.local/share}/perfilador/venv` (instalación no editable,
el repo puede borrarse después), enlace `~/.local/bin/perfilador`, entrada `.desktop` y
acciones de Nemo. Al reinstalar aparta el venv viejo a `venv.anterior` y lo restaura si
falla (no se puede renombrar un venv: los shebangs llevan rutas absolutas). Se niega a pisar
un `~/.local/bin/perfilador` que no sea enlace; `desinstalar.sh` solo actúa si el enlace
apunta a su propio venv.

Dependencia de Qt: `PySide6-Essentials` (solo se usan QtCore, QtGui y QtWidgets). No añadas
módulos de PySide6-Addons sin necesidad: el paquete completo duplica el tamaño instalado.

## Tests y seguridad

- `tests/conftest.py` aísla **todo** en `tmp_path` (`PERFILADOR_HOME`, `XDG_DATA_HOME`,
  `XDG_CONFIG_HOME`, `PERFILADOR_SERVICES_DIR`) y fija `PERFILADOR_PLATAFORMA=linux`. Los
  tests nuevos que toquen rutas deben usar esas variables, nunca `Path.home()` directo.
- Qt corre con `QT_QPA_PLATFORM=offscreen`. No abras ventanas en el display real.
- **Nunca** ejecutes `instalar.sh`, `desinstalar.sh` ni `perfilador acciones ...` contra el
  HOME real durante el desarrollo: modifican el menú de Nemo del usuario. Usa un HOME
  temporal.
- En `~/.local/share/nemo/actions/` hay acciones de otro proyecto (`melguns*.nemo_action`):
  no las toques.
- El editor ignora SIGINT; para cerrarlo en una prueba usa SIGTERM sobre el proceso que
  lanzaste.

## Forma de trabajo

- TDD: test que falla primero, luego el código.
- Commits pequeños en español, descriptivos. Hay remoto en GitHub (privado, `origin`); push solo cuando el usuario lo pida. Cada push a `main` gasta minutos
  de macOS (×10 en repos privados).
- Limitaciones conocidas (8 bits por canal, WebP/HEIC sin DPI, RAW sin EXIF): ver README.
