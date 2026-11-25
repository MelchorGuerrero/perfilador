# archivo: perfilador/gui/previa.py
"""Panel de vista previa: original con el marco de recorte y resultado."""
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from perfilador import imagen, perfiles
from perfilador.gui.qtimagen import a_pixmap
from perfilador.perfiles import Perfil

LADO = 320


def _tamano_legible(n: int) -> str:
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidad == "GB":
            return f"{n:.0f} {unidad}" if unidad == "B" else f"{n:.1f} {unidad}".replace(".", ",")
        n /= 1024
    return ""


class _Senales(QObject):
    listo = Signal(int, object)       # generación, Previa
    fallo = Signal(int, str)


class _Trabajo(QRunnable):
    def __init__(self, gen: int, perfil: Perfil, ruta: Path, senales: _Senales):
        super().__init__()
        self.gen, self.perfil, self.ruta, self.senales = gen, perfil, ruta, senales

    def run(self):
        try:
            self.senales.listo.emit(self.gen, imagen.vista_previa(self.perfil, self.ruta, LADO))
        except Exception as e:  # noqa: BLE001
            self.senales.fallo.emit(self.gen, str(e))


class PanelPrevia(QWidget):
    imagen_elegida = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ruta: Path | None = None
        self._perfil: Perfil | None = None
        self._gen = 0
        self._senales = _Senales()
        self._senales.listo.connect(self._al_terminar)
        self._senales.fallo.connect(self._al_fallar)
        self._temporizador = QTimer(self, singleShot=True, interval=300)
        self._temporizador.timeout.connect(self._lanzar)

        self.boton = QPushButton("Elegir imagen…")
        self.boton.clicked.connect(self._elegir)
        self.original, self.resultado = QLabel(), QLabel()
        for etiqueta in (self.original, self.resultado):
            etiqueta.setFixedSize(LADO, LADO)
            etiqueta.setAlignment(Qt.AlignmentFlag.AlignCenter)
            etiqueta.setStyleSheet("background: #2b2b2b; border-radius: 6px;")
        self.info = QLabel("Elige una imagen de muestra para ver el resultado.")
        fila = QHBoxLayout()
        fila.addWidget(self.original)
        fila.addWidget(QLabel("→"))
        fila.addWidget(self.resultado)
        caja = QVBoxLayout(self)
        cabecera = QHBoxLayout()
        cabecera.addWidget(QLabel("<b>Vista previa</b>"))
        cabecera.addStretch(1)
        cabecera.addWidget(self.boton)
        caja.addLayout(cabecera)
        caja.addLayout(fila)
        caja.addWidget(self.info)

    def _pedir_imagen(self) -> Path | None:
        ruta, _ = QFileDialog.getOpenFileName(self, "Imagen de muestra", "",
                                              "Imágenes (*.jpg *.jpeg *.png *.tif *.tiff *.webp "
                                              "*.heic *.heif *.cr2 *.cr3 *.nef *.arw *.dng)")
        return Path(ruta) if ruta else None

    def _elegir(self):
        ruta = self._pedir_imagen()
        if ruta:
            self.set_imagen(ruta)

    def set_imagen(self, ruta: Path) -> None:
        self._ruta = Path(ruta)
        self.imagen_elegida.emit()
        self._temporizador.start()

    def set_perfil(self, p: Perfil) -> None:
        self._perfil = p
        self._temporizador.start()

    def _lanzar(self):
        self._gen += 1      # invalida cualquier resultado en vuelo
        if not (self._ruta and self._perfil):
            return
        if perfiles.validar(self._perfil):
            self.info.setText("Corrige los errores del perfil para ver la vista previa.")
            return
        self.info.setText("Generando vista previa…")
        QThreadPool.globalInstance().start(_Trabajo(self._gen, self._perfil, self._ruta,
                                                    self._senales))

    def _al_terminar(self, gen: int, v):
        if gen != self._gen:
            return      # resultado viejo: el perfil cambió mientras se calculaba
        pm = a_pixmap(v.original)
        if v.marco:
            pintor = QPainter(pm)
            pintor.setPen(QPen(QColor("#00c2ff"), 2))
            x0, y0, x1, y1 = v.marco
            pintor.drawRect(x0, y0, x1 - x0 - 1, y1 - y0 - 1)
            pintor.end()
        self.original.setPixmap(pm)
        self.resultado.setPixmap(a_pixmap(v.resultado))
        ancho, alto = v.tamano
        self.info.setText(f"{ancho}×{alto} px · {v.modo} · ~{_tamano_legible(v.bytes_estimados)}")

    def _al_fallar(self, gen: int, mensaje: str):
        if gen == self._gen:
            self.info.setText(f"No se pudo generar la vista previa: {mensaje}")
