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

    if encuadre in ("recortar", "recortar_sin_escalar"):
        if encuadre == "recortar_sin_escalar":
            s = 1.0   # se corta a tamaño real: pierde ancho y alto a la vez
        else:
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
