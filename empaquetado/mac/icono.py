# archivo: empaquetado/mac/icono.py
"""Convierte el SVG del icono en una carpeta .iconset para `iconutil -c icns` (macOS).

Uso: python icono.py <icono.svg> <carpeta.iconset>
"""
import os
import sys
from pathlib import Path

TAMANOS = (16, 32, 128, 256, 512)


def nombres() -> dict[str, int]:
    """Nombre de cada PNG del iconset → lado en píxeles."""
    r = {}
    for t in TAMANOS:
        r[f"icon_{t}x{t}.png"] = t
        r[f"icon_{t}x{t}@2x.png"] = t * 2
    return r


def generar(svg: Path, destino: Path) -> list[Path]:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    _app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841 - debe vivir
    render = QSvgRenderer(str(svg))
    if not render.isValid():
        raise ValueError(f"SVG no válido: {svg}")
    destino.mkdir(parents=True, exist_ok=True)
    escritos = []
    for nombre, lado in nombres().items():
        img = QImage(lado, lado, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        pintor = QPainter(img)
        render.render(pintor)
        pintor.end()
        ruta = destino / nombre
        if not img.save(str(ruta), "PNG"):
            raise OSError(f"No se pudo escribir {ruta}")
        escritos.append(ruta)
    return escritos


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    generar(Path(sys.argv[1]), Path(sys.argv[2]))
