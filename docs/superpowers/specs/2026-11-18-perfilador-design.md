# Perfilador — diseño

Fecha: 2026-11-18 · Estado: aprobado por secciones, pendiente de revisión final

## 1. Objetivo

App para macOS que guarda **perfiles de exportación de imágenes** (p. ej. `cliente1`) y, desde
Finder, transforma imágenes o carpetas a un perfil con un clic derecho, dejando el resultado en
una carpeta nueva. Una ventana permite crear y editar perfiles.

Uso: personal / equipo pequeño. Sin App Store ni notarización.

Restricción de desarrollo: hoy no hay Mac. El trabajo se divide en:

- **Fase 1 (Linux, ahora):** motor, orden de terminal, editor de perfiles y generación de las
  Acciones rápidas, todo con tests. Motor y editor son usables en Linux.
- **Fase 2 (Mac, después):** empaquetado `.app`/`.dmg`, instalación de las Acciones rápidas,
  notificaciones y la lista de comprobación manual (§7).

Stack: Python 3.12, Pillow (con `ImageCms`/LittleCMS), `pillow-heif`, `rawpy`, PySide6,
pytest + pytest-qt. Desarrollo en un entorno virtual (`.venv`). Empaquetado con py2app en Fase 2.

## 2. Perfil

Un archivo JSON por perfil en `~/Library/Application Support/Perfilador/perfiles/<nombre>.json`.
Los `.icc` importados se copian a `~/Library/Application Support/Perfilador/icc/`.
En Linux la raíz es `~/.config/perfilador/` (mismo contenido). La raíz se puede sobrescribir con
la variable de entorno `PERFILADOR_HOME` (usada por los tests).

### Campos

| Grupo | Campo | Valores |
|---|---|---|
| General | `version` | entero, hoy `3` (v2 añade `origen`; v3, `recortar_sin_escalar`) |
| | `nombre` | texto; único; caracteres válidos para nombre de archivo |
| | `carpeta_salida` | texto; por defecto igual a `nombre` |
| | `mostrar_en_finder` | bool, por defecto `true` |
| Formato | `formato` | `origen` · `jpeg` · `png` · `tiff` · `webp` · `heic` (`jpeg` se muestra «JPG» y siempre sale con extensión `.jpg`) |
| Tamaño | `ancho`, `alto` | número > 0 o `null` |
| | `unidad` | `px` · `cm` · `in` |
| | `no_ampliar` | bool; si es `true` la imagen nunca se agranda |
| Encuadre | `encuadre` | `origen` · `recortar` · `recortar_sin_escalar` · `encajar` · `limitar` |
| | `ancla` | `arriba-izq` `arriba` `arriba-der` `izq` `centro` `der` `abajo-izq` `abajo` `abajo-der` (solo `recortar` y `recortar_sin_escalar`) |
| | `relleno` | color `#RRGGBB` en sRGB, por defecto `#FFFFFF` |
| DPI | `dpi` | entero > 0 o `origen` |
| Color | `icc` | `origen`, `srgb` (incluido) o nombre de archivo dentro de `icc/` |
| | `intento` | `perceptual` · `relativo` |
| | `punto_negro` | bool (compensación de punto negro) |
| Calidad | `calidad` | 1–100 (jpeg, webp, heic) |
| | `compresion_png` | 0–9 |
| | `compresion_tiff` | `ninguna` · `lzw` · `zip` |
| Metadatos | `metadatos` | `conservar` · `quitar_gps` · `quitar_todo` |
| | `autor`, `copyright` | texto o `null` |

### «Igual al origen» (`origen`)

`formato`, `encuadre`, `dpi` e `icc` admiten `origen`: ese aspecto de la imagen no se cambia.
En el editor aparece como «Igual al origen». (Para metadatos, el equivalente es `conservar`.)

- `formato`: la salida usa el formato del original según su extensión (jpg/jpeg → JPEG,
  png → PNG, tif/tiff → TIFF, webp → WebP, heic/heif → HEIC). Reserva fija para lo que no se
  puede escribir: RAW → TIFF, BMP/GIF → PNG. Si `icc` es CMYK y ese formato no admite CMYK, la
  imagen sale en TIFF.
