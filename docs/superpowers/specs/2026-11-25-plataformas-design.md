# Perfilador: versiones Mac y Linux, y menú de Nemo

Fecha: 2026-11-25. Parte de la Fase 1 (`docs/superpowers/specs/2026-11-18-perfilador-design.md`).

## 1. Objetivo

- **Una capa por sistema.** Reorganizar el paquete para que lo propio de cada sistema operativo viva en una capa separada (`plataforma/mac` y `plataforma/linux`). El motor, los perfiles, la CLI y el editor siguen siendo comunes.
- **Clic derecho en Linux Mint.** En el gestor de archivos Nemo aparece un submenú «Perfilador ▸» con un perfil por línea y «Elegir…».
- **Instalador para Linux.** `empaquetado/linux/instalar.sh` deja Perfilador instalado sin depender del repositorio.

Lo que hace hoy la versión Mac no cambia: Acciones rápidas de Finder y notificaciones con `osascript`.

## 2. Estructura

```
perfilador/
  color.py geometria.py perfiles.py metadatos.py imagen.py lote.py cli.py rutas.py   (común)
  gui/                       (común)
  plataforma/
    __init__.py              actual(): elige la capa
    mac/acciones.py          Acciones rápidas (.workflow)   ← antes perfilador/mac/acciones.py
    mac/sistema.py           osascript, open               ← antes perfilador/mac/sistema.py
    linux/acciones.py        .nemo_action + submenú en actions-tree.json
    linux/sistema.py         notify-send, xdg-open
empaquetado/
  mac/LEEME.md               reservado para py2app (Fase 2)
  linux/instalar.sh
  linux/desinstalar.sh
  linux/perfilador.desktop
tests/
  plataforma/test_mac.py     ← antes tests/test_acciones.py
  plataforma/test_linux.py
  test_instalador.py
```

Se elimina `perfilador/mac/`.

## 3. Interfaz común de la capa

`perfilador.plataforma.actual()` devuelve el módulo de la capa:
- `PERFILADOR_PLATAFORMA=mac|linux` la fuerza (lo usan los tests).
- Si no, se usa `mac` cuando `sys.platform == "darwin"` y `linux` en cualquier otro caso.

Cada capa (`mac/__init__.py` y `linux/__init__.py`) expone lo mismo:

| Nombre | Qué hace |
|---|---|
| `NOMBRE_MENU` | «Finder» o «Nemo», para los textos de la interfaz |
| `sincronizar(perfiles) -> list[Path]` | deja instaladas exactamente las acciones de los perfiles con `mostrar_en_finder`, más «Elegir…» |
| `quitar() -> None` | quita todo lo que instaló la capa y nada más |
| `notificar(titulo, mensaje) -> None` | notificación del sistema; si falla, no lanza excepción |
| `abrir_carpeta(ruta) -> None` | abre la carpeta en el gestor de archivos; si falla, no lanza excepción |
| `ejecutable() -> str` | ruta absoluta del programa `perfilador` que usarán las acciones |

Otros cambios:
- `texto_resumen(resumen, perfil_nombre)` no depende del sistema y pasa a `perfilador/lote.py`.
- `cli.py`, `gui/app.py`, `gui/dialogos.py` y `gui/ventana.py` usan `plataforma.actual()` y no importan ninguna capa directamente.
- La ventana titula su menú con `NOMBRE_MENU`: «Reinstalar acciones de Nemo», «Quitar acciones de Nemo».
- El formulario muestra la casilla como «Mostrar en el menú de clic derecho».
- El campo del perfil se sigue llamando `mostrar_en_finder`, así no hace falta migrar los perfiles guardados.

`ejecutable()`, en este orden:
1. La variable `PERFILADOR_EXEC`, si está definida.
2. En Mac, `sys.executable` si la app está empaquetada (`sys.frozen`); si no, `/Applications/Perfilador.app/Contents/MacOS/perfilador`. Es el comportamiento actual.
3. En Linux, `~/.local/bin/perfilador` si existe.
4. Si no, `Path(sys.executable).parent / "perfilador"`, el del entorno en uso, si existe.
5. Si no, `shutil.which("perfilador")`.
6. Si no, `~/.local/bin/perfilador`.

## 4. Capa Linux: acciones de Nemo

**Carpetas.** Se respetan las variables XDG, y los tests las redirigen:
- acciones: `${XDG_DATA_HOME:-~/.local/share}/nemo/actions/`
- diseño del menú: `${XDG_CONFIG_HOME:-~/.config}/nemo/actions-tree.json`

**Archivo por perfil.**
- Nombre: `perfilador-<id>.nemo_action`. El `<id>` es el nombre del perfil en minúsculas, con todo lo que no sea `[a-z0-9]` cambiado por `-`, sin guiones repetidos y sin guiones en los extremos.
- Si el `<id>` queda vacío, es `elegir` (reservado para el archivo genérico), o dos perfiles darían el mismo `<id>`, se le añaden `-` y los 6 primeros caracteres hexadecimales del sha1 del nombre original (si estaba vacío, el `<id>` son solo esos 6 caracteres).

