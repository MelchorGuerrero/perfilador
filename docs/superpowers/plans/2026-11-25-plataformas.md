# Perfilador: capas Mac y Linux, y menú de Nemo — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Separar lo propio de cada sistema en `perfilador/plataforma/{mac,linux}` y dar a Linux Mint un submenú «Perfilador ▸» en el clic derecho de Nemo, con un instalador de usuario.

**Architecture:** `perfilador.plataforma.actual()` devuelve el módulo de la capa (mac o linux), que expone `NOMBRE_MENU`, `sincronizar`, `quitar`, `notificar`, `abrir_carpeta` y `ejecutable`. CLI y GUI solo hablan con `plataforma.actual()`. La capa Linux escribe archivos `.nemo_action` marcados con `X-Perfilador=1` y gestiona un único nodo submenú en `~/.config/nemo/actions-tree.json`.

**Tech Stack:** Python 3.12, PySide6, pytest + pytest-qt (offscreen), bash para el instalador.

**Spec:** `docs/superpowers/specs/2026-11-25-plataformas-design.md` (leerla entera antes de empezar).

## Global Constraints

- Repositorio: `/home/melinux/Desktop/my_proyects/Perfilador`, rama `plataformas`. Nunca hacer push ni añadir remotos.
- Tests: `cd /home/melinux/Desktop/my_proyects/Perfilador && .venv/bin/python -m pytest -q -W error`. La suite entera debe pasar al final de cada tarea.
- Los tests NUNCA escriben en `~/.local/share/nemo/actions`, `~/.config/nemo` ni `~/.local/bin` reales: `tests/conftest.py` redirige `XDG_DATA_HOME` y `XDG_CONFIG_HOME` a `tmp_path`. No borres ni toques los `melguns*.nemo_action` reales.
- Nunca lanzar ventanas en el display real `:0`; las pruebas de GUI van con `QT_QPA_PLATFORM=offscreen` (ya lo pone `conftest.py`).
- Identificadores, mensajes y comentarios en español. Cada archivo Python empieza con `# archivo: <ruta relativa>`.
- El campo del perfil se sigue llamando `mostrar_en_finder` (sin migración).
- Mensaje de commit en español, terminado con:
  ```
  Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq
  ```
- Marca de propiedad de las acciones de Nemo: línea exacta `X-Perfilador=1`. Prefijo de archivos y nodos: `perfilador-`. Nodo submenú: `uuid` `perfilador-submenu`, `user-label` `Perfilador`, icono `image-x-generic`. Copia de seguridad: `actions-tree.json.antes-de-perfilador`.

---

## Estructura de archivos

| Archivo | Responsabilidad |
|---|---|
| `perfilador/plataforma/__init__.py` | `nombre()`, `actual()`, `INTERFAZ` |
| `perfilador/plataforma/mac/{__init__,acciones,sistema}.py` | Capa Mac (movida desde `perfilador/mac/`) |
| `perfilador/plataforma/linux/arbol.py` | Submenú en `actions-tree.json` (puro: recibe la ruta) |
| `perfilador/plataforma/linux/acciones.py` | Archivos `.nemo_action`, rutas XDG, `ejecutable()` |
| `perfilador/plataforma/linux/sistema.py` | `notify-send`, `xdg-open` |
| `perfilador/plataforma/linux/__init__.py` | Interfaz de la capa Linux |
| `perfilador/lote.py` | + `texto_resumen` |
| `perfilador/cli.py` | usa `plataforma`; + `perfilador acciones instalar|quitar` |
| `perfilador/gui/{app,dialogos,ventana,formulario}.py` | usan `plataforma`; textos según `NOMBRE_MENU` |
| `empaquetado/linux/{instalar.sh,desinstalar.sh,perfilador.desktop}` | Instalación de usuario |
| `empaquetado/mac/LEEME.md` | Reservado para la Fase 2 |
| `tests/plataforma/test_mac.py` | (antes `tests/test_acciones.py`) |
| `tests/plataforma/test_linux_arbol.py`, `tests/plataforma/test_linux.py` | Capa Linux |
| `tests/test_plataforma.py`, `tests/test_instalador.py` | Selección de capa; scripts |

`tests/plataforma/` NO lleva `__init__.py` (pytest en modo *prepend*; los nombres de los módulos de test son únicos).

---

### Task 1: Capa de plataforma y capa Mac movida

Refactor sin cambio de comportamiento: la capa Mac pasa a `perfilador/plataforma/mac/`, `texto_resumen` pasa a `lote`, y todos los usuarios hablan con `plataforma.actual()`. Mientras no exista la capa Linux, `conftest.py` fuerza `PERFILADOR_PLATAFORMA=mac`.

**Files:**
- Create: `perfilador/plataforma/__init__.py`, `perfilador/plataforma/mac/__init__.py`, `tests/test_plataforma.py`
- Move: `perfilador/mac/acciones.py` → `perfilador/plataforma/mac/acciones.py`; `perfilador/mac/sistema.py` → `perfilador/plataforma/mac/sistema.py`; `tests/test_acciones.py` → `tests/plataforma/test_mac.py`
- Delete: `perfilador/mac/__init__.py` (y la carpeta `perfilador/mac/`)
- Modify: `perfilador/lote.py`, `perfilador/cli.py`, `perfilador/gui/app.py`, `perfilador/gui/dialogos.py`, `perfilador/gui/ventana.py`, `tests/conftest.py`, `tests/test_cli.py`, `tests/test_gui_app.py`, `tests/test_gui_ventana.py`, `tests/test_lote.py`

**Interfaces:**
- Produces: `perfilador.plataforma.nombre() -> str` (`"mac"`/`"linux"`), `perfilador.plataforma.actual() -> ModuleType`, `perfilador.plataforma.INTERFAZ: tuple[str, ...]`; `perfilador.lote.texto_resumen(resumen, perfil_nombre: str) -> str`; `perfilador.plataforma.mac` con `NOMBRE_MENU = "Finder"`, `sincronizar`, `quitar`, `notificar`, `abrir_carpeta`, `ejecutable`.
- Regla para quien llama: resolver SIEMPRE en el momento de usarla, `plataforma.actual().notificar(...)`, nunca guardar la función en una variable de módulo (los tests sustituyen atributos del módulo de la capa con `monkeypatch.setattr(plataforma.actual(), "notificar", ...)`).

- [ ] **Step 1: Aislar los tests (conftest)**

Sustituye la fixture `home` de `tests/conftest.py` por:

```python
@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Cada test tiene sus propias carpetas de datos, de servicios y XDG:
    nunca se tocan las del usuario."""
    h = tmp_path / "home"
    monkeypatch.setenv("PERFILADOR_HOME", str(h))
    monkeypatch.setenv("PERFILADOR_SERVICES_DIR", str(tmp_path / "Services"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg-data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    monkeypatch.setenv("PERFILADOR_PLATAFORMA", "mac")  # la Task 4 lo cambia a "linux"
    return h
```

- [ ] **Step 2: Escribir los tests que fallan**

`tests/test_plataforma.py`:

```python
# archivo: tests/test_plataforma.py
import importlib

import pytest

from perfilador import plataforma


def test_variable_fuerza_la_capa(monkeypatch):
    monkeypatch.setenv("PERFILADOR_PLATAFORMA", "mac")
    monkeypatch.setattr(plataforma.sys, "platform", "linux")
    assert plataforma.nombre() == "mac"
    assert plataforma.actual().NOMBRE_MENU == "Finder"


def test_sin_variable_segun_el_sistema(monkeypatch):
    monkeypatch.delenv("PERFILADOR_PLATAFORMA", raising=False)
    monkeypatch.setattr(plataforma.sys, "platform", "darwin")
    assert plataforma.nombre() == "mac"
    monkeypatch.setattr(plataforma.sys, "platform", "linux")
    assert plataforma.nombre() == "linux"


def test_valor_desconocido_se_ignora(monkeypatch):
    monkeypatch.setenv("PERFILADOR_PLATAFORMA", "windows")
    monkeypatch.setattr(plataforma.sys, "platform", "darwin")
    assert plataforma.nombre() == "mac"


@pytest.mark.parametrize("capa", ["mac"])
def test_la_capa_expone_la_interfaz(capa):
    modulo = importlib.import_module(f"perfilador.plataforma.{capa}")
    for nombre in plataforma.INTERFAZ:
        assert hasattr(modulo, nombre), nombre
```

Añade al final de `tests/test_lote.py`:

```python
def test_texto_resumen():
    from perfilador.lote import Resumen, texto_resumen
    r = Resumen(total=50, correctas=48, errores=[("a", "x"), ("b", "y")])
    assert texto_resumen(r, "cliente1") == "48 imágenes → cliente1 (2 errores)"
    assert texto_resumen(Resumen(total=1, correctas=1), "c") == "1 imagen → c"
    assert texto_resumen(Resumen(total=3, correctas=1, cancelado=True), "c") == \
        "1 imagen → c · cancelado"
```

- [ ] **Step 3: Ver que fallan**

Run: `.venv/bin/python -m pytest -q tests/test_plataforma.py tests/test_lote.py::test_texto_resumen`
Expected: FAIL (`ModuleNotFoundError: perfilador.plataforma` / `ImportError: texto_resumen`).

- [ ] **Step 4: Mover la capa Mac**