- `encuadre`: no se escala, ni recorta, ni pinta lienzo; `ancho`, `alto`, `ancla`, `relleno`
  y `no_ampliar` no se usan.
- `dpi`: se escribe el DPI del original; si no lo indica, no se escribe DPI. Para convertir
  `cm`/`in` a píxeles se usa ese DPI, o 72 si falta.
- `icc`: no hay conversión de color. Se incrusta el ICC del original (ninguno si no tenía).
  CMYK y escala de grises conservan su modo. Si el formato de salida no admite ese modo (CMYK en
  PNG/WebP/HEIC, gris en WebP/HEIC) se convierte a sRGB con el perfil del original y se incrusta
  sRGB. `intento` y `punto_negro` no se usan.

### Reglas de validación

- `recortar`, `recortar_sin_escalar` y `encajar` exigen `ancho` y `alto`. `limitar` exige al menos uno.
- Píxeles con `cm`/`in`: `round(valor / 2.54 * dpi)` y `round(valor * dpi)`.
- Un `icc` CMYK solo se admite con `jpeg`, `tiff` u `origen`.
- `ancla` solo aplica a `recortar` y `recortar_sin_escalar`; `relleno` aplica a `encajar` y al aplanado de transparencia.
- Un perfil con `version` mayor que la soportada se rechaza con mensaje claro; uno con `version`
  menor se migra al cargar.

## 3. Motor

Paquete Python sin dependencias de Qt.

- API: `procesar(perfil, rutas, progreso=None, cancelado=None) -> Resumen`
- CLI: `perfilador procesar --perfil <nombre> <rutas…>`. Emite progreso como líneas JSON por
  stdout (`{"hecho": n, "total": m, "archivo": "..."}`) y un resumen final. Código de salida 0 si
  todo salió bien, 1 si hubo errores de imagen, 2 si el perfil o los argumentos son inválidos.

### Pipeline por imagen (en este orden)

1. **Abrir:** Pillow; HEIC con `pillow-heif`; RAW (`.cr2 .cr3 .nef .arw .dng .raf .orf .rw2`)
   con `rawpy` (balance de blancos de cámara, salida sRGB 8 bits). Aplicar orientación EXIF.
2. **Encuadre y tamaño** en el espacio de color de origen. El `relleno` (sRGB) se convierte a ese
   espacio antes de usarlo. Remuestreo Lanczos.
   - `recortar`: escalar para cubrir el tamaño destino y recortar según `ancla`.
   - `recortar_sin_escalar`: sin escalar (factor 1), cortar un cuadro de `ancho`×`alto` según
     `ancla`, quitando ancho y alto a la vez. Si la foto es menor que el cuadro en algún lado, se
     centra sobre un lienzo de `ancho`×`alto` pintado con `relleno`. `no_ampliar` no aplica.
   - `encajar`: escalar para caber entera y centrar sobre un lienzo del tamaño destino pintado con
     `relleno`.
   - `limitar`: escalar para caber en el ancho/alto dados (el que falte no limita); sin lienzo.
   - `no_ampliar`: el factor de escala nunca supera 1 (en `recortar`/`encajar` el lienzo conserva
     el tamaño destino).
3. **Transparencia:** si el formato de salida no admite alfa (jpeg, o destino CMYK), aplanar
   sobre `relleno`.
4. **Color:** perfil origen = ICC incrustado o sRGB si no hay. Convertir al `icc` destino con
   `ImageCms` usando `intento` y `punto_negro`. Incrustar el ICC destino. Destino CMYK → modo `CMYK`.
5. **Metadatos:** `conservar` copia el EXIF; `quitar_gps` elimina el IFD GPS; `quitar_todo` no
   copia EXIF/XMP/IPTC. Escribe `autor` (Artist) y `copyright` (Copyright) si se definen. La
   orientación EXIF se fija en 1.
6. **Guardar** con `dpi`, calidad/compresión del formato, en un archivo temporal dentro de la
   carpeta de salida y luego `rename` atómico.

### Lotes

- Entrada: lista de archivos y/o carpetas. Las carpetas se recorren recursivamente. Se ignoran
  archivos ocultos y los que no son imagen (por extensión y luego por apertura).
