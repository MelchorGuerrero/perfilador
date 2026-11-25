# archivo: perfilador/gui/dialogos.py
"""Diálogo para elegir perfil y ventana de progreso."""
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QListWidget, QProgressBar,
                               QPushButton, QVBoxLayout)


class DialogoElegirPerfil(QDialog):
    def __init__(self, nombres: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Perfilador")
        self.lista = QListWidget()
        self.lista.addItems(nombres)
        if nombres:
            self.lista.setCurrentRow(0)
        botones = QDialogButtonBox()
        self.boton_procesar = botones.addButton("Procesar", QDialogButtonBox.ButtonRole.AcceptRole)
        botones.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        self.lista.itemDoubleClicked.connect(lambda _: self.accept())
        self.boton_procesar.setEnabled(bool(nombres))
        caja = QVBoxLayout(self)
        caja.addWidget(QLabel("Elige el perfil:" if nombres else
                              "No hay perfiles. Crea uno en Perfilador."))
        caja.addWidget(self.lista)
        caja.addWidget(botones)

    def elegido(self) -> str | None:
        item = self.lista.currentItem()
        return item.text() if item else None


class VentanaProgreso(QDialog):
    def __init__(self, titulo: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.cancelado = False
        self.carpeta = None
        self._terminado = False
        self.barra = QProgressBar()
        self.etiqueta = QLabel("Preparando…")
        self.boton_cancelar = QPushButton("Cancelar")
        self.boton_abrir = QPushButton("Abrir carpeta")
        self.boton_cerrar = QPushButton("Cerrar")
        self.boton_abrir.hide()
        self.boton_cerrar.hide()
        self.boton_cancelar.clicked.connect(self._cancelar)
        self.boton_cerrar.clicked.connect(self.accept)
        self.boton_abrir.clicked.connect(self._abrir)
        caja = QVBoxLayout(self)
        for w in (self.etiqueta, self.barra, self.boton_cancelar, self.boton_abrir,
                  self.boton_cerrar):
            caja.addWidget(w)
        self.resize(420, 140)

    def _cancelar(self):
        self.cancelado = True
        self.boton_cancelar.setEnabled(False)
        self.etiqueta.setText("Cancelando…")

    def _abrir(self):
        from perfilador import plataforma
        if self.carpeta:
            plataforma.actual().abrir_carpeta(self.carpeta)

    def actualizar(self, hecho: int, total: int, archivo: str) -> None:
        self.barra.setMaximum(total)
        self.barra.setValue(hecho)
        if not self.cancelado:
            self.etiqueta.setText(f"{hecho} de {total} · {archivo}")

    def terminar(self, texto: str, carpeta) -> None:
        self._terminado = True
        self.carpeta = carpeta
        self.etiqueta.setText(texto)
        self.boton_cancelar.hide()
        self.boton_abrir.setVisible(carpeta is not None)
        self.boton_cerrar.show()

    def closeEvent(self, e):
        if not self._terminado:
            self._cancelar()        # cerrar mientras procesa equivale a cancelar
            e.ignore()
        else:
            super().closeEvent(e)

    def reject(self):
        if not self._terminado:
            self._cancelar()        # Esc mientras procesa equivale a cancelar
        else:
            super().reject()