```bash
cd /home/melinux/Desktop/my_proyects/Perfilador
mkdir -p perfilador/plataforma/mac tests/plataforma
git mv perfilador/mac/acciones.py perfilador/plataforma/mac/acciones.py
git mv perfilador/mac/sistema.py perfilador/plataforma/mac/sistema.py
git rm -q perfilador/mac/__init__.py
rm -rf perfilador/mac
git mv tests/test_acciones.py tests/plataforma/test_mac.py
sed -i '1s|.*|# archivo: perfilador/plataforma/mac/acciones.py|' perfilador/plataforma/mac/acciones.py
sed -i '1s|.*|# archivo: perfilador/plataforma/mac/sistema.py|' perfilador/plataforma/mac/sistema.py
sed -i '1s|.*|# archivo: tests/plataforma/test_mac.py|' tests/plataforma/test_mac.py
```

- [ ] **Step 5: Crear el paquete `plataforma`**

`perfilador/plataforma/__init__.py`:

```python
# archivo: perfilador/plataforma/__init__.py
"""Integración con el sistema operativo: menú de clic derecho y notificaciones.

`actual()` devuelve la capa del sistema en uso (`mac`: Finder; `linux`: Nemo). Todas
exponen los nombres de INTERFAZ. PERFILADOR_PLATAFORMA=mac|linux la fuerza (tests).
"""
import importlib
import os
import sys
from types import ModuleType

PLATAFORMAS = ("mac", "linux")
INTERFAZ = ("NOMBRE_MENU", "sincronizar", "quitar", "notificar", "abrir_carpeta",
            "ejecutable")


def nombre() -> str:
    forzada = os.environ.get("PERFILADOR_PLATAFORMA")
    if forzada in PLATAFORMAS:
        return forzada
    return "mac" if sys.platform == "darwin" else "linux"


def actual() -> ModuleType:
    return importlib.import_module(f"perfilador.plataforma.{nombre()}")
```

`perfilador/plataforma/mac/__init__.py`:

```python
# archivo: perfilador/plataforma/mac/__init__.py
"""macOS: Acciones rápidas de Finder y notificaciones con osascript."""
from perfilador.plataforma.mac.acciones import ejecutable, quitar, sincronizar
from perfilador.plataforma.mac.sistema import abrir_carpeta, notificar

NOMBRE_MENU = "Finder"

__all__ = ["NOMBRE_MENU", "sincronizar", "quitar", "notificar", "abrir_carpeta",
           "ejecutable"]
```

- [ ] **Step 6: `texto_resumen` a `lote`; `sistema` de Mac solo con lo suyo**

Borra `texto_resumen` de `perfilador/plataforma/mac/sistema.py` y añádela, idéntica, al final de `perfilador/lote.py`:

```python
def texto_resumen(resumen: Resumen, perfil_nombre: str) -> str:
    """«48 imágenes → cliente1 (2 errores)»: aviso final, igual en todos los sistemas."""
    n_ok = resumen.correctas
    texto = f"{n_ok} {'imagen' if n_ok == 1 else 'imágenes'} → {perfil_nombre}"
    if resumen.errores:
        n = len(resumen.errores)
        texto += f" ({n} error{'es' if n != 1 else ''})"
    if resumen.cancelado:
        texto += " · cancelado"
    return texto
```

En `perfilador/plataforma/mac/sistema.py`, `abrir_carpeta` pasa a usar siempre `open` (esta capa solo se usa en macOS):

```python
def abrir_carpeta(ruta: Path) -> None:
    try:
        subprocess.Popen(["open", str(ruta)])
    except (OSError, subprocess.SubprocessError):
        pass
```

y su docstring de módulo queda `"""macOS: notificaciones con osascript y abrir carpetas con open."""`.

- [ ] **Step 7: Usuarios de la capa**

`perfilador/cli.py`, dentro de `_cargar_perfil.fallo`, sustituye las dos líneas del import y la llamada por:

```python
        if avisar:
            from perfilador import plataforma
            plataforma.actual().notificar("Perfilador", mensaje)
```

y el docstring de `_cargar_perfil` dice «(Finder y Nemo no muestran stderr)».

`perfilador/gui/app.py`:
- borra `from perfilador.mac import sistema`;
- `from perfilador import cli, lote, perfiles` → `from perfilador import cli, lote, perfiles, plataforma`;
- en `iniciar_con_progreso.fin`:
  ```python
      def fin(resumen):
          texto = lote.texto_resumen(resumen, perfil.nombre)
          ventana.terminar(texto, resumen.carpetas[0] if resumen.carpetas else None)
          plataforma.actual().notificar("Perfilador", texto)
  ```
- en `procesar_con_gui`:
  ```python
          plataforma.actual().notificar("Perfilador",
                                        lote.texto_resumen(resumen, perfil.nombre))
  ```

`perfilador/gui/dialogos.py`, método `_abrir`:

```python
    def _abrir(self):
        from perfilador import plataforma
        if self.carpeta:
            plataforma.actual().abrir_carpeta(self.carpeta)
```

`perfilador/gui/ventana.py`:
- borra `from perfilador.mac import acciones`; `from perfilador import color, perfiles` → `from perfilador import color, perfiles, plataforma`;
- el menú (líneas ~64-66) pasa a:
  ```python
          capa = plataforma.actual()
          menu = self.menuBar().addMenu(capa.NOMBRE_MENU)
          menu.addAction(f"Reinstalar acciones de {capa.NOMBRE_MENU}",
                         self._sincronizar_acciones)
          menu.addAction(f"Quitar acciones de {capa.NOMBRE_MENU}", self._quitar_acciones)
  ```
- `_sincronizar_acciones` y el nuevo `_quitar_acciones`:
  ```python
      def _sincronizar_acciones(self) -> None:
          capa = plataforma.actual()
          try:
              capa.sincronizar(perfiles.cargar_todos())
          except OSError as e:
              self._avisar(f"No se pudieron actualizar las acciones de {capa.NOMBRE_MENU}: {e}")

      def _quitar_acciones(self) -> None:
          capa = plataforma.actual()
          try:
              capa.quitar()
          except OSError as e:
              self._avisar(f"No se pudieron quitar las acciones de {capa.NOMBRE_MENU}: {e}")
  ```

- [ ] **Step 8: Adaptar los tests existentes**

```bash
cd /home/melinux/Desktop/my_proyects/Perfilador
sed -i 's|app\.sistema, "notificar"|app.plataforma.actual(), "notificar"|' tests/test_gui_app.py
sed -i 's|from perfilador.mac import sistema|from perfilador import plataforma|; s|monkeypatch.setattr(sistema, "notificar"|monkeypatch.setattr(plataforma.actual(), "notificar"|' tests/test_cli.py
sed -i 's|monkeypatch.setattr(modulo.acciones, "sincronizar", roto)|monkeypatch.setattr(modulo.plataforma.actual(), "sincronizar", roto)|' tests/test_gui_ventana.py
grep -rn "perfilador.mac\|app.sistema\|modulo.acciones" tests perfilador   # debe salir vacío
```

En `tests/plataforma/test_mac.py`:
- `from perfilador.mac import acciones, sistema` → `from perfilador.plataforma.mac import acciones, sistema`;
- borra `from perfilador.lote import Resumen` y la función `test_texto_resumen` (ya está en `test_lote.py`).

Añade a `tests/test_gui_ventana.py` (usa la fixture `ventana` existente):

```python
def test_quitar_acciones_oserror_avisa(ventana, monkeypatch):
    from perfilador import plataforma
    avisos = []
    monkeypatch.setattr(ventana, "_avisar", avisos.append)

    def roto():
        raise OSError("sin permiso")

    monkeypatch.setattr(plataforma.actual(), "quitar", roto)
    ventana._quitar_acciones()
    assert len(avisos) == 1 and "sin permiso" in avisos[0]
```

- [ ] **Step 9: Ver que todo pasa**

Run: `.venv/bin/python -m pytest -q -W error`
Expected: todo PASS (los 218 anteriores, con `test_texto_resumen` movido, más los nuevos).

- [ ] **Step 10: Commit**

```bash
git add -A perfilador tests
git commit -m "Capa de plataforma: la integración de Mac pasa a perfilador/plataforma/mac

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 2: Linux — submenú en `actions-tree.json`

Módulo puro: recibe la ruta del JSON, no sabe nada de XDG ni de perfiles.

**Files:**
- Create: `perfilador/plataforma/linux/__init__.py` (vacío salvo cabecera y docstring en esta tarea), `perfilador/plataforma/linux/arbol.py`
- Test: `tests/plataforma/test_linux_arbol.py`

**Interfaces:**
- Produces (`perfilador.plataforma.linux.arbol`): constantes `PREFIJO = "perfilador-"`, `UUID_SUBMENU = "perfilador-submenu"`, `ETIQUETA = "Perfilador"`, `ICONO = "image-x-generic"`, `SUFIJO_COPIA = ".antes-de-perfilador"`; `submenu(archivos: list[str]) -> dict`; `leer(ruta: Path) -> dict | None`; `actualizar(ruta: Path, archivos: list[str]) -> bool`; `limpiar(ruta: Path) -> None`.

- [ ] **Step 1: Escribir los tests que fallan**

`tests/plataforma/test_linux_arbol.py`:

```python
# archivo: tests/plataforma/test_linux_arbol.py
import json

from perfilador.plataforma.linux import arbol

A = "perfilador-a.nemo_action"
E = "perfilador-elegir.nemo_action"