```ini
[Nemo Action]
Active=true
Name=<nombre del perfil>
Comment=Transformar con el perfil <nombre>
Exec=<ejecutable entrecomillado> procesar --gui --perfil=<nombre entrecomillado> %F
Icon-Name=image-x-generic
Selection=notnone
Extensions=dir;.arw;.bmp;.cr2;.cr3;.dng;.gif;.heic;.heif;.jpeg;.jpg;.nef;.orf;.png;.raf;.rw2;.tif;.tiff;.webp;
Quote=double
X-Perfilador=1
```

**Extensiones.** Son las de `imagen.EXT_IMAGEN`, con el punto y ordenadas, más `dir`. Nemo compara cada entrada como sufijo del nombre (sin distinguir mayúsculas), por eso llevan el punto; y la acción solo aparece si todos los archivos seleccionados coinciden.

**Entrecomillado en `Exec`.** Sigue lo que hace Nemo de verdad (código de `nemo-action.c`, verificado el 2026-11-25): lee `Exec` con `g_key_file_get_string`, sustituye `%%` por `%` y `%F` por las rutas, y ejecuta con `g_spawn_command_line_async`, que trocea como un shell pero sin shell. Por tanto:
- El ejecutable y el nombre del perfil se entrecomillan con `shlex.quote` (comillas simples; `g_shell_parse_argv` las interpreta igual que `sh`).
- Después, `%` se escribe como `%%`.
- Por último se aplican los escapes de valor de key file: `\` → `\\`, salto de línea → `\n`, tabulador → `\t`, retorno → `\r`.
- `Name` y `Comment` reciben los dos últimos pasos (Nemo también sustituye tokens en ellos).

**Archivo genérico.** `perfilador-elegir.nemo_action` tiene `Name=Elegir…` y `Exec=<ejecutable> elegir %F`. El resto de campos son iguales a los del archivo por perfil.

**`sincronizar`.**
1. Crea la carpeta de acciones si no existe.
2. Borra los archivos `perfilador-*.nemo_action` que contengan la línea `X-Perfilador=1`, y solo esos. Un archivo ajeno con ese mismo nombre lo deja intacto y no escribe el suyo encima.
3. Escribe el archivo genérico y uno por cada perfil con `mostrar_en_finder`.
4. Actualiza el submenú (ver abajo).
5. Devuelve las rutas escritas.

**Submenú en `actions-tree.json`.**

El nodo que gestiona la capa es este:
```json
{"uuid": "perfilador-submenu", "type": "submenu", "user-label": "Perfilador",
 "user-icon": "image-x-generic", "accelerator": null,
 "children": [{"uuid": "perfilador-<id>.nemo_action", "type": "action",
               "user-label": null, "user-icon": null, "accelerator": null}, …,
              {"uuid": "perfilador-elegir.nemo_action", …}]}
