# Perfilador

Perfiles de exportación de imágenes (formato, tamaño, DPI, perfil de color, encuadre,
calidad y metadatos). En macOS, clic derecho en Finder → *Acciones rápidas* → «Perfilador: <perfil>».
En Linux Mint (Nemo), clic derecho → *Perfilador ▸ <perfil>*. Transforma las imágenes o carpetas
seleccionadas a una carpeta nueva.

Diseño: `docs/superpowers/specs/2026-11-18-perfilador-design.md`.
Versiones Mac y Linux: `docs/superpowers/specs/2026-11-25-plataformas-design.md`.

## Instalar en Linux Mint

    empaquetado/linux/instalar.sh

Crea su propio entorno en `~/.local/share/perfilador/`, la orden `~/.local/bin/perfilador`,
la entrada *Perfilador* en el menú de aplicaciones (Gráficos) y el submenú *Perfilador ▸*
en el clic derecho de Nemo. El repositorio puede moverse o borrarse después. Volver a
ejecutarlo actualiza la instalación. Para quitarlo: `empaquetado/linux/desinstalar.sh`
(los perfiles se conservan; `--borrar-perfiles` también los borra).

En el editor, la casilla «Mostrar en el menú de clic derecho» decide qué perfiles salen en
el submenú, y el menú *Nemo* permite reinstalar o quitar las acciones. Si ya tenías
`~/.config/nemo/actions-tree.json`, la primera vez se guarda una copia en
`actions-tree.json.antes-de-perfilador`.

## Instalar en macOS (Apple Silicon)

Descarga `Perfilador-<versión>-arm64.dmg` del último run del workflow *macOS* en GitHub
Actions (`gh run download --name Perfilador-mac-arm64`), ábrelo y arrastra Perfilador a
Aplicaciones. La primera vez: clic derecho → Abrir (la app no está notarizada). Al abrirse
instala las Acciones rápidas de Finder. Construcción y detalles: `empaquetado/mac/LEEME.md`.

Para desinstalar: en la app, menú *Finder* → *Desinstalar Perfilador…*. Quita las Acciones
rápidas y borra la app de forma definitiva (y los perfiles, si se marca la casilla). Arrastrar
la app a la Papelera no basta: las Acciones rápidas seguirían en `~/Library/Services`.

## Estructura

- `perfilador/` — motor, perfiles, CLI y editor (comunes).
- `perfilador/plataforma/mac/` — Acciones rápidas de Finder y notificaciones de macOS.
- `perfilador/plataforma/linux/` — acciones de Nemo y notificaciones con `notify-send`.
- `empaquetado/linux/` — instalador de usuario; `empaquetado/mac/` — `Perfilador.app` con PyInstaller (ver su `LEEME.md`).

## Desarrollo (Linux o macOS)

    /usr/bin/python3 -m venv .venv
    .venv/bin/pip install -e '.[dev]'
    .venv/bin/python -m pytest

## Uso

    .venv/bin/perfilador                     # abre el editor de perfiles
    .venv/bin/perfilador perfiles            # lista los perfiles
    .venv/bin/perfilador acciones instalar     # instala el menú de clic derecho (Finder o Nemo)
    .venv/bin/perfilador procesar --perfil cliente1 Fotos/ foto.jpg

- Archivos sueltos de `X/` → `X/cliente1/`.
- Carpeta `Fotos/` → `Fotos (cliente1)/`, con las subcarpetas replicadas.
- Si la carpeta de salida existe se usa `… (2)`. Si alguna imagen falla, queda `errores.txt`.

Encuadres: **Limitar** (cabe sin recortar), **Recortar para llenar** (escala y recorta un
lado), **Recortar sin escalar** (corta un cuadro de Ancho × Alto a tamaño real, quitando ancho
y alto a la vez; si la foto es menor, se completa con el relleno) y **Encajar con relleno**.

Formato, encuadre, DPI y perfil ICC admiten **«Igual al origen»**: ese aspecto no se cambia.
Con formato «origen», RAW sale en TIFF y BMP/GIF en PNG. Con ICC «origen» no hay conversión de
color; CMYK y gris se conservan salvo que el formato de salida no los admita (entonces, sRGB).

En el editor, **Perfil ICC → «Desde imagen…»** añade a la biblioteca el perfil ICC incrustado en
una foto (Adobe RGB, Display P3, un CMYK de imprenta…). Si la imagen no lleva perfil, se avisa.

Datos: `~/.config/perfilador/` en Linux y `~/Library/Application Support/Perfilador/` en macOS.

## Limitaciones conocidas

- Salida a 8 bits por canal (TIFF/RAW de 16 bits salen a 8 bits).
- WebP y HEIC no guardan DPI (los formatos no lo admiten).
- La notificación de macOS no tiene botón; en lotes de 10 imágenes o más, la ventana de
  progreso ofrece «Abrir carpeta».
- Los RAW no llevan EXIF a la salida.
- La app de macOS es solo para Apple Silicon y no está notarizada (primera apertura con clic
  derecho → Abrir). Las Acciones rápidas solo se instalan si la app está en Aplicaciones.
- En Linux, el submenú de Nemo usa `actions-tree.json`; si ese archivo está dañado, las acciones de Perfilador aparecen sueltas en el menú.
