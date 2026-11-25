# Perfilador — Fase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Motor de transformación de imágenes por perfiles, orden de terminal, editor de perfiles en Qt y generación de Acciones rápidas de Finder, todo probado en Linux.

**Architecture:** Paquete Python `perfilador`. El motor (`rutas`, `color`, `geometria`, `perfiles`, `metadatos`, `imagen`, `lote`) no depende de Qt. `cli` es la orden `perfilador`. `mac/` genera las Acciones rápidas y notifica; en Linux no instala nada. `gui/` es la interfaz PySide6 y solo usa `perfiles` e `imagen`.

**Tech Stack:** Python 3.12, Pillow (ImageCms/LittleCMS), pillow-heif, rawpy, PySide6, pytest, pytest-qt.

**Spec:** `docs/superpowers/specs/2026-11-18-perfilador-design.md`

## Global Constraints

- Directorio del proyecto: `/home/melinux/Desktop/my_proyects/Perfilador` (repo git propio, rama `main`, **sin remoto; nunca hacer push**).
- Entorno: `.venv` creado con **`/usr/bin/python3`** (en el PATH hay otro python3 de Linuxbrew; no usarlo).
- Ejecutar tests siempre con `.venv/bin/python -m pytest` desde la raíz del proyecto. Los tests de interfaz usan `QT_QPA_PLATFORM=offscreen` (lo fija `tests/conftest.py`).
- Cada test usa su propia carpeta de datos: la fixture autouse `home` fija `PERFILADOR_HOME` y `PERFILADOR_SERVICES_DIR` en `tmp_path`. Ningún test toca `~/.config/perfilador` ni `~/Library`.
- Textos de interfaz y mensajes en español.
- Raíz de datos: `PERFILADOR_HOME` si existe; si no, macOS `~/Library/Application Support/Perfilador`, otros `~/.config/perfilador`.
- Formatos de salida: `jpeg png tiff webp heic`. CMYK solo con `jpeg` o `tiff`.
- Umbral de ventana de progreso: 10 imágenes (`UMBRAL_PROGRESO = 10`).
- Códigos de salida de la CLI: 0 todo bien, 1 errores de imagen, 2 perfil/argumentos inválidos.
- Cada commit termina con estas dos líneas:
  ```
  Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq
  ```
- Cada bloque de código empieza con un comentario `# archivo: <ruta>`; créalo en esa ruta con el contenido exacto (el comentario incluido).

## Hechos verificados (Pillow 13, PySide6 6.12)

- `ImageCms.ImageCmsProfile(...).profile.xcolor_space` trae espacio al final (`"RGB "`): usar `.strip()`.
- WebP y HEIC no guardan DPI (los formatos no lo tienen); JPEG, PNG y TIFF sí. PNG lo devuelve con decimales (`299.9994`): comparar con `round`.
- EXIF ASCII no admite `©` ni tildes: Autor y Copyright se escriben como bytes UTF-8 (como exiftool/macOS). Pillow los lee como latin-1; `metadatos.texto_exif` los decodifica.
- Un `Image.Exif` creado con `get_ifd(0x8825)` no muestra la etiqueta GPS en `in`; por eso `preparar_exif` recarga una copia con `exif.load(original.tobytes())` antes de borrar.
- `ImageOps.exif_transpose` quita la etiqueta de orientación; leerla con `.get(0x0112, 1)`.
- `ProcessPoolExecutor` con `fork` desde un proceso con hilos (Qt) puede bloquearse: usar contexto `spawn`.
- Perfiles ICC de prueba: `AdobeRGB1998.icc` y `FOGRA39L_coated.icc` de `/usr/share/color/icc/colord/` (paquete `colord-data`, licencia CC0-1.0).

## Mapa de archivos

| Archivo | Responsabilidad |
|---|---|
| `pyproject.toml` | paquete, dependencias, entrada `perfilador`, config pytest |
| `perfilador/__init__.py`, `__main__.py` | paquete y `python -m perfilador` |
| `perfilador/rutas.py` | carpetas de datos |
| `perfilador/color.py` | biblioteca ICC, conversión, color de relleno |
| `perfilador/geometria.py` | cálculo puro de escala, recorte y lienzo |
| `perfilador/perfiles.py` | modelo `Perfil`, validación, JSON, exportar/importar |
| `perfilador/metadatos.py` | EXIF/XMP de salida |
| `perfilador/imagen.py` | pipeline de una imagen y vista previa |
| `perfilador/lote.py` | lotes: rutas de salida, paralelismo, errores |
| `perfilador/cli.py` | orden `perfilador` |
| `perfilador/mac/acciones.py` | Acciones rápidas `.workflow` |
| `perfilador/mac/sistema.py` | notificación, abrir carpeta, texto de resumen |
| `perfilador/gui/qtimagen.py` | Pillow → QPixmap |
| `perfilador/gui/formulario.py` | formulario de perfil |
| `perfilador/gui/previa.py` | vista previa en segundo plano |
| `perfilador/gui/dialogos.py` | elegir perfil, ventana de progreso |
| `perfilador/gui/ventana.py` | ventana principal |
| `perfilador/gui/app.py` | entradas con interfaz (editor, elegir, procesar con progreso) |
| `tests/conftest.py`, `tests/imagenes.py`, `tests/fixtures/` | fixtures y fábrica de imágenes |

---

### Task 1: Esqueleto del proyecto y rutas

**Files:**
- Create: `pyproject.toml`, `perfilador/__init__.py`, `perfilador/__main__.py`, `perfilador/rutas.py`
- Create: `tests/conftest.py`, `tests/fixtures/AdobeRGB1998.icc`, `tests/fixtures/FOGRA39L_coated.icc`, `tests/fixtures/LEEME.md`
- Test: `tests/test_rutas.py`

**Interfaces:**
- Produces: `rutas.raiz() -> Path`, `rutas.perfiles_dir() -> Path`, `rutas.icc_dir() -> Path` (crean la carpeta). Fixtures `home`, `icc_adobe`, `icc_fogra` (devuelven el nombre del archivo instalado en la biblioteca); constantes `FIXTURES`, `ADOBE`, `FOGRA` en `conftest`.

- [ ] **Step 1: Crear el entorno y los archivos base**

```bash
cd /home/melinux/Desktop/my_proyects/Perfilador
/usr/bin/python3 -m venv .venv
mkdir -p perfilador/mac perfilador/gui tests/fixtures
cp /usr/share/color/icc/colord/AdobeRGB1998.icc /usr/share/color/icc/colord/FOGRA39L_coated.icc tests/fixtures/
```

```toml
# archivo: pyproject.toml
[build-system]
requires = ["setuptools>=69"]
build-backend = "setuptools.build_meta"

[project]
name = "perfilador"
version = "0.1.0"
description = "Perfiles de exportación de imágenes con integración en Finder"
requires-python = ">=3.12"
dependencies = [
    "pillow>=11",
    "pillow-heif>=0.18",
    "rawpy>=0.21",
    "PySide6>=6.7",
]

[project.optional-dependencies]
dev = ["pytest>=8", "pytest-qt>=4.4"]

[project.scripts]
perfilador = "perfilador.cli:main"

[tool.setuptools.packages.find]
include = ["perfilador*"]

[tool.pytest.ini_options]
testpaths = ["tests"]
qt_api = "pyside6"
```

```python
# archivo: perfilador/__init__.py
"""Perfilador: perfiles de exportación de imágenes."""
```

```markdown
<!-- archivo: tests/fixtures/LEEME.md -->
`AdobeRGB1998.icc` y `FOGRA39L_coated.icc` provienen del paquete Debian `colord-data`
(`/usr/share/color/icc/colord/`), licencia CC0-1.0.
```

Run: `.venv/bin/pip install -e '.[dev]'`
Expected: termina con `Successfully installed ... perfilador-0.1.0 ...`

- [ ] **Step 2: Escribir los tests**

```python
# archivo: tests/conftest.py
import os
import shutil
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

FIXTURES = Path(__file__).parent / "fixtures"
ADOBE = FIXTURES / "AdobeRGB1998.icc"
FOGRA = FIXTURES / "FOGRA39L_coated.icc"


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Cada test tiene su propia carpeta de datos y de servicios."""
    h = tmp_path / "home"
    monkeypatch.setenv("PERFILADOR_HOME", str(h))
    monkeypatch.setenv("PERFILADOR_SERVICES_DIR", str(tmp_path / "Services"))
    return h


@pytest.fixture
def icc_adobe(home):
    """Instala AdobeRGB1998.icc en la biblioteca y devuelve su nombre."""
    from perfilador import rutas
    shutil.copy(ADOBE, rutas.icc_dir() / ADOBE.name)
    return ADOBE.name


@pytest.fixture
def icc_fogra(home):
    from perfilador import rutas
    shutil.copy(FOGRA, rutas.icc_dir() / FOGRA.name)
    return FOGRA.name
```

```python
# archivo: tests/test_rutas.py
from pathlib import Path

from perfilador import rutas


def test_raiz_usa_variable_de_entorno(home):
    assert rutas.raiz() == home
    assert home.is_dir()


def test_subcarpetas_se_crean(home):
    assert rutas.perfiles_dir() == home / "perfiles"
    assert rutas.icc_dir() == home / "icc"
    assert (home / "perfiles").is_dir() and (home / "icc").is_dir()


def test_raiz_por_plataforma(monkeypatch, tmp_path):
    monkeypatch.delenv("PERFILADOR_HOME")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(rutas.sys, "platform", "darwin")
    assert rutas.raiz() == tmp_path / "Library" / "Application Support" / "Perfilador"
    monkeypatch.setattr(rutas.sys, "platform", "linux")
    assert rutas.raiz() == tmp_path / ".config" / "perfilador"
```

- [ ] **Step 3: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_rutas.py -q`
Expected: FAIL con `ImportError: cannot import name 'rutas'`

- [ ] **Step 4: Implementar**

```python
# archivo: perfilador/rutas.py
"""Dónde viven los datos de Perfilador."""
import os
import sys
from pathlib import Path


def raiz() -> Path:
    """Carpeta de datos. PERFILADOR_HOME la sobrescribe (tests)."""
    env = os.environ.get("PERFILADOR_HOME")
    if env:
        base = Path(env)
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "Perfilador"
    else:
        base = Path.home() / ".config" / "perfilador"
    base.mkdir(parents=True, exist_ok=True)
    return base


def perfiles_dir() -> Path:
    d = raiz() / "perfiles"
    d.mkdir(parents=True, exist_ok=True)
    return d


def icc_dir() -> Path:
    d = raiz() / "icc"
    d.mkdir(parents=True, exist_ok=True)
    return d
```

- [ ] **Step 5: Ver que pasan**

Run: `.venv/bin/python -m pytest tests/test_rutas.py -q`
Expected: `3 passed`

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml perfilador tests
git commit -m "Esqueleto del proyecto y carpetas de datos

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 2: Color (biblioteca ICC y conversión)

**Files:**
- Create: `perfilador/color.py`
- Test: `tests/test_color.py`

**Interfaces:**
- Consumes: `rutas.icc_dir()`.
- Produces:
  - `SRGB = "srgb"`, `class ColorError(Exception)`
  - `perfil_srgb() -> ImageCmsProfile` (cacheado), `cargar_icc(nombre) -> ImageCmsProfile`
  - `espacio(nombre) -> str` («RGB», «CMYK»…), `descripcion(nombre) -> str`, `listar_icc() -> list[str]`, `bytes_icc(nombre) -> bytes`
  - `instalar_icc_bytes(nombre, datos) -> str`, `importar_icc(ruta) -> str`
  - `perfil_de_imagen(img) -> ImageCmsProfile`, `hex_a_rgb(color) -> tuple`, `relleno_en(color, perfil) -> tuple[int,int,int]`
  - `convertir(img, origen, destino: str, intento: str, punto_negro: bool) -> Image` (destino CMYK → modo CMYK; RGBA conserva alfa en destino RGB)

- [ ] **Step 1: Escribir los tests**

```python
# archivo: tests/test_color.py
import io

import pytest
from PIL import Image, ImageCms

from conftest import ADOBE
from perfilador import color, rutas


def test_srgb_incluido():
    assert color.espacio("srgb") == "RGB"
    assert "sRGB" in color.descripcion("srgb")


def test_espacio_de_icc_importados(icc_adobe, icc_fogra):
    assert color.espacio(icc_adobe) == "RGB"
    assert color.espacio(icc_fogra) == "CMYK"
    assert color.listar_icc() == sorted([icc_adobe, icc_fogra])


def test_icc_inexistente():
    with pytest.raises(color.ColorError):
        color.cargar_icc("nada.icc")


def test_importar_icc_copia_y_evita_choques(tmp_path):
    nombre = color.importar_icc(ADOBE)
    assert nombre == "AdobeRGB1998.icc"
    assert color.importar_icc(ADOBE) == "AdobeRGB1998.icc"  # mismo contenido: reutiliza
    otro = tmp_path / "AdobeRGB1998.icc"
    otro.write_bytes(color.perfil_srgb().tobytes())
    assert color.importar_icc(otro) == "AdobeRGB1998-2.icc"
    assert (rutas.icc_dir() / "AdobeRGB1998-2.icc").is_file()


def test_importar_rechaza_no_icc(tmp_path):
    malo = tmp_path / "x.icc"
    malo.write_bytes(b"no soy un icc")
    with pytest.raises(color.ColorError):
        color.importar_icc(malo)
    with pytest.raises(color.ColorError):
        color.importar_icc(tmp_path / "x.txt")


def test_rojo_srgb_a_adobe(icc_adobe):
    img = Image.new("RGB", (2, 2), (255, 0, 0))
    out = color.convertir(img, color.perfil_srgb(), icc_adobe, "relativo", False)
    t = ImageCms.buildTransform(color.perfil_srgb(), ImageCms.ImageCmsProfile(str(ADOBE)),
                                "RGB", "RGB",
                                renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC)
    esperado = ImageCms.applyTransform(img, t).getpixel((0, 0))
    assert out.getpixel((0, 0)) == esperado
    assert esperado != (255, 0, 0)


def test_destino_cmyk_da_modo_cmyk(icc_fogra):
    out = color.convertir(Image.new("RGB", (2, 2), (255, 0, 0)), color.perfil_srgb(),
                          icc_fogra, "perceptual", True)
    assert out.mode == "CMYK"


def test_alfa_se_conserva_en_rgb(icc_adobe):
    img = Image.new("RGBA", (2, 2), (255, 0, 0, 100))
    out = color.convertir(img, color.perfil_srgb(), icc_adobe, "perceptual", True)
    assert out.mode == "RGBA" and out.getpixel((0, 0))[3] == 100


def test_perfil_de_imagen():
    img = Image.new("RGB", (2, 2))
    assert color.perfil_de_imagen(img) is color.perfil_srgb()
    buf = io.BytesIO()
    img.save(buf, "PNG", icc_profile=ADOBE.read_bytes())
    buf.seek(0)
    p = color.perfil_de_imagen(Image.open(buf))
    assert "Adobe" in ImageCms.getProfileDescription(p)


def test_relleno_en_srgb_no_cambia():
    assert color.relleno_en("#FF8000", color.perfil_srgb()) == (255, 128, 0)
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_color.py -q`
Expected: FAIL con `ImportError: cannot import name 'color'`

- [ ] **Step 3: Implementar**

```python
# archivo: perfilador/color.py
"""Perfiles ICC: biblioteca, conversión y color de relleno."""
import functools
import io
from pathlib import Path

from PIL import Image, ImageCms

from perfilador import rutas

SRGB = "srgb"
EXTENSIONES_ICC = {".icc", ".icm"}
_INTENTOS = {
    "perceptual": ImageCms.Intent.PERCEPTUAL,
    "relativo": ImageCms.Intent.RELATIVE_COLORIMETRIC,
}


class ColorError(Exception):
    pass


@functools.cache
def perfil_srgb() -> ImageCms.ImageCmsProfile:
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))


def cargar_icc(nombre: str) -> ImageCms.ImageCmsProfile:
    """«srgb» o el nombre de un archivo dentro de la biblioteca icc/."""
    if nombre == SRGB:
        return perfil_srgb()
    ruta = rutas.icc_dir() / nombre
    if not ruta.is_file():
        raise ColorError(f"No existe el perfil ICC «{nombre}»")
    try:
        return ImageCms.ImageCmsProfile(str(ruta))
    except (OSError, ImageCms.PyCMSError) as e:
        raise ColorError(f"El perfil ICC «{nombre}» no es válido: {e}") from e


def espacio(nombre: str) -> str:
    """Espacio de color del perfil: «RGB», «CMYK», «GRAY»…"""
    return cargar_icc(nombre).profile.xcolor_space.strip()


def descripcion(nombre: str) -> str:
    if nombre == SRGB:
        return "sRGB (incluido)"
    return ImageCms.getProfileDescription(cargar_icc(nombre)).strip() or nombre


def listar_icc() -> list[str]:
    return sorted(p.name for p in rutas.icc_dir().iterdir()
                  if p.suffix.lower() in EXTENSIONES_ICC)


def bytes_icc(nombre: str) -> bytes:
    return cargar_icc(nombre).tobytes()


def instalar_icc_bytes(nombre: str, datos: bytes) -> str:
    """Guarda un ICC en la biblioteca. Si ya existe uno igual se reutiliza;
    si existe uno distinto con ese nombre se usa «nombre-2.icc», «-3»…"""
    try:
        ImageCms.ImageCmsProfile(io.BytesIO(datos))
    except (OSError, ImageCms.PyCMSError) as e:
        raise ColorError(f"«{nombre}» no es un perfil ICC válido") from e
    destino_dir = rutas.icc_dir()
    base = Path(nombre)
    candidato, n = base.name, 1
    while (destino_dir / candidato).exists():
        if (destino_dir / candidato).read_bytes() == datos:
            return candidato
        n += 1
        candidato = f"{base.stem}-{n}{base.suffix}"
    (destino_dir / candidato).write_bytes(datos)
    return candidato


def importar_icc(ruta: Path) -> str:
    """Copia un .icc/.icm a la biblioteca y devuelve el nombre con que quedó."""
    ruta = Path(ruta)
    if ruta.suffix.lower() not in EXTENSIONES_ICC:
        raise ColorError("El archivo debe ser .icc o .icm")
    return instalar_icc_bytes(ruta.name, ruta.read_bytes())


def perfil_de_imagen(img: Image.Image) -> ImageCms.ImageCmsProfile:
    """Perfil RGB incrustado en la imagen, o sRGB si no tiene o no es RGB."""
    datos = img.info.get("icc_profile")
    if datos:
        try:
            p = ImageCms.ImageCmsProfile(io.BytesIO(datos))
            if p.profile.xcolor_space.strip() == "RGB":
                return p
        except (OSError, ImageCms.PyCMSError):
            pass
    return perfil_srgb()


def hex_a_rgb(color: str) -> tuple[int, int, int]:
    c = color.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def relleno_en(color: str, perfil: ImageCms.ImageCmsProfile) -> tuple[int, int, int]:
    """Color #RRGGBB (sRGB) expresado en el espacio RGB `perfil`."""
    px = Image.new("RGB", (1, 1), hex_a_rgb(color))
    t = ImageCms.buildTransform(perfil_srgb(), perfil, "RGB", "RGB")
    return ImageCms.applyTransform(px, t).getpixel((0, 0))


