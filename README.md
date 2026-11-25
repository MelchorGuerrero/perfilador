# Perfilador

Perfiles de exportación de imágenes (formato, tamaño, DPI, perfil de color, encuadre,
calidad y metadatos). En macOS, clic derecho en Finder → *Acciones rápidas* →
«Perfilador: <perfil>» transforma las imágenes o carpetas seleccionadas a una carpeta nueva.

Diseño: `docs/superpowers/specs/2026-11-18-perfilador-design.md`.

## Desarrollo (Linux o macOS)

    /usr/bin/python3 -m venv .venv
    .venv/bin/pip install -e '.[dev]'
    .venv/bin/python -m pytest

## Uso

    .venv/bin/perfilador                     # abre el editor de perfiles
    .venv/bin/perfilador perfiles            # lista los perfiles
    .venv/bin/perfilador procesar --perfil cliente1 Fotos/ foto.jpg

- Archivos sueltos de `X/` → `X/cliente1/`.
- Carpeta `Fotos/` → `Fotos (cliente1)/`, con las subcarpetas replicadas.
- Si la carpeta de salida existe se usa `… (2)`. Si alguna imagen falla, queda `errores.txt`.

Datos: `~/.config/perfilador/` en Linux y `~/Library/Application Support/Perfilador/` en macOS.

## Limitaciones conocidas

- Salida a 8 bits por canal (TIFF/RAW de 16 bits salen a 8 bits).
- WebP y HEIC no guardan DPI (los formatos no lo admiten).
- La notificación de macOS no tiene botón; en lotes de 10 imágenes o más, la ventana de
  progreso ofrece «Abrir carpeta».
- Los RAW no llevan EXIF a la salida.
- En macOS, el «spawn» de procesos dentro de la app empaquetada queda pendiente para la Fase 2.
- La Fase 2 (empaquetado `.app`, instalación de las Acciones rápidas en Finder) se hace en un Mac.
