# archivo: perfilador/gui/qtimagen.py
"""Conversión de imágenes Pillow a QPixmap."""
from PIL import Image
from PySide6.QtGui import QImage, QPixmap


def a_pixmap(img: Image.Image) -> QPixmap:
    rgb = img.convert("RGB")
    datos = rgb.tobytes()
    q = QImage(datos, rgb.width, rgb.height, 3 * rgb.width, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(q.copy())