def convertir(img: Image.Image, origen: ImageCms.ImageCmsProfile, destino: str,
              intento: str, punto_negro: bool) -> Image.Image:
    """Convierte una imagen RGB/RGBA al perfil `destino` (nombre de la biblioteca).
    Un destino CMYK devuelve modo CMYK (la imagen ya debe venir sin alfa)."""
    dest = cargar_icc(destino)
    modo_salida = "CMYK" if dest.profile.xcolor_space.strip() == "CMYK" else "RGB"
    alfa = img.getchannel("A") if img.mode == "RGBA" else None
    rgb = img.convert("RGB") if img.mode != "RGB" else img
    flags = ImageCms.Flags.BLACKPOINTCOMPENSATION if punto_negro else ImageCms.Flags.NONE
    t = ImageCms.buildTransform(origen, dest, "RGB", modo_salida,
                                renderingIntent=_INTENTOS[intento], flags=flags)
    out = ImageCms.applyTransform(rgb, t)
    if alfa is not None and modo_salida == "RGB":
        out.putalpha(alfa)
    return out
```

- [ ] **Step 4: Ver que pasan**

Run: `.venv/bin/python -m pytest tests/test_color.py -q`
Expected: `10 passed`

- [ ] **Step 5: Commit**

```bash
git add perfilador/color.py tests/test_color.py
git commit -m "Color: biblioteca ICC, conversión y relleno

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 3: Geometría (escala, recorte, lienzo)

**Files:**
- Create: `perfilador/geometria.py`
- Test: `tests/test_geometria.py`

**Interfaces:**
- Produces:
  - `ANCLAS` (tupla de 9 nombres)
  - `@dataclass(frozen=True) Plan(escala_a, recorte, lienzo, pegar_en, factor)`
  - `a_px(valor, unidad, dpi) -> int | None`
  - `planificar(origen, ancho, alto, encuadre, ancla="centro", no_ampliar=False) -> Plan` (lanza `ValueError` si faltan medidas)
  - `tamano_final(plan) -> tuple[int,int]`, `marco_en_origen(plan) -> tuple | None`

- [ ] **Step 1: Escribir los tests**

```python
# archivo: tests/test_geometria.py
import pytest

from perfilador.geometria import a_px, marco_en_origen, planificar, tamano_final


def test_unidades():
    assert a_px(1080, "px", 72) == 1080
    assert a_px(2.54, "cm", 300) == 300
    assert a_px(20, "cm", 300) == 2362
    assert a_px(2, "in", 150) == 300
    assert a_px(None, "px", 72) is None


def test_recortar_centrado_horizontal():
    p = planificar((3000, 2000), 1000, 1000, "recortar")
    assert p.escala_a == (1500, 1000)
    assert p.recorte == (250, 0, 1250, 1000)
    assert p.lienzo is None
    assert tamano_final(p) == (1000, 1000)


@pytest.mark.parametrize("ancla,caja", [
    ("izq", (0, 0, 1000, 1000)),
    ("der", (500, 0, 1500, 1000)),
    ("arriba-izq", (0, 0, 1000, 1000)),
    ("abajo-der", (500, 0, 1500, 1000)),
])
def test_recortar_anclas_horizontales(ancla, caja):
    assert planificar((3000, 2000), 1000, 1000, "recortar", ancla).recorte == caja


@pytest.mark.parametrize("ancla,caja", [
    ("arriba", (0, 0, 1000, 1000)),
    ("centro", (0, 250, 1000, 1250)),
    ("abajo", (0, 500, 1000, 1500)),
])
def test_recortar_anclas_verticales(ancla, caja):
    assert planificar((2000, 3000), 1000, 1000, "recortar", ancla).recorte == caja


def test_recortar_no_ampliar_usa_lienzo():
    p = planificar((400, 300), 1000, 1000, "recortar", no_ampliar=True)
    assert p.escala_a == (400, 300)
    assert p.recorte == (0, 0, 400, 300)
    assert p.lienzo == (1000, 1000) and p.pegar_en == (300, 350)
    assert tamano_final(p) == (1000, 1000)


def test_encajar():
    p = planificar((3000, 2000), 1000, 1000, "encajar")
    assert p.escala_a == (1000, 667)
    assert p.lienzo == (1000, 1000) and p.pegar_en == (0, 166)
    assert p.recorte is None


def test_encajar_no_ampliar():
    p = planificar((300, 200), 1000, 1000, "encajar", no_ampliar=True)
    assert p.escala_a == (300, 200) and p.pegar_en == (350, 400)


def test_limitar_un_lado():
    assert planificar((3000, 2000), 1500, None, "limitar").escala_a == (1500, 1000)
    assert planificar((3000, 2000), None, 500, "limitar").escala_a == (750, 500)


def test_limitar_amplia_salvo_no_ampliar():
    assert planificar((300, 200), 600, 600, "limitar").escala_a == (600, 400)
    assert planificar((300, 200), 600, 600, "limitar", no_ampliar=True).escala_a == (300, 200)


def test_errores():
    with pytest.raises(ValueError):
        planificar((10, 10), None, None, "limitar")
    with pytest.raises(ValueError):
        planificar((10, 10), 5, None, "recortar")
    with pytest.raises(ValueError):
        a_px(1, "mm", 72)


def test_marco_en_origen():
    p = planificar((3000, 2000), 1000, 1000, "recortar")
    assert marco_en_origen(p) == (500, 0, 2500, 2000)
    assert marco_en_origen(planificar((3000, 2000), 1000, 1000, "encajar")) is None
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_geometria.py -q`
Expected: FAIL con `ModuleNotFoundError: No module named 'perfilador.geometria'`

- [ ] **Step 3: Implementar**

```python
# archivo: perfilador/geometria.py
"""Cálculo puro del tamaño final, la escala y el recorte."""
from dataclasses import dataclass

ANCLAS = ("arriba-izq", "arriba", "arriba-der", "izq", "centro", "der",
          "abajo-izq", "abajo", "abajo-der")


@dataclass(frozen=True)
class Plan:
    escala_a: tuple[int, int]                       # tamaño al que se redimensiona el original
    recorte: tuple[int, int, int, int] | None      # caja sobre la imagen ya redimensionada
    lienzo: tuple[int, int] | None                 # tamaño del lienzo de relleno, si hay
    pegar_en: tuple[int, int] | None               # posición sobre el lienzo
    factor: float                                   # escala aplicada al original


def a_px(valor: float | None, unidad: str, dpi: int) -> int | None:
    if valor is None:
        return None
    if unidad == "px":
        return max(1, round(valor))
    if unidad == "cm":
        return max(1, round(valor / 2.54 * dpi))
    if unidad == "in":
        return max(1, round(valor * dpi))
    raise ValueError(f"unidad desconocida: {unidad}")


def _fracciones(ancla: str) -> tuple[float, float]:
    fx = 0.0 if "izq" in ancla else 1.0 if "der" in ancla else 0.5
    fy = 0.0 if ancla.startswith("arriba") else 1.0 if ancla.startswith("abajo") else 0.5
    return fx, fy


def _escalar(w: int, h: int, s: float) -> tuple[int, int]:
    return max(1, round(w * s)), max(1, round(h * s))


def planificar(origen: tuple[int, int], ancho: int | None, alto: int | None,
               encuadre: str, ancla: str = "centro", no_ampliar: bool = False) -> Plan:
    w, h = origen
    if encuadre == "limitar":
        factores = [x / d for x, d in ((ancho, w), (alto, h)) if x]
        if not factores:
            raise ValueError("limitar necesita ancho o alto")
        s = min(factores)
        if no_ampliar:
            s = min(s, 1.0)
        return Plan(_escalar(w, h, s), None, None, None, s)

    if not (ancho and alto):
        raise ValueError(f"{encuadre} necesita ancho y alto")

    if encuadre == "encajar":
        s = min(ancho / w, alto / h)
        if no_ampliar:
            s = min(s, 1.0)
        nw, nh = _escalar(w, h, s)
        return Plan((nw, nh), None, (ancho, alto), ((ancho - nw) // 2, (alto - nh) // 2), s)

    if encuadre == "recortar":
        s = max(ancho / w, alto / h)
        if no_ampliar:
            s = min(s, 1.0)
        nw, nh = _escalar(w, h, s)
        cw, ch = min(nw, ancho), min(nh, alto)
        fx, fy = _fracciones(ancla)
        izq, arr = round((nw - cw) * fx), round((nh - ch) * fy)
        recorte = (izq, arr, izq + cw, arr + ch)
        if (cw, ch) == (ancho, alto):
            return Plan((nw, nh), recorte, None, None, s)
        return Plan((nw, nh), recorte, (ancho, alto), ((ancho - cw) // 2, (alto - ch) // 2), s)

    raise ValueError(f"encuadre desconocido: {encuadre}")


def tamano_final(plan: Plan) -> tuple[int, int]:
    if plan.lienzo:
        return plan.lienzo
    if plan.recorte:
        x0, y0, x1, y1 = plan.recorte
        return x1 - x0, y1 - y0
    return plan.escala_a


def marco_en_origen(plan: Plan) -> tuple[int, int, int, int] | None:
    """Caja del recorte en coordenadas del original (para la vista previa)."""
    if not plan.recorte:
        return None
    return tuple(round(v / plan.factor) for v in plan.recorte)
```

- [ ] **Step 4: Ver que pasan**

Run: `.venv/bin/python -m pytest tests/test_geometria.py -q`
Expected: `16 passed`

- [ ] **Step 5: Commit**

```bash
git add perfilador/geometria.py tests/test_geometria.py
git commit -m "Geometría: escala, recorte con ancla y lienzo

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 4: Perfiles (modelo, validación, JSON, exportar/importar)

**Files:**
- Create: `perfilador/perfiles.py`
- Test: `tests/test_perfiles.py`

**Interfaces:**
- Consumes: `color.SRGB`, `color.espacio`, `color.ColorError`, `color.bytes_icc`, `color.instalar_icc_bytes`, `geometria.ANCLAS`, `rutas.perfiles_dir`.
- Produces:
  - `VERSION = 1`, constantes `FORMATOS`, `UNIDADES`, `ENCUADRES`, `INTENTOS`, `COMPRESIONES_TIFF`, `METADATOS`, `FORMATOS_CMYK`
  - `class PerfilError(Exception)` con atributo `errores: dict[str, str]`
  - `@dataclass Perfil` con los campos de la spec §2 y la propiedad `nombre_salida`
  - `validar_nombre(nombre) -> str | None`, `validar(p) -> dict[str, str]`
  - `a_dict(p) -> dict`, `desde_dict(d) -> Perfil`
  - `listar() -> list[str]`, `existe(nombre) -> bool`, `cargar(nombre) -> Perfil`, `cargar_todos() -> list[Perfil]`
  - `guardar(p)`, `borrar(nombre)`, `renombrar(viejo, nuevo) -> Perfil`, `nombre_libre(base) -> str`, `duplicar(nombre) -> Perfil`
  - `exportar(nombre, destino)`, `leer_exportado(ruta) -> Perfil` (instala el ICC, no guarda el perfil)

- [ ] **Step 1: Escribir los tests**

```python
# archivo: tests/test_perfiles.py
import json

import pytest

from perfilador import color, perfiles, rutas
from perfilador.perfiles import Perfil, PerfilError


def test_perfil_por_defecto_es_valido():
    assert perfiles.validar(Perfil("cliente1")) == {}


def test_nombre_salida():
    assert Perfil("cliente1").nombre_salida == "cliente1"
    assert Perfil("cliente1", carpeta_salida="entrega").nombre_salida == "entrega"


@pytest.mark.parametrize("nombre", ["", " a", ".oculto", "a/b", "a:b", "x" * 65])
def test_nombres_invalidos(nombre):
    assert "nombre" in perfiles.validar(Perfil(nombre))


@pytest.mark.parametrize("cambios,campo", [
    ({"encuadre": "recortar", "alto": None}, "alto"),
    ({"encuadre": "encajar", "ancho": None}, "ancho"),
    ({"encuadre": "limitar", "ancho": None, "alto": None}, "ancho"),
    ({"ancho": 0}, "ancho"),
    ({"relleno": "blanco"}, "relleno"),
    ({"dpi": 0}, "dpi"),
    ({"calidad": 101}, "calidad"),
    ({"compresion_png": 10}, "compresion_png"),
    ({"formato": "gif"}, "formato"),
    ({"icc": "nada.icc"}, "icc"),
    ({"ancla": "medio"}, "ancla"),
])
def test_reglas(cambios, campo):
    assert campo in perfiles.validar(Perfil("p", **cambios))


def test_limitar_con_un_solo_lado_es_valido():
    assert perfiles.validar(Perfil("p", encuadre="limitar", ancho=None, alto=500)) == {}


def test_cmyk_solo_jpeg_o_tiff(icc_fogra):
    assert perfiles.validar(Perfil("p", icc=icc_fogra, formato="jpeg")) == {}
    assert perfiles.validar(Perfil("p", icc=icc_fogra, formato="tiff")) == {}
    for f in ("png", "webp", "heic"):
        assert "icc" in perfiles.validar(Perfil("p", icc=icc_fogra, formato=f))


def test_guardar_y_cargar():
    p = Perfil("cliente1", formato="png", ancho=20, alto=25, unidad="cm", dpi=300,
               autor="Yo", copyright="© Yo")
    perfiles.guardar(p)
    assert (rutas.perfiles_dir() / "cliente1.json").is_file()
    assert perfiles.cargar("cliente1") == p
    assert perfiles.listar() == ["cliente1"]


def test_guardar_rechaza_invalido():
    with pytest.raises(PerfilError) as e:
        perfiles.guardar(Perfil("p", dpi=0))
    assert "dpi" in e.value.errores


def test_version_futura_rechazada():
    (rutas.perfiles_dir() / "x.json").write_text(json.dumps({"nombre": "x", "version": 99}))
    with pytest.raises(PerfilError):
        perfiles.cargar("x")


def test_version_antigua_y_claves_desconocidas():
    (rutas.perfiles_dir() / "x.json").write_text(
        json.dumps({"nombre": "x", "formato": "png", "campo_viejo": 1}))
    p = perfiles.cargar("x")
    assert p.formato == "png" and p.version == perfiles.VERSION


def test_cargar_todos_omite_danados():
    perfiles.guardar(Perfil("bueno"))
    (rutas.perfiles_dir() / "malo.json").write_text("{no json")
    assert [p.nombre for p in perfiles.cargar_todos()] == ["bueno"]


def test_renombrar_borrar_duplicar():
    perfiles.guardar(Perfil("a"))
    perfiles.renombrar("a", "b")
    assert perfiles.listar() == ["b"]
    copia = perfiles.duplicar("b")
    assert copia.nombre == "b copia"
    assert perfiles.duplicar("b").nombre == "b copia 2"
    perfiles.borrar("b")
    assert perfiles.listar() == ["b copia", "b copia 2"]


def test_renombrar_a_existente_falla():
    perfiles.guardar(Perfil("a"))
    perfiles.guardar(Perfil("b"))
    with pytest.raises(PerfilError):
        perfiles.renombrar("a", "b")


def test_exportar_e_importar_con_icc(tmp_path, icc_adobe, monkeypatch):
    perfiles.guardar(Perfil("cliente1", icc=icc_adobe))
    destino = tmp_path / "cliente1.json"
    perfiles.exportar("cliente1", destino)
    assert "icc_embebido" in json.loads(destino.read_text())
    # Otro equipo: biblioteca vacía
    monkeypatch.setenv("PERFILADOR_HOME", str(tmp_path / "otro"))
    p = perfiles.leer_exportado(destino)
    assert p.icc == icc_adobe
    assert color.listar_icc() == [icc_adobe]
    assert perfiles.listar() == []  # leer no guarda


def test_exportar_srgb_sin_icc(tmp_path):
    perfiles.guardar(Perfil("web"))
    destino = tmp_path / "web.json"
    perfiles.exportar("web", destino)
    assert "icc_embebido" not in json.loads(destino.read_text())
    assert perfiles.leer_exportado(destino).icc == "srgb"
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_perfiles.py -q`
Expected: FAIL con `ImportError: cannot import name 'perfiles'`

- [ ] **Step 3: Implementar**

```python
# archivo: perfilador/perfiles.py
"""Modelo de perfil, validación y almacenamiento en JSON."""
import base64
import dataclasses
import json
import re
from dataclasses import dataclass
from pathlib import Path

from perfilador import color, rutas
from perfilador.geometria import ANCLAS

VERSION = 1
FORMATOS = ("jpeg", "png", "tiff", "webp", "heic")
UNIDADES = ("px", "cm", "in")
ENCUADRES = ("recortar", "encajar", "limitar")
INTENTOS = ("perceptual", "relativo")
COMPRESIONES_TIFF = ("ninguna", "lzw", "zip")
METADATOS = ("conservar", "quitar_gps", "quitar_todo")
FORMATOS_CMYK = ("jpeg", "tiff")
_NOMBRE_INVALIDO = re.compile(r'[/:\\\x00-\x1f]')
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


class PerfilError(Exception):
    def __init__(self, mensaje: str, errores: dict[str, str] | None = None):
        super().__init__(mensaje)
        self.errores = errores or {}


@dataclass
class Perfil:
    nombre: str
    carpeta_salida: str | None = None
    mostrar_en_finder: bool = True
    formato: str = "jpeg"
    ancho: float | None = 1920
    alto: float | None = 1080
    unidad: str = "px"
    no_ampliar: bool = False
    encuadre: str = "limitar"
    ancla: str = "centro"
    relleno: str = "#FFFFFF"
    dpi: int = 72
    icc: str = color.SRGB
    intento: str = "perceptual"
    punto_negro: bool = True
    calidad: int = 90
    compresion_png: int = 6
    compresion_tiff: str = "lzw"
    metadatos: str = "quitar_gps"
    autor: str | None = None
    copyright: str | None = None
    version: int = VERSION

    @property
    def nombre_salida(self) -> str:
        return self.carpeta_salida or self.nombre


def validar_nombre(nombre: str) -> str | None:
    if not nombre or not nombre.strip():
        return "El nombre no puede estar vacío"
    if nombre != nombre.strip() or nombre.startswith("."):
        return "El nombre no puede empezar con punto ni tener espacios en los extremos"
    if _NOMBRE_INVALIDO.search(nombre):
        return "El nombre no puede contener / : \\"
    if len(nombre) > 64:
        return "El nombre admite como máximo 64 caracteres"
    return None


