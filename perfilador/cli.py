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


def _cargar_perfil(nombre: str, avisar: bool = False):
    """Perfil válido o None. Con `avisar` el error también sale como notificación
    (Finder y Nemo no muestran stderr)."""
    from perfilador import perfiles

    def fallo(mensaje: str) -> None:
        print(f"perfilador: {mensaje}", file=sys.stderr)
        if avisar:
            from perfilador import plataforma
            plataforma.actual().notificar("Perfilador", mensaje)

    try:
        p = perfiles.cargar(nombre)
    except perfiles.PerfilError as e:
        fallo(str(e))
        return None
    errores = perfiles.validar(p)
    if errores:
        detalle = "; ".join(f"{k}: {v}" for k, v in errores.items())
        fallo(f"el perfil «{nombre}» no es válido ({detalle})")
        return None
    return p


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


def main(argv: list[str] | None = None) -> int:
    # Necesario en la app empaquetada con PyInstaller: los procesos hijos del lote
    # (contexto «spawn») arrancan con este mismo ejecutable y aquí se desvían a su trabajo.
    multiprocessing.freeze_support()
    ap = argparse.ArgumentParser(prog="perfilador",
                                 description="Transforma imágenes según perfiles.")
    sub = ap.add_subparsers(dest="orden")
    pr = sub.add_parser("procesar", help="procesar imágenes o carpetas con un perfil")
    pr.add_argument("--perfil", required=True)
    pr.add_argument("--gui", action="store_true",
                    help="mostrar progreso y aviso final (lo usan Finder y Nemo)")
    pr.add_argument("rutas", nargs="+", type=Path)
    el = sub.add_parser("elegir", help="elegir el perfil en un diálogo y procesar")
    el.add_argument("rutas", nargs="+", type=Path)
    sub.add_parser("perfiles", help="listar perfiles")
    sub.add_parser("editor", help="abrir el editor de perfiles")
    ac = sub.add_parser("acciones",
                        help="instalar o quitar las acciones del menú de clic derecho")
    ac.add_argument("que", choices=["instalar", "quitar"])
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
        perfil = _cargar_perfil(args.perfil, avisar=args.gui)
        if perfil is None:
            return SALIDA_USO
        if args.gui:
            from perfilador.gui.app import procesar_con_gui
            return procesar_con_gui(perfil, args.rutas)
        return _procesar_terminal(perfil, args.rutas)
    if args.orden == "elegir":
        from perfilador.gui.app import elegir_y_procesar
        return elegir_y_procesar(args.rutas)
    if args.orden == "acciones":
        return _acciones(args.que)
    from perfilador.gui.app import abrir_editor
    return abrir_editor()