- Salida:
  - Archivos sueltos de la carpeta `X` → `X/<carpeta_salida>/`.
  - Carpeta `F` → carpeta hermana `F (<carpeta_salida>)/`, replicando subcarpetas.
  - Si la carpeta de salida existe se usa `… (2)`, `… (3)`… Nunca se sobrescribe.
- Nombre de archivo: el original con la extensión del formato (con `formato: origen`, la de
  cada imagen). Si dos salidas chocan en la misma
  carpeta, la segunda recibe `-2`, la tercera `-3`…
- Paralelismo: `ProcessPoolExecutor` con un proceso por núcleo.
- Errores: un fallo por imagen no detiene el lote. Al terminar, si hubo errores, se escribe
  `errores.txt` en la carpeta de salida (ruta y motivo por línea).
- Cancelación: `cancelado()` se consulta entre imágenes; lo terminado se conserva.
- `Resumen`: carpetas de salida, cantidad correcta, lista de errores, si fue cancelado.

### Limitación conocida

Pillow trabaja a 8 bits por canal: TIFF/RAW de 16 bits salen a 8 bits.
WebP y HEIC no guardan DPI (los formatos no lo admiten); JPEG, PNG y TIFF sí.
Autor y copyright se escriben en EXIF como UTF-8 (EXIF «ASCII» no admite tildes ni ©).

### Módulos

| Módulo | Responsabilidad |
|---|---|
| `perfilador/perfiles.py` | modelo `Perfil`, cargar/guardar/validar/migrar, listar, renombrar, borrar, importar/exportar |
| `perfilador/rutas.py` | raíz de datos según plataforma y `PERFILADOR_HOME` |
| `perfilador/geometria.py` | cálculo puro de tamaño final, escala y caja de recorte |
| `perfilador/color.py` | carga de ICC, conversión, color de relleno, detección RGB/CMYK |
| `perfilador/metadatos.py` | EXIF: copiar, quitar GPS, autor/copyright |
| `perfilador/imagen.py` | `procesar_imagen(perfil, origen, destino)` (pasos 1–6) |
| `perfilador/lote.py` | expansión de entradas, rutas de salida, colisiones, pool, resumen |
| `perfilador/cli.py` | orden `perfilador` |

## 4. Editor de perfiles (PySide6)

Ventana principal con dos columnas:

- **Izquierda:** lista de perfiles; botones crear, duplicar, borrar (con confirmación), importar
  y exportar. Exportar produce un `.json` que lleva el `.icc` embebido en base64; importar lo
  extrae a `icc/`. Si el nombre ya existe al importar, se pregunta si reemplazar o renombrar.
- **Derecha:** formulario por grupos (Formato y tamaño, Encuadre, Color, Metadatos, Finder).
  Controles dependientes: la calidad cambia según el formato, el ancla solo se ve con `recortar`
  y `recortar_sin_escalar`, y el relleno con `encajar` y `recortar_sin_escalar`. Botón
  «Importar .icc…» que muestra su descripción y si es RGB o CMYK. Botón «Desde imagen…»: copia a
  `icc/` el perfil incrustado en una imagen (nombre a partir de su descripción; si ya hay uno
  idéntico se reutiliza) y lo selecciona; si la imagen no lleva perfil (RAW, muchos PNG) avisa
  junto al campo.
- **Ayudas emergentes:** al pasar el ratón por la etiqueta o el control de los ajustes menos
  evidentes (formato, calidad, compresión, tamaño, DPI, encuadre, ancla, relleno, perfil ICC,
  intento, punto negro, metadatos…) aparece una explicación breve; las opciones de los
  desplegables y cada modo de encuadre tienen la suya. Los textos están en `gui/ayuda.py`.
- **Validación en vivo:** los errores se muestran junto al campo; «Guardar» se desactiva mientras
  haya errores.
- **Cambios sin guardar:** marca `•` en la lista; aviso al cambiar de perfil o cerrar.
- **Vista previa:** «Elegir imagen…» → original con el marco de recorte dibujado encima y el
  resultado al lado, generado con `imagen.py` a tamaño reducido en un hilo de fondo. Debajo:
  medidas en px, modo de color y tamaño estimado de archivo.

El editor solo usa `perfiles.py` e `imagen.py`; no contiene lógica de procesamiento.