def validar(p: Perfil) -> dict[str, str]:
    """Errores por campo; un diccionario vacío significa perfil válido."""
    e: dict[str, str] = {}
    if msg := validar_nombre(p.nombre):
        e["nombre"] = msg
    if p.carpeta_salida is not None and (msg := validar_nombre(p.carpeta_salida)):
        e["carpeta_salida"] = msg.replace("El nombre", "La carpeta")
    if p.formato not in FORMATOS:
        e["formato"] = "Formato no admitido"
    if p.unidad not in UNIDADES:
        e["unidad"] = "Unidad no admitida"
    if p.encuadre not in ENCUADRES:
        e["encuadre"] = "Encuadre no admitido"
    if p.ancla not in ANCLAS:
        e["ancla"] = "Ancla no admitida"
    for campo in ("ancho", "alto"):
        v = getattr(p, campo)
        if v is not None and not v > 0:
            e[campo] = "Debe ser mayor que 0"
    if p.encuadre in ("recortar", "encajar"):
        for campo in ("ancho", "alto"):
            if getattr(p, campo) is None:
                e.setdefault(campo, "Obligatorio para recortar o encajar")
    elif p.encuadre == "limitar" and p.ancho is None and p.alto is None:
        e["ancho"] = "Indica al menos el ancho o el alto"
    if not _HEX.match(p.relleno or ""):
        e["relleno"] = "Usa un color #RRGGBB"
    if not (isinstance(p.dpi, int) and p.dpi > 0):
        e["dpi"] = "Debe ser un entero mayor que 0"
    if p.intento not in INTENTOS:
        e["intento"] = "Intento no admitido"
    if not 1 <= p.calidad <= 100:
        e["calidad"] = "Entre 1 y 100"
    if not 0 <= p.compresion_png <= 9:
        e["compresion_png"] = "Entre 0 y 9"
    if p.compresion_tiff not in COMPRESIONES_TIFF:
        e["compresion_tiff"] = "Compresión no admitida"
    if p.metadatos not in METADATOS:
        e["metadatos"] = "Opción no admitida"
    try:
        esp = color.espacio(p.icc)
        if esp == "CMYK" and p.formato not in FORMATOS_CMYK:
            e["icc"] = "Un perfil CMYK solo se admite con JPEG o TIFF"
        elif esp not in ("RGB", "CMYK"):
            e["icc"] = f"Perfil {esp} no admitido; usa uno RGB o CMYK"
    except color.ColorError as err:
        e["icc"] = str(err)
    return e


def a_dict(p: Perfil) -> dict:
    return dataclasses.asdict(p)


def desde_dict(d: dict) -> Perfil:
    """Crea un perfil desde JSON, migrando versiones antiguas e ignorando claves desconocidas."""
    version = d.get("version", 1)
    if version > VERSION:
        raise PerfilError(f"El perfil usa la versión {version}; esta app admite hasta la {VERSION}. "
                          "Actualiza Perfilador.")
    # Migraciones futuras: if version < 2: ...
    campos = {f.name for f in dataclasses.fields(Perfil)}
    datos = {k: v for k, v in d.items() if k in campos}
    datos["version"] = VERSION
    if "nombre" not in datos:
        raise PerfilError("El perfil no tiene nombre")
    return Perfil(**datos)


def _ruta(nombre: str) -> Path:
    return rutas.perfiles_dir() / f"{nombre}.json"


def listar() -> list[str]:
    return sorted((p.stem for p in rutas.perfiles_dir().glob("*.json")), key=str.casefold)


def existe(nombre: str) -> bool:
    return _ruta(nombre).is_file()