def _valida_como_nemo(nodos):
    """Mismas reglas que nemo_action_layout_editor.py (validate_node)."""
    for n in nodos:
        assert isinstance(n["uuid"], str) and n["uuid"]
        assert n["type"] in ("action", "submenu", "separator")
        assert n.get("user-label") is None or (isinstance(n["user-label"], str)
                                               and n["user-label"])
        if n["type"] == "submenu":
            assert isinstance(n["children"], list)
            _valida_como_nemo(n["children"])


def _leer(ruta):
    return json.loads(ruta.read_text(encoding="utf-8"))


def _ajeno(uuid, tipo="action"):
    return {"uuid": uuid, "type": tipo, "user-label": None, "user-icon": None,
            "accelerator": None}


def test_submenu_tiene_la_forma_de_nemo():
    nodo = arbol.submenu([A, E])
    assert nodo["uuid"] == "perfilador-submenu"
    assert nodo["type"] == "submenu" and nodo["user-label"] == "Perfilador"
    assert nodo["user-icon"] == "image-x-generic"
    assert [c["uuid"] for c in nodo["children"]] == [A, E]
    _valida_como_nemo([nodo])


def test_sin_archivo_lo_crea(tmp_path):
    ruta = tmp_path / "nemo" / "actions-tree.json"
    assert arbol.actualizar(ruta, [A, E]) is True
    assert _leer(ruta) == {"toplevel": [arbol.submenu([A, E])]}
    assert not ruta.with_name("actions-tree.json.antes-de-perfilador").exists()
    assert not ruta.with_name("actions-tree.json.tmp").exists()


