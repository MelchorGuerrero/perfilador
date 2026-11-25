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


def _sufijo(nombre: str, largo: int = 6) -> str:
    return hashlib.sha1(nombre.encode("utf-8")).hexdigest()[:largo]


def _id(nombre: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", nombre.lower()).strip("-")


def nombres_archivo(nombres: list[str]) -> dict[str, str]:
    """Nombre de perfil → nombre de archivo .nemo_action, sin choques entre ellos ni
    con el archivo genérico. Si el nombre calculado ya está tomado, se alarga el hash."""
    ids = {n: _id(n) for n in nombres}
    repetidos = Counter(ids.values())
    usados = {ARCHIVO_ELEGIR}
    salida = {}
    for n, i in ids.items():
        if not i:
            candidatos = [_sufijo(n), _sufijo(n, 12), _sufijo(n, 40)]
        elif i == "elegir" or repetidos[i] > 1:
            candidatos = [f"{i}-{_sufijo(n)}", f"{i}-{_sufijo(n, 12)}",
                          f"{i}-{_sufijo(n, 40)}"]
        else:
            candidatos = [i, f"{i}-{_sufijo(n)}", f"{i}-{_sufijo(n, 12)}",
                          f"{i}-{_sufijo(n, 40)}"]
        archivo = next(f"{arbol.PREFIJO}{c}.nemo_action" for c in candidatos
                       if f"{arbol.PREFIJO}{c}.nemo_action" not in usados)
        usados.add(archivo)
        salida[n] = archivo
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
    """Escribe en un temporal y lo enlaza en su sitio solo si el destino no existe
    (ni como enlace colgante): el archivo aparece completo y nunca pisa uno ajeno."""
    destino = carpeta / archivo
    if destino.exists() or destino.is_symlink():
        return None   # ajeno: no se toca
    tmp = carpeta / f".{archivo}.{os.getpid()}.tmp"
    try:
        tmp.write_text(contenido, encoding="utf-8")
        try:
            os.link(tmp, destino)
        except FileExistsError:
            return None
    finally:
        tmp.unlink(missing_ok=True)
    return destino


def _avisar_ajeno(archivo: str) -> None:
    print(f"perfilador: {archivo} es de otro programa y no se modificó; "
          "esa acción no aparecerá en el menú de Nemo", file=sys.stderr)


def sincronizar(perfiles) -> list[Path]:
    """Deja exactamente las acciones de los perfiles con mostrar_en_finder (por nombre)
    más «Elegir…», y el submenú con ellas en ese orden. Idempotente."""
    carpeta = dir_acciones()
    carpeta.mkdir(parents=True, exist_ok=True)
    borrados = set()
    for p in _propias(carpeta):
        p.unlink()
        borrados.add(p.name)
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
        else:
            _avisar_ajeno(archivos[p.nombre])
    hecho = _escribir(carpeta, ARCHIVO_ELEGIR,
                      _contenido("Elegir…", "Elegir el perfil y transformar", comando(None)))
    if hecho:
        escritas.append(hecho)
    else:
        _avisar_ajeno(ARCHIVO_ELEGIR)
    ruta = archivo_arbol()
    if not arbol.actualizar(ruta, [p.name for p in escritas],
                          borrados | {p.name for p in escritas}):
        print(f"perfilador: {ruta} no es válido; las acciones de Perfilador aparecerán "
              "sueltas en el menú de Nemo", file=sys.stderr)
    return escritas


def quitar() -> None:
    carpeta = dir_acciones()
    borrados = set()
    if carpeta.is_dir():
        for p in _propias(carpeta):
            p.unlink()
            borrados.add(p.name)
    arbol.limpiar(archivo_arbol(), borrados)