def cargar(nombre: str) -> Perfil:
    ruta = _ruta(nombre)
    if not ruta.is_file():
        raise PerfilError(f"No existe el perfil «{nombre}»")
    try:
        return desde_dict(json.loads(ruta.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, TypeError) as e:
        raise PerfilError(f"El perfil «{nombre}» está dañado: {e}") from e


def cargar_todos() -> list[Perfil]:
    """Perfiles legibles; los dañados se omiten."""
    salida = []
    for n in listar():
        try:
            salida.append(cargar(n))
        except PerfilError:
            pass
    return salida


def guardar(p: Perfil) -> None:
    errores = validar(p)
    if errores:
        raise PerfilError("El perfil tiene errores", errores)
    ruta = _ruta(p.nombre)
    tmp = ruta.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(a_dict(p), ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(ruta)


def borrar(nombre: str) -> None:
    _ruta(nombre).unlink(missing_ok=True)


def renombrar(viejo: str, nuevo: str) -> Perfil:
    if viejo == nuevo:
        return cargar(viejo)
    if msg := validar_nombre(nuevo):
        raise PerfilError(msg, {"nombre": msg})
    if existe(nuevo):
        raise PerfilError(f"Ya existe un perfil «{nuevo}»", {"nombre": "Ya existe"})
    p = cargar(viejo)
    p.nombre = nuevo
    guardar(p)
    borrar(viejo)
    return p


def nombre_libre(base: str) -> str:
    if not existe(base):
        return base
    n = 2
    while existe(f"{base} {n}"):
        n += 1
    return f"{base} {n}"


def duplicar(nombre: str) -> Perfil:
    p = cargar(nombre)
    p.nombre = nombre_libre(f"{nombre} copia")
    guardar(p)
    return p


def exportar(nombre: str, destino: Path) -> None:
    """JSON del perfil con su ICC embebido (base64) para compartirlo."""
    p = cargar(nombre)
    datos = a_dict(p)
    if p.icc != color.SRGB:
        datos["icc_embebido"] = {"nombre": p.icc,
                                 "datos": base64.b64encode(color.bytes_icc(p.icc)).decode()}
    Path(destino).write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")


def leer_exportado(ruta: Path) -> Perfil:
    """Lee un perfil exportado e instala su ICC en la biblioteca. No lo guarda:
    quien llama decide qué hacer si el nombre ya existe."""
    try:
        d = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise PerfilError(f"No se pudo leer «{Path(ruta).name}»: {e}") from e
    emb = d.pop("icc_embebido", None)
    p = desde_dict(d)
    if emb:
        p.icc = color.instalar_icc_bytes(emb["nombre"], base64.b64decode(emb["datos"]))
    return p
```

- [ ] **Step 4: Ver que pasan**

Run: `.venv/bin/python -m pytest tests/test_perfiles.py -q`
Expected: `30 passed`

- [ ] **Step 5: Commit**

```bash
git add perfilador/perfiles.py tests/test_perfiles.py
git commit -m "Perfiles: modelo, validación, JSON, exportar e importar

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 5: Metadatos (EXIF y XMP)

**Files:**
- Create: `perfilador/metadatos.py`, `tests/imagenes.py`
- Test: `tests/test_metadatos.py`

**Interfaces:**
- Produces:
  - `preparar_exif(original: Image.Exif, modo, autor, copyright) -> bytes | None`
  - `preparar_xmp(info: dict, modo) -> bytes | None`
  - `texto_exif(valor) -> str`
  - Constantes `GPS_IFD`, `ORIENTACION`, `AUTOR`, `COPYRIGHT`
  - `tests/imagenes.py`: `foto(ruta, tamano=(300,200), modo="RGB", color=(200,30,30), exif=None, **guardar) -> Path`, `exif_con_gps(orientacion=1) -> Image.Exif`

- [ ] **Step 1: Escribir la fábrica de imágenes y los tests**

```python
# archivo: tests/imagenes.py
"""Fábrica de imágenes de prueba."""
from pathlib import Path

from PIL import Image


def foto(ruta: Path, tamano=(300, 200), modo="RGB", color=(200, 30, 30), exif=None,
         **guardar) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new(modo, tamano, color)
    if exif is not None:
        guardar["exif"] = exif.tobytes()
    img.save(ruta, **guardar)
    return ruta


def exif_con_gps(orientacion=1) -> Image.Exif:
    ex = Image.Exif()
    ex[0x010F] = "Canon"
    ex[0x0112] = orientacion
    gps = ex.get_ifd(0x8825)
    gps[1] = "S"
    gps[2] = (33.0, 27.0, 0.0)
    return ex
```

```python
# archivo: tests/test_metadatos.py
from PIL import Image

from imagenes import exif_con_gps
from perfilador import metadatos


def _leer(datos: bytes) -> Image.Exif:
    ex = Image.Exif()
    ex.load(datos)
    return ex


def test_conservar_mantiene_gps_y_fija_orientacion():
    ex = _leer(metadatos.preparar_exif(exif_con_gps(6), "conservar", None, None))
    assert 0x8825 in ex and ex[0x0112] == 1 and ex[0x010F] == "Canon"


def test_quitar_gps():
    ex = _leer(metadatos.preparar_exif(exif_con_gps(), "quitar_gps", None, None))
    assert 0x8825 not in ex and ex[0x010F] == "Canon"


def test_quitar_todo_sin_autor_no_escribe_nada():
    assert metadatos.preparar_exif(exif_con_gps(), "quitar_todo", None, None) is None


def test_quitar_todo_con_autor():
    ex = _leer(metadatos.preparar_exif(exif_con_gps(), "quitar_todo", "Yo", "© Yo"))
    assert set(ex) == {0x013B, 0x8298}
    assert metadatos.texto_exif(ex[0x013B]) == "Yo"
    assert metadatos.texto_exif(ex[0x8298]) == "© Yo"


def test_autor_con_tildes():
    ex = _leer(metadatos.preparar_exif(Image.Exif(), "conservar", "José Núñez", None))
    assert metadatos.texto_exif(ex[0x013B]) == "José Núñez"


def test_xmp_solo_al_conservar():
    info = {"xmp": b"<x/>"}
    assert metadatos.preparar_xmp(info, "conservar") == b"<x/>"
    assert metadatos.preparar_xmp(info, "quitar_gps") is None
    assert metadatos.preparar_xmp({"xmp": "<x/>"}, "conservar") == b"<x/>"
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_metadatos.py -q`
Expected: FAIL con `ImportError: cannot import name 'metadatos'`

- [ ] **Step 3: Implementar**

```python
# archivo: perfilador/metadatos.py
"""EXIF y XMP de salida según el perfil."""
from PIL import Image

GPS_IFD = 0x8825
ORIENTACION = 0x0112
AUTOR = 0x013B
COPYRIGHT = 0x8298


def preparar_exif(original: Image.Exif, modo: str, autor: str | None,
                  copyright: str | None) -> bytes | None:
    """Bytes EXIF a escribir, o None si no hay nada que escribir."""
    if modo == "quitar_todo":
        exif = Image.Exif()
    else:
        exif = Image.Exif()
        exif.load(original.tobytes())   # copia normalizada: las sub-IFD quedan como etiquetas
        if modo == "quitar_gps" and GPS_IFD in exif:
            del exif[GPS_IFD]
        if ORIENTACION in exif:
            exif[ORIENTACION] = 1   # los píxeles ya van girados
    # EXIF «ASCII» no admite tildes ni ©: se escribe UTF-8, como hacen exiftool y macOS.
    if autor:
        exif[AUTOR] = autor.encode("utf-8")
    if copyright:
        exif[COPYRIGHT] = copyright.encode("utf-8")
    return exif.tobytes() if len(exif) else None


def preparar_xmp(info: dict, modo: str) -> bytes | None:
    """El XMP solo se conserva con «conservar» (puede llevar GPS)."""
    if modo != "conservar":
        return None
    xmp = info.get("xmp")
    if isinstance(xmp, str):
        xmp = xmp.encode("utf-8")
    return xmp or None


def texto_exif(valor) -> str:
    """Lee una etiqueta de texto escrita como UTF-8 (Pillow la entrega como latin-1)."""
    if isinstance(valor, bytes):
        return valor.decode("utf-8", "replace")
    try:
        return valor.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return valor
```

- [ ] **Step 4: Ver que pasan**

Run: `.venv/bin/python -m pytest tests/test_metadatos.py -q`
Expected: `6 passed`

- [ ] **Step 5: Commit**

```bash
git add perfilador/metadatos.py tests/imagenes.py tests/test_metadatos.py
git commit -m "Metadatos: EXIF con GPS opcional, autor y copyright en UTF-8

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 6: Imagen (pipeline completo y vista previa)

**Files:**
- Create: `perfilador/imagen.py`
- Test: `tests/test_imagen.py`

**Interfaces:**
- Consumes: `color.*`, `geometria.planificar/a_px/marco_en_origen`, `metadatos.preparar_exif/preparar_xmp`, `perfiles.Perfil`.
- Produces:
  - `EXTENSION: dict[str, str]` (formato → extensión de salida), `EXT_RAW`, `EXT_IMAGEN` (sets de extensiones en minúscula con punto)
  - `class ImagenError(Exception)`
  - `@dataclass Abierta(imagen, perfil_origen, exif, info)`, `abrir(ruta) -> Abierta`, `_abrir_raw(ruta) -> Image` (los tests lo reemplazan)
  - `plan_para(perfil, tamano) -> geometria.Plan`, `transformar(perfil, a) -> Image`
  - `codificar(img, perfil, destino, exif, xmp)` (destino: ruta o BytesIO)
  - `procesar_imagen(perfil, origen, destino) -> Path` (escritura atómica; lanza `ImagenError`)
  - `@dataclass Previa(original, marco, resultado, tamano, modo, bytes_estimados)`, `vista_previa(perfil, origen, lado=600) -> Previa`

- [ ] **Step 1: Escribir los tests**

```python
# archivo: tests/test_imagen.py
import pytest
from PIL import Image, ImageCms

from conftest import ADOBE
from imagenes import exif_con_gps, foto
from perfilador import imagen, metadatos
from perfilador.perfiles import Perfil


def _abrir(ruta):
    img = Image.open(ruta)
    img.load()
    return img


def test_tamano_dpi_y_formato(tmp_path):
    src = foto(tmp_path / "a.jpg", (3000, 2000))
    p = Perfil("p", encuadre="recortar", ancho=10, alto=10, unidad="cm", dpi=300)
    out = imagen.procesar_imagen(p, src, tmp_path / "o" / "a.jpg")
    img = _abrir(out)
    assert img.format == "JPEG" and img.size == (1181, 1181)
    assert tuple(round(v) for v in img.info["dpi"]) == (300, 300)


def test_icc_incrustado_es_el_del_perfil(tmp_path, icc_adobe):
    src = foto(tmp_path / "a.png")
    out = imagen.procesar_imagen(Perfil("p", formato="png", icc=icc_adobe), src,
                                 tmp_path / "a-out.png")
    assert _abrir(out).info["icc_profile"] == ADOBE.read_bytes()


def test_rojo_convertido_a_adobe(tmp_path, icc_adobe):
    src = foto(tmp_path / "rojo.png", (50, 50), color=(255, 0, 0))
    p = Perfil("p", formato="png", icc=icc_adobe, intento="relativo", punto_negro=False,
               encuadre="limitar", ancho=50, alto=50)
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.png"))
    t = ImageCms.buildTransform(ImageCms.createProfile("sRGB"),
                                ImageCms.ImageCmsProfile(str(ADOBE)), "RGB", "RGB",
                                renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC)
    esperado = ImageCms.applyTransform(Image.new("RGB", (1, 1), (255, 0, 0)), t).getpixel((0, 0))
    assert out.getpixel((25, 25)) == esperado


def test_salida_cmyk(tmp_path, icc_fogra):
    src = foto(tmp_path / "a.jpg")
    for fmt, ext in (("jpeg", ".jpg"), ("tiff", ".tif")):
        out = _abrir(imagen.procesar_imagen(Perfil("p", formato=fmt, icc=icc_fogra), src,
                                            tmp_path / f"o{ext}"))
        assert out.mode == "CMYK"


def test_quitar_gps_y_autor(tmp_path):
    src = foto(tmp_path / "a.jpg", exif=exif_con_gps())
    p = Perfil("p", metadatos="quitar_gps", autor="Yo", copyright="© Yo")
    ex = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.jpg")).getexif()
    assert 0x8825 not in ex
    assert metadatos.texto_exif(ex[0x013B]) == "Yo"
    assert metadatos.texto_exif(ex[0x8298]) == "© Yo"
    assert ex[0x010F] == "Canon"


def test_quitar_todo(tmp_path):
    src = foto(tmp_path / "a.jpg", exif=exif_con_gps())
    out = _abrir(imagen.procesar_imagen(Perfil("p", metadatos="quitar_todo"), src,
                                        tmp_path / "o.jpg"))
    assert len(out.getexif()) == 0


def test_orientacion_exif_aplicada(tmp_path):
    src = foto(tmp_path / "a.jpg", (300, 200), exif=exif_con_gps(orientacion=6))
    p = Perfil("p", encuadre="limitar", ancho=1000, alto=1000, no_ampliar=True,
               metadatos="conservar")
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.jpg"))
    assert out.size == (200, 300)
    assert out.getexif().get(0x0112, 1) == 1


def test_transparencia_aplanada_en_jpeg(tmp_path):
    src = foto(tmp_path / "a.png", (10, 10), modo="RGBA", color=(0, 0, 0, 0))
    p = Perfil("p", encuadre="limitar", ancho=10, alto=10, relleno="#00FF00")
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.jpg"))
    assert out.mode == "RGB"
    r, g, b = out.getpixel((5, 5))
    assert g > 240 and r < 15 and b < 15


def test_transparencia_se_conserva_en_png(tmp_path):
    src = foto(tmp_path / "a.png", (10, 10), modo="RGBA", color=(0, 0, 0, 0))
    out = _abrir(imagen.procesar_imagen(Perfil("p", formato="png", ancho=10, alto=10),
                                        src, tmp_path / "o.png"))
    assert out.mode == "RGBA" and out.getpixel((5, 5))[3] == 0


def test_encajar_rellena(tmp_path):
    src = foto(tmp_path / "a.png", (300, 100), color=(0, 0, 0))
    p = Perfil("p", formato="png", encuadre="encajar", ancho=300, alto=300, relleno="#FFFFFF")
    out = _abrir(imagen.procesar_imagen(p, src, tmp_path / "o.png"))
    assert out.size == (300, 300)
    assert out.getpixel((150, 10)) == (255, 255, 255) and out.getpixel((150, 150)) == (0, 0, 0)


def test_mas_calidad_mas_peso(tmp_path):
    src = tmp_path / "ruido.png"
    Image.effect_noise((400, 400), 80).convert("RGB").save(src)
    baja = imagen.procesar_imagen(Perfil("p", calidad=20, ancho=400, alto=400), src,
                                  tmp_path / "b.jpg")
    alta = imagen.procesar_imagen(Perfil("p", calidad=95, ancho=400, alto=400), src,
                                  tmp_path / "a.jpg")
    assert alta.stat().st_size > baja.stat().st_size


@pytest.mark.parametrize("fmt", ["png", "tiff", "webp", "heic"])
def test_todos_los_formatos(tmp_path, fmt):
    src = foto(tmp_path / "a.jpg")
    out = imagen.procesar_imagen(Perfil("p", formato=fmt, ancho=100, alto=100), src,
                                 tmp_path / f"o{imagen.EXTENSION[fmt]}")
    assert _abrir(out).size == (100, 67)


@pytest.mark.parametrize("modo,color", [("L", 128), ("P", 3), ("CMYK", (0, 0, 0, 0)),
                                        ("I;16", 40000)])
def test_modos_de_entrada(tmp_path, modo, color):
    ext = ".tif" if modo in ("CMYK", "I;16") else ".png"
    src = foto(tmp_path / f"a{ext}", (20, 20), modo=modo, color=color)
    out = _abrir(imagen.procesar_imagen(Perfil("p", ancho=10, alto=10), src, tmp_path / "o.jpg"))
    assert out.mode == "RGB" and out.size == (10, 10)


def test_imagen_danada(tmp_path):
    malo = tmp_path / "malo.jpg"
    malo.write_bytes(b"no es una imagen")
    with pytest.raises(imagen.ImagenError):
        imagen.procesar_imagen(Perfil("p"), malo, tmp_path / "o.jpg")
    assert list(tmp_path.glob(".*tmp")) == []


def test_raw_usa_rawpy(tmp_path, monkeypatch):
    llamado = {}

    def falso(ruta):
        llamado["ruta"] = ruta
        return Image.new("RGB", (40, 20), (10, 20, 30))

    monkeypatch.setattr(imagen, "_abrir_raw", falso)
    src = tmp_path / "foto.dng"
    src.write_bytes(b"raw")
    out = imagen.procesar_imagen(Perfil("p", ancho=20, alto=20), src, tmp_path / "o.jpg")
    assert llamado["ruta"] == src and _abrir(out).size == (20, 10)


def test_vista_previa(tmp_path):
    src = foto(tmp_path / "a.jpg", (3000, 2000))
    p = Perfil("p", encuadre="recortar", ancho=1000, alto=1000)
    v = imagen.vista_previa(p, src, lado=300)
    assert v.tamano == (1000, 1000) and v.modo == "RGB"
    assert v.original.size == (300, 200)
    assert v.marco == (50, 0, 250, 200)
    assert v.resultado.size == (300, 300)
    assert v.bytes_estimados > 0
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_imagen.py -q`
Expected: FAIL con `ImportError: cannot import name 'imagen'`

- [ ] **Step 3: Implementar**

```python
# archivo: perfilador/imagen.py
"""Procesar una imagen según un perfil (pipeline de la especificación §3)."""
import io
import os
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageCms, ImageOps
from pillow_heif import register_heif_opener

from perfilador import color, geometria, metadatos
from perfilador.perfiles import Perfil

register_heif_opener()
Image.MAX_IMAGE_PIXELS = 300_000_000   # fotos grandes, pero con límite

EXTENSION = {"jpeg": ".jpg", "png": ".png", "tiff": ".tif", "webp": ".webp", "heic": ".heic"}
_FORMATO_PIL = {"jpeg": "JPEG", "png": "PNG", "tiff": "TIFF", "webp": "WEBP", "heic": "HEIF"}
_CON_ALFA = {"png", "tiff", "webp", "heic"}
_TIFF = {"ninguna": None, "lzw": "tiff_lzw", "zip": "tiff_adobe_deflate"}
_XMP = {"jpeg", "webp"}
EXT_RAW = {".cr2", ".cr3", ".nef", ".arw", ".dng", ".raf", ".orf", ".rw2"}
EXT_IMAGEN = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".heic", ".heif",
              ".bmp", ".gif"} | EXT_RAW


class ImagenError(Exception):
    pass


@dataclass
class Abierta:
    imagen: Image.Image          # RGB o RGBA, ya orientada
    perfil_origen: object        # ImageCmsProfile RGB
    exif: Image.Exif
    info: dict


def _abrir_raw(ruta: Path) -> Image.Image:
    import rawpy
    with rawpy.imread(str(ruta)) as raw:
        rgb = raw.postprocess(use_camera_wb=True, output_bps=8,
                              output_color=rawpy.ColorSpace.sRGB)
    return Image.fromarray(rgb)


def _a_rgb(img: Image.Image) -> tuple[Image.Image, bool]:
    """Normaliza a RGB/RGBA. Devuelve (imagen, conserva_perfil_origen)."""
    if img.mode in ("RGB", "RGBA"):
        return img, True
    if img.mode == "CMYK":
        datos = img.info.get("icc_profile")
        if datos:
            try:
                origen = ImageCms.ImageCmsProfile(io.BytesIO(datos))
                t = ImageCms.buildTransform(origen, color.perfil_srgb(), "CMYK", "RGB")
                return ImageCms.applyTransform(img, t), False
            except (OSError, ImageCms.PyCMSError):
                pass
        return img.convert("RGB"), False
    if img.mode.startswith("I;16"):
        img = img.point(lambda v: v / 256).convert("L")
    tiene_alfa = img.mode in ("LA", "PA") or (img.mode == "P" and "transparency" in img.info)
    return img.convert("RGBA" if tiene_alfa else "RGB"), False


def abrir(ruta: Path) -> Abierta:
    ruta = Path(ruta)
    try:
        if ruta.suffix.lower() in EXT_RAW:
            img = _abrir_raw(ruta)
        else:
            img = Image.open(ruta)
            img.load()
    except Exception as e:  # noqa: BLE001 - cualquier fallo de lectura es un error de imagen
        raise ImagenError(f"No se pudo abrir: {e}") from e
    info = dict(img.info)
    img = ImageOps.exif_transpose(img)
    exif = img.getexif()
    img, conserva = _a_rgb(img)
    origen = color.perfil_de_imagen(img) if conserva else color.perfil_srgb()
    return Abierta(img, origen, exif, info)


def plan_para(perfil: Perfil, tamano: tuple[int, int]) -> geometria.Plan:
    return geometria.planificar(
        tamano,
        geometria.a_px(perfil.ancho, perfil.unidad, perfil.dpi),
        geometria.a_px(perfil.alto, perfil.unidad, perfil.dpi),
        perfil.encuadre, perfil.ancla, perfil.no_ampliar)


def transformar(perfil: Perfil, a: Abierta) -> Image.Image:
    """Pasos 2–4: encuadre/tamaño, transparencia y color."""
    img = a.imagen
    plan = plan_para(perfil, img.size)
    relleno = color.relleno_en(perfil.relleno, a.perfil_origen)
    if img.size != plan.escala_a:
        img = img.resize(plan.escala_a, Image.Resampling.LANCZOS)
    if plan.recorte:
        img = img.crop(plan.recorte)
    if plan.lienzo:
        lienzo = Image.new(img.mode, plan.lienzo, relleno + ((0,) if img.mode == "RGBA" else ()))
        lienzo.paste(img, plan.pegar_en)
        img = lienzo
    destino_cmyk = color.espacio(perfil.icc) == "CMYK"
    if img.mode == "RGBA" and (perfil.formato not in _CON_ALFA or destino_cmyk):
        fondo = Image.new("RGB", img.size, relleno)
        fondo.paste(img, mask=img.getchannel("A"))
        img = fondo
    return color.convertir(img, a.perfil_origen, perfil.icc, perfil.intento, perfil.punto_negro)


def _opciones(perfil: Perfil) -> dict:
    if perfil.formato in ("jpeg", "webp", "heic"):
        return {"quality": perfil.calidad}
    if perfil.formato == "png":
        return {"compress_level": perfil.compresion_png}
    return {"compression": _TIFF[perfil.compresion_tiff]}


def codificar(img: Image.Image, perfil: Perfil, destino, exif: bytes | None,
              xmp: bytes | None) -> None:
    """Paso 6 sin la escritura atómica: guarda en una ruta o un BytesIO."""
    img.info = {}
    kwargs = {"dpi": (perfil.dpi, perfil.dpi), "icc_profile": color.bytes_icc(perfil.icc),
              **_opciones(perfil)}
    if exif:
        kwargs["exif"] = exif
    if xmp and perfil.formato in _XMP:
        kwargs["xmp"] = xmp
    img.save(destino, _FORMATO_PIL[perfil.formato], **kwargs)


def procesar_imagen(perfil: Perfil, origen: Path, destino: Path) -> Path:
    a = abrir(origen)
    try:
        img = transformar(perfil, a)
    except Exception as e:  # noqa: BLE001
        raise ImagenError(f"No se pudo transformar: {e}") from e
    exif = metadatos.preparar_exif(a.exif, perfil.metadatos, perfil.autor, perfil.copyright)
    xmp = metadatos.preparar_xmp(a.info, perfil.metadatos)
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(f".{destino.name}.{os.getpid()}.tmp")
    try:
        codificar(img, perfil, tmp, exif, xmp)
        os.replace(tmp, destino)
    except Exception as e:  # noqa: BLE001
        tmp.unlink(missing_ok=True)
        raise ImagenError(f"No se pudo guardar: {e}") from e
    return destino


@dataclass
class Previa:
    original: Image.Image                         # miniatura del original (RGB)
    marco: tuple[int, int, int, int] | None       # recorte sobre la miniatura
    resultado: Image.Image                        # miniatura del resultado (RGB para mostrar)
    tamano: tuple[int, int]                       # px reales del resultado
    modo: str                                     # «RGB», «RGBA» o «CMYK»
    bytes_estimados: int


def vista_previa(perfil: Perfil, origen: Path, lado: int = 600) -> Previa:
    """Procesa a tamaño real (para medidas y peso exactos) y devuelve miniaturas."""
    a = abrir(origen)
    plan = plan_para(perfil, a.imagen.size)
    img = transformar(perfil, a)
    buf = io.BytesIO()
    codificar(img, perfil, buf, None, None)
    mini = a.imagen.convert("RGB")
    mini.thumbnail((lado, lado))
    f = mini.width / a.imagen.width
    marco = geometria.marco_en_origen(plan)
    if marco:
        marco = tuple(round(v * f) for v in marco)
    res = img.convert("RGB")
    res.thumbnail((lado, lado))
    return Previa(mini, marco, res, img.size, img.mode, buf.tell())
```

- [ ] **Step 4: Ver que pasan**

Run: `.venv/bin/python -m pytest tests/test_imagen.py -q`
Expected: `22 passed`

- [ ] **Step 5: Commit**

```bash
git add perfilador/imagen.py tests/test_imagen.py
git commit -m "Imagen: pipeline completo (encuadre, color, metadatos, formatos) y vista previa

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 7: Lote (rutas de salida, paralelismo, errores, cancelar)

**Files:**
- Create: `perfilador/lote.py`
- Test: `tests/test_lote.py`

**Interfaces:**
- Consumes: `imagen.EXTENSION`, `imagen.EXT_IMAGEN`, `imagen.procesar_imagen`, `imagen.ImagenError`, `perfiles.Perfil`.
- Produces:
  - `@dataclass(frozen=True) Tarea(origen, destino, carpeta)`
  - `@dataclass Resumen(total=0, correctas=0, errores: list[tuple[Path,str]], carpetas: list[Path], cancelado=False)`
  - `es_candidata(ruta) -> bool`, `carpeta_libre(base, reservadas) -> Path`
  - `planificar(perfil, entradas) -> list[Tarea]` (no crea nada)
  - `procesar(perfil, entradas, progreso=None, cancelado=None, trabajadores=None) -> Resumen`; `progreso(hecho, total, origen)`; `cancelado() -> bool`

- [ ] **Step 1: Escribir los tests**

```python
# archivo: tests/test_lote.py
from pathlib import Path

from imagenes import foto
from perfilador import lote
from perfilador.perfiles import Perfil

P = Perfil("cliente1", ancho=50, alto=50)


def _rel(raiz: Path, rutas) -> list[str]:
    return sorted(str(Path(r).relative_to(raiz)) for r in rutas)


def test_archivos_sueltos_van_a_subcarpeta(tmp_path):
    a = foto(tmp_path / "Fotos" / "a.png")
    b = foto(tmp_path / "Fotos" / "b.jpg")
    r = lote.procesar(P, [a, b], trabajadores=1)
    assert r.correctas == 2 and r.errores == []
    assert r.carpetas == [tmp_path / "Fotos" / "cliente1"]
    assert _rel(tmp_path, (tmp_path / "Fotos" / "cliente1").iterdir()) == [
        "Fotos/cliente1/a.jpg", "Fotos/cliente1/b.jpg"]


def test_carpeta_replica_subcarpetas_en_hermana(tmp_path):
    foto(tmp_path / "Fotos" / "a.png")
    foto(tmp_path / "Fotos" / "viaje" / "b.png")
    foto(tmp_path / "Fotos" / ".oculta" / "c.png")
    (tmp_path / "Fotos" / "notas.txt").write_text("x")
    (tmp_path / "Fotos" / ".DS_Store").write_bytes(b"x")
    r = lote.procesar(P, [tmp_path / "Fotos"], trabajadores=1)
    salida = tmp_path / "Fotos (cliente1)"
    assert r.carpetas == [salida] and r.total == 2
    assert _rel(tmp_path, salida.rglob("*.jpg")) == [
        "Fotos (cliente1)/a.jpg", "Fotos (cliente1)/viaje/b.jpg"]


def test_carpeta_de_salida_existente(tmp_path):
    a = foto(tmp_path / "Fotos" / "a.png")
    (tmp_path / "Fotos" / "cliente1").mkdir()
    (tmp_path / "Fotos" / "cliente1 (2)").mkdir()
    r = lote.procesar(P, [a], trabajadores=1)
    assert r.carpetas == [tmp_path / "Fotos" / "cliente1 (3)"]


def test_colision_de_nombres(tmp_path):
    a = foto(tmp_path / "F" / "foto.png")
    b = foto(tmp_path / "F" / "foto.jpg")
    c = foto(tmp_path / "F" / "foto.tif")
    lote.procesar(P, [a, b, c], trabajadores=1)
    assert sorted(p.name for p in (tmp_path / "F" / "cliente1").iterdir()) == [
        "foto-2.jpg", "foto-3.jpg", "foto.jpg"]


def test_carpeta_salida_del_perfil(tmp_path):
    a = foto(tmp_path / "F" / "a.png")
    r = lote.procesar(Perfil("cliente1", carpeta_salida="entrega"), [a], trabajadores=1)
    assert r.carpetas == [tmp_path / "F" / "entrega"]


def test_imagen_danada_no_detiene_el_lote(tmp_path):
    a = foto(tmp_path / "F" / "a.png")
    malo = tmp_path / "F" / "malo.jpg"
    malo.write_bytes(b"roto")
    r = lote.procesar(P, [a, malo], trabajadores=1)
    assert r.correctas == 1 and [e[0] for e in r.errores] == [malo]
    errores = (tmp_path / "F" / "cliente1" / "errores.txt").read_text()
    assert str(malo) in errores


def test_progreso(tmp_path):
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(3)]
    vistos = []
    lote.procesar(P, rutas, progreso=lambda h, t, r: vistos.append((h, t)), trabajadores=1)
    assert vistos == [(1, 3), (2, 3), (3, 3)]


def test_cancelar(tmp_path):
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(5)]
    vistos = []
    r = lote.procesar(P, rutas, progreso=lambda h, t, ruta: vistos.append(h),
                      cancelado=lambda: len(vistos) >= 2, trabajadores=1)
    assert r.cancelado and r.correctas == 2
    assert len(list((tmp_path / "F" / "cliente1").iterdir())) == 2


def test_en_paralelo(tmp_path):
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(6)]
    r = lote.procesar(P, rutas, trabajadores=2)
    assert r.correctas == 6 and len(list((tmp_path / "F" / "cliente1").iterdir())) == 6


def test_sin_imagenes_no_crea_carpetas(tmp_path):
    (tmp_path / "F").mkdir()
    (tmp_path / "F" / "x.txt").write_text("x")
    r = lote.procesar(P, [tmp_path / "F" / "x.txt"], trabajadores=1)
    assert r.total == 0 and r.carpetas == []
    assert sorted(p.name for p in (tmp_path / "F").iterdir()) == ["x.txt"]
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_lote.py -q`
Expected: FAIL con `ImportError: cannot import name 'lote'`

- [ ] **Step 3: Implementar**

```python
# archivo: perfilador/lote.py
"""Procesar lotes: expandir entradas, decidir rutas de salida y repartir el trabajo."""
import multiprocessing
import os
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from perfilador import imagen
from perfilador.perfiles import Perfil

Progreso = Callable[[int, int, Path], None]


@dataclass(frozen=True)
class Tarea:
    origen: Path
    destino: Path
    carpeta: Path          # carpeta de salida principal a la que pertenece


@dataclass
class Resumen:
    total: int = 0
    correctas: int = 0
    errores: list[tuple[Path, str]] = field(default_factory=list)
    carpetas: list[Path] = field(default_factory=list)
    cancelado: bool = False


def es_candidata(ruta: Path) -> bool:
    return not ruta.name.startswith(".") and ruta.suffix.lower() in imagen.EXT_IMAGEN


def carpeta_libre(base: Path, reservadas: set[Path]) -> Path:
    """`base`, o «base (2)», «base (3)»… si ya existe o está reservada."""
    candidato, n = base, 1
    while candidato.exists() or candidato in reservadas:
        n += 1
        candidato = base.with_name(f"{base.name} ({n})")
    reservadas.add(candidato)
    return candidato


def _recorrer(carpeta: Path):
    """Imágenes dentro de `carpeta`, recursivo, en orden estable, sin ocultos."""
    for raiz, dirs, archivos in os.walk(carpeta):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for nombre in sorted(archivos):
            ruta = Path(raiz) / nombre
            if es_candidata(ruta):
                yield ruta


def planificar(perfil: Perfil, entradas: list[Path]) -> list[Tarea]:
    ext = imagen.EXTENSION[perfil.formato]
    reservadas: set[Path] = set()
    usados: dict[Path, set[str]] = defaultdict(set)
    tareas: list[Tarea] = []

    def destino_en(dir_destino: Path, origen: Path) -> Path:
        stem, n = origen.stem, 1
        nombre = f"{stem}{ext}"
        while nombre.casefold() in usados[dir_destino]:
            n += 1
            nombre = f"{stem}-{n}{ext}"
        usados[dir_destino].add(nombre.casefold())
        return dir_destino / nombre

    sueltos: dict[Path, list[Path]] = defaultdict(list)
    for e in (Path(x).resolve() for x in entradas):
        if e.is_dir():
            salida = carpeta_libre(e.parent / f"{e.name} ({perfil.nombre_salida})", reservadas)
            for img in _recorrer(e):
                rel = img.parent.relative_to(e)
                tareas.append(Tarea(img, destino_en(salida / rel, img), salida))
        elif e.is_file() and es_candidata(e):
            sueltos[e.parent].append(e)
    for padre, archivos in sueltos.items():
        salida = carpeta_libre(padre / perfil.nombre_salida, reservadas)
        for img in sorted(archivos):
            tareas.append(Tarea(img, destino_en(salida, img), salida))
    return tareas


def _trabajo(perfil: Perfil, origen: Path, destino: Path) -> str | None:
    try:
        imagen.procesar_imagen(perfil, origen, destino)
        return None
    except imagen.ImagenError as e:
        return str(e)
    except Exception as e:  # noqa: BLE001 - un fallo no debe tumbar el lote
        return f"Error inesperado: {e}"


def _escribir_errores(resumen: Resumen, tareas: list[Tarea]) -> None:
    carpeta_de = {t.origen: t.carpeta for t in tareas}
    por_carpeta: dict[Path, list[str]] = defaultdict(list)
    for origen, motivo in resumen.errores:
        por_carpeta[carpeta_de[origen]].append(f"{origen}\t{motivo}")
    for carpeta, lineas in por_carpeta.items():
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "errores.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def procesar(perfil: Perfil, entradas: list[Path], progreso: Progreso | None = None,
             cancelado: Callable[[], bool] | None = None,
             trabajadores: int | None = None) -> Resumen:
    tareas = planificar(perfil, entradas)
    resumen = Resumen(total=len(tareas))
    carpetas = list(dict.fromkeys(t.carpeta for t in tareas))
    for c in carpetas:
        c.mkdir(parents=True)
    resumen.carpetas = carpetas
    hecho = 0

    def registrar(tarea: Tarea, error: str | None) -> None:
        nonlocal hecho
        hecho += 1
        if error:
            resumen.errores.append((tarea.origen, error))
        else:
            resumen.correctas += 1
        if progreso:
            progreso(hecho, resumen.total, tarea.origen)

    n = trabajadores or os.cpu_count() or 1
    if n == 1 or len(tareas) <= 1:
        for t in tareas:
            if cancelado and cancelado():
                resumen.cancelado = True
                break
            registrar(t, _trabajo(perfil, t.origen, t.destino))
    else:
        # «spawn»: hacer fork desde un proceso con hilos (Qt) puede bloquearse.
        contexto = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=n, mp_context=contexto) as pool:
            pendientes = {pool.submit(_trabajo, perfil, t.origen, t.destino): t for t in tareas}
            while pendientes:
                listos, _ = wait(pendientes, timeout=0.2, return_when=FIRST_COMPLETED)
                for fut in listos:
                    registrar(pendientes.pop(fut), fut.result())
                if cancelado and cancelado():
                    resumen.cancelado = True
                    for fut in pendientes:
                        fut.cancel()
                    for fut, t in list(pendientes.items()):
                        if not fut.cancelled():
                            registrar(t, fut.result())
                    break
    _escribir_errores(resumen, tareas)
    return resumen
```

- [ ] **Step 4: Ver que pasan**

Run: `.venv/bin/python -m pytest tests/test_lote.py -q`
Expected: `10 passed`

- [ ] **Step 5: Commit**

```bash
git add perfilador/lote.py tests/test_lote.py
git commit -m "Lote: carpetas de salida, colisiones, paralelismo, errores y cancelación

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 8: Orden de terminal `perfilador`

**Files:**
- Create: `perfilador/cli.py`, `perfilador/__main__.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `perfiles.cargar/validar/listar/PerfilError`, `lote.procesar`.
- Produces:
  - `SALIDA_OK = 0`, `SALIDA_ERRORES = 1`, `SALIDA_USO = 2`, `UMBRAL_PROGRESO = 10`
  - `main(argv=None) -> int`. Subórdenes: `procesar --perfil N [--gui] rutas…`, `elegir rutas…`, `perfiles`, `editor`; sin suborden abre el editor.
  - Importa de forma diferida (dentro de la función) `perfilador.gui.app.procesar_con_gui(perfil, rutas) -> int`, `elegir_y_procesar(rutas) -> int` y `abrir_editor() -> int`, que crea la Task 13.

- [ ] **Step 1: Escribir los tests**

```python
# archivo: tests/test_cli.py
import json

from imagenes import foto
from perfilador import cli, perfiles
from perfilador.perfiles import Perfil


def _lineas(capsys):
    return [json.loads(l) for l in capsys.readouterr().out.splitlines()]


def test_procesar_ok(tmp_path, capsys):
    perfiles.guardar(Perfil("cliente1", ancho=20, alto=20))
    a = foto(tmp_path / "F" / "a.png")
    assert cli.main(["procesar", "--perfil", "cliente1", str(a)]) == 0
    lineas = _lineas(capsys)
    assert lineas[0] == {"hecho": 1, "total": 1, "archivo": str(a)}
    assert lineas[-1]["resumen"]["correctas"] == 1
    assert lineas[-1]["resumen"]["carpetas"] == [str(tmp_path / "F" / "cliente1")]


def test_procesar_con_errores_sale_1(tmp_path, capsys):
    perfiles.guardar(Perfil("cliente1"))
    malo = tmp_path / "malo.jpg"
    malo.write_bytes(b"x")
    assert cli.main(["procesar", "--perfil", "cliente1", str(malo)]) == 1
    assert _lineas(capsys)[-1]["resumen"]["errores"][0]["archivo"] == str(malo)


def test_perfil_inexistente_sale_2(tmp_path, capsys):
    assert cli.main(["procesar", "--perfil", "nada", str(tmp_path)]) == 2
    assert "nada" in capsys.readouterr().err


def test_perfil_invalido_sale_2(tmp_path):
    (tmp_path / "home" / "perfiles").mkdir(parents=True, exist_ok=True)
    (tmp_path / "home" / "perfiles" / "x.json").write_text('{"nombre": "x", "dpi": 0}')
    assert cli.main(["procesar", "--perfil", "x", str(tmp_path)]) == 2


def test_argumentos_invalidos_sale_2():
    assert cli.main(["procesar"]) == 2


def test_listar(capsys):
    perfiles.guardar(Perfil("b"))
    perfiles.guardar(Perfil("a"))
    assert cli.main(["perfiles"]) == 0
    assert capsys.readouterr().out.split() == ["a", "b"]
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_cli.py -q`
Expected: FAIL con `ImportError: cannot import name 'cli'`

- [ ] **Step 3: Implementar**

```python
# archivo: perfilador/cli.py
"""Orden `perfilador`."""
import argparse
import json
import multiprocessing
import sys
from pathlib import Path

SALIDA_OK, SALIDA_ERRORES, SALIDA_USO = 0, 1, 2
UMBRAL_PROGRESO = 10


def _resumen_json(r) -> dict:
    return {"total": r.total, "correctas": r.correctas, "cancelado": r.cancelado,
            "carpetas": [str(c) for c in r.carpetas],
            "errores": [{"archivo": str(a), "motivo": m} for a, m in r.errores]}


def _procesar_terminal(perfil, rutas: list[Path]) -> int:
    from perfilador import lote

    def progreso(hecho, total, archivo):
        print(json.dumps({"hecho": hecho, "total": total, "archivo": str(archivo)},
                         ensure_ascii=False), flush=True)

    r = lote.procesar(perfil, rutas, progreso=progreso)
    print(json.dumps({"resumen": _resumen_json(r)}, ensure_ascii=False), flush=True)
    return SALIDA_ERRORES if r.errores else SALIDA_OK


def _cargar_perfil(nombre: str):
    from perfilador import perfiles
    try:
        p = perfiles.cargar(nombre)
    except perfiles.PerfilError as e:
        print(f"perfilador: {e}", file=sys.stderr)
        return None
    errores = perfiles.validar(p)
    if errores:
        detalle = "; ".join(f"{k}: {v}" for k, v in errores.items())
        print(f"perfilador: el perfil «{nombre}» no es válido ({detalle})", file=sys.stderr)
        return None
    return p


def main(argv: list[str] | None = None) -> int:
    multiprocessing.freeze_support()   # necesario dentro de la app empaquetada (Fase 2)
    ap = argparse.ArgumentParser(prog="perfilador",
                                 description="Transforma imágenes según perfiles.")
    sub = ap.add_subparsers(dest="orden")
    pr = sub.add_parser("procesar", help="procesar imágenes o carpetas con un perfil")
    pr.add_argument("--perfil", required=True)
    pr.add_argument("--gui", action="store_true",
                    help="mostrar progreso y aviso final (lo usa Finder)")
    pr.add_argument("rutas", nargs="+", type=Path)
    el = sub.add_parser("elegir", help="elegir el perfil en un diálogo y procesar")
    el.add_argument("rutas", nargs="+", type=Path)
    sub.add_parser("perfiles", help="listar perfiles")
    sub.add_parser("editor", help="abrir el editor de perfiles")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return SALIDA_USO if e.code else SALIDA_OK

    if args.orden == "perfiles":
        from perfilador import perfiles
        for n in perfiles.listar():
            print(n)
        return SALIDA_OK
    if args.orden == "procesar":
        perfil = _cargar_perfil(args.perfil)
        if perfil is None:
            return SALIDA_USO
        if args.gui:
            from perfilador.gui.app import procesar_con_gui
            return procesar_con_gui(perfil, args.rutas)
        return _procesar_terminal(perfil, args.rutas)
    if args.orden == "elegir":
        from perfilador.gui.app import elegir_y_procesar
        return elegir_y_procesar(args.rutas)
    from perfilador.gui.app import abrir_editor
    return abrir_editor()
```

```python
# archivo: perfilador/__main__.py
from perfilador.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Ver que pasan**

Run: `.venv/bin/python -m pytest tests/test_cli.py -q`
Expected: `6 passed`

- [ ] **Step 5: Commit**

```bash
git add perfilador/cli.py perfilador/__main__.py tests/test_cli.py
git commit -m "CLI: orden perfilador con progreso JSON y códigos de salida

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 9: Finder (Acciones rápidas) y avisos del sistema

**Files:**
- Create: `perfilador/mac/__init__.py`, `perfilador/mac/acciones.py`, `perfilador/mac/sistema.py`
- Test: `tests/test_acciones.py`

**Interfaces:**
- Consumes: objetos con atributos `nombre` y `mostrar_en_finder` (`Perfil`); `lote.Resumen` en los tests.
- Produces:
  - `acciones.dir_servicios() -> Path | None` (`PERFILADOR_SERVICES_DIR`; macOS `~/Library/Services`; si no, `None`)
  - `acciones.ejecutable() -> str` (`PERFILADOR_EXEC` o `/Applications/Perfilador.app/Contents/MacOS/perfilador`), `acciones.comando(nombre | None) -> str`
  - `acciones.generar_workflow(carpeta, archivo, titulo, cmd) -> Path`, `acciones.sincronizar(perfiles) -> list[Path]`, `acciones.quitar()`
  - `sistema.notificar(titulo, mensaje)`, `sistema.abrir_carpeta(ruta)`, `sistema.texto_resumen(resumen, perfil_nombre) -> str`

- [ ] **Step 1: Escribir los tests**

```python
# archivo: tests/test_acciones.py
import plistlib

from perfilador.lote import Resumen
from perfilador.mac import acciones, sistema
from perfilador.perfiles import Perfil


def _leer(wf, archivo):
    with open(wf / "Contents" / archivo, "rb") as f:
        return plistlib.load(f)


def test_sincronizar_crea_acciones(tmp_path, monkeypatch):
    monkeypatch.setenv("PERFILADOR_EXEC", "/Apps/Perfilador.app/Contents/MacOS/perfilador")
    creadas = acciones.sincronizar([Perfil("cliente1"), Perfil("oculto", mostrar_en_finder=False)])
    nombres = sorted(p.name for p in creadas)
    assert nombres == ["Perfilador - cliente1.workflow", "Perfilador….workflow"]
    wf = tmp_path / "Services" / "Perfilador - cliente1.workflow"
    info = _leer(wf, "Info.plist")
    assert info["NSServices"][0]["NSMenuItem"]["default"] == "Perfilador: cliente1"
    doc = _leer(wf, "document.wflow")
    cmd = doc["actions"][0]["action"]["ActionParameters"]["COMMAND_STRING"]
    assert cmd == ('/Apps/Perfilador.app/Contents/MacOS/perfilador procesar --gui '
                   '--perfil cliente1 "$@"')
    assert doc["workflowMetaData"]["workflowTypeIdentifier"] == "com.apple.Automator.servicesMenu"


def test_nombre_con_espacios_se_entrecomilla():
    assert "--perfil 'cliente 1'" in acciones.comando("cliente 1")


def test_sincronizar_borra_las_que_sobran_y_respeta_ajenas(tmp_path):
    servicios = tmp_path / "Services"
    acciones.sincronizar([Perfil("a"), Perfil("b")])
    (servicios / "Otra cosa.workflow").mkdir()
    acciones.sincronizar([Perfil("b")])
    assert sorted(p.name for p in servicios.iterdir()) == [
        "Otra cosa.workflow", "Perfilador - b.workflow", "Perfilador….workflow"]


def test_quitar(tmp_path):
    acciones.sincronizar([Perfil("a")])
    acciones.quitar()
    assert list((tmp_path / "Services").iterdir()) == []


def test_sin_carpeta_de_servicios_no_hace_nada(monkeypatch):
    monkeypatch.delenv("PERFILADOR_SERVICES_DIR")
    monkeypatch.setattr(acciones.sys, "platform", "linux")
    assert acciones.sincronizar([Perfil("a")]) == []


def test_texto_resumen():
    r = Resumen(total=50, correctas=48, errores=[("a", "x"), ("b", "y")])
    assert sistema.texto_resumen(r, "cliente1") == "48 imágenes → cliente1 (2 errores)"
    assert sistema.texto_resumen(Resumen(total=1, correctas=1), "c") == "1 imagen → c"


def test_notificar_fuera_de_mac_no_hace_nada(monkeypatch):
    monkeypatch.setattr(sistema.sys, "platform", "linux")
    monkeypatch.setattr(sistema.subprocess, "run", lambda *a, **k: 1 / 0)
    sistema.notificar("t", "m")
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_acciones.py -q`
Expected: FAIL con `ModuleNotFoundError: No module named 'perfilador.mac'`

- [ ] **Step 3: Implementar**

```python
# archivo: perfilador/mac/__init__.py
"""Integración con macOS (Finder, notificaciones). En Linux no instala nada."""
```

```python
# archivo: perfilador/mac/acciones.py
"""Acciones rápidas de Finder (.workflow) generadas a partir de los perfiles.

Cada perfil con `mostrar_en_finder` produce «Perfilador - <nombre>.workflow», cuyo título en
el menú es «Perfilador: <nombre>». Además hay una acción genérica «Perfilador…».
El formato del .workflow se verifica en el Mac (Fase 2, lista de comprobación).
"""
import os
import plistlib
import shlex
import shutil
import sys
import uuid
from pathlib import Path

PREFIJO_ARCHIVO = "Perfilador - "
GENERICA = "Perfilador…"
EJECUTABLE_POR_DEFECTO = "/Applications/Perfilador.app/Contents/MacOS/perfilador"


def dir_servicios() -> Path | None:
    """Carpeta de servicios, o None si en esta plataforma no se instalan acciones."""
    env = os.environ.get("PERFILADOR_SERVICES_DIR")
    if env:
        return Path(env)
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Services"
    return None


def ejecutable() -> str:
    return os.environ.get("PERFILADOR_EXEC", EJECUTABLE_POR_DEFECTO)


def comando(nombre_perfil: str | None) -> str:
    exe = shlex.quote(ejecutable())
    if nombre_perfil is None:
        return f'{exe} elegir "$@"'
    return f'{exe} procesar --gui --perfil {shlex.quote(nombre_perfil)} "$@"'


def _info_plist(titulo: str) -> dict:
    return {"NSServices": [{
        "NSMenuItem": {"default": titulo},
        "NSMessage": "runWorkflowAsService",
        "NSRequiredContext": {"NSApplicationIdentifier": "com.apple.finder"},
        "NSSendFileTypes": ["public.image", "public.folder"],
    }]}


def _document(cmd: str) -> dict:
    accion = {
        "AMAccepts": {"Container": "List", "Optional": True,
                      "Types": ["com.apple.cocoa.string"]},
        "AMActionVersion": "2.0.3",
        "AMApplication": ["Automator"],
        "AMParameterProperties": {"COMMAND_STRING": {}, "CheckedForUserDefaultShell": {},
                                  "inputMethod": {}, "shell": {}, "source": {}},
        "AMProvides": {"Container": "List", "Types": ["com.apple.cocoa.string"]},
        "ActionBundlePath": "/System/Library/Automator/Run Shell Script.action",
        "ActionName": "Run Shell Script",
        "ActionParameters": {"COMMAND_STRING": cmd, "CheckedForUserDefaultShell": True,
                             "inputMethod": 1, "shell": "/bin/bash", "source": ""},
        "BundleIdentifier": "com.apple.RunShellScript",
        "CFBundleVersion": "2.0.3",
        "CanShowSelectedItemsWhenRun": False,
        "CanShowWhenRun": True,
        "Category": ["AMCategoryUtilities"],
        "Class Name": "RunShellScriptAction",
        "InputUUID": str(uuid.uuid4()).upper(),
        "Keywords": ["Shell", "Script", "Command", "Run", "Unix"],
        "OutputUUID": str(uuid.uuid4()).upper(),
        "UUID": str(uuid.uuid4()).upper(),
        "UnlocalizedApplications": ["Automator"],
        "arguments": {},
        "isViewVisible": 1,
        "location": "309.000000:253.000000",
        "nibPath": "/System/Library/Automator/Run Shell Script.action/Contents/Resources/"
                   "Base.lproj/main.nib",
    }
    return {
        "AMApplicationBuild": "523",
        "AMApplicationVersion": "2.10",
        "AMDocumentVersion": "2",
        "actions": [{"action": accion, "isViewVisible": 1}],
        "connectors": {},
        "workflowMetaData": {
            "applicationBundleIDsByPath": {},
            "applicationPaths": [],
            "inputTypeIdentifier": "com.apple.Automator.fileSystemObject",
            "outputTypeIdentifier": "com.apple.Automator.nothing",
            "presentationMode": 15,
            "processesInput": 0,
            "serviceApplicationBundleID": "com.apple.finder",
            "serviceApplicationPath": "/System/Library/CoreServices/Finder.app",
            "serviceInputTypeIdentifier": "com.apple.Automator.fileSystemObject",
            "serviceOutputTypeIdentifier": "com.apple.Automator.nothing",
            "serviceProcessesInput": 0,
            "systemImageName": "NSActionTemplate",
            "useAutomaticInputType": 0,
            "workflowTypeIdentifier": "com.apple.Automator.servicesMenu",
        },
    }


def generar_workflow(carpeta: Path, archivo: str, titulo: str, cmd: str) -> Path:
    destino = Path(carpeta) / f"{archivo}.workflow"
    if destino.exists():
        shutil.rmtree(destino)
    contenidos = destino / "Contents"
    contenidos.mkdir(parents=True)
    with open(contenidos / "Info.plist", "wb") as f:
        plistlib.dump(_info_plist(titulo), f)
    with open(contenidos / "document.wflow", "wb") as f:
        plistlib.dump(_document(cmd), f)
    return destino


def _propias(carpeta: Path) -> list[Path]:
    return [p for p in carpeta.glob("*.workflow")
            if p.name.startswith(PREFIJO_ARCHIVO) or p.name == f"{GENERICA}.workflow"]


def sincronizar(perfiles) -> list[Path]:
    """Deja en la carpeta de servicios exactamente las acciones de `perfiles`
    (los que tienen mostrar_en_finder) más la genérica. Idempotente."""
    carpeta = dir_servicios()
    if carpeta is None:
        return []
    carpeta.mkdir(parents=True, exist_ok=True)
    for p in _propias(carpeta):
        shutil.rmtree(p)
    creadas = [generar_workflow(carpeta, GENERICA, GENERICA, comando(None))]
    for p in perfiles:
        if p.mostrar_en_finder:
            creadas.append(generar_workflow(carpeta, f"{PREFIJO_ARCHIVO}{p.nombre}",
                                            f"Perfilador: {p.nombre}", comando(p.nombre)))
    return creadas


def quitar() -> None:
    carpeta = dir_servicios()
    if carpeta is None or not carpeta.is_dir():
        return
    for p in _propias(carpeta):
        shutil.rmtree(p)
```

```python
# archivo: perfilador/mac/sistema.py
"""Notificaciones y abrir carpetas, según la plataforma."""
import subprocess
import sys
from pathlib import Path


def _applescript_texto(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def notificar(titulo: str, mensaje: str) -> None:
    """Notificación del sistema. En macOS usa osascript; en otras plataformas no hace nada."""
    if sys.platform != "darwin":
        return
    script = (f"display notification {_applescript_texto(mensaje)} "
              f"with title {_applescript_texto(titulo)}")
    subprocess.run(["osascript", "-e", script], check=False, timeout=5)


def abrir_carpeta(ruta: Path) -> None:
    if sys.platform == "darwin":
        subprocess.Popen(["open", str(ruta)])
    else:
        subprocess.Popen(["xdg-open", str(ruta)])


def texto_resumen(resumen, perfil_nombre: str) -> str:
    n_ok = resumen.correctas
    texto = f"{n_ok} {'imagen' if n_ok == 1 else 'imágenes'} → {perfil_nombre}"
    if resumen.errores:
        n = len(resumen.errores)
        texto += f" ({n} error{'es' if n != 1 else ''})"
    if resumen.cancelado:
        texto += " · cancelado"
    return texto
```

- [ ] **Step 4: Ver que pasan**

Run: `.venv/bin/python -m pytest tests/test_acciones.py -q`
Expected: `7 passed`

- [ ] **Step 5: Commit**

```bash
git add perfilador/mac tests/test_acciones.py
git commit -m "Finder: generación y sincronización de Acciones rápidas; avisos del sistema

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 10: Formulario de perfil (Qt)

**Files:**
- Create: `perfilador/gui/__init__.py`, `perfilador/gui/formulario.py`
- Test: `tests/test_gui_formulario.py`

**Interfaces:**
- Consumes: `color.SRGB/listar_icc/descripcion/espacio/importar_icc/ColorError`, `geometria.ANCLAS`, `perfiles.Perfil`.
- Produces: `class FormularioPerfil(QWidget)` con:
  - señal `cambiado` (no se emite durante `set_perfil`)
  - `set_perfil(p)`, `perfil() -> Perfil`, `mostrar_errores(dict)`, `recargar_icc(elegir=None)`
  - widgets públicos usados por los tests y la ventana: `nombre`, `dpi`, `relleno`, `ancho`, `boton_importar_icc`, `info_icc`, `errores: dict[str, QLabel]`, `_f_formato` (filas: 0 formato, 1 calidad, 2 compresión PNG, 3 compresión TIFF), `_f_encuadre` (filas: 0 modo, 1 ancla, 2 relleno)
  - `_pedir_archivo_icc() -> Path | None` (los tests lo reemplazan)

- [ ] **Step 1: Escribir los tests**

```python
# archivo: tests/test_gui_formulario.py
import pytest

from conftest import FOGRA
from perfilador.gui.formulario import FormularioPerfil
from perfilador.perfiles import Perfil


@pytest.fixture
def form(qtbot):
    f = FormularioPerfil()
    qtbot.addWidget(f)
    return f


def test_ida_y_vuelta(form, icc_adobe):
    form.recargar_icc()
    p = Perfil("cliente1", carpeta_salida="entrega", mostrar_en_finder=False, formato="png",
               ancho=20, alto=None, unidad="cm", no_ampliar=True, encuadre="limitar",
               ancla="abajo-der", relleno="#112233", dpi=300, icc=icc_adobe, intento="relativo",
               punto_negro=False, calidad=70, compresion_png=9, compresion_tiff="zip",
               metadatos="quitar_todo", autor="Yo", copyright="© Yo")
    form.set_perfil(p)
    assert form.perfil() == p


def test_cambio_emite_senal(form, qtbot):
    with qtbot.waitSignal(form.cambiado, timeout=1000):
        form.dpi.setValue(300)


def test_set_perfil_no_emite(form, qtbot):
    with qtbot.assertNotEmitted(form.cambiado):
        form.set_perfil(Perfil("otro", dpi=150))


def test_campos_dependientes_del_formato(form):
    form.set_perfil(Perfil("p", formato="jpeg"))
    f = form._f_formato
    assert f.isRowVisible(1) and not f.isRowVisible(2) and not f.isRowVisible(3)
    form.set_perfil(Perfil("p", formato="png"))
    assert not f.isRowVisible(1) and f.isRowVisible(2)
    form.set_perfil(Perfil("p", formato="tiff"))
    assert f.isRowVisible(3)


def test_campos_dependientes_del_encuadre(form):
    f = form._f_encuadre
    form.set_perfil(Perfil("p", encuadre="recortar"))
    assert f.isRowVisible(1) and not f.isRowVisible(2)
    form.set_perfil(Perfil("p", encuadre="encajar"))
    assert not f.isRowVisible(1) and f.isRowVisible(2)
    form.set_perfil(Perfil("p", encuadre="limitar"))
    assert not f.isRowVisible(1) and not f.isRowVisible(2)


def test_ancho_vacio_es_none(form):
    form.ancho.setText("")
    assert form.perfil().ancho is None


def test_mostrar_errores(form):
    form.mostrar_errores({"dpi": "Debe ser un entero mayor que 0"})
    assert form.errores["dpi"].text() == "Debe ser un entero mayor que 0"
    assert not form.errores["dpi"].isHidden()
    form.mostrar_errores({})
    assert form.errores["dpi"].isHidden()


def test_importar_icc(form, monkeypatch):
    monkeypatch.setattr(form, "_pedir_archivo_icc", lambda: FOGRA)
    form.boton_importar_icc.click()
    assert form.perfil().icc == "FOGRA39L_coated.icc"
    assert "CMYK" in form.info_icc.text()


def test_icc_desaparecido_se_conserva(form):
    form.set_perfil(Perfil("p", icc="borrado.icc"))
    assert form.perfil().icc == "borrado.icc"
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_gui_formulario.py -q`
Expected: FAIL con `ModuleNotFoundError: No module named 'perfilador.gui'`

- [ ] **Step 3: Implementar**

```python
# archivo: perfilador/gui/__init__.py
"""Interfaz Qt de Perfilador."""
```

```python
# archivo: perfilador/gui/formulario.py
"""Formulario de edición de un perfil."""
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor, QDoubleValidator
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QColorDialog, QComboBox, QFileDialog,
                               QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QRadioButton, QSpinBox, QToolButton,
                               QVBoxLayout, QWidget)

