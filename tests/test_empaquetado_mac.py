# archivo: tests/test_empaquetado_mac.py
import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MAC = REPO / "empaquetado" / "mac"
SVG = REPO / "empaquetado" / "linux" / "perfilador.svg"


def _cargar(nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, MAC / f"{nombre}.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_icono_nombres_son_los_de_iconutil():
    icono = _cargar("icono")
    assert icono.nombres() == {
        "icon_16x16.png": 16, "icon_16x16@2x.png": 32,
        "icon_32x32.png": 32, "icon_32x32@2x.png": 64,
        "icon_128x128.png": 128, "icon_128x128@2x.png": 256,
        "icon_256x256.png": 256, "icon_256x256@2x.png": 512,
        "icon_512x512.png": 512, "icon_512x512@2x.png": 1024,
    }


def test_icono_genera_el_iconset_completo(tmp_path, qapp):
    from PySide6.QtGui import QImage
    icono = _cargar("icono")
    escritos = icono.generar(SVG, tmp_path / "perfilador.iconset")
    assert sorted(p.name for p in escritos) == sorted(icono.nombres())
    for p in escritos:
        img = QImage(str(p))
        lado = icono.nombres()[p.name]
        assert (img.width(), img.height()) == (lado, lado)
    grande = QImage(str(tmp_path / "perfilador.iconset" / "icon_512x512@2x.png"))
    assert any(grande.pixelColor(x, y).alpha() > 0
               for x in range(0, 1024, 32) for y in range(0, 1024, 32))
