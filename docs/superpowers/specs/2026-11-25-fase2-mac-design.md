# Perfilador — Fase 2: app para macOS

Fecha: 2026-11-25. Completa la Fase 2 de `2026-11-18-perfilador-design.md` (§6 y lista de §7).
Sustituye py2app por PyInstaller.

## 1. Objetivo y restricciones

Entregar `Perfilador.app` en un `.dmg` que otra persona instala en su Mac arrastrando a
Aplicaciones, sin Python ni terminal. Las Acciones rápidas de Finder se instalan al abrir la app.

- No hay Mac de desarrollo: la app se construye y se prueba automáticamente en **GitHub
  Actions** (`macos-latest`, arm64). La verificación de Finder, notificaciones y Gatekeeper es manual y la
  hace quien recibe la app.
- **Solo Apple Silicon (arm64).** No se hace binario universal: rawpy y pillow-heif no publican
  wheels `universal2`.
- **Firma ad hoc** (`codesign -s -`), sin notarización. La primera apertura requiere clic
  derecho → Abrir (o Ajustes → Privacidad y seguridad → «Abrir igualmente»).
- **Repo privado en GitHub** creado con `gh`. Los minutos de macOS cuentan ×10 contra el cupo
  gratuito; cada ejecución completa ronda 10–15 min.

## 2. Por qué PyInstaller y no py2app

PyInstaller trae hooks mantenidos para PySide6 (plugins `platforms/libqcocoa`, `imageformats`),
Pillow y las `.dylib` de rawpy y pillow-heif, y soporta `multiprocessing` con contexto `spawn`
en apps congeladas siempre que se llame a `multiprocessing.freeze_support()` al inicio
(`cli.main` ya lo hace). py2app requiere ajustes manuales con Qt 6 y cada intento costaría un
run de CI sin Mac para depurar.

## 3. Estructura

```
empaquetado/mac/
  LEEME.md            cómo construir (local en un Mac o por CI) y qué verifica cada parte
  perfilador.spec     receta de PyInstaller (onedir + BUNDLE)
  entrada.py          punto de entrada: from perfilador.cli import main; sys.exit(main())
  icono.py            perfilador.svg → PNG (QtSvg) → perfilador.icns (iconutil)
  construir.sh        venv limpio, pip install . pyinstaller, icono, pyinstaller, codesign, dmg
  humo.sh             prueba de humo sobre la app construida
  COMPROBAR.md        lista manual (§7 de la spec original) para quien recibe la app
  LEEME-dmg.txt       va dentro del .dmg: cómo instalar y abrir la primera vez
.github/workflows/mac.yml
```

`perfilador.svg` se reutiliza desde `empaquetado/linux/`.

## 4. La app

- `BUNDLE` con `name="Perfilador.app"`, `bundle_identifier="com.perfilador.app"`, icono
  `perfilador.icns`, `info_plist` con `CFBundleShortVersionString` = versión de
  `pyproject.toml`, `LSMinimumSystemVersion` = `12.0`, `NSHighResolutionCapable` = true.
- El ejecutable interno se llama **`perfilador`**: así
  `/Applications/Perfilador.app/Contents/MacOS/perfilador` coincide con
  `EJECUTABLE_POR_DEFECTO` de `plataforma/mac/acciones.py`, y en la app congelada
  `ejecutable()` devuelve `sys.executable`, que es esa misma ruta.
- `target_arch="arm64"`; `console=False` (al hacer doble clic no se abre terminal). La salida por
  stdout/stderr sigue funcionando cuando la lanza una Acción rápida o la terminal.
- Doble clic sin argumentos → `cli.main` sin suborden → editor (comportamiento existente).
- Se excluyen de PySide6 todos los módulos salvo QtCore, QtGui y QtWidgets para reducir tamaño.
  QtSvg solo se usa en `icono.py`, al construir, y no entra en la app.
- `construir.sh` firma con `codesign --force --deep --sign - Perfilador.app` y comprueba con
  `codesign --verify --deep --strict`.
- DMG: `hdiutil create -volname Perfilador -srcfolder <carpeta> -format UDZO`, con la app, un
  enlace a `/Applications` y `LEEME.txt`. Nombre: `Perfilador-<versión>-arm64.dmg`.

## 5. Ubicación de la app y Acciones rápidas

Las Acciones rápidas guardan la ruta absoluta del ejecutable. Si la app se abre desde el `.dmg`
(`/Volumes/...`) o macOS la «traslada» por cuarentena (`.../AppTranslocation/...`), esa ruta deja
de existir y las acciones quedan rotas.

Regla nueva en `plataforma/mac/acciones.py`: en la app congelada, `sincronizar` solo escribe si
el ejecutable está dentro de `/Applications/` o `~/Applications/`. Si no, lanza
`FueraDeAplicaciones` (subclase de `OSError`) con el mensaje «Mueve Perfilador.app a la carpeta
Aplicaciones y ábrela desde allí para instalar las Acciones rápidas.». Los llamadores existentes
(`ventana._sincronizar_acciones`, `cli._acciones`) ya capturan `OSError` y muestran el mensaje.
Fuera de la app congelada (desarrollo, tests) no cambia nada. `PERFILADOR_EXEC` desactiva la
comprobación (sirve para la prueba de humo y para tests).