```
Los perfiles van ordenados por nombre y «Elegir…» va al final.

Cómo se actualiza el archivo:
- Si ninguna acción llegó a escribirse (todas bloqueadas por archivos ajenos), no se inserta submenú.
- **Si no existe**, se crea con `{"toplevel": [nodo]}`. Las acciones que no aparecen en el JSON (las de MelGuns y las del sistema) Nemo las sigue mostrando al final del menú, así que no se pierde ninguna.
- **Si existe y es un JSON válido con `toplevel` como lista:**
  - Si todavía no hay copia de seguridad y el archivo tiene algo que no es de Perfilador, se guarda una en `actions-tree.json.antes-de-perfilador` (un archivo que solo contiene lo nuestro no necesita copia).
  - Se quitan del árbol, a cualquier profundidad, los nodos cuyo `uuid` empiece por `perfilador-`.
  - El nodo nuevo se inserta donde estaba `perfilador-submenu`, en el mismo padre y la misma posición. Si no estaba, se añade al final de `toplevel`.
  - El resto del contenido se conserva tal cual.
- **Si existe pero no es válido** (JSON roto o sin `toplevel` como lista), no se toca. Se escribe un aviso en stderr y las acciones aparecen sueltas en el menú.
- **Escritura atómica:** se escribe en un `.tmp` y luego se hace `replace`.

**`quitar`.**
- Borra los archivos con la marca `X-Perfilador=1`.
- Quita del JSON los nodos `perfilador-*`. Si el JSON queda exactamente como `{"toplevel": []}`, borra el archivo (para Nemo equivale a no tenerlo; si era tuyo, la copia de seguridad sigue ahí). Un JSON dañado no se toca.

**Sistema.**
- `notificar` llama a `notify-send -a Perfilador -- <título> <mensaje>` con un tiempo máximo de 5 s.
- `abrir_carpeta` usa `xdg-open`.
- En los dos casos se ignoran `OSError` y `SubprocessError`.

## 5. CLI

Suborden nueva: `perfilador acciones instalar|quitar`.
- `instalar` crea `cliente1` si no hay perfiles. Después llama a `sincronizar(perfiles.cargar_todos())` e imprime cuántas acciones instaló y dónde.
- `quitar` llama a `quitar()`.
- Código de salida 0, o 1 si hay un `OSError`; en ese caso el mensaje va a stderr.

## 6. Instalador Linux

`empaquetado/linux/instalar.sh` está escrito en bash con `set -euo pipefail` y no usa sudo. Se ejecuta desde cualquier carpeta y localiza el repositorio a partir de su propia ruta. Pasos:
1. **Requisitos.** Exige `/usr/bin/python3` (o el de `PERFILADOR_PYTHON`, útil en pruebas) 3.12 o superior y que `python3 -m venv` funcione. Si falta algo, dice que lo instales con `sudo apt install python3-venv` y termina con código 1.
2. **Entorno.** Borra `~/.local/share/perfilador/venv` si existe, lo crea de nuevo y hace `pip install <repo>`. Es una copia, no una instalación editable, así que el repositorio se puede mover o borrar después.
3. **Orden.** Crea `~/.local/bin/perfilador` como enlace simbólico a `venv/bin/perfilador`.
4. **Menú de aplicaciones.** Copia `perfilador.desktop` a `~/.local/share/applications/` con `Exec=<HOME>/.local/bin/perfilador editor`, `Icon=image-x-generic` y `Categories=Graphics;Photography;`.
5. **Acciones de Nemo.** Ejecuta `~/.local/bin/perfilador acciones instalar`.
6. **Resumen.** Imprime lo que instaló y cómo usarlo.

Respeta `XDG_DATA_HOME`. Las rutas de `~/.local/bin` y del entorno se calculan a partir de `HOME`. Volver a ejecutarlo actualiza la instalación y conserva los perfiles y los ICC, que están en `~/.config/perfilador/`.

`desinstalar.sh`:
- Ejecuta `perfilador acciones quitar` si la orden existe.
- Borra el `.desktop`, el enlace de la orden y `~/.local/share/perfilador`.
- Con `--borrar-perfiles` también borra `~/.config/perfilador`.
- Termina con código 0 aunque falten partes.

`empaquetado/mac/LEEME.md` indica que el empaquetado para Mac se hace en la Fase 2.

## 7. Pruebas

- **Aislamiento.** La fixture autouse de `conftest` redirige `PERFILADOR_HOME`, `PERFILADOR_SERVICES_DIR`, `XDG_DATA_HOME` y `XDG_CONFIG_HOME` a `tmp_path`, y fija `PERFILADOR_PLATAFORMA=linux`. Ningún test toca `~/.local` ni `~/.config` reales.
- **`tests/plataforma/test_mac.py`:** los tests actuales de `test_acciones.py` con los imports nuevos.
- **`tests/plataforma/test_linux.py`:**
  - Formato de los archivos de acción: se leen con `configparser` y se comprueba `Exec` en tres casos (nombre con espacio, con comilla doble y con `$`).
  - Normalización del `<id>` y desempate cuando dos perfiles coinciden.
  - Las acciones ajenas sobreviven a la sincronización.
  - Los perfiles ocultos no generan acción.
  - Fusión del JSON en cada caso: ausente, existente con nodos ajenos, submenú movido dentro de otro submenú, inválido. También que se crea la copia de seguridad y que `quitar` deja el JSON limpio o lo borra.
- **`tests/test_plataforma.py`:** `actual()` respeta la variable y el sistema. Las dos capas exponen la misma interfaz, comprobado con `hasattr` sobre la lista de nombres.
- **CLI:** `acciones instalar` y `acciones quitar`.
- **Interfaz:** el menú de la ventana muestra «Nemo». Las pruebas existentes se adaptan a los nuevos imports.
- **`tests/test_instalador.py`, parte rápida (siempre se ejecuta):**
  - `bash -n` sobre los dos scripts, y `shellcheck` si está instalado.
  - El `.desktop` se valida con `desktop-file-validate` si existe.
  - `desinstalar.sh` se ejecuta sobre una instalación simulada en `tmp_path` (`HOME` redirigido). Debe borrar todo menos los perfiles, y con `--borrar-perfiles` también los perfiles.
- **`tests/test_instalador.py`, instalación completa (opcional):**
  - Se marca con `@pytest.mark.instalador` y solo se ejecuta si `PERFILADOR_PROBAR_INSTALADOR=1`, porque descarga PySide6 y el resto de dependencias.
  - Lanza `instalar.sh` con `HOME` en `tmp_path` y comprueba el enlace, el `.desktop`, las acciones y el JSON. Después lanza `desinstalar.sh`.
  - Se ejecuta una vez durante la implementación y el resultado se anota en el informe.

## 8. Fuera de alcance

- Paquete `.deb` e icono propio.
- Empaquetado para Mac (Fase 2).
- Pendientes ya registrados en la revisión final de la Fase 1.
