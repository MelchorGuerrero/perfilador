# archivo: perfilador/perfiles.py
"""Modelo de perfil, validación y almacenamiento en JSON."""
import base64
import dataclasses
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from perfilador import color, rutas
from perfilador.geometria import ANCLAS

VERSION = 3
ORIGEN = "origen"   # «Igual al origen»: no se cambia ese aspecto de la imagen
FORMATOS = ("jpeg", "png", "tiff", "webp", "heic")
UNIDADES = ("px", "cm", "in")
ENCUADRES = ("recortar", "recortar_sin_escalar", "encajar", "limitar")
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
    dpi: int | str = 72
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
    if nombre.startswith("-"):
        return "El nombre no puede empezar con guion"
    if _NOMBRE_INVALIDO.search(nombre):
        return "El nombre no puede contener / : \\"
    if len(nombre) > 64:
        return "El nombre admite como máximo 64 caracteres"
    return None


def _es_entero(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _es_numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _errores_de_tipo(p: Perfil) -> dict[str, str]:
    e: dict[str, str] = {}
    for campo in ("nombre", "formato", "unidad", "encuadre", "ancla", "relleno", "icc",
                  "intento", "compresion_tiff", "metadatos"):
        if not isinstance(getattr(p, campo), str):
            e[campo] = "Tipo no válido"
    for campo in ("carpeta_salida", "autor", "copyright"):
        v = getattr(p, campo)
        if v is not None and not isinstance(v, str):
            e[campo] = "Tipo no válido"
    for campo in ("mostrar_en_finder", "no_ampliar", "punto_negro"):
        if not isinstance(getattr(p, campo), bool):
            e[campo] = "Tipo no válido"
    for campo in ("ancho", "alto"):
        v = getattr(p, campo)
        if v is not None and not _es_numero(v):
            e[campo] = "Tipo no válido"
    for campo in ("calidad", "compresion_png"):
        if not _es_entero(getattr(p, campo)):
            e[campo] = "Tipo no válido"
    if not (_es_entero(p.dpi) or p.dpi == ORIGEN):
        e["dpi"] = "Tipo no válido"
    return e


def validar(p: Perfil) -> dict[str, str]:
    """Errores por campo; un diccionario vacío significa perfil válido."""
    e = _errores_de_tipo(p)
    bien = lambda *campos: all(c not in e for c in campos)  # noqa: E731
    if bien("nombre") and (msg := validar_nombre(p.nombre)):
        e["nombre"] = msg
    if bien("carpeta_salida") and p.carpeta_salida is not None \
            and (msg := validar_nombre(p.carpeta_salida)):
        e["carpeta_salida"] = msg.replace("El nombre", "La carpeta")
    if bien("formato") and p.formato not in FORMATOS + (ORIGEN,):
        e["formato"] = "Formato no admitido"
    if bien("unidad") and p.unidad not in UNIDADES:
        e["unidad"] = "Unidad no admitida"
    if bien("encuadre") and p.encuadre not in ENCUADRES + (ORIGEN,):
        e["encuadre"] = "Encuadre no admitido"
    if bien("ancla") and p.ancla not in ANCLAS:
        e["ancla"] = "Ancla no admitida"
    for campo in ("ancho", "alto"):
        v = getattr(p, campo)
        if bien(campo) and v is not None and not v > 0:
            e[campo] = "Debe ser mayor que 0"
    if bien("encuadre") and p.encuadre in ("recortar", "recortar_sin_escalar", "encajar"):
        for campo in ("ancho", "alto"):
            if getattr(p, campo) is None:
                e.setdefault(campo, "Obligatorio para recortar o encajar")
    elif bien("encuadre", "ancho", "alto") and p.encuadre == "limitar" \
            and p.ancho is None and p.alto is None:
        e["ancho"] = "Indica al menos el ancho o el alto"
    if bien("relleno") and not _HEX.match(p.relleno or ""):
        e["relleno"] = "Usa un color #RRGGBB"
    if bien("dpi") and p.dpi != ORIGEN and not p.dpi > 0:
        e["dpi"] = "Debe ser un entero mayor que 0"
    if bien("intento") and p.intento not in INTENTOS:
        e["intento"] = "Intento no admitido"
    if bien("calidad") and not 1 <= p.calidad <= 100:
        e["calidad"] = "Entre 1 y 100"
    if bien("compresion_png") and not 0 <= p.compresion_png <= 9:
        e["compresion_png"] = "Entre 0 y 9"
    if bien("compresion_tiff") and p.compresion_tiff not in COMPRESIONES_TIFF:
        e["compresion_tiff"] = "Compresión no admitida"
    if bien("metadatos") and p.metadatos not in METADATOS:
        e["metadatos"] = "Opción no admitida"
    if bien("icc") and p.icc != ORIGEN:
        try:
            esp = color.espacio(p.icc)
            # Con formato «origen», la imagen que no admita CMYK sale en TIFF.
            if esp == "CMYK" and bien("formato") and p.formato not in FORMATOS_CMYK + (ORIGEN,):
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
    if not isinstance(d, dict):
        raise PerfilError("El archivo del perfil no tiene el formato esperado")
    version = d.get("version", 1)
    if not _es_entero(version):
        raise PerfilError("La versión del perfil no es válida")
    if version > VERSION:
        raise PerfilError(f"El perfil usa la versión {version}; esta app admite hasta la {VERSION}. "
                          "Actualiza Perfilador.")
    # v2 añade «origen» y v3 «recortar_sin_escalar»: los datos anteriores valen tal cual.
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
    except (ValueError, TypeError, OSError) as e:  # incluye JSON y UnicodeDecodeError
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
    try:
        if p.icc not in (color.SRGB, ORIGEN):
            crudo = (rutas.icc_dir() / p.icc).read_bytes()
            datos["icc_embebido"] = {"nombre": p.icc, "datos": base64.b64encode(crudo).decode()}
        Path(destino).write_text(json.dumps(datos, ensure_ascii=False, indent=2),
                                 encoding="utf-8")
    except (color.ColorError, OSError) as e:
        raise PerfilError(f"No se pudo exportar «{nombre}»: {e}") from e


def leer_exportado(ruta: Path) -> Perfil:
    """Lee un perfil exportado e instala su ICC en la biblioteca. No lo guarda:
    quien llama decide qué hacer si el nombre ya existe."""
    nombre_arch = Path(ruta).name
    try:
        d = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise PerfilError(f"No se pudo leer «{nombre_arch}»: {e}") from e
    if not isinstance(d, dict):
        raise PerfilError(f"«{nombre_arch}» no es un perfil exportado válido")
    emb = d.pop("icc_embebido", None)
    try:
        p = desde_dict(d)
    except TypeError as e:
        raise PerfilError(f"«{nombre_arch}» tiene datos no válidos: {e}") from e
    if emb is not None:
        try:
            p.icc = color.instalar_icc_bytes(emb["nombre"], base64.b64decode(emb["datos"], validate=True))
        except (KeyError, TypeError, ValueError, OSError, color.ColorError) as e:
            raise PerfilError(f"El perfil ICC embebido en «{nombre_arch}» no es válido: {e}") from e
    return p