def test_sin_archivo_y_sin_acciones_no_crea_nada(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    assert arbol.actualizar(ruta, []) is True
    assert not ruta.exists()


def test_recrear_el_propio_no_hace_copia(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    arbol.actualizar(ruta, [A, E])
    arbol.actualizar(ruta, [E])
    assert _leer(ruta) == {"toplevel": [arbol.submenu([E])]}
    assert not ruta.with_name("actions-tree.json.antes-de-perfilador").exists()


def test_conserva_lo_ajeno_y_hace_copia(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    original = {"version": 2, "toplevel": [_ajeno("melguns.nemo_action"),
                                            _ajeno("separator", "separator")]}
    texto = json.dumps(original)
    ruta.write_text(texto, encoding="utf-8")
    assert arbol.actualizar(ruta, [A, E]) is True
    datos = _leer(ruta)
    assert datos["version"] == 2
    assert datos["toplevel"][:2] == original["toplevel"]
    assert datos["toplevel"][2] == arbol.submenu([A, E])
    _valida_como_nemo(datos["toplevel"])
    copia = ruta.with_name("actions-tree.json.antes-de-perfilador")
    assert copia.read_text(encoding="utf-8") == texto
    arbol.actualizar(ruta, [E])
    assert copia.read_text(encoding="utf-8") == texto   # la copia no se pisa


def test_respeta_donde_lo_movio_el_usuario(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    viejo = arbol.submenu(["perfilador-viejo.nemo_action"])
    mis_cosas = {"uuid": "Mis cosas", "type": "submenu", "user-label": "Mis cosas",
                 "user-icon": None, "accelerator": None,
                 "children": [_ajeno("x.nemo_action"), viejo, _ajeno("y.nemo_action")]}
    ruta.write_text(json.dumps({"toplevel": [_ajeno("perfilador-suelta.nemo_action"),
                                             mis_cosas]}), encoding="utf-8")
    arbol.actualizar(ruta, [A, E])
    datos = _leer(ruta)
    assert len(datos["toplevel"]) == 1          # la suelta propia desaparece
    hijos = datos["toplevel"][0]["children"]
    assert [h["uuid"] for h in hijos] == ["x.nemo_action", "perfilador-submenu",
                                          "y.nemo_action"]
    assert hijos[1] == arbol.submenu([A, E])


def test_sin_acciones_quita_el_submenu(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    ruta.write_text(json.dumps({"toplevel": [_ajeno("m.nemo_action"),
                                             arbol.submenu([A])]}), encoding="utf-8")
    arbol.actualizar(ruta, [])
    assert _leer(ruta) == {"toplevel": [_ajeno("m.nemo_action")]}


def test_json_danado_no_se_toca(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    for texto in ("{roto", "[]", '{"toplevel": 3}', '{"otra": []}'):
        ruta.write_text(texto, encoding="utf-8")
        assert arbol.actualizar(ruta, [A]) is False
        assert ruta.read_text(encoding="utf-8") == texto
        arbol.limpiar(ruta)
        assert ruta.read_text(encoding="utf-8") == texto
    assert not ruta.with_name("actions-tree.json.antes-de-perfilador").exists()


def test_limpiar_borra_el_archivo_si_solo_era_nuestro(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    arbol.actualizar(ruta, [A, E])
    arbol.limpiar(ruta)
    assert not ruta.exists()


def test_limpiar_conserva_lo_ajeno(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    ruta.write_text(json.dumps({"toplevel": [_ajeno("m.nemo_action")], "x": 1}),
                    encoding="utf-8")
    arbol.actualizar(ruta, [A])
    arbol.limpiar(ruta)
    assert _leer(ruta) == {"toplevel": [_ajeno("m.nemo_action")], "x": 1}


def test_limpiar_sin_cambios_no_reescribe(tmp_path):
    ruta = tmp_path / "actions-tree.json"
    texto = '{"toplevel":[{"uuid":"m.nemo_action","type":"action"}]}'
    ruta.write_text(texto, encoding="utf-8")
    arbol.limpiar(ruta)
    assert ruta.read_text(encoding="utf-8") == texto


def test_limpiar_sin_archivo(tmp_path):
    arbol.limpiar(tmp_path / "no-existe.json")
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest -q tests/plataforma/test_linux_arbol.py`
Expected: FAIL con `ModuleNotFoundError: No module named 'perfilador.plataforma.linux'`.

- [ ] **Step 3: Implementar**

`perfilador/plataforma/linux/__init__.py` (en esta tarea solo esto; la Task 3 lo completa):

```python
# archivo: perfilador/plataforma/linux/__init__.py
"""Linux (Nemo, Linux Mint/Cinnamon): acciones .nemo_action y notify-send."""
```

`perfilador/plataforma/linux/arbol.py`:

```python
# archivo: perfilador/plataforma/linux/arbol.py
"""Submenú «Perfilador» dentro del diseño del menú de Nemo (actions-tree.json).

Nemo muestra al final del menú, sueltas, las acciones que el JSON no menciona; si el
JSON está dañado, las muestra todas sueltas. Por eso basta con gestionar un único nodo
propio y dejar el resto del archivo tal cual.
"""
import json
import shutil
from pathlib import Path

PREFIJO = "perfilador-"
UUID_SUBMENU = "perfilador-submenu"
ETIQUETA = "Perfilador"
ICONO = "image-x-generic"
SUFIJO_COPIA = ".antes-de-perfilador"


def _accion(uuid: str) -> dict:
    return {"uuid": uuid, "type": "action", "user-label": None, "user-icon": None,
            "accelerator": None}


def submenu(archivos: list[str]) -> dict:
    """Nodo submenú con una acción por archivo .nemo_action, en ese orden."""
    return {"uuid": UUID_SUBMENU, "type": "submenu", "user-label": ETIQUETA,
            "user-icon": ICONO, "accelerator": None,
            "children": [_accion(a) for a in archivos]}


def _es_propio(nodo) -> bool:
    return (isinstance(nodo, dict) and isinstance(nodo.get("uuid"), str)
            and nodo["uuid"].startswith(PREFIJO))


def _quitar_propios(nodos: list) -> tuple[list, int] | None:
    """Quita en sitio los nodos perfilador-* a cualquier profundidad. Devuelve
    (lista, posición) donde estaba el submenú propio, o None si no estaba."""
    sitio = None
    i = 0
    while i < len(nodos):
        nodo = nodos[i]
        if _es_propio(nodo):
            if nodo["uuid"] == UUID_SUBMENU and sitio is None:
                sitio = (nodos, i)
            del nodos[i]
            continue
        if isinstance(nodo, dict) and isinstance(nodo.get("children"), list):
            interior = _quitar_propios(nodo["children"])
            if sitio is None:
                sitio = interior
        i += 1
    return sitio


def leer(ruta: Path) -> dict | None:
    """{} si no existe; None si está dañado (o no se puede leer); si no, su contenido."""
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None
    if not isinstance(datos, dict) or not isinstance(datos.get("toplevel"), list):
        return None
    return datos


def _escribir(ruta: Path, datos: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_name(ruta.name + ".tmp")
    tmp.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    tmp.replace(ruta)


def _tiene_ajeno(datos: dict) -> bool:
    copia = json.loads(json.dumps(datos))
    _quitar_propios(copia["toplevel"])
    return copia != {"toplevel": []}


def actualizar(ruta: Path, archivos: list[str]) -> bool:
    """Deja el submenú propio con `archivos` (nombres .nemo_action, en orden), en el
    sitio donde estaba o al final. Sin archivos, solo quita lo propio.
    Devuelve False, sin tocar nada, si el JSON existente está dañado."""
    datos = leer(ruta)
    if datos is None:
        return False
    if not datos:
        if not archivos:
            return True
        datos = {"toplevel": []}
    else:
        copia = ruta.with_name(ruta.name + SUFIJO_COPIA)
        if not copia.exists() and _tiene_ajeno(datos):
            shutil.copy2(ruta, copia)
    sitio = _quitar_propios(datos["toplevel"])
    if archivos:
        lista, i = sitio if sitio is not None else (datos["toplevel"],
                                                    len(datos["toplevel"]))
        lista.insert(i, submenu(archivos))
    _escribir(ruta, datos)
    return True


def limpiar(ruta: Path) -> None:
    """Quita lo propio. Si solo queda {"toplevel": []}, borra el archivo (para Nemo es
    lo mismo que no tenerlo). Un JSON dañado o ausente no se toca."""
    datos = leer(ruta)
    if not datos:
        return
    antes = json.dumps(datos)
    _quitar_propios(datos["toplevel"])
    if datos == {"toplevel": []}:
        ruta.unlink()
    elif json.dumps(datos) != antes:
        _escribir(ruta, datos)
```

- [ ] **Step 4: Ver que pasan**

Run: `.venv/bin/python -m pytest -q tests/plataforma/test_linux_arbol.py` → PASS.
Run: `.venv/bin/python -m pytest -q -W error` → todo PASS.

- [ ] **Step 5: Commit**

```bash
git add perfilador/plataforma/linux tests/plataforma/test_linux_arbol.py
git commit -m "Linux: submenú Perfilador en actions-tree.json de Nemo

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 3: Linux — acciones `.nemo_action`, sistema e interfaz de la capa

**Files:**
- Create: `perfilador/plataforma/linux/acciones.py`, `perfilador/plataforma/linux/sistema.py`
- Modify: `perfilador/plataforma/linux/__init__.py`, `tests/test_plataforma.py` (parametrize `["mac", "linux"]`)
- Test: `tests/plataforma/test_linux.py`

**Interfaces:**
- Consumes: `arbol.PREFIJO`, `arbol.ICONO`, `arbol.actualizar(ruta, archivos) -> bool`, `arbol.limpiar(ruta)` (Task 2); `perfilador.imagen.EXT_IMAGEN: set[str]` (extensiones con punto, ya existe).
- Produces (`perfilador.plataforma.linux.acciones`): `MARCA = "X-Perfilador=1"`, `ARCHIVO_ELEGIR = "perfilador-elegir.nemo_action"`, `EXTENSIONES: str`, `dir_acciones() -> Path`, `archivo_arbol() -> Path`, `ejecutable() -> str`, `comando(nombre_perfil: str | None) -> str` (valor de `Exec=`), `nombres_archivo(nombres: list[str]) -> dict[str, str]`, `sincronizar(perfiles) -> list[Path]`, `quitar() -> None`. (`perfilador.plataforma.linux.sistema`): `notificar(titulo, mensaje) -> None`, `abrir_carpeta(ruta) -> None`. (`perfilador.plataforma.linux`): `NOMBRE_MENU = "Nemo"` + los cinco nombres de INTERFAZ.

Cómo lee Nemo una acción (verificado en `nemo-action.c`; ver spec §4): `Exec` se lee con `g_key_file_get_string` (escapes `\\ \n \t \r \s`), luego se sustituyen `%%` → `%` y `%F` → rutas entre comillas dobles (`Quote=double`), y se ejecuta con `g_spawn_command_line_async` (troceado tipo shell, sin shell). Los tests simulan exactamente eso; si `/usr/bin/python3` tiene `gi`, un test extra lo comprueba con GLib de verdad.

- [ ] **Step 1: Escribir los tests que fallan**

`tests/plataforma/test_linux.py`:

```python
# archivo: tests/plataforma/test_linux.py
import hashlib
import json
import re
import shlex
import subprocess
from pathlib import Path

import pytest

from perfilador.perfiles import Perfil
from perfilador.plataforma.linux import acciones, sistema

EXE = "/opt/mi perfilador/bin/perfilador"


@pytest.fixture(autouse=True)
def exe(monkeypatch):
    monkeypatch.setenv("PERFILADOR_EXEC", EXE)


@pytest.fixture
def carpeta(tmp_path):
    return tmp_path / "xdg-data" / "nemo" / "actions"


def _leer(p: Path) -> dict[str, str]:
    lineas = p.read_text(encoding="utf-8").splitlines()
    assert lineas[0] == "[Nemo Action]"
    return dict(linea.split("=", 1) for linea in lineas[1:] if linea)


_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "s": " ", "\\": "\\"}


def _como_glib(valor: str) -> str:
    """Lo que devuelve g_key_file_get_string."""
    return re.sub(r"\\(.)", lambda m: _ESCAPES.get(m.group(1), m.group(0)), valor)


def _expandir(valor: str, rutas: list[str]) -> str:
    """Sustitución de tokens de Nemo con Quote=double (solo %% y %F)."""
    def sub(m):
        if m.group(1) == "%":
            return "%"
        if m.group(1) == "F":
            return " ".join('"' + r.replace("\\", "\\\\").replace('"', '\\"') + '"'
                            for r in rutas)
        return m.group(0)
    return re.sub(r"%(.)", sub, valor)


def _argv(p: Path, rutas: list[str]) -> list[str]:
    return shlex.split(_expandir(_como_glib(_leer(p)["Exec"]), rutas))


def _h(nombre: str) -> str:
    return hashlib.sha1(nombre.encode("utf-8")).hexdigest()[:6]


def test_carpetas_respetan_xdg(tmp_path):
    assert acciones.dir_acciones() == tmp_path / "xdg-data" / "nemo" / "actions"
    assert acciones.archivo_arbol() == tmp_path / "xdg-config" / "nemo" / "actions-tree.json"


def test_carpetas_por_defecto(monkeypatch, tmp_path):
    monkeypatch.delenv("XDG_DATA_HOME")
    monkeypatch.setenv("XDG_CONFIG_HOME", "relativa/no/vale")
    monkeypatch.setenv("HOME", str(tmp_path / "h"))
    assert acciones.dir_acciones() == tmp_path / "h" / ".local" / "share" / "nemo" / "actions"
    assert acciones.archivo_arbol() == tmp_path / "h" / ".config" / "nemo" / "actions-tree.json"


def test_sincronizar_escribe_acciones(carpeta):
    escritas = acciones.sincronizar([Perfil("cliente1"),
                                     Perfil("oculto", mostrar_en_finder=False)])
    assert [p.name for p in escritas] == ["perfilador-cliente1.nemo_action",
                                          "perfilador-elegir.nemo_action"]
    datos = _leer(carpeta / "perfilador-cliente1.nemo_action")
    assert datos["Name"] == "cliente1"
    assert datos["Comment"] == "Transformar con el perfil cliente1"
    assert datos["Active"] == "true" and datos["Selection"] == "notnone"
    assert datos["Quote"] == "double" and datos["Icon-Name"] == "image-x-generic"
    assert datos["X-Perfilador"] == "1"
    assert datos["Extensions"] == acciones.EXTENSIONES
    assert acciones.EXTENSIONES.startswith("dir;") and ";.jpg;" in acciones.EXTENSIONES
    assert acciones.EXTENSIONES.endswith(";")
    assert _argv(carpeta / "perfilador-cliente1.nemo_action", ["/a b/x.jpg"]) == [
        EXE, "procesar", "--gui", "--perfil=cliente1", "/a b/x.jpg"]


def test_accion_elegir(carpeta):
    acciones.sincronizar([])
    p = carpeta / "perfilador-elegir.nemo_action"
    assert _leer(p)["Name"] == "Elegir…"
    assert _argv(p, ["/x/1.jpg", "/x/2.jpg"]) == [EXE, "elegir", "/x/1.jpg", "/x/2.jpg"]


def test_sincronizar_actualiza_el_submenu(tmp_path):
    acciones.sincronizar([Perfil("b"), Perfil("A")])
    datos = json.loads((tmp_path / "xdg-config" / "nemo" / "actions-tree.json").read_text())
    hijos = [h["uuid"] for h in datos["toplevel"][0]["children"]]
    assert hijos == ["perfilador-a.nemo_action", "perfilador-b.nemo_action",
                     "perfilador-elegir.nemo_action"]


NOMBRES_RAROS = ["cliente 1", "o'brien", 'dice "hola"', "50% off", "$HOME", "a`b`",
                 "-web", "ñandú"]


@pytest.mark.parametrize("nombre", NOMBRES_RAROS)
def test_nombres_raros_ida_y_vuelta(carpeta, nombre):
    acciones.sincronizar([Perfil(nombre)])
    p = carpeta / acciones.nombres_archivo([nombre])[nombre]
    assert f"--perfil={nombre}" in _argv(p, ["/x.jpg"])
    assert _expandir(_como_glib(_leer(p)["Name"]), []) == nombre


_GLIB = r'''
import json, re, sys
from gi.repository import GLib
kf = GLib.KeyFile()
kf.load_from_file(sys.argv[1], GLib.KeyFileFlags.NONE)
rutas = sys.argv[2:]
def sub(m):
    if m.group(1) == "%": return "%"
    if m.group(1) == "F":
        return " ".join('"' + r.replace("\\", "\\\\").replace('"', '\\"') + '"' for r in rutas)
    return m.group(0)
ok, argv = GLib.shell_parse_argv(re.sub(r"%(.)", sub, kf.get_string("Nemo Action", "Exec")))
print(json.dumps({"argv": argv, "name": kf.get_string("Nemo Action", "Name")}))
'''


def _hay_glib() -> bool:
    try:
        return subprocess.run(["/usr/bin/python3", "-I", "-c", "from gi.repository import GLib"],
                              capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


@pytest.mark.skipif(not _hay_glib(), reason="sin python3-gi en /usr/bin/python3")
@pytest.mark.parametrize("nombre", NOMBRES_RAROS)
def test_exec_con_glib_de_verdad(carpeta, nombre):
    acciones.sincronizar([Perfil(nombre)])
    p = carpeta / acciones.nombres_archivo([nombre])[nombre]
    ruta = '/tmp/con espacio/y "comillas".jpg'
    r = subprocess.run(["/usr/bin/python3", "-I", "-c", _GLIB, str(p), ruta],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    salida = json.loads(r.stdout)
    assert salida["argv"] == [EXE, "procesar", "--gui", f"--perfil={nombre}", ruta]
    assert salida["name"].replace("%%", "%") == nombre


def test_nombres_archivo():
    nombres = ["Cliente 1", "cliente-1", "web", "Ñandú", "elegir", "!!!"]
    r = acciones.nombres_archivo(nombres)
    assert r["web"] == "perfilador-web.nemo_action"
    assert r["Ñandú"] == "perfilador-and.nemo_action"
    assert r["Cliente 1"] == f"perfilador-cliente-1-{_h('Cliente 1')}.nemo_action"
    assert r["cliente-1"] == f"perfilador-cliente-1-{_h('cliente-1')}.nemo_action"
    assert r["elegir"] == f"perfilador-elegir-{_h('elegir')}.nemo_action"
    assert r["!!!"] == f"perfilador-{_h('!!!')}.nemo_action"
    assert len(set(r.values())) == len(nombres)


def test_sobrantes_se_borran(carpeta):
    acciones.sincronizar([Perfil("a"), Perfil("b")])
    acciones.sincronizar([Perfil("b")])
    assert sorted(p.name for p in carpeta.iterdir()) == [
        "perfilador-b.nemo_action", "perfilador-elegir.nemo_action"]


def test_ajenas_sobreviven(carpeta):
    carpeta.mkdir(parents=True)
    melguns = carpeta / "melguns.nemo_action"
    melguns.write_text("[Nemo Action]\nName=MelGuns\n", encoding="utf-8")
    homonima = carpeta / "perfilador-cliente1.nemo_action"
    homonima.write_text("[Nemo Action]\nName=De otro\n", encoding="utf-8")
    escritas = acciones.sincronizar([Perfil("cliente1")])
    assert [p.name for p in escritas] == ["perfilador-elegir.nemo_action"]
    assert homonima.read_text(encoding="utf-8") == "[Nemo Action]\nName=De otro\n"
    acciones.quitar()
    assert melguns.exists() and homonima.exists()
    assert not (carpeta / "perfilador-elegir.nemo_action").exists()


def test_enlace_simbolico_no_se_sigue(carpeta, tmp_path):
    carpeta.mkdir(parents=True)
    destino = tmp_path / "destino.nemo_action"
    destino.write_text("[Nemo Action]\nX-Perfilador=1\n", encoding="utf-8")
    enlace = carpeta / "perfilador-z.nemo_action"
    enlace.symlink_to(destino)
    acciones.sincronizar([Perfil("a")])
    acciones.quitar()
    assert enlace.is_symlink() and destino.exists()


def test_quitar_lo_deja_todo_limpio(carpeta, tmp_path):
    acciones.sincronizar([Perfil("a")])
    acciones.quitar()
    assert list(carpeta.iterdir()) == []
    assert not (tmp_path / "xdg-config" / "nemo" / "actions-tree.json").exists()


def test_quitar_sin_nada_instalado():
    acciones.quitar()


def test_json_danado_avisa_y_las_acciones_se_escriben(carpeta, tmp_path, capsys):
    arbol_json = tmp_path / "xdg-config" / "nemo" / "actions-tree.json"
    arbol_json.parent.mkdir(parents=True)
    arbol_json.write_text("{roto", encoding="utf-8")
    assert len(acciones.sincronizar([Perfil("a")])) == 2
    assert "no es válido" in capsys.readouterr().err
    assert arbol_json.read_text(encoding="utf-8") == "{roto"


def test_ejecutable_orden(monkeypatch, tmp_path):
    monkeypatch.delenv("PERFILADOR_EXEC")
    casa = tmp_path / "h"
    monkeypatch.setenv("HOME", str(casa))
    venv_bin = tmp_path / "venv" / "bin"
    venv_bin.mkdir(parents=True)
    monkeypatch.setattr(acciones.sys, "executable", str(venv_bin / "python"))
    monkeypatch.setattr(acciones.shutil, "which", lambda n: None)
    instalado = casa / ".local" / "bin" / "perfilador"
    assert acciones.ejecutable() == str(instalado)           # último recurso
    monkeypatch.setattr(acciones.shutil, "which", lambda n: "/usr/bin/perfilador")
    assert acciones.ejecutable() == "/usr/bin/perfilador"
    (venv_bin / "perfilador").write_text("")
    assert acciones.ejecutable() == str(venv_bin / "perfilador")
    instalado.parent.mkdir(parents=True)
    instalado.write_text("")
    assert acciones.ejecutable() == str(instalado)
    monkeypatch.setenv("PERFILADOR_EXEC", "/otro")
    assert acciones.ejecutable() == "/otro"


def test_notificar_usa_notify_send(monkeypatch):
    llamadas = []
    monkeypatch.setattr(sistema.subprocess, "run",
                        lambda args, **k: llamadas.append((args, k)))
    sistema.notificar("Perfilador", "-3 imágenes")
    assert llamadas[0][0] == ["notify-send", "-a", "Perfilador", "--", "Perfilador",
                              "-3 imágenes"]
    assert llamadas[0][1]["timeout"] == 5


def test_notificar_tolera_fallos(monkeypatch):
    for exc in (FileNotFoundError(), subprocess.TimeoutExpired("notify-send", 5)):
        def falla(*a, _e=exc, **k):
            raise _e
        monkeypatch.setattr(sistema.subprocess, "run", falla)
        sistema.notificar("t", "m")


def test_abrir_carpeta_usa_xdg_open_y_tolera_fallos(monkeypatch, tmp_path):
    llamadas = []
    monkeypatch.setattr(sistema.subprocess, "Popen", lambda args, **k: llamadas.append(args))
    sistema.abrir_carpeta(tmp_path)
    assert llamadas == [["xdg-open", str(tmp_path)]]

    def falla(*a, **k):
        raise FileNotFoundError()
    monkeypatch.setattr(sistema.subprocess, "Popen", falla)
    sistema.abrir_carpeta(tmp_path)
```

En `tests/test_plataforma.py` cambia `@pytest.mark.parametrize("capa", ["mac"])` por `@pytest.mark.parametrize("capa", ["mac", "linux"])` y añade:

```python
def test_nombre_menu_de_cada_capa():
    assert importlib.import_module("perfilador.plataforma.mac").NOMBRE_MENU == "Finder"
    assert importlib.import_module("perfilador.plataforma.linux").NOMBRE_MENU == "Nemo"
```

- [ ] **Step 2: Ver que fallan**

Run: `.venv/bin/python -m pytest -q tests/plataforma/test_linux.py tests/test_plataforma.py`
Expected: FAIL (`ImportError: cannot import name 'acciones'` …).

- [ ] **Step 3: Implementar `sistema.py`**

```python
# archivo: perfilador/plataforma/linux/sistema.py
"""Linux: notificaciones con notify-send y abrir carpetas con xdg-open."""
import subprocess
from pathlib import Path


def notificar(titulo: str, mensaje: str) -> None:
    """Notificación del escritorio. Si falla, no pasa nada."""
    try:
        subprocess.run(["notify-send", "-a", "Perfilador", "--", titulo, mensaje],
                       check=False, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


def abrir_carpeta(ruta: Path) -> None:
    try:
        subprocess.Popen(["xdg-open", str(ruta)])
    except (OSError, subprocess.SubprocessError):
        pass
```

- [ ] **Step 4: Implementar `acciones.py`**

```python
# archivo: perfilador/plataforma/linux/acciones.py
"""Acciones de Nemo (.nemo_action) generadas a partir de los perfiles.

Cada perfil con `mostrar_en_finder` produce «perfilador-<id>.nemo_action»; además está
«perfilador-elegir.nemo_action». Todas van dentro del submenú «Perfilador» (arbol.py).
Solo se tocan archivos con la línea X-Perfilador=1: los demás (MelGuns, sistema) son
ajenos y no se modifican nunca.
"""
import hashlib
import os
import re
import shlex
import shutil
import sys
from collections import Counter
from pathlib import Path

from perfilador.imagen import EXT_IMAGEN
from perfilador.plataforma.linux import arbol

MARCA = "X-Perfilador=1"
ARCHIVO_ELEGIR = f"{arbol.PREFIJO}elegir.nemo_action"
# Nemo compara cada entrada como sufijo del nombre (sin mayúsculas): llevan el punto.
EXTENSIONES = "dir;" + "".join(f"{e};" for e in sorted(EXT_IMAGEN))


def _xdg(variable: str, defecto: str) -> Path:
    valor = os.environ.get(variable)
    if valor and os.path.isabs(valor):
        return Path(valor)
    return Path.home() / defecto


def dir_acciones() -> Path:
    return _xdg("XDG_DATA_HOME", ".local/share") / "nemo" / "actions"


def archivo_arbol() -> Path:
    return _xdg("XDG_CONFIG_HOME", ".config") / "nemo" / "actions-tree.json"


def ejecutable() -> str:
    """Programa que lanzan las acciones: PERFILADOR_EXEC, el instalado por instalar.sh,
    el del entorno en uso, el del PATH y, si no hay ninguno, la ruta de instalación."""
    env = os.environ.get("PERFILADOR_EXEC")
    if env:
        return env
    instalado = Path.home() / ".local" / "bin" / "perfilador"
    if instalado.exists():
        return str(instalado)
    junto = Path(sys.executable).parent / "perfilador"
    if junto.exists():
        return str(junto)
    return shutil.which("perfilador") or str(instalado)


def _valor(texto: str) -> str:
    """Protege los tokens % de Nemo y aplica los escapes de valor de key file de GLib."""
    texto = texto.replace("%", "%%")
    return (texto.replace("\\", "\\\\").replace("\n", "\\n")
                 .replace("\t", "\\t").replace("\r", "\\r"))


def comando(nombre_perfil: str | None) -> str:
    """Valor de Exec=. Nemo lo trocea como un shell (sin shell): basta shlex.quote."""
    exe = shlex.quote(ejecutable())
    if nombre_perfil is None:
        orden = f"{exe} elegir"
    else:
        orden = f"{exe} procesar --gui --perfil={shlex.quote(nombre_perfil)}"
    return f"{_valor(orden)} %F"


def _sufijo(nombre: str) -> str:
    return hashlib.sha1(nombre.encode("utf-8")).hexdigest()[:6]


def _id(nombre: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", nombre.lower()).strip("-")


def nombres_archivo(nombres: list[str]) -> dict[str, str]:
    """Nombre de perfil → nombre de archivo .nemo_action, sin choques entre ellos ni
    con el archivo genérico."""
    ids = {n: _id(n) for n in nombres}
    repetidos = Counter(ids.values())
    salida = {}
    for n, i in ids.items():
        if not i:
            i = _sufijo(n)
        elif i == "elegir" or repetidos[i] > 1:
            i = f"{i}-{_sufijo(n)}"
        salida[n] = f"{arbol.PREFIJO}{i}.nemo_action"
    return salida


def _contenido(titulo: str, comentario: str, exec_: str) -> str:
    return "\n".join([
        "[Nemo Action]",
        "Active=true",
        f"Name={_valor(titulo)}",
        f"Comment={_valor(comentario)}",
        f"Exec={exec_}",
        f"Icon-Name={arbol.ICONO}",
        "Selection=notnone",
        f"Extensions={EXTENSIONES}",
        "Quote=double",
        MARCA,
    ]) + "\n"


def _es_nuestra(p: Path) -> bool:
    """Archivo real (no enlace) que lleva la línea de marca."""
    try:
        if p.is_symlink() or not p.is_file():
            return False
        return MARCA in p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False


def _propias(carpeta: Path) -> list[Path]:
    return [p for p in carpeta.glob(f"{arbol.PREFIJO}*.nemo_action") if _es_nuestra(p)]


def _escribir(carpeta: Path, archivo: str, contenido: str) -> Path | None:
    destino = carpeta / archivo
    if destino.exists() or destino.is_symlink():
        return None   # ajeno: no se toca
    destino.write_text(contenido, encoding="utf-8")
    return destino


def sincronizar(perfiles) -> list[Path]:
    """Deja exactamente las acciones de los perfiles con mostrar_en_finder (por nombre)
    más «Elegir…», y el submenú con ellas en ese orden. Idempotente."""
    carpeta = dir_acciones()
    carpeta.mkdir(parents=True, exist_ok=True)
    for p in _propias(carpeta):
        p.unlink()
    visibles = sorted((p for p in perfiles if p.mostrar_en_finder),
                      key=lambda p: p.nombre.casefold())
    archivos = nombres_archivo([p.nombre for p in visibles])
    escritas = []
    for p in visibles:
        hecho = _escribir(carpeta, archivos[p.nombre],
                          _contenido(p.nombre, f"Transformar con el perfil {p.nombre}",
                                     comando(p.nombre)))
        if hecho:
            escritas.append(hecho)
    hecho = _escribir(carpeta, ARCHIVO_ELEGIR,
                      _contenido("Elegir…", "Elegir el perfil y transformar", comando(None)))
    if hecho:
        escritas.append(hecho)
    ruta = archivo_arbol()
    if not arbol.actualizar(ruta, [p.name for p in escritas]):
        print(f"perfilador: {ruta} no es válido; las acciones de Perfilador aparecerán "
              "sueltas en el menú de Nemo", file=sys.stderr)
    return escritas


def quitar() -> None:
    carpeta = dir_acciones()
    if carpeta.is_dir():
        for p in _propias(carpeta):
            p.unlink()
    arbol.limpiar(archivo_arbol())
```

- [ ] **Step 5: Completar `linux/__init__.py`**

```python
# archivo: perfilador/plataforma/linux/__init__.py
"""Linux (Nemo, Linux Mint/Cinnamon): acciones .nemo_action y notify-send."""
from perfilador.plataforma.linux.acciones import ejecutable, quitar, sincronizar
from perfilador.plataforma.linux.sistema import abrir_carpeta, notificar

NOMBRE_MENU = "Nemo"

__all__ = ["NOMBRE_MENU", "sincronizar", "quitar", "notificar", "abrir_carpeta",
           "ejecutable"]
```

- [ ] **Step 6: Ver que pasan**

Run: `.venv/bin/python -m pytest -q tests/plataforma tests/test_plataforma.py` → PASS (los `test_exec_con_glib_de_verdad` deben ejecutarse, no saltarse, en esta máquina: `/usr/bin/python3` tiene `gi`; compruébalo con `-rs`).
Run: `.venv/bin/python -m pytest -q -W error` → todo PASS.
Comprueba también que no se tocó nada real: `ls ~/.local/share/nemo/actions/` solo muestra los `melguns*.nemo_action` de antes y `ls ~/.config/nemo/actions-tree.json` dice que no existe.

- [ ] **Step 7: Commit**

```bash
git add perfilador/plataforma/linux tests/plataforma/test_linux.py tests/test_plataforma.py
git commit -m "Linux: acciones de Nemo, notify-send y xdg-open

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 4: Linux por defecto en Linux; GUI y CLI `acciones`

**Files:**
- Modify: `tests/conftest.py`, `perfilador/gui/formulario.py`, `perfilador/cli.py`, `tests/test_gui_ventana.py`, `tests/test_cli.py`, `tests/test_gui_formulario.py`

**Interfaces:**
- Consumes: `plataforma.actual()` con `NOMBRE_MENU`, `sincronizar(perfiles) -> list[Path]`, `quitar()` (Tasks 1 y 3); `perfiles.listar()`, `perfiles.guardar(Perfil)`, `perfiles.cargar_todos()`.
- Produces: orden `perfilador acciones instalar|quitar` (salida 0; 1 si `OSError`; 2 si falta la subacción). La usan `instalar.sh` y `desinstalar.sh` (Task 5). Al instalar imprime en stdout `"{n} acciones de {NOMBRE_MENU} instaladas en {carpeta}"` (sin «en …» si no se escribió ninguna); al quitar, `"Acciones de {NOMBRE_MENU} quitadas"`.

- [ ] **Step 1: Cambiar la capa de los tests a Linux y adaptar los tests de la ventana**

En `tests/conftest.py`: `monkeypatch.setenv("PERFILADOR_PLATAFORMA", "mac")  # la Task 4 lo cambia a "linux"` → `monkeypatch.setenv("PERFILADOR_PLATAFORMA", "linux")`.

En `tests/test_gui_ventana.py` añade arriba, junto a los demás helpers:

```python
def _acciones(home):
    return home.parent / "xdg-data" / "nemo" / "actions"
```

y sustituye las comprobaciones de `.workflow`:
- en `test_editar_marca_y_guardar`: `assert (home.parent / "Services" / "Perfilador - a.workflow").is_dir()` → `assert (_acciones(home) / "perfilador-a.nemo_action").is_file()`;
- en `test_renombrar_al_guardar`: las tres líneas de `servicios` →
  ```python
      assert not (_acciones(home) / "perfilador-a.nemo_action").exists()
      assert (_acciones(home) / "perfilador-cliente1.nemo_action").is_file()
  ```
- en el test de borrar (el que comprueba `Perfilador - cliente1.workflow` y `Perfilador - solo.workflow`) →
  ```python
      assert (_acciones(home) / "perfilador-cliente1.nemo_action").is_file()
      assert not (_acciones(home) / "perfilador-solo.nemo_action").exists()
  ```

Añade:

```python
def test_menu_lleva_el_nombre_del_gestor(ventana):
    menu = ventana.menuBar().actions()[0]
    assert menu.text() == "Nemo"
    textos = [a.text() for a in menu.menu().actions()]
    assert textos == ["Reinstalar acciones de Nemo", "Quitar acciones de Nemo"]


def test_quitar_acciones_desde_el_menu(ventana, home):
    ventana._sincronizar_acciones()   # la fixture no sincroniza al arrancar (ya hay perfiles)
    assert (_acciones(home) / "perfilador-elegir.nemo_action").exists()
    ventana._quitar_acciones()
    assert not list(_acciones(home).glob("perfilador-*"))
```

- [ ] **Step 2: Texto de la casilla**

En `tests/test_gui_formulario.py` añade (la fixture `form` ya existe en ese archivo):

```python
def test_texto_de_la_casilla_del_menu(form):
    assert form.mostrar_en_finder.text() == "Mostrar en el menú de clic derecho"
```

En `perfilador/gui/formulario.py`: `QCheckBox("Mostrar en el menú de Finder")` → `QCheckBox("Mostrar en el menú de clic derecho")`.

- [ ] **Step 3: Tests de la CLI**

Añade a `tests/test_cli.py` (cambia el import `from perfilador import cli, perfiles` por `from perfilador import cli, perfiles, plataforma`; `Perfil` ya está importado):

```python
def _carpeta_acciones(home):
    return home.parent / "xdg-data" / "nemo" / "actions"


def test_acciones_instalar_crea_cliente1(home, capsys):
    assert cli.main(["acciones", "instalar"]) == 0
    assert perfiles.listar() == ["cliente1"]
    carpeta = _carpeta_acciones(home)
    assert (carpeta / "perfilador-cliente1.nemo_action").is_file()
    assert (carpeta / "perfilador-elegir.nemo_action").is_file()
    assert f"2 acciones de Nemo instaladas en {carpeta}" in capsys.readouterr().out


def test_acciones_instalar_respeta_los_perfiles(home):
    perfiles.guardar(Perfil("web"))
    assert cli.main(["acciones", "instalar"]) == 0
    assert perfiles.listar() == ["web"]
    assert (_carpeta_acciones(home) / "perfilador-web.nemo_action").is_file()


def test_acciones_quitar(home, capsys):
    cli.main(["acciones", "instalar"])
    assert cli.main(["acciones", "quitar"]) == 0
    assert not list(_carpeta_acciones(home).glob("perfilador-*"))
    assert not (home.parent / "xdg-config" / "nemo" / "actions-tree.json").exists()
    assert "Acciones de Nemo quitadas" in capsys.readouterr().out


def test_acciones_oserror(monkeypatch, capsys):
    def roto(_):
        raise OSError("sin permiso")

    monkeypatch.setattr(plataforma.actual(), "sincronizar", roto)
    assert cli.main(["acciones", "instalar"]) == 1
    assert "sin permiso" in capsys.readouterr().err


def test_acciones_sin_subaccion_es_error_de_uso():
    assert cli.main(["acciones"]) == 2
    assert cli.main(["acciones", "otra"]) == 2
```

- [ ] **Step 4: Ver que fallan**

Run: `.venv/bin/python -m pytest -q tests/test_cli.py tests/test_gui_formulario.py tests/test_gui_ventana.py`
Expected: FAIL en los tests nuevos de `acciones` (orden desconocida → 2) y en el de la casilla.

- [ ] **Step 5: Implementar la orden `acciones`**

En `perfilador/cli.py`, añade la función:

```python
def _acciones(que: str) -> int:
    """Instala o quita las acciones del menú de clic derecho (Finder o Nemo)."""
    from perfilador import perfiles, plataforma
    capa = plataforma.actual()
    try:
        if que == "quitar":
            capa.quitar()
            print(f"Acciones de {capa.NOMBRE_MENU} quitadas")
            return SALIDA_OK
        if not perfiles.listar():
            perfiles.guardar(perfiles.Perfil("cliente1"))
        escritas = capa.sincronizar(perfiles.cargar_todos())
    except OSError as e:
        print(f"perfilador: no se pudieron {que} las acciones de {capa.NOMBRE_MENU}: {e}",
              file=sys.stderr)
        return SALIDA_ERRORES
    donde = f" en {escritas[0].parent}" if escritas else ""
    print(f"{len(escritas)} acciones de {capa.NOMBRE_MENU} instaladas{donde}")
    return SALIDA_OK
```

En `main`, después del subparser `editor`:

```python
    ac = sub.add_parser("acciones",
                        help="instalar o quitar las acciones del menú de clic derecho")
    ac.add_argument("que", choices=["instalar", "quitar"])
```

y, antes de la línea final `from perfilador.gui.app import abrir_editor`:

```python
    if args.orden == "acciones":
        return _acciones(args.que)
```

En la ayuda de `--gui`, «(lo usa Finder)» → «(lo usan Finder y Nemo)».

- [ ] **Step 6: Ver que pasa todo**

Run: `.venv/bin/python -m pytest -q -W error` → todo PASS.
Run: `ls ~/.local/share/nemo/actions/; ls ~/.config/nemo/` → sin archivos `perfilador-*` ni `actions-tree.json` reales.

- [ ] **Step 7: Commit**

```bash
git add perfilador tests
git commit -m "Linux usa la capa de Nemo; orden «perfilador acciones instalar|quitar»

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 5: Instalador de Linux

**Files:**
- Create: `empaquetado/linux/instalar.sh` (ejecutable), `empaquetado/linux/desinstalar.sh` (ejecutable), `empaquetado/linux/perfilador.desktop`
- Modify: `pyproject.toml` (marca `instalador`)
- Test: `tests/test_instalador.py`

**Interfaces:**
- Consumes: `perfilador acciones instalar|quitar` (Task 4); `ejecutable()` de Linux encuentra `~/.local/bin/perfilador` (Task 3).
- Rutas (HOME = `$HOME`, DATOS = `${XDG_DATA_HOME:-$HOME/.local/share}`): entorno `DATOS/perfilador/venv`; orden `$HOME/.local/bin/perfilador` (enlace simbólico a `venv/bin/perfilador`); menú `DATOS/applications/perfilador.desktop`; perfiles `$HOME/.config/perfilador` (es lo que usa `perfilador/rutas.py` en Linux; no depende de XDG).

- [ ] **Step 1: Registrar la marca de pytest**

En `pyproject.toml`, dentro de `[tool.pytest.ini_options]`:

```toml
markers = ["instalador: instala de verdad en un HOME temporal (descarga dependencias)"]
```

- [ ] **Step 2: Escribir los tests que fallan**

`tests/test_instalador.py`:

```python
# archivo: tests/test_instalador.py
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LINUX = REPO / "empaquetado" / "linux"
INSTALAR = LINUX / "instalar.sh"
DESINSTALAR = LINUX / "desinstalar.sh"
DESKTOP = LINUX / "perfilador.desktop"


def _entorno(casa: Path) -> dict:
    """Entorno limpio con HOME en `casa`: sin las redirecciones de conftest."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("PERFILADOR_") and k not in ("XDG_DATA_HOME", "XDG_CONFIG_HOME")}
    env["HOME"] = str(casa)
    return env


def _correr(script: Path, casa: Path, *args: str, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(script), *args], env=kw.pop("env", _entorno(casa)),
                          capture_output=True, text=True, timeout=kw.pop("timeout", 60))


@pytest.mark.parametrize("script", [INSTALAR, DESINSTALAR])
def test_scripts_ejecutables_y_sin_errores_de_sintaxis(script):
    assert os.access(script, os.X_OK)
    assert subprocess.run(["bash", "-n", str(script)]).returncode == 0


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="sin shellcheck")
@pytest.mark.parametrize("script", [INSTALAR, DESINSTALAR])
def test_shellcheck(script):
    r = subprocess.run(["shellcheck", str(script)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


@pytest.mark.skipif(shutil.which("desktop-file-validate") is None,
                    reason="sin desktop-file-validate")
def test_desktop_valido(tmp_path):
    f = tmp_path / "perfilador.desktop"
    f.write_text(DESKTOP.read_text(encoding="utf-8").replace(
        "@EXEC@", "/home/x/.local/bin/perfilador"), encoding="utf-8")
    r = subprocess.run(["desktop-file-validate", str(f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def _instalacion_simulada(casa: Path) -> Path:
    """Lo que deja instalar.sh, con un `perfilador` falso que apunta sus argumentos."""
    datos = casa / ".local" / "share"
    venv_bin = datos / "perfilador" / "venv" / "bin"
    venv_bin.mkdir(parents=True)
    registro = casa / "registro.txt"
    falso = venv_bin / "perfilador"
    falso.write_text(f'#!/bin/sh\necho "$@" >> "{registro}"\n', encoding="utf-8")
    falso.chmod(0o755)
    (casa / ".local" / "bin").mkdir(parents=True)
    (casa / ".local" / "bin" / "perfilador").symlink_to(falso)
    (datos / "applications").mkdir(parents=True)
    (datos / "applications" / "perfilador.desktop").write_text("[Desktop Entry]\n")
    perfiles_dir = casa / ".config" / "perfilador" / "perfiles"
    perfiles_dir.mkdir(parents=True)
    (perfiles_dir / "cliente1.json").write_text("{}")
    return registro


def test_desinstalar_quita_todo_menos_los_perfiles(tmp_path):
    casa = tmp_path / "casa"
    registro = _instalacion_simulada(casa)
    r = _correr(DESINSTALAR, casa)
    assert r.returncode == 0, r.stderr
    assert registro.read_text().splitlines() == ["acciones quitar"]
    orden = casa / ".local" / "bin" / "perfilador"
    assert not orden.exists() and not orden.is_symlink()
    assert not (casa / ".local" / "share" / "applications" / "perfilador.desktop").exists()
    assert not (casa / ".local" / "share" / "perfilador").exists()
    assert (casa / ".config" / "perfilador" / "perfiles" / "cliente1.json").exists()


def test_desinstalar_borrar_perfiles(tmp_path):
    casa = tmp_path / "casa"
    _instalacion_simulada(casa)
    assert _correr(DESINSTALAR, casa, "--borrar-perfiles").returncode == 0
    assert not (casa / ".config" / "perfilador").exists()


def test_desinstalar_sin_orden_quita_las_acciones_marcadas(tmp_path):
    casa = tmp_path / "casa"
    acciones = casa / ".local" / "share" / "nemo" / "actions"
    acciones.mkdir(parents=True)
    propia = acciones / "perfilador-a.nemo_action"
    propia.write_text("[Nemo Action]\nX-Perfilador=1\n")
    ajena = acciones / "perfilador-b.nemo_action"
    ajena.write_text("[Nemo Action]\nName=otra\n")
    melguns = acciones / "melguns.nemo_action"
    melguns.write_text("[Nemo Action]\n")
    r = _correr(DESINSTALAR, casa)
    assert r.returncode == 0, r.stderr
    assert not propia.exists() and ajena.exists() and melguns.exists()


def test_desinstalar_no_borra_una_orden_que_no_es_enlace(tmp_path):
    casa = tmp_path / "casa"
    orden = casa / ".local" / "bin" / "perfilador"
    orden.parent.mkdir(parents=True)
    orden.write_text("#!/bin/sh\nexit 0\n")
    orden.chmod(0o755)
    assert _correr(DESINSTALAR, casa).returncode == 0
    assert orden.exists()


def test_desinstalar_opcion_desconocida(tmp_path):
    assert _correr(DESINSTALAR, tmp_path, "--nada").returncode == 2


def test_instalar_sin_python_valido_avisa(tmp_path):
    env = _entorno(tmp_path)
    env["PERFILADOR_PYTHON"] = str(tmp_path / "no-existe")
    r = _correr(INSTALAR, tmp_path, env=env)
    assert r.returncode == 1
    assert "python3" in r.stderr
    assert not (tmp_path / ".local").exists()


@pytest.mark.instalador
@pytest.mark.skipif(os.environ.get("PERFILADOR_PROBAR_INSTALADOR") != "1",
                    reason="solo con PERFILADOR_PROBAR_INSTALADOR=1 (descarga dependencias)")
def test_instalar_y_desinstalar_de_verdad(tmp_path):
    casa = tmp_path / "casa"
    casa.mkdir()
    env = _entorno(casa)
    env["PIP_CACHE_DIR"] = str(Path.home() / ".cache" / "pip")
    r = _correr(INSTALAR, casa, env=env, timeout=1800)
    assert r.returncode == 0, r.stdout + r.stderr
    orden = casa / ".local" / "bin" / "perfilador"
    venv_orden = casa / ".local" / "share" / "perfilador" / "venv" / "bin" / "perfilador"
    assert orden.is_symlink() and orden.resolve() == venv_orden.resolve()
    accion = casa / ".local" / "share" / "nemo" / "actions" / "perfilador-cliente1.nemo_action"
    assert f"Exec={orden} procesar --gui --perfil=cliente1 %F" in accion.read_text()
    arbol = json.loads((casa / ".config" / "nemo" / "actions-tree.json").read_text())
    assert arbol["toplevel"][0]["uuid"] == "perfilador-submenu"
    desktop = casa / ".local" / "share" / "applications" / "perfilador.desktop"
    assert f'Exec="{orden}" editor' in desktop.read_text()
    if shutil.which("desktop-file-validate"):
        assert subprocess.run(["desktop-file-validate", str(desktop)]).returncode == 0
    perfil = casa / ".config" / "perfilador" / "perfiles" / "cliente1.json"
    assert perfil.exists()
    r = _correr(DESINSTALAR, casa, env=env)
    assert r.returncode == 0, r.stderr
    assert not accion.exists()
    assert not (casa / ".config" / "nemo" / "actions-tree.json").exists()
    assert not (casa / ".local" / "share" / "perfilador").exists()
    assert not desktop.exists() and not orden.is_symlink()
    assert perfil.exists()
```

- [ ] **Step 3: Ver que fallan**

Run: `.venv/bin/python -m pytest -q tests/test_instalador.py`
Expected: FAIL (los scripts no existen).

- [ ] **Step 4: `perfilador.desktop`**

```ini
[Desktop Entry]
Type=Application
Name=Perfilador
GenericName=Perfiles de exportación de imágenes
Comment=Crear y editar perfiles para transformar imágenes
Exec="@EXEC@" editor
Icon=image-x-generic
Terminal=false
Categories=Graphics;Photography;
StartupNotify=true
```

- [ ] **Step 5: `instalar.sh`**

```bash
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

echo "→ Creando el entorno en $VENV"
rm -rf "$VENV"
mkdir -p "$BASE"
if ! "$PY" -m venv "$VENV"; then
  rm -rf "$VENV"
  falta "no se pudo crear el entorno de python3. Instala el módulo venv con: sudo apt install python3-venv"
fi

echo "→ Instalando Perfilador y sus dependencias (puede tardar unos minutos)"
"$VENV/bin/python" -m pip install --quiet "$REPO"

echo "→ Orden: $ORDEN"
mkdir -p "$BIN_DIR"
ln -sfn "$VENV/bin/perfilador" "$ORDEN"

echo "→ Menú de aplicaciones: $APPS/perfilador.desktop"
mkdir -p "$APPS"
plantilla="$(cat "$REPO/empaquetado/linux/perfilador.desktop")"
printf '%s\n' "${plantilla//@EXEC@/"$ORDEN"}" > "$APPS/perfilador.desktop"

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
```

- [ ] **Step 6: `desinstalar.sh`**

```bash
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

if [[ -L "$ORDEN" && -x "$ORDEN" ]] && "$ORDEN" acciones quitar; then
  :
else
  echo "Aviso: quito las acciones de Nemo a mano (el submenú puede quedar vacío en actions-tree.json)." >&2
  quitar_a_mano
fi

rm -f "$DATOS/applications/perfilador.desktop"
if [[ -L "$ORDEN" ]]; then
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
```

- [ ] **Step 7: Permisos y prueba**

```bash
chmod +x empaquetado/linux/instalar.sh empaquetado/linux/desinstalar.sh
.venv/bin/python -m pytest -q tests/test_instalador.py -rs
```
Expected: PASS; saltados solo `test_shellcheck` (no hay shellcheck) y `test_instalar_y_desinstalar_de_verdad`.
Run: `.venv/bin/python -m pytest -q -W error` → todo PASS.

- [ ] **Step 8: Commit**

```bash
git add empaquetado pyproject.toml tests/test_instalador.py
git commit -m "Instalador de usuario para Linux: entorno, orden, menú y acciones de Nemo

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```

---

### Task 6: Documentación y verificación final

**Files:**
- Create: `empaquetado/mac/LEEME.md`
- Modify: `README.md`, `pyproject.toml` (`description`)

**Interfaces:**
- Consumes: todo lo anterior. No produce código nuevo.

- [ ] **Step 1: `empaquetado/mac/LEEME.md`**

```markdown
# Empaquetado para macOS

Pendiente de la Fase 2, que se hace en un Mac: crear `Perfilador.app` con py2app,
resolver el «spawn» de procesos dentro de la app empaquetada e instalar las Acciones
rápidas de Finder con `perfilador acciones instalar`.
```

- [ ] **Step 2: README**

- Primer párrafo: «En macOS, clic derecho en Finder → *Acciones rápidas* → «Perfilador: <perfil>». En Linux Mint (Nemo), clic derecho → *Perfilador ▸ <perfil>*. Transforma las imágenes o carpetas seleccionadas a una carpeta nueva.»
- Tras `Diseño: …`, añade la línea `Versiones Mac y Linux: docs/superpowers/specs/2026-11-25-plataformas-design.md.`
- Nueva sección antes de «## Desarrollo»:

  ```markdown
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

  ## Estructura

  - `perfilador/` — motor, perfiles, CLI y editor (comunes).
  - `perfilador/plataforma/mac/` — Acciones rápidas de Finder y notificaciones de macOS.
  - `perfilador/plataforma/linux/` — acciones de Nemo y notificaciones con `notify-send`.
  - `empaquetado/linux/` — instalador de usuario; `empaquetado/mac/` — Fase 2.
  ```
- En «## Uso» añade `.venv/bin/perfilador acciones instalar     # instala el menú de clic derecho (Finder o Nemo)`.
- En «## Limitaciones conocidas» añade «En Linux, el submenú de Nemo usa `actions-tree.json`; si ese archivo está dañado, las acciones de Perfilador aparecen sueltas en el menú.»

En `pyproject.toml`: `description = "Perfiles de exportación de imágenes con integración en Finder y Nemo"`.

- [ ] **Step 3: Verificación completa**

```bash
cd /home/melinux/Desktop/my_proyects/Perfilador
ls ~/.local/share/nemo/actions/ > /tmp/claude-1000/antes.txt 2>&1; ls ~/.config/nemo/ >> /tmp/claude-1000/antes.txt 2>&1
.venv/bin/python -m pytest -q -W error -rs
PERFILADOR_PROBAR_INSTALADOR=1 .venv/bin/python -m pytest -q tests/test_instalador.py -k de_verdad -rs
ls ~/.local/share/nemo/actions/ > /tmp/claude-1000/despues.txt 2>&1; ls ~/.config/nemo/ >> /tmp/claude-1000/despues.txt 2>&1
diff /tmp/claude-1000/antes.txt /tmp/claude-1000/despues.txt && echo "sin cambios reales"
git status --short   # sin build/ ni *.egg-info sin ignorar
```

Expected: suite entera PASS; el test de instalación real PASS (si falla solo por falta de red, anótalo en el informe con el error exacto); «sin cambios reales».

- [ ] **Step 4: Commit**

```bash
git add README.md pyproject.toml empaquetado/mac/LEEME.md
git commit -m "Documentación de las versiones Mac y Linux y del instalador

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01SDyxNqchhVWCudnBoDKxYq"
```