Arranque: el editor crea `cliente1` y sincroniza cuando no hay perfiles. Además, en la app
empaquetada sincroniza en cada arranque (diferido con `QTimer.singleShot(0, …)`), porque la app
pudo abrirse antes desde el `.dmg` y luego moverse a Aplicaciones.

### 5.1 Desinstalar desde la app (solo macOS)

En el menú *Finder* del editor, tras un separador: **«Desinstalar Perfilador…»**. Solo aparece
si la capa ofrece `desinstalar` (en Linux vale `None`; allí sigue `desinstalar.sh`).

Confirmación (`QMessageBox` de aviso): «¿Desinstalar Perfilador?» con el texto «Se quitarán las
Acciones rápidas y se borrará Perfilador.app de forma definitiva (no va a la Papelera). Esto no
se puede deshacer.», la casilla «Borrar también mis perfiles» (desmarcada) y los botones
«Desinstalar» / «Cancelar».

`plataforma/mac/desinstalacion.py`, `desinstalar(borrar_perfiles: bool) -> list[str]` (líneas para
mostrar al usuario), en este orden:
1. `acciones.quitar()`.
2. Si `borrar_perfiles`: `shutil.rmtree(rutas.raiz())` (perfiles e ICC).
3. Borra `Perfilador.app` con `shutil.rmtree` **solo** si `bundle_propio()` la encuentra: app
   empaquetada (`sys.frozen`), `sys.executable` con la forma `<X>/Contents/MacOS/<exe>`, `<X>` se
   llama exactamente `Perfilador.app` y está dentro de `/Applications` o `~/Applications` (misma
   regla que `FueraDeAplicaciones`, extraída a `acciones.en_aplicaciones(ruta)`). Si no, la
   línea de resultado pide eliminarla a mano.

Un `OSError` en cualquier paso se muestra con `_avisar` y la app no se cierra. Si todo va bien
se muestran las líneas con `_informar` y la ventana se cierra sin preguntar por cambios sin
guardar (si no, «Guardar» volvería a crear perfiles recién borrados); al cerrarse la última
ventana termina la app.

La interfaz de plataforma pasa a incluir `desinstalar` en `INTERFAZ`.

## 6. CI (`.github/workflows/mac.yml`)

Disparo: `push` a `main` y `workflow_dispatch`. Un job en `macos-latest` (arm64):

1. `actions/setup-python` 3.12; `pip install -e '.[dev]'`.
2. `QT_QPA_PLATFORM=offscreen python -m pytest -q -W error -rs`. Los tests que dependen de Linux
   (instalador en bash, GLib, shellcheck) se saltan en macOS con razón explícita.
3. `empaquetado/mac/construir.sh`.
4. `empaquetado/mac/humo.sh` sobre `dist/Perfilador.app` con HOME temporal:
   - genera 12 imágenes (JPEG, PNG y HEIC) y ejecuta
     `Perfilador.app/Contents/MacOS/perfilador procesar --perfil cliente1 <carpeta>`;
     comprueba código 0 y 12 salidas con el tamaño del perfil (ejercita `spawn` congelado con
     varios procesos y los binarios de pillow-heif);
   - `perfilador acciones instalar` con `PERFILADOR_SERVICES_DIR` temporal y
     `PERFILADOR_EXEC` apuntando al binario; `plutil -lint` sobre cada `Contents/Info.plist` y
     `document.wflow` generados;
   - `codesign --verify --deep --strict` de la app.
5. `actions/upload-artifact` con el `.dmg` (retención 30 días).

Lo que la CI no puede comprobar: que el menú de Finder muestre las acciones, que lleguen las
notificaciones, el diálogo de Gatekeeper y un RAW de cámara real. Va en `COMPROBAR.md`.

## 7. Documentación y reglas del repo

- `CLAUDE.md`: hay remoto en GitHub (privado); push solo cuando el usuario lo pida. Añadir la
  sección de empaquetado Mac.
- `README.md`: «Instalar en macOS» (descargar el `.dmg` del run de Actions, arrastrar a
  Aplicaciones, primera apertura) y quitar las limitaciones ya resueltas.
- `2026-11-18-perfilador-design.md` §6: py2app → PyInstaller, solo arm64, referencia a esta spec.
- Comentario de `cli.main` sobre `freeze_support`: actualizarlo (ya no «queda por resolver»).

## 8. Pruebas en Linux (TDD)

- `FueraDeAplicaciones`: con `sys.frozen` y `sys.executable` simulados — dentro de
  `/Applications/...` y `~/Applications/...` escribe; en `/Volumes/...` y en
  `.../AppTranslocation/...` lanza; sin `frozen` no comprueba; `PERFILADOR_EXEC` la desactiva.
- `cli acciones instalar` con la app fuera de Aplicaciones: código de error y mensaje en stderr.
- Los scripts de `empaquetado/mac/*.sh` pasan `bash -n` y shellcheck (si está instalado).

## 9. Fuera de alcance

Notarización y firma con Developer ID, binario Intel o universal, publicación como Release de
GitHub, actualizaciones automáticas, App Store.
