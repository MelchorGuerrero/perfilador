# archivo: perfilador/gui/app.py
"""Puntos de entrada con interfaz: editor, elegir perfil y procesar con progreso."""
import sys
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QApplication

from perfilador import lote, perfiles
from perfilador.cli import SALIDA_ERRORES, SALIDA_OK, SALIDA_USO, UMBRAL_PROGRESO
from perfilador.gui.dialogos import DialogoElegirPerfil, VentanaProgreso
from perfilador.mac import sistema


def _app() -> QApplication:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Perfilador")
    return app


def abrir_editor() -> int:
    from perfilador.gui.ventana import VentanaPrincipal
    app = _app()
    v = VentanaPrincipal()
    v.show()
    return app.exec()


class TrabajoLote(QThread):
    progreso = Signal(int, int, str)
    terminado = Signal(object)

    def __init__(self, perfil, rutas, ventana: VentanaProgreso):
        super().__init__()
        self.perfil, self.rutas, self.ventana = perfil, rutas, ventana
        self.resumen = None

    def run(self):
        try:
            self.resumen = lote.procesar(
                self.perfil, self.rutas,
                progreso=lambda h, t, r: self.progreso.emit(h, t, Path(r).name),
                cancelado=lambda: self.ventana.cancelado)
        except Exception as e:  # noqa: BLE001 - la ventana de progreso debe poder cerrarse
            self.resumen = lote.Resumen(total=len(self.rutas),
                                        errores=[(Path("."), f"Error inesperado: {e}")])
        self.terminado.emit(self.resumen)


def _codigo(resumen) -> int:
    return SALIDA_ERRORES if resumen.errores else SALIDA_OK


def iniciar_con_progreso(perfil, rutas) -> tuple[VentanaProgreso, TrabajoLote]:
    """Muestra la ventana de progreso y lanza el lote en un hilo."""
    _app()
    ventana = VentanaProgreso(f"Perfilador: {perfil.nombre}")
    trabajo = TrabajoLote(perfil, rutas, ventana)
    trabajo.progreso.connect(ventana.actualizar)

    def fin(resumen):
        texto = sistema.texto_resumen(resumen, perfil.nombre)
        ventana.terminar(texto, resumen.carpetas[0] if resumen.carpetas else None)
        sistema.notificar("Perfilador", texto)

    trabajo.terminado.connect(fin)
    ventana.show()
    trabajo.start()
    return ventana, trabajo


def procesar_con_gui(perfil, rutas: list[Path]) -> int:
    """Lotes pequeños: solo notificación. Lotes de UMBRAL_PROGRESO o más: ventana de progreso."""
    if len(lote.planificar(perfil, rutas)) < UMBRAL_PROGRESO:
        resumen = lote.procesar(perfil, rutas)
        sistema.notificar("Perfilador", sistema.texto_resumen(resumen, perfil.nombre))
        return _codigo(resumen)
    app = _app()
    ventana, trabajo = iniciar_con_progreso(perfil, rutas)
    ventana.finished.connect(app.quit)
    app.exec()
    trabajo.wait()
    return _codigo(trabajo.resumen)


def elegir_y_procesar(rutas: list[Path]) -> int:
    _app()
    dialogo = DialogoElegirPerfil(perfiles.listar())
    if not dialogo.exec() or not dialogo.elegido():
        return SALIDA_OK
    try:
        perfil = perfiles.cargar(dialogo.elegido())
    except perfiles.PerfilError as e:
        print(f"perfilador: {e}", file=sys.stderr)
        return SALIDA_USO
    return procesar_con_gui(perfil, rutas)