from perfilador import color
from perfilador.geometria import ANCLAS
from perfilador.perfiles import Perfil

FORMATOS = [("jpeg", "JPEG"), ("png", "PNG"), ("tiff", "TIFF"), ("webp", "WebP"), ("heic", "HEIC")]
UNIDADES = [("px", "px"), ("cm", "cm"), ("in", "pulgadas")]
ENCUADRES = [("recortar", "Recortar para llenar"), ("encajar", "Encajar con relleno"),
             ("limitar", "Limitar")]
INTENTOS = [("perceptual", "Perceptual"), ("relativo", "Colorimétrico relativo")]
TIFF = [("ninguna", "Sin compresión"), ("lzw", "LZW"), ("zip", "ZIP")]
METADATOS = [("conservar", "Conservar todo"), ("quitar_gps", "Quitar solo la ubicación GPS"),
             ("quitar_todo", "Quitar todo")]
_CON_CALIDAD = ("jpeg", "webp", "heic")


def _combo(opciones) -> QComboBox:
    c = QComboBox()
    for clave, texto in opciones:
        c.addItem(texto, clave)
    return c


def _elegir(combo: QComboBox, clave) -> None:
    i = combo.findData(clave)
    combo.setCurrentIndex(max(i, 0))


def _numero(texto: str) -> float | None:
    texto = texto.strip().replace(",", ".")
    if not texto:
        return None
    try:
        return float(texto)
    except ValueError:
        return 0.0      # la validación lo marcará como error


