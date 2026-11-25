# archivo: perfilador/lote.py
"""Procesar lotes: expandir entradas, decidir rutas de salida y repartir el trabajo."""
import multiprocessing
import os
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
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
    reservadas: set[Path] = set()
    usados: dict[Path, set[str]] = defaultdict(set)
    tareas: list[Tarea] = []

    def destino_en(dir_destino: Path, origen: Path) -> Path:
        ext = imagen.EXTENSION[imagen.formato_salida(perfil, origen)]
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
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
            (carpeta / "errores.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")
        except OSError:
            pass   # el aviso de errores es secundario; no debe tumbar el lote


def procesar(perfil: Perfil, entradas: list[Path], progreso: Progreso | None = None,
             cancelado: Callable[[], bool] | None = None,
             trabajadores: int | None = None) -> Resumen:
    tareas = planificar(perfil, entradas)
    resumen = Resumen(total=len(tareas))
    carpetas = list(dict.fromkeys(t.carpeta for t in tareas))
    try:
        for c in carpetas:
            c.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        motivo = f"No se pudo crear la carpeta de salida: {e}"
        resumen.errores = [(t.origen, motivo) for t in tareas]
        return resumen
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
            def resultado(fut) -> tuple[str | None, bool]:
                """(error, pool_roto): un fallo del proceso de trabajo es un error de la imagen."""
                try:
                    return fut.result(), False
                except BrokenProcessPool as e:
                    return f"El proceso de trabajo falló: {e}", True
                except Exception as e:  # noqa: BLE001
                    return f"El proceso de trabajo falló: {e}", False

            roto = False
            while pendientes and not roto:
                listos, _ = wait(pendientes, timeout=0.2, return_when=FIRST_COMPLETED)
                for fut in listos:
                    error, roto_ahora = resultado(fut)
                    roto = roto or roto_ahora
                    registrar(pendientes.pop(fut), error)
                if roto:
                    break
                if cancelado and cancelado():
                    resumen.cancelado = True
                    for fut in pendientes:
                        fut.cancel()
                    for fut, t in list(pendientes.items()):
                        del pendientes[fut]
                        if not fut.cancelled():
                            error, roto_ahora = resultado(fut)
                            roto = roto or roto_ahora
                            registrar(t, error)
                    break
            if roto:
                for fut, t in list(pendientes.items()):
                    registrar(t, "El proceso de trabajo falló: el grupo de procesos se interrumpió")
    _escribir_errores(resumen, tareas)
    return resumen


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