Diálogo aparte, «Elegir perfil», usado por la acción genérica de Finder: lista de perfiles,
botón Procesar.

Ventana de progreso (lotes de 10 imágenes o más): barra, archivo actual, botón Cancelar.

## 5. Integración con Finder (módulo `perfilador/mac/`)

- `acciones.py`: genera un bundle de Acción rápida (`.workflow`) por perfil con
  `mostrar_en_finder = true`, llamado `Perfilador: <nombre>`, que recibe archivos y carpetas en
  Finder y ejecuta
  `"<Perfilador.app>/Contents/MacOS/perfilador" procesar --perfil <nombre> "$@"`.
  Más una acción genérica `Perfilador…` que abre el diálogo «Elegir perfil».
  Se instalan en `~/Library/Services/`. Guardar, renombrar o borrar un perfil sincroniza su
  acción. Menú de la app: «Reinstalar acciones de Finder» y «Quitar acciones de Finder».
- `sistema.py`: notificación de fin («48 imágenes → cliente1 (2 errores)») con `osascript`.
  Las notificaciones de `osascript` no admiten botones: «Abrir carpeta» está en la ventana de
  progreso (lotes de 10 imágenes o más).
- En Linux estos módulos existen pero las funciones de instalación/notificación no hacen nada;
  la generación de los archivos de la acción sí se ejecuta y se prueba.

Cuando la acción procesa 10 imágenes o más, muestra la ventana de progreso; con menos, solo la
notificación final.

## 6. Empaquetado (Fase 2)

- PyInstaller (no py2app) → `Perfilador.app`, solo arm64, entregado en `.dmg`. Se construye y
  prueba en GitHub Actions. Detalle: `2026-11-25-fase2-mac-design.md`.
- Primer arranque: instala las Acciones rápidas (solo si la app está en Aplicaciones).
- Firma ad hoc (`codesign -s -`). La primera apertura requiere clic derecho → Abrir.

## 7. Pruebas

Fase 1, todas en Linux:

- `geometria`: casos puros (cada encuadre, cada ancla, `no_ampliar`, unidades cm/in).
- `perfiles`: validación (cada regla de §2), guardar/cargar ida y vuelta, migración de versión,
  exportar/importar con ICC embebido, renombrar/borrar.
- `imagen` con imágenes generadas: tamaño y DPI exactos; ICC incrustado igual al del perfil;
  salida CMYK en modo CMYK; GPS eliminado con `quitar_gps`; EXIF ausente con `quitar_todo`;
  autor/copyright escritos; orientación EXIF aplicada; transparencia aplanada en JPEG; un rojo
  sRGB conocido llega al valor esperado en Adobe RGB (referencia calculada con `ImageCms`);
  mayor calidad → archivo más grande.
- `lote`: subcarpetas replicadas, carpeta de salida existente → `(2)`, colisión de nombres →
  `-2`, archivos no imagen ignorados, imagen dañada → `errores.txt` y el lote sigue,
  cancelación.
- `cli`: códigos de salida y formato de las líneas de progreso.
- `mac/acciones`: el `.workflow` generado es un plist válido con el nombre y la orden correctos;
  sincronización al renombrar/borrar (sobre un directorio temporal).
- Editor con pytest-qt (`QT_QPA_PLATFORM=offscreen`): crear/duplicar/borrar, validación que
  bloquea guardar, marca de cambios sin guardar, controles dependientes, importar/exportar,
  vista previa con las medidas correctas.

Fase 2, lista de comprobación manual en el Mac:

1. La app abre (clic derecho → Abrir) y el editor funciona.
2. Las Acciones rápidas aparecen en Finder para imágenes y carpetas.
3. Procesar archivos sueltos y una carpeta con subcarpetas; revisar ubicación y nombres de salida.
4. HEIC y un RAW de cámara se procesan.
5. Perfil CMYK: el JPEG resultante abre en Vista Previa con el perfil incrustado.
6. Notificación final y botón para abrir la carpeta.
7. Renombrar y borrar un perfil actualiza el menú de Finder.
8. Lote grande: ventana de progreso y cancelar.

## 8. Fuera de alcance

Marca de agua, patrones de nombre, salida a 16 bits, App Store, notarización, sincronización de
perfiles entre equipos (se usa exportar/importar).