class FormularioPerfil(QWidget):
    cambiado = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cargando = False
        self.errores: dict[str, QLabel] = {}
        raiz = QVBoxLayout(self)

        g = QGroupBox("General")
        f = QFormLayout(g)
        self.nombre = QLineEdit()
        self.carpeta_salida = QLineEdit()
        self.carpeta_salida.setPlaceholderText("igual que el nombre")
        self.mostrar_en_finder = QCheckBox("Mostrar en el menú de Finder")
        self._fila(f, "Nombre", self.nombre, "nombre")
        self._fila(f, "Carpeta de salida", self.carpeta_salida, "carpeta_salida")
        f.addRow("", self.mostrar_en_finder)
        raiz.addWidget(g)

        g = QGroupBox("Formato y tamaño")
        self._f_formato = f = QFormLayout(g)
        self.formato = _combo(FORMATOS)
        self.calidad = QSpinBox(minimum=1, maximum=100)
        self.compresion_png = QSpinBox(minimum=0, maximum=9)
        self.compresion_tiff = _combo(TIFF)
        self.ancho, self.alto = QLineEdit(), QLineEdit()
        for campo in (self.ancho, self.alto):
            campo.setValidator(QDoubleValidator(0.0, 100000.0, 3))
            campo.setPlaceholderText("libre")
        self.unidad = _combo(UNIDADES)
        self.dpi = QSpinBox(minimum=1, maximum=4800)
        self.no_ampliar = QCheckBox("No ampliar imágenes más pequeñas")
        self._fila(f, "Formato", self.formato, "formato")
        self._fila(f, "Calidad", self.calidad, "calidad")
        self._fila(f, "Compresión PNG", self.compresion_png, "compresion_png")
        self._fila(f, "Compresión TIFF", self.compresion_tiff, "compresion_tiff")
        tam = QHBoxLayout()
        tam.addWidget(QLabel("Ancho"))
        tam.addWidget(self.ancho)
        tam.addWidget(QLabel("Alto"))
        tam.addWidget(self.alto)
        tam.addWidget(self.unidad)
        self._fila(f, "Tamaño", tam, "ancho", extra_error="alto")
        self._fila(f, "DPI", self.dpi, "dpi")
        f.addRow("", self.no_ampliar)
        raiz.addWidget(g)

        g = QGroupBox("Encuadre")
        self._f_encuadre = f = QFormLayout(g)
        self.grupo_encuadre = QButtonGroup(self)
        caja = QHBoxLayout()
        self.radios_encuadre: dict[str, QRadioButton] = {}
        for clave, texto in ENCUADRES:
            r = QRadioButton(texto)
            self.radios_encuadre[clave] = r
            self.grupo_encuadre.addButton(r)
            caja.addWidget(r)
        f.addRow("Modo", caja)
        self.grupo_ancla = QButtonGroup(self)
        rejilla = QGridLayout()
        self.botones_ancla: dict[str, QToolButton] = {}
        for i, clave in enumerate(ANCLAS):
            b = QToolButton(checkable=True)
            b.setToolTip(clave)
            b.setFixedSize(22, 22)
            self.botones_ancla[clave] = b
            self.grupo_ancla.addButton(b)
            rejilla.addWidget(b, i // 3, i % 3)
        self._contenedor_ancla = QWidget()
        self._contenedor_ancla.setLayout(rejilla)
        f.addRow("Ancla", self._contenedor_ancla)
        rel = QHBoxLayout()
        self.relleno = QLineEdit()
        self.relleno.setMaxLength(7)
        self.boton_relleno = QPushButton("Elegir…")
        rel.addWidget(self.relleno)
        rel.addWidget(self.boton_relleno)
        self._fila(f, "Color de relleno", rel, "relleno")
        raiz.addWidget(g)

        g = QGroupBox("Color")
        f = QFormLayout(g)
        fila_icc = QHBoxLayout()
        self.icc = QComboBox()
        self.boton_importar_icc = QPushButton("Importar .icc…")
        fila_icc.addWidget(self.icc, 1)
        fila_icc.addWidget(self.boton_importar_icc)
        self.info_icc = QLabel()
        self.intento = _combo(INTENTOS)
        self.punto_negro = QCheckBox("Compensación de punto negro")
        self._fila(f, "Perfil ICC", fila_icc, "icc")
        f.addRow("", self.info_icc)
        f.addRow("Intento", self.intento)
        f.addRow("", self.punto_negro)
        raiz.addWidget(g)

        g = QGroupBox("Metadatos")
        f = QFormLayout(g)
        self.metadatos = _combo(METADATOS)
        self.autor, self.copyright = QLineEdit(), QLineEdit()
        f.addRow("EXIF", self.metadatos)
        f.addRow("Autor", self.autor)
        f.addRow("Copyright", self.copyright)
        raiz.addWidget(g)
        raiz.addStretch(1)

        self.recargar_icc()
        for w in (self.nombre, self.carpeta_salida, self.ancho, self.alto, self.relleno,
                  self.autor, self.copyright):
            w.textChanged.connect(self._al_cambiar)
        for w in (self.formato, self.compresion_tiff, self.unidad, self.icc, self.intento,
                  self.metadatos):
            w.currentIndexChanged.connect(self._al_cambiar)
        for w in (self.calidad, self.compresion_png, self.dpi):
            w.valueChanged.connect(self._al_cambiar)
        for w in (self.mostrar_en_finder, self.no_ampliar, self.punto_negro):
            w.toggled.connect(self._al_cambiar)
        self.grupo_encuadre.buttonToggled.connect(self._al_cambiar)
        self.grupo_ancla.buttonToggled.connect(self._al_cambiar)
        self.boton_relleno.clicked.connect(self._elegir_relleno)
        self.boton_importar_icc.clicked.connect(self._importar_icc)
        self.set_perfil(Perfil("perfil"))

    # --- construcción -------------------------------------------------------
    def _fila(self, form: QFormLayout, etiqueta: str, campo, clave: str, extra_error=None):
        caja = QVBoxLayout()
        if isinstance(campo, QWidget):
            caja.addWidget(campo)
        else:
            caja.addLayout(campo)
        for k in filter(None, (clave, extra_error)):
            err = QLabel()
            err.setStyleSheet("color: #c0392b;")
            err.setVisible(False)
            self.errores[k] = err
            caja.addWidget(err)
        form.addRow(etiqueta, caja)

    def recargar_icc(self, elegir: str | None = None) -> None:
        actual = elegir or self.icc.currentData()
        self.icc.blockSignals(True)
        self.icc.clear()
        self.icc.addItem(color.descripcion(color.SRGB), color.SRGB)
        for nombre in color.listar_icc():
            try:
                texto = f"{color.descripcion(nombre)} ({color.espacio(nombre)})"
            except color.ColorError:
                texto = f"{nombre} (no válido)"
            self.icc.addItem(texto, nombre)
        _elegir(self.icc, actual or color.SRGB)
        self.icc.blockSignals(False)
        self._actualizar_info_icc()

    # --- datos ---------------------------------------------------------------
    def set_perfil(self, p: Perfil) -> None:
        self._cargando = True
        try:
            self.nombre.setText(p.nombre)
            self.carpeta_salida.setText(p.carpeta_salida or "")
            self.mostrar_en_finder.setChecked(p.mostrar_en_finder)
            _elegir(self.formato, p.formato)
            self.calidad.setValue(p.calidad)
            self.compresion_png.setValue(p.compresion_png)
            _elegir(self.compresion_tiff, p.compresion_tiff)
            self.ancho.setText("" if p.ancho is None else f"{p.ancho:g}")
            self.alto.setText("" if p.alto is None else f"{p.alto:g}")
            _elegir(self.unidad, p.unidad)
            self.dpi.setValue(p.dpi)
            self.no_ampliar.setChecked(p.no_ampliar)
            self.radios_encuadre.get(p.encuadre, self.radios_encuadre["limitar"]).setChecked(True)
            self.botones_ancla.get(p.ancla, self.botones_ancla["centro"]).setChecked(True)
            self.relleno.setText(p.relleno)
            self.recargar_icc(elegir=p.icc)
            if self.icc.currentData() != p.icc:      # ICC que ya no está en la biblioteca
                self.icc.addItem(f"{p.icc} (no encontrado)", p.icc)
                _elegir(self.icc, p.icc)
            _elegir(self.intento, p.intento)
            self.punto_negro.setChecked(p.punto_negro)
            _elegir(self.metadatos, p.metadatos)
            self.autor.setText(p.autor or "")
            self.copyright.setText(p.copyright or "")
        finally:
            self._cargando = False
        self._actualizar_visibilidad()
        self._actualizar_info_icc()

    def perfil(self) -> Perfil:
        encuadre = next((k for k, r in self.radios_encuadre.items() if r.isChecked()), "limitar")
        ancla = next((k for k, b in self.botones_ancla.items() if b.isChecked()), "centro")
        return Perfil(
            nombre=self.nombre.text(),
            carpeta_salida=self.carpeta_salida.text().strip() or None,
            mostrar_en_finder=self.mostrar_en_finder.isChecked(),
            formato=self.formato.currentData(),
            ancho=_numero(self.ancho.text()),
            alto=_numero(self.alto.text()),
            unidad=self.unidad.currentData(),
            no_ampliar=self.no_ampliar.isChecked(),
            encuadre=encuadre,
            ancla=ancla,
            relleno=self.relleno.text().strip().upper(),
            dpi=self.dpi.value(),
            icc=self.icc.currentData(),
            intento=self.intento.currentData(),
            punto_negro=self.punto_negro.isChecked(),
            calidad=self.calidad.value(),
            compresion_png=self.compresion_png.value(),
            compresion_tiff=self.compresion_tiff.currentData(),
            metadatos=self.metadatos.currentData(),
            autor=self.autor.text().strip() or None,
            copyright=self.copyright.text().strip() or None,
        )

    def mostrar_errores(self, errores: dict[str, str]) -> None:
        for clave, etiqueta in self.errores.items():
            etiqueta.setText(errores.get(clave, ""))
            etiqueta.setVisible(clave in errores)

    # --- comportamiento ------------------------------------------------------
    def _al_cambiar(self, *_):
        self._actualizar_visibilidad()
        self._actualizar_info_icc()
        if not self._cargando:
            self.cambiado.emit()

    def _actualizar_visibilidad(self) -> None:
        fmt = self.formato.currentData()
        self._f_formato.setRowVisible(1, fmt in _CON_CALIDAD)
        self._f_formato.setRowVisible(2, fmt == "png")
        self._f_formato.setRowVisible(3, fmt == "tiff")
        encuadre = next((k for k, r in self.radios_encuadre.items() if r.isChecked()), "limitar")
        self._f_encuadre.setRowVisible(1, encuadre == "recortar")
        self._f_encuadre.setRowVisible(2, encuadre == "encajar")

    def _actualizar_info_icc(self) -> None:
        nombre = self.icc.currentData()
        try:
            self.info_icc.setText(f"Espacio de color: {color.espacio(nombre)}")
        except (color.ColorError, TypeError):
            self.info_icc.setText("")

    def _elegir_relleno(self) -> None:
        c = QColorDialog.getColor(QColor(self.relleno.text() or "#FFFFFF"), self)
        if c.isValid():
            self.relleno.setText(c.name().upper())

    def _pedir_archivo_icc(self) -> Path | None:
        ruta, _ = QFileDialog.getOpenFileName(self, "Importar perfil ICC", "",
                                              "Perfiles ICC (*.icc *.icm)")
        return Path(ruta) if ruta else None

    def _importar_icc(self) -> None:
        ruta = self._pedir_archivo_icc()
        if not ruta:
            return
        try:
            nombre = color.importar_icc(ruta)
        except color.ColorError as e:
            self.errores["icc"].setText(str(e))
            self.errores["icc"].setVisible(True)
            return
        self.recargar_icc(elegir=nombre)
        self._al_cambiar()
```

- [ ] **Step 4: Ver que pasan**

Run: `.venv/bin/python -m pytest tests/test_gui_formulario.py -q`
Expected: `9 passed`

- [ ] **Step 5: Commit**

```bash
git add perfilador/gui/__init__.py perfilador/gui/formulario.py tests/test_gui_formulario.py
git commit -m "Interfaz: formulario de perfil con campos dependientes e ICC

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 11: Vista previa y diálogos (Qt)

**Files:**
- Create: `perfilador/gui/qtimagen.py`, `perfilador/gui/previa.py`, `perfilador/gui/dialogos.py`
- Test: `tests/test_gui_previa.py`, `tests/test_gui_dialogos.py`

**Interfaces:**
- Consumes: `imagen.vista_previa`, `perfiles.validar`, `mac.sistema.abrir_carpeta`.
- Produces:
  - `qtimagen.a_pixmap(img) -> QPixmap`
  - `class PanelPrevia(QWidget)`: `set_imagen(ruta)`, `set_perfil(p)`; atributos `info`, `original`, `resultado` (QLabel); `_pedir_imagen()` reemplazable
  - `class DialogoElegirPerfil(QDialog)`: `__init__(nombres)`, `elegido() -> str | None`, atributos `lista`, `boton_procesar`
  - `class VentanaProgreso(QDialog)`: `__init__(titulo)`, atributos `cancelado`, `carpeta`, `barra`, `etiqueta`, `boton_cancelar`, `boton_abrir`, `boton_cerrar`; métodos `actualizar(hecho, total, archivo)`, `terminar(texto, carpeta)`

- [ ] **Step 1: Escribir los tests**

```python
# archivo: tests/test_gui_previa.py
from imagenes import foto
from perfilador.gui.previa import PanelPrevia
from perfilador.perfiles import Perfil


def test_previa_muestra_medidas(qtbot, tmp_path):
    panel = PanelPrevia()
    qtbot.addWidget(panel)
    panel.set_imagen(foto(tmp_path / "a.jpg", (3000, 2000)))
    panel.set_perfil(Perfil("p", encuadre="recortar", ancho=1000, alto=1000))
    qtbot.waitUntil(lambda: "px" in panel.info.text(), timeout=5000)
    assert panel.info.text().startswith("1000×1000 px · RGB")
    assert not panel.original.pixmap().isNull() and not panel.resultado.pixmap().isNull()


def test_previa_con_perfil_invalido(qtbot, tmp_path):
    panel = PanelPrevia()
    qtbot.addWidget(panel)
    panel.set_imagen(foto(tmp_path / "a.jpg"))
    panel.set_perfil(Perfil("p", dpi=0))
    qtbot.waitUntil(lambda: "Corrige" in panel.info.text(), timeout=2000)


def test_previa_imagen_danada(qtbot, tmp_path):
    malo = tmp_path / "malo.jpg"
    malo.write_bytes(b"x")
    panel = PanelPrevia()
    qtbot.addWidget(panel)
    panel.set_imagen(malo)
    panel.set_perfil(Perfil("p"))
    qtbot.waitUntil(lambda: "No se pudo" in panel.info.text(), timeout=5000)
```

```python
# archivo: tests/test_gui_dialogos.py
from perfilador.gui.dialogos import DialogoElegirPerfil, VentanaProgreso


def test_ventana_progreso_cancelar(qtbot):
    v = VentanaProgreso("x")
    qtbot.addWidget(v)
    v.show()
    v.actualizar(1, 10, "a.jpg")
    assert v.etiqueta.text() == "1 de 10 · a.jpg"
    v.boton_cancelar.click()
    assert v.cancelado
    v.terminar("listo", None)
    assert v.boton_cerrar.isVisible() and not v.boton_abrir.isVisible()


def test_dialogo_elegir(qtbot):
    d = DialogoElegirPerfil(["a", "b"])
    qtbot.addWidget(d)
    assert d.elegido() == "a"
    d.lista.setCurrentRow(1)
    assert d.elegido() == "b"
    vacio = DialogoElegirPerfil([])
    qtbot.addWidget(vacio)
    assert not vacio.boton_procesar.isEnabled() and vacio.elegido() is None
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_gui_previa.py tests/test_gui_dialogos.py -q`
Expected: FAIL con `ModuleNotFoundError: No module named 'perfilador.gui.previa'`

- [ ] **Step 3: Implementar**

```python
# archivo: perfilador/gui/qtimagen.py
"""Conversión de imágenes Pillow a QPixmap."""
from PIL import Image
from PySide6.QtGui import QImage, QPixmap


def a_pixmap(img: Image.Image) -> QPixmap:
    rgb = img.convert("RGB")
    datos = rgb.tobytes()
    q = QImage(datos, rgb.width, rgb.height, 3 * rgb.width, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(q.copy())
```

```python
# archivo: perfilador/gui/previa.py
"""Panel de vista previa: original con el marco de recorte y resultado."""
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from perfilador import imagen, perfiles
from perfilador.gui.qtimagen import a_pixmap
from perfilador.perfiles import Perfil

LADO = 320


def _tamano_legible(n: int) -> str:
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidad == "GB":
            return f"{n:.0f} {unidad}" if unidad == "B" else f"{n:.1f} {unidad}".replace(".", ",")
        n /= 1024
    return ""


class _Senales(QObject):
    listo = Signal(int, object)       # generación, Previa
    fallo = Signal(int, str)


class _Trabajo(QRunnable):
    def __init__(self, gen: int, perfil: Perfil, ruta: Path, senales: _Senales):
        super().__init__()
        self.gen, self.perfil, self.ruta, self.senales = gen, perfil, ruta, senales

    def run(self):
        try:
            self.senales.listo.emit(self.gen, imagen.vista_previa(self.perfil, self.ruta, LADO))
        except Exception as e:  # noqa: BLE001
            self.senales.fallo.emit(self.gen, str(e))


class PanelPrevia(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._ruta: Path | None = None
        self._perfil: Perfil | None = None
        self._gen = 0
        self._senales = _Senales()
        self._senales.listo.connect(self._al_terminar)
        self._senales.fallo.connect(self._al_fallar)
        self._temporizador = QTimer(self, singleShot=True, interval=300)
        self._temporizador.timeout.connect(self._lanzar)

        self.boton = QPushButton("Elegir imagen…")
        self.boton.clicked.connect(self._elegir)
        self.original, self.resultado = QLabel(), QLabel()
        for etiqueta in (self.original, self.resultado):
            etiqueta.setFixedSize(LADO, LADO)
            etiqueta.setAlignment(Qt.AlignmentFlag.AlignCenter)
            etiqueta.setStyleSheet("background: #2b2b2b; border-radius: 6px;")
        self.info = QLabel("Elige una imagen de muestra para ver el resultado.")
        fila = QHBoxLayout()
        fila.addWidget(self.original)
        fila.addWidget(QLabel("→"))
        fila.addWidget(self.resultado)
        caja = QVBoxLayout(self)
        cabecera = QHBoxLayout()
        cabecera.addWidget(QLabel("<b>Vista previa</b>"))
        cabecera.addStretch(1)
        cabecera.addWidget(self.boton)
        caja.addLayout(cabecera)
        caja.addLayout(fila)
        caja.addWidget(self.info)

    def _pedir_imagen(self) -> Path | None:
        ruta, _ = QFileDialog.getOpenFileName(self, "Imagen de muestra", "",
                                              "Imágenes (*.jpg *.jpeg *.png *.tif *.tiff *.webp "
                                              "*.heic *.heif *.cr2 *.cr3 *.nef *.arw *.dng)")
        return Path(ruta) if ruta else None

    def _elegir(self):
        ruta = self._pedir_imagen()
        if ruta:
            self.set_imagen(ruta)

    def set_imagen(self, ruta: Path) -> None:
        self._ruta = Path(ruta)
        self._temporizador.start()

    def set_perfil(self, p: Perfil) -> None:
        self._perfil = p
        self._temporizador.start()

    def _lanzar(self):
        if not (self._ruta and self._perfil):
            return
        if perfiles.validar(self._perfil):
            self.info.setText("Corrige los errores del perfil para ver la vista previa.")
            return
        self._gen += 1
        self.info.setText("Generando vista previa…")
        QThreadPool.globalInstance().start(_Trabajo(self._gen, self._perfil, self._ruta,
                                                    self._senales))

    def _al_terminar(self, gen: int, v):
        if gen != self._gen:
            return      # resultado viejo: el perfil cambió mientras se calculaba
        pm = a_pixmap(v.original)
        if v.marco:
            pintor = QPainter(pm)
            pintor.setPen(QPen(QColor("#00c2ff"), 2))
            x0, y0, x1, y1 = v.marco
            pintor.drawRect(x0, y0, x1 - x0 - 1, y1 - y0 - 1)
            pintor.end()
        self.original.setPixmap(pm)
        self.resultado.setPixmap(a_pixmap(v.resultado))
        ancho, alto = v.tamano
        self.info.setText(f"{ancho}×{alto} px · {v.modo} · ~{_tamano_legible(v.bytes_estimados)}")

    def _al_fallar(self, gen: int, mensaje: str):
        if gen == self._gen:
            self.info.setText(f"No se pudo generar la vista previa: {mensaje}")
```

```python
# archivo: perfilador/gui/dialogos.py
"""Diálogo para elegir perfil y ventana de progreso."""
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QListWidget, QProgressBar,
                               QPushButton, QVBoxLayout)


class DialogoElegirPerfil(QDialog):
    def __init__(self, nombres: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Perfilador")
        self.lista = QListWidget()
        self.lista.addItems(nombres)
        if nombres:
            self.lista.setCurrentRow(0)
        botones = QDialogButtonBox()
        self.boton_procesar = botones.addButton("Procesar", QDialogButtonBox.ButtonRole.AcceptRole)
        botones.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        self.lista.itemDoubleClicked.connect(lambda _: self.accept())
        self.boton_procesar.setEnabled(bool(nombres))
        caja = QVBoxLayout(self)
        caja.addWidget(QLabel("Elige el perfil:" if nombres else
                              "No hay perfiles. Crea uno en Perfilador."))
        caja.addWidget(self.lista)
        caja.addWidget(botones)

    def elegido(self) -> str | None:
        item = self.lista.currentItem()
        return item.text() if item else None


class VentanaProgreso(QDialog):
    def __init__(self, titulo: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.cancelado = False
        self.carpeta = None
        self.barra = QProgressBar()
        self.etiqueta = QLabel("Preparando…")
        self.boton_cancelar = QPushButton("Cancelar")
        self.boton_abrir = QPushButton("Abrir carpeta")
        self.boton_cerrar = QPushButton("Cerrar")
        self.boton_abrir.hide()
        self.boton_cerrar.hide()
        self.boton_cancelar.clicked.connect(self._cancelar)
        self.boton_cerrar.clicked.connect(self.accept)
        self.boton_abrir.clicked.connect(self._abrir)
        caja = QVBoxLayout(self)
        for w in (self.etiqueta, self.barra, self.boton_cancelar, self.boton_abrir,
                  self.boton_cerrar):
            caja.addWidget(w)
        self.resize(420, 140)

    def _cancelar(self):
        self.cancelado = True
        self.boton_cancelar.setEnabled(False)
        self.etiqueta.setText("Cancelando…")

    def _abrir(self):
        from perfilador.mac import sistema
        if self.carpeta:
            sistema.abrir_carpeta(self.carpeta)

    def actualizar(self, hecho: int, total: int, archivo: str) -> None:
        self.barra.setMaximum(total)
        self.barra.setValue(hecho)
        if not self.cancelado:
            self.etiqueta.setText(f"{hecho} de {total} · {archivo}")

    def terminar(self, texto: str, carpeta) -> None:
        self.carpeta = carpeta
        self.etiqueta.setText(texto)
        self.boton_cancelar.hide()
        self.boton_abrir.setVisible(carpeta is not None)
        self.boton_cerrar.show()

    def closeEvent(self, e):
        if self.boton_cancelar.isVisible():
            self._cancelar()        # cerrar mientras procesa equivale a cancelar
            e.ignore()
        else:
            super().closeEvent(e)
```

- [ ] **Step 4: Ver que pasan**

Run: `.venv/bin/python -m pytest tests/test_gui_previa.py tests/test_gui_dialogos.py -q`
Expected: `5 passed`

- [ ] **Step 5: Commit**

```bash
git add perfilador/gui/qtimagen.py perfilador/gui/previa.py perfilador/gui/dialogos.py tests/test_gui_previa.py tests/test_gui_dialogos.py
git commit -m "Interfaz: vista previa en segundo plano, elegir perfil y ventana de progreso

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 12: Ventana principal (Qt)

**Files:**
- Create: `perfilador/gui/ventana.py`
- Test: `tests/test_gui_ventana.py`

**Interfaces:**
- Consumes: `FormularioPerfil`, `PanelPrevia`, `perfiles.*`, `acciones.sincronizar/quitar`.
- Produces: `MARCA = "• "`, `class VentanaPrincipal(QMainWindow)` con:
  - `guardar() -> bool`, `nuevo()`, `duplicar()`, `borrar()`, `exportar()`, `importar()`, `sucio() -> bool`, `errores_actuales() -> dict`
  - atributos `lista`, `formulario`, `previa`, `boton_guardar`
  - diálogos reemplazables en tests: `_confirmar(texto) -> bool`, `_preguntar_descartar() -> "guardar"|"descartar"|"cancelar"`, `_preguntar_reemplazo(nombre) -> "reemplazar"|"renombrar"|"cancelar"`, `_avisar(texto)`, `_pedir_ruta_exportar(sugerido) -> Path|None`, `_pedir_ruta_importar() -> Path|None`
- Nota: los tests reemplazan siempre `_preguntar_descartar` en la fixture. Si no, al cerrar la ventana con cambios en el `teardown` se abre un diálogo modal real y la suite se cuelga.

- [ ] **Step 1: Escribir los tests**

```python
# archivo: tests/test_gui_ventana.py
import json

import pytest

from perfilador import perfiles
from perfilador.gui.ventana import MARCA, VentanaPrincipal
from perfilador.perfiles import Perfil


def _nombres(v):
    return [v.lista.item(i).text() for i in range(v.lista.count())]


def _sin_dialogos(v, monkeypatch):
    """Ningún test puede abrir un diálogo modal real (colgaría la suite)."""
    monkeypatch.setattr(v, "_preguntar_descartar", lambda: "descartar")
    monkeypatch.setattr(v, "_avisar", lambda texto: None)


@pytest.fixture
def ventana(qtbot, monkeypatch):
    perfiles.guardar(Perfil("a"))
    perfiles.guardar(Perfil("b"))
    v = VentanaPrincipal()
    _sin_dialogos(v, monkeypatch)
    qtbot.addWidget(v)
    return v


def test_sin_perfiles_crea_cliente1(qtbot, monkeypatch):
    v = VentanaPrincipal()
    _sin_dialogos(v, monkeypatch)
    qtbot.addWidget(v)
    assert _nombres(v) == ["cliente1"]


def test_carga_el_primero(ventana):
    assert ventana.formulario.perfil().nombre == "a"
    assert not ventana.boton_guardar.isEnabled()


def test_editar_marca_y_guardar(ventana, home):
    ventana.formulario.dpi.setValue(300)
    assert _nombres(ventana)[0] == MARCA + "a"
    assert ventana.boton_guardar.isEnabled()
    ventana.boton_guardar.click()
    assert perfiles.cargar("a").dpi == 300
    assert _nombres(ventana) == ["a", "b"]
    assert (home.parent / "Services" / "Perfilador - a.workflow").is_dir()


def test_errores_bloquean_guardar(ventana):
    ventana.formulario.relleno.setText("rojo")
    assert not ventana.boton_guardar.isEnabled()
    assert ventana.formulario.errores["relleno"].text()


def test_nombre_repetido_es_error(ventana):
    ventana.formulario.nombre.setText("b")
    assert "nombre" in ventana.errores_actuales()
    assert not ventana.boton_guardar.isEnabled()


def test_renombrar_al_guardar(ventana, home):
    ventana.formulario.nombre.setText("cliente1")
    ventana.guardar()
    assert perfiles.listar() == ["b", "cliente1"]
    servicios = home.parent / "Services"
    assert not (servicios / "Perfilador - a.workflow").exists()
    assert (servicios / "Perfilador - cliente1.workflow").exists()


def test_cambiar_de_perfil_con_cambios(ventana, monkeypatch):
    ventana.formulario.dpi.setValue(300)
    monkeypatch.setattr(ventana, "_preguntar_descartar", lambda: "cancelar")
    ventana.lista.setCurrentRow(1)
    assert ventana.formulario.perfil().nombre == "a"
    monkeypatch.setattr(ventana, "_preguntar_descartar", lambda: "descartar")
    ventana.lista.setCurrentRow(1)
    assert ventana.formulario.perfil().nombre == "b"
    assert perfiles.cargar("a").dpi == 72
    assert _nombres(ventana) == ["a", "b"]


def test_cambiar_de_perfil_guardando(ventana, monkeypatch):
    ventana.formulario.dpi.setValue(300)
    monkeypatch.setattr(ventana, "_preguntar_descartar", lambda: "guardar")
    ventana.lista.setCurrentRow(1)
    assert perfiles.cargar("a").dpi == 300
    assert ventana.formulario.perfil().nombre == "b"


def test_nuevo_y_duplicar(ventana):
    ventana.nuevo()
    assert "perfil nuevo" in perfiles.listar()
    assert ventana.formulario.perfil().nombre == "perfil nuevo"
    ventana.duplicar()
    assert ventana.formulario.perfil().nombre == "perfil nuevo copia"


def test_borrar(ventana, monkeypatch):
    monkeypatch.setattr(ventana, "_confirmar", lambda texto: False)
    ventana.borrar()
    assert perfiles.listar() == ["a", "b"]
    monkeypatch.setattr(ventana, "_confirmar", lambda texto: True)
    ventana.borrar()
    assert perfiles.listar() == ["b"]
    assert ventana.formulario.perfil().nombre == "b"


def test_exportar_e_importar(ventana, monkeypatch, tmp_path):
    destino = tmp_path / "a.json"
    monkeypatch.setattr(ventana, "_pedir_ruta_exportar", lambda sugerido: destino)
    ventana.exportar()
    assert json.loads(destino.read_text())["nombre"] == "a"
    monkeypatch.setattr(ventana, "_pedir_ruta_importar", lambda: destino)
    monkeypatch.setattr(ventana, "_preguntar_reemplazo", lambda nombre: "renombrar")
    ventana.importar()
    assert perfiles.listar() == ["a", "a 2", "b"]
    assert ventana.formulario.perfil().nombre == "a 2"


def test_importar_cancelado(ventana, monkeypatch, tmp_path):
    destino = tmp_path / "a.json"
    perfiles.exportar("a", destino)
    monkeypatch.setattr(ventana, "_pedir_ruta_importar", lambda: destino)
    monkeypatch.setattr(ventana, "_preguntar_reemplazo", lambda nombre: "cancelar")
    ventana.importar()
    assert perfiles.listar() == ["a", "b"]


def test_cerrar_con_cambios_pregunta(ventana, monkeypatch):
    ventana.show()
    ventana.formulario.dpi.setValue(300)
    monkeypatch.setattr(ventana, "_preguntar_descartar", lambda: "cancelar")
    assert not ventana.close()
    monkeypatch.setattr(ventana, "_preguntar_descartar", lambda: "descartar")
    assert ventana.close()
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_gui_ventana.py -q`
Expected: FAIL con `ModuleNotFoundError: No module named 'perfilador.gui.ventana'`

- [ ] **Step 3: Implementar**

```python
# archivo: perfilador/gui/ventana.py
"""Ventana principal: lista de perfiles, formulario y vista previa."""
from pathlib import Path

from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QListWidget, QMainWindow, QMessageBox,
                               QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget)

