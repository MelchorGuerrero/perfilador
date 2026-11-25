# archivo: perfilador/plataforma/mac/acciones.py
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
MENSAJE_FUERA = ("Mueve Perfilador.app a la carpeta Aplicaciones y ábrela desde allí "
                 "para instalar las Acciones rápidas.")


class FueraDeAplicaciones(OSError):
    """La app empaquetada se ejecuta fuera de Aplicaciones (desde el .dmg o trasladada por
    la cuarentena de macOS): las acciones apuntarían a una ruta que desaparece."""


def en_aplicaciones(ruta: Path) -> bool:
    """¿Está `ruta` dentro de /Applications o ~/Applications?"""
    return any(ruta.is_relative_to(c) for c in (Path("/Applications"),
                                                Path.home() / "Applications"))


def comprobar_ubicacion() -> None:
    """En la app empaquetada, exige estar en /Applications o ~/Applications.
    PERFILADOR_EXEC (pruebas y prueba de humo) y el código sin empaquetar no se comprueban."""
    if os.environ.get("PERFILADOR_EXEC") or not getattr(sys, "frozen", False):
        return
    if not en_aplicaciones(Path(sys.executable)):
        raise FueraDeAplicaciones(MENSAJE_FUERA)


def dir_servicios() -> Path | None:
    """Carpeta de servicios, o None si en esta plataforma no se instalan acciones."""
    env = os.environ.get("PERFILADOR_SERVICES_DIR")
    if env:
        return Path(env)
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Services"
    return None


def ejecutable() -> str:
    env = os.environ.get("PERFILADOR_EXEC")
    if env:
        return env
    if getattr(sys, "frozen", False):
        return sys.executable
    return EJECUTABLE_POR_DEFECTO


def comando(nombre_perfil: str | None) -> str:
    exe = shlex.quote(ejecutable())
    if nombre_perfil is None:
        return f'{exe} elegir "$@"'
    return f'{exe} procesar --gui --perfil={shlex.quote(nombre_perfil)} "$@"'


def _info_plist(titulo: str) -> dict:
    return {"PerfiladorGenerado": True, "NSServices": [{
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
    if _es_nuestra(destino):
        shutil.rmtree(destino)
    elif destino.exists() or destino.is_symlink():
        return destino   # ajeno: no se toca
    contenidos = destino / "Contents"
    contenidos.mkdir(parents=True)
    with open(contenidos / "Info.plist", "wb") as f:
        plistlib.dump(_info_plist(titulo), f)
    with open(contenidos / "document.wflow", "wb") as f:
        plistlib.dump(_document(cmd), f)
    return destino


def _es_nuestra(p: Path) -> bool:
    """Directorio real (no enlace) cuyo Info.plist lleva la marca PerfiladorGenerado."""
    try:
        if p.is_symlink() or not p.is_dir():
            return False
        with open(p / "Contents" / "Info.plist", "rb") as f:
            return plistlib.load(f).get("PerfiladorGenerado") is True
    except Exception:
        return False


def _propias(carpeta: Path) -> list[Path]:
    return [p for p in carpeta.glob("*.workflow")
            if (p.name.startswith(PREFIJO_ARCHIVO) or p.name == f"{GENERICA}.workflow")
            and _es_nuestra(p)]


def sincronizar(perfiles) -> list[Path]:
    """Deja en la carpeta de servicios exactamente las acciones de `perfiles`
    (los que tienen mostrar_en_finder) más la genérica. Idempotente."""
    carpeta = dir_servicios()
    if carpeta is None:
        return []
    comprobar_ubicacion()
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