from perfilador import perfiles
from perfilador.gui.formulario import FormularioPerfil
from perfilador.gui.previa import PanelPrevia
from perfilador.mac import acciones
from perfilador.perfiles import Perfil, PerfilError

MARCA = "• "


class VentanaPrincipal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Perfilador")
        self._actual: str | None = None
        self._guardado: Perfil | None = None
        self._cambiando_seleccion = False

        self.lista = QListWidget()
        self.boton_nuevo = QPushButton("+")
        self.boton_duplicar = QPushButton("Duplicar")
        self.boton_borrar = QPushButton("Borrar")
        self.boton_importar = QPushButton("Importar…")
        self.boton_exportar = QPushButton("Exportar…")
        izq = QVBoxLayout()
        izq.addWidget(self.lista, 1)
        fila = QHBoxLayout()
        for b in (self.boton_nuevo, self.boton_duplicar, self.boton_borrar):
            fila.addWidget(b)
        izq.addLayout(fila)
        izq.addWidget(self.boton_importar)
        izq.addWidget(self.boton_exportar)
        panel_izq = QWidget()
        panel_izq.setLayout(izq)

        self.formulario = FormularioPerfil()
        self.boton_guardar = QPushButton("Guardar")
        self.previa = PanelPrevia()
        desplazable = QScrollArea()
        desplazable.setWidgetResizable(True)
        desplazable.setWidget(self.formulario)
        der = QVBoxLayout()
        cab = QHBoxLayout()
        cab.addStretch(1)
        cab.addWidget(self.boton_guardar)
        der.addLayout(cab)
        der.addWidget(desplazable, 1)
        der.addWidget(self.previa)
        panel_der = QWidget()
        panel_der.setLayout(der)

        division = QSplitter()
        division.addWidget(panel_izq)
        division.addWidget(panel_der)
        division.setStretchFactor(1, 1)
        self.setCentralWidget(division)

        menu = self.menuBar().addMenu("Finder")
        menu.addAction("Reinstalar acciones de Finder", self._sincronizar_acciones)
        menu.addAction("Quitar acciones de Finder", acciones.quitar)

        self.lista.currentRowChanged.connect(self._al_elegir_fila)
        self.formulario.cambiado.connect(self._al_editar)
        self.boton_guardar.clicked.connect(self.guardar)
        self.boton_nuevo.clicked.connect(self.nuevo)
        self.boton_duplicar.clicked.connect(self.duplicar)
        self.boton_borrar.clicked.connect(self.borrar)
        self.boton_importar.clicked.connect(self.importar)
        self.boton_exportar.clicked.connect(self.exportar)

        if not perfiles.listar():
            perfiles.guardar(Perfil("cliente1"))
            self._sincronizar_acciones()
        self._recargar_lista(elegir=perfiles.listar()[0])
        self.resize(1000, 900)

    # --- diálogos (se reemplazan en los tests) -------------------------------
    def _confirmar(self, texto: str) -> bool:
        return QMessageBox.question(self, "Perfilador", texto) == QMessageBox.StandardButton.Yes

    def _preguntar_descartar(self) -> str:
        """«guardar», «descartar» o «cancelar»."""
        r = QMessageBox.question(
            self, "Perfilador", "Hay cambios sin guardar. ¿Guardarlos?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel)
        return {QMessageBox.StandardButton.Save: "guardar",
                QMessageBox.StandardButton.Discard: "descartar"}.get(r, "cancelar")

    def _preguntar_reemplazo(self, nombre: str) -> str:
        """«reemplazar», «renombrar» o «cancelar»."""
        caja = QMessageBox(self)
        caja.setText(f"Ya existe un perfil «{nombre}».")
        reemplazar = caja.addButton("Reemplazar", QMessageBox.ButtonRole.DestructiveRole)
        renombrar = caja.addButton("Guardar como copia", QMessageBox.ButtonRole.AcceptRole)
        caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.exec()
        return {reemplazar: "reemplazar", renombrar: "renombrar"}.get(caja.clickedButton(),
                                                                      "cancelar")

    def _avisar(self, texto: str) -> None:
        QMessageBox.warning(self, "Perfilador", texto)

    def _pedir_ruta_exportar(self, sugerido: str) -> Path | None:
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar perfil", sugerido, "Perfil (*.json)")
        return Path(ruta) if ruta else None

    def _pedir_ruta_importar(self) -> Path | None:
        ruta, _ = QFileDialog.getOpenFileName(self, "Importar perfil", "", "Perfil (*.json)")
        return Path(ruta) if ruta else None

    # --- estado ----------------------------------------------------------------
    def sucio(self) -> bool:
        return self._guardado is not None and self.formulario.perfil() != self._guardado

    def errores_actuales(self) -> dict[str, str]:
        p = self.formulario.perfil()
        errores = perfiles.validar(p)
        if "nombre" not in errores and p.nombre != self._actual and perfiles.existe(p.nombre):
            errores["nombre"] = "Ya existe un perfil con ese nombre"
        return errores

    def _recargar_lista(self, elegir: str | None) -> None:
        self._cambiando_seleccion = True
        self.lista.clear()
        nombres = perfiles.listar()
        self.lista.addItems(nombres)
        self._cambiando_seleccion = False
        if elegir in nombres:
            self.lista.setCurrentRow(nombres.index(elegir))
        elif nombres:
            self.lista.setCurrentRow(0)
        else:
            self._actual = self._guardado = None

    def _cargar(self, nombre: str) -> None:
        try:
            p = perfiles.cargar(nombre)
        except PerfilError as e:
            self._avisar(str(e))
            return
        self._actual, self._guardado = nombre, p
        self.formulario.set_perfil(p)
        self._al_editar()

    def _al_elegir_fila(self, fila: int) -> None:
        if self._cambiando_seleccion or fila < 0:
            return
        nombre = self.lista.item(fila).text().removeprefix(MARCA)
        if nombre == self._actual:
            return
        if not self._puede_salir_del_actual():
            self._seleccionar_sin_eventos(self._actual)
            return
        self._seleccionar_sin_eventos(nombre)   # guardar() pudo recargar la lista
        self._cargar(nombre)

    def _seleccionar_sin_eventos(self, nombre: str | None) -> None:
        self._cambiando_seleccion = True
        for i in range(self.lista.count()):
            if self.lista.item(i).text().removeprefix(MARCA) == nombre:
                self.lista.setCurrentRow(i)
        self._cambiando_seleccion = False

    def _al_editar(self) -> None:
        errores = self.errores_actuales()
        self.formulario.mostrar_errores(errores)
        sucio = self.sucio()
        self.boton_guardar.setEnabled(sucio and not errores)
        for i in range(self.lista.count()):
            item = self.lista.item(i)
            nombre = item.text().removeprefix(MARCA)
            item.setText((MARCA if sucio and nombre == self._actual else "") + nombre)
        self.previa.set_perfil(self.formulario.perfil())

    def _sincronizar_acciones(self) -> None:
        acciones.sincronizar(perfiles.cargar_todos())

    # --- acciones ----------------------------------------------------------------
    def guardar(self) -> bool:
        if self.errores_actuales():
            return False
        p = self.formulario.perfil()
        try:
            if self._actual and p.nombre != self._actual:
                perfiles.renombrar(self._actual, p.nombre)
            perfiles.guardar(p)
        except PerfilError as e:
            self._avisar(str(e))
            return False
        self._sincronizar_acciones()
        self._actual, self._guardado = p.nombre, p
        self._recargar_lista(elegir=p.nombre)
        self._al_editar()
        return True

    def _puede_salir_del_actual(self) -> bool:
        if not self.sucio():
            return True
        decision = self._preguntar_descartar()
        return decision == "descartar" or (decision == "guardar" and self.guardar())

    def nuevo(self) -> None:
        if not self._puede_salir_del_actual():
            return
        p = Perfil(perfiles.nombre_libre("perfil nuevo"))
        perfiles.guardar(p)
        self._sincronizar_acciones()
        self._actual = None
        self._recargar_lista(elegir=p.nombre)

    def duplicar(self) -> None:
        if not self._actual or not self._puede_salir_del_actual():
            return
        copia = perfiles.duplicar(self._actual)
        self._sincronizar_acciones()
        self._actual = None
        self._recargar_lista(elegir=copia.nombre)

    def borrar(self) -> None:
        if not self._actual or not self._confirmar(f"¿Borrar el perfil «{self._actual}»?"):
            return
        perfiles.borrar(self._actual)
        self._sincronizar_acciones()
        self._actual = self._guardado = None
        if not perfiles.listar():
            perfiles.guardar(Perfil("cliente1"))
        self._recargar_lista(elegir=None)

    def exportar(self) -> None:
        if not self._actual:
            return
        ruta = self._pedir_ruta_exportar(f"{self._actual}.json")
        if ruta:
            try:
                perfiles.exportar(self._actual, ruta)
            except (PerfilError, OSError) as e:
                self._avisar(str(e))

    def importar(self) -> None:
        if not self._puede_salir_del_actual():
            return
        ruta = self._pedir_ruta_importar()
        if not ruta:
            return
        try:
            p = perfiles.leer_exportado(ruta)
        except PerfilError as e:
            self._avisar(str(e))
            return
        if perfiles.existe(p.nombre):
            decision = self._preguntar_reemplazo(p.nombre)
            if decision == "cancelar":
                return
            if decision == "renombrar":
                p.nombre = perfiles.nombre_libre(p.nombre)
        try:
            perfiles.guardar(p)
        except PerfilError as e:
            self._avisar(f"El perfil importado no es válido: {e.errores or e}")
            return
        self._sincronizar_acciones()
        self._actual = None
        self._recargar_lista(elegir=p.nombre)

    def closeEvent(self, e):
        if self._puede_salir_del_actual():
            e.accept()
        else:
            e.ignore()
```

- [ ] **Step 4: Ver que pasan**

Run: `timeout 120 .venv/bin/python -m pytest tests/test_gui_ventana.py -q`
Expected: `13 passed`. Si `timeout` corta la ejecución, algún camino abrió un diálogo modal real: revisa que el test reemplace los diálogos.

- [ ] **Step 5: Commit**

```bash
git add perfilador/gui/ventana.py tests/test_gui_ventana.py
git commit -m "Interfaz: ventana principal con lista, cambios sin guardar, importar y exportar

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 13: Entradas con interfaz, README y verificación final

**Files:**
- Create: `perfilador/gui/app.py`, `README.md`
- Test: `tests/test_gui_app.py`

**Interfaces:**
- Consumes: `lote.planificar/procesar`, `perfiles.listar/cargar`, `cli.SALIDA_*`, `cli.UMBRAL_PROGRESO`, `DialogoElegirPerfil`, `VentanaProgreso`, `VentanaPrincipal`, `sistema.notificar/texto_resumen`.
- Produces (lo que usa `cli.py`): `abrir_editor() -> int`, `procesar_con_gui(perfil, rutas) -> int`, `elegir_y_procesar(rutas) -> int`. Además `iniciar_con_progreso(perfil, rutas) -> (VentanaProgreso, TrabajoLote)` y `class TrabajoLote(QThread)` con atributo `resumen`.

- [ ] **Step 1: Escribir los tests**

```python
# archivo: tests/test_gui_app.py
from imagenes import foto
from perfilador.gui import app
from perfilador.perfiles import Perfil

P = Perfil("cliente1", ancho=20, alto=20)


def test_lote_pequeno_solo_notifica(tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(app.sistema, "notificar", lambda t, m: avisos.append(m))
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(3)]
    assert app.procesar_con_gui(P, rutas) == 0
    assert avisos == ["3 imágenes → cliente1"]


def test_lote_grande_con_progreso(qtbot, tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(app.sistema, "notificar", lambda t, m: avisos.append(m))
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(12)]
    ventana, trabajo = app.iniciar_con_progreso(P, rutas)
    qtbot.addWidget(ventana)
    qtbot.waitUntil(lambda: ventana.boton_cerrar.isVisible(), timeout=60000)
    trabajo.wait()
    assert trabajo.resumen.correctas == 12
    assert ventana.barra.value() == 12
    assert ventana.carpeta == tmp_path / "F" / "cliente1"
    assert avisos == ["12 imágenes → cliente1"]
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest tests/test_gui_app.py -q`
Expected: FAIL con `ImportError: cannot import name 'app'`

- [ ] **Step 3: Implementar**

```python
# archivo: perfilador/gui/app.py
"""Puntos de entrada con interfaz: editor, elegir perfil y procesar con progreso."""
import sys
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QApplication

from perfilador import lote, perfiles
from perfilador.cli import SALIDA_ERRORES, SALIDA_OK, SALIDA_USO, UMBRAL_PROGRESO
from perfilador.gui.dialogos import DialogoElegirPerfil, VentanaProgreso
from perfilador.mac import sistema


def _app() -> QApplication:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Perfilador")
    return app


def abrir_editor() -> int:
    from perfilador.gui.ventana import VentanaPrincipal
    app = _app()
    v = VentanaPrincipal()
    v.show()
    return app.exec()


class TrabajoLote(QThread):
    progreso = Signal(int, int, str)
    terminado = Signal(object)

    def __init__(self, perfil, rutas, ventana: VentanaProgreso):
        super().__init__()
        self.perfil, self.rutas, self.ventana = perfil, rutas, ventana
        self.resumen = None

    def run(self):
        self.resumen = lote.procesar(
            self.perfil, self.rutas,
            progreso=lambda h, t, r: self.progreso.emit(h, t, Path(r).name),
            cancelado=lambda: self.ventana.cancelado)
        self.terminado.emit(self.resumen)


def _codigo(resumen) -> int:
    return SALIDA_ERRORES if resumen.errores else SALIDA_OK


def iniciar_con_progreso(perfil, rutas) -> tuple[VentanaProgreso, TrabajoLote]:
    """Muestra la ventana de progreso y lanza el lote en un hilo."""
    _app()
    ventana = VentanaProgreso(f"Perfilador: {perfil.nombre}")
    trabajo = TrabajoLote(perfil, rutas, ventana)
    trabajo.progreso.connect(ventana.actualizar)

    def fin(resumen):
        texto = sistema.texto_resumen(resumen, perfil.nombre)
        ventana.terminar(texto, resumen.carpetas[0] if resumen.carpetas else None)
        sistema.notificar("Perfilador", texto)

    trabajo.terminado.connect(fin)
    ventana.show()
    trabajo.start()
    return ventana, trabajo


def procesar_con_gui(perfil, rutas: list[Path]) -> int:
    """Lotes pequeños: solo notificación. Lotes de UMBRAL_PROGRESO o más: ventana de progreso."""
    if len(lote.planificar(perfil, rutas)) < UMBRAL_PROGRESO:
        resumen = lote.procesar(perfil, rutas)
        sistema.notificar("Perfilador", sistema.texto_resumen(resumen, perfil.nombre))
        return _codigo(resumen)
    app = _app()
    ventana, trabajo = iniciar_con_progreso(perfil, rutas)
    ventana.finished.connect(app.quit)
    app.exec()
    trabajo.wait()
    return _codigo(trabajo.resumen)


def elegir_y_procesar(rutas: list[Path]) -> int:
    _app()
    dialogo = DialogoElegirPerfil(perfiles.listar())
    if not dialogo.exec() or not dialogo.elegido():
        return SALIDA_OK
    try:
        perfil = perfiles.cargar(dialogo.elegido())
    except perfiles.PerfilError as e:
        print(f"perfilador: {e}", file=sys.stderr)
        return SALIDA_USO
    return procesar_con_gui(perfil, rutas)
```

```markdown
<!-- archivo: README.md -->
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
- La Fase 2 (empaquetado `.app`, instalación de las Acciones rápidas en Finder) se hace en un Mac.
```

- [ ] **Step 4: Ver que pasan**

Run: `.venv/bin/python -m pytest tests/test_gui_app.py -q`
Expected: `2 passed`

- [ ] **Step 5: Suite completa**

Run: `timeout 600 .venv/bin/python -m pytest -q`
Expected: todos pasan (`139 passed`), sin cuelgues.

- [ ] **Step 6: Prueba manual de humo en Linux (fuera de los tests)**

```bash
export PERFILADOR_HOME=$(mktemp -d)
mkdir -p "$PERFILADOR_HOME/fotos/sub"
.venv/bin/python - <<'EOF'
import os
from pathlib import Path
from PIL import Image
d = Path(os.environ["PERFILADOR_HOME"]) / "fotos"
for i in range(3):
    Image.effect_noise((1200, 800), 60).convert("RGB").save(d / f"f{i}.jpg")
Image.new("RGB", (800, 1200), (0, 120, 200)).save(d / "sub" / "v.png")
from perfilador import perfiles
perfiles.guardar(perfiles.Perfil("cliente1", encuadre="recortar", ancho=10, alto=10,
                                 unidad="cm", dpi=300))
EOF
.venv/bin/perfilador procesar --perfil cliente1 "$PERFILADOR_HOME/fotos"
ls -R "$PERFILADOR_HOME/fotos (cliente1)"
```

Expected: 4 líneas de progreso, un resumen con `"correctas": 4` y la carpeta `fotos (cliente1)` con `f0.jpg f1.jpg f2.jpg` y `sub/v.jpg`.

- [ ] **Step 7: Commit**

```bash
git add perfilador/gui/app.py README.md tests/test_gui_app.py
git commit -m "Interfaz: editor, elegir perfil y procesar con progreso; README

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

## Cobertura de la especificación

| Spec | Tareas |
|---|---|
| §2 Perfil (campos, validación, almacenamiento, migración) | 1, 4 |
| §3 Pipeline (abrir, encuadre, transparencia, color, metadatos, guardar) | 2, 3, 5, 6 |
| §3 Lotes (salida, colisiones, paralelo, errores, cancelar) y CLI | 7, 8 |
| §4 Editor, vista previa, elegir perfil, progreso | 10, 11, 12, 13 |
| §5 Acciones rápidas, notificación | 9, 13 |
| §6 Empaquetado | Fase 2 (fuera de este plan) |
| §7 Pruebas Fase 1 | todas |
