# archivo: perfilador/gui/ventana.py
"""Ventana principal: lista de perfiles, formulario y vista previa."""
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QListWidget, QMainWindow,
                               QMessageBox, QPushButton, QScrollArea, QSplitter, QVBoxLayout,
                               QWidget)

from perfilador import color, perfiles, plataforma
from perfilador.gui.formulario import FormularioPerfil
from perfilador.gui.previa import PanelPrevia
from perfilador.perfiles import Perfil, PerfilError

MARCA = "• "


class VentanaPrincipal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Perfilador")
        self._actual: str | None = None
        self._guardado: Perfil | None = None
        self._cambiando_seleccion = False

        self.lista = QListWidget()
        self.boton_nuevo = QPushButton("+")
        self.boton_duplicar = QPushButton("Duplicar")
        self.boton_borrar = QPushButton("Borrar")
        self.boton_importar = QPushButton("Importar…")
        self.boton_exportar = QPushButton("Exportar…")
        izq = QVBoxLayout()
        izq.addWidget(self.lista, 1)
        fila = QHBoxLayout()
        for b in (self.boton_nuevo, self.boton_duplicar, self.boton_borrar):
            fila.addWidget(b)
        izq.addLayout(fila)
        izq.addWidget(self.boton_importar)
        izq.addWidget(self.boton_exportar)
        panel_izq = QWidget()
        panel_izq.setLayout(izq)

        self.formulario = FormularioPerfil()
        self.boton_guardar = QPushButton("Guardar")
        self.previa = PanelPrevia()
        desplazable = QScrollArea()
        desplazable.setWidgetResizable(True)
        desplazable.setWidget(self.formulario)
        # Botón siempre visible para abrir o cerrar la vista previa: en macOS el asa del
        # divisor no se dibuja y, colapsada, queda en el borde inferior de la ventana, donde
        # arrastrar redimensiona la ventana en vez de mover el divisor.
        self.boton_previa = QPushButton("Vista previa")
        self.boton_previa.setCheckable(True)
        der = QVBoxLayout()
        cab = QHBoxLayout()
        cab.addWidget(self.boton_previa)
        cab.addStretch(1)
        cab.addWidget(self.boton_guardar)
        der.addLayout(cab)
        # La vista previa va en un divisor vertical: se arrastra el asa hacia abajo para
        # colapsarla (y hacia arriba para recuperarla).
        self.division_vertical = QSplitter(Qt.Orientation.Vertical)
        self.division_vertical.addWidget(desplazable)
        self.division_vertical.addWidget(self.previa)
        self.division_vertical.setStretchFactor(0, 1)
        self.division_vertical.setCollapsible(0, False)
        self.division_vertical.setCollapsible(1, True)
        self.division_vertical.setSizes([1, 0])     # sin imagen de muestra: colapsada
        self.previa.imagen_elegida.connect(self._mostrar_previa)
        self.boton_previa.toggled.connect(self._alternar_previa)
        self.division_vertical.splitterMoved.connect(self._sincronizar_boton_previa)
        der.addWidget(self.division_vertical, 1)
        panel_der = QWidget()
        panel_der.setLayout(der)

        division = QSplitter()
        division.addWidget(panel_izq)
        division.addWidget(panel_der)
        division.setStretchFactor(1, 1)
        self.setCentralWidget(division)

        capa = plataforma.actual()
        menu = self.menuBar().addMenu(capa.NOMBRE_MENU)
        menu.addAction(f"Reinstalar acciones de {capa.NOMBRE_MENU}",
                       self._sincronizar_acciones)
        menu.addAction(f"Quitar acciones de {capa.NOMBRE_MENU}", self._quitar_acciones)
        if capa.desinstalar is not None:
            menu.addSeparator()
            menu.addAction("Desinstalar Perfilador…", self.desinstalar)
        self._desinstalada = False

        self.lista.currentRowChanged.connect(self._al_elegir_fila)
        self.formulario.cambiado.connect(self._al_editar)
        self.boton_guardar.clicked.connect(self.guardar)
        self.boton_nuevo.clicked.connect(self.nuevo)
        self.boton_duplicar.clicked.connect(self.duplicar)
        self.boton_borrar.clicked.connect(self.borrar)
        self.boton_importar.clicked.connect(self.importar)
        self.boton_exportar.clicked.connect(self.exportar)

        if not perfiles.listar():
            perfiles.guardar(Perfil("cliente1"))
            self._sincronizar_acciones()
        elif getattr(sys, "frozen", False):
            # La app empaquetada pudo cambiar de sitio (p. ej., abierta antes desde el .dmg):
            # se vuelven a escribir las acciones en cada arranque. Diferido para que un aviso
            # salga con la ventana ya visible.
            QTimer.singleShot(0, self._sincronizar_acciones)
        self._recargar_lista(elegir=perfiles.listar()[0])
        self.resize(1000, 900)

    def _mostrar_previa(self) -> None:
        """Al elegir una imagen, abre la vista previa si estaba colapsada."""
        self.boton_previa.setChecked(True)

    def _alternar_previa(self, abrir: bool) -> None:
        tamanos = self.division_vertical.sizes()
        total = sum(tamanos)
        if abrir and tamanos[1] == 0:
            self.division_vertical.setSizes([total // 2, total - total // 2])
        elif not abrir and tamanos[1] > 0:
            self.division_vertical.setSizes([total, 0])

    def _sincronizar_boton_previa(self, *_) -> None:
        """Si el usuario arrastra el asa, el botón refleja si la vista previa está abierta."""
        abierta = self.division_vertical.sizes()[1] > 0
        if self.boton_previa.isChecked() != abierta:
            self.boton_previa.blockSignals(True)
            self.boton_previa.setChecked(abierta)
            self.boton_previa.blockSignals(False)

    # --- diálogos (se reemplazan en los tests) -------------------------------
    def _confirmar(self, texto: str) -> bool:
        return QMessageBox.question(self, "Perfilador", texto) == QMessageBox.StandardButton.Yes

    def _informar(self, texto: str) -> None:
        QMessageBox.information(self, "Perfilador", texto)

    def _preguntar_desinstalar(self) -> bool | None:
        """None si se cancela; si no, si hay que borrar también los perfiles."""
        caja = QMessageBox(self)
        caja.setIcon(QMessageBox.Icon.Warning)
        caja.setText("¿Desinstalar Perfilador?")
        caja.setInformativeText(
            "Se quitarán las Acciones rápidas y se borrará Perfilador.app de forma definitiva "
            "(no va a la Papelera). Esto no se puede deshacer.")
        casilla = QCheckBox("Borrar también mis perfiles")
        caja.setCheckBox(casilla)
        desinstalar = caja.addButton("Desinstalar", QMessageBox.ButtonRole.DestructiveRole)
        cancelar = caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.setDefaultButton(cancelar)
        caja.exec()
        return casilla.isChecked() if caja.clickedButton() is desinstalar else None

    def _preguntar_descartar(self) -> str:
        """«guardar», «descartar» o «cancelar»."""
        r = QMessageBox.question(
            self, "Perfilador", "Hay cambios sin guardar. ¿Guardarlos?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel)
        return {QMessageBox.StandardButton.Save: "guardar",
                QMessageBox.StandardButton.Discard: "descartar"}.get(r, "cancelar")

    def _preguntar_reemplazo(self, nombre: str) -> str:
        """«reemplazar», «renombrar» o «cancelar»."""
        caja = QMessageBox(self)
        caja.setText(f"Ya existe un perfil «{nombre}».")
        reemplazar = caja.addButton("Reemplazar", QMessageBox.ButtonRole.DestructiveRole)
        renombrar = caja.addButton("Guardar como copia", QMessageBox.ButtonRole.AcceptRole)
        caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.exec()
        return {reemplazar: "reemplazar", renombrar: "renombrar"}.get(caja.clickedButton(),
                                                                      "cancelar")

    def _avisar(self, texto: str) -> None:
        QMessageBox.warning(self, "Perfilador", texto)

    def _pedir_ruta_exportar(self, sugerido: str) -> Path | None:
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar perfil", sugerido, "Perfil (*.json)")
        return Path(ruta) if ruta else None

    def _pedir_ruta_importar(self) -> Path | None:
        ruta, _ = QFileDialog.getOpenFileName(self, "Importar perfil", "", "Perfil (*.json)")
        return Path(ruta) if ruta else None

    # --- estado ----------------------------------------------------------------
    def sucio(self) -> bool:
        return self._guardado is not None and self.formulario.perfil() != self._guardado

    def errores_actuales(self) -> dict[str, str]:
        p = self.formulario.perfil()
        errores = perfiles.validar(p)
        if "nombre" not in errores and p.nombre != self._actual and perfiles.existe(p.nombre):
            errores["nombre"] = "Ya existe un perfil con ese nombre"
        return errores

    def _recargar_lista(self, elegir: str | None) -> None:
        self._cambiando_seleccion = True
        self.lista.clear()
        nombres = perfiles.listar()
        self.lista.addItems(nombres)
        self._cambiando_seleccion = False
        if elegir in nombres:
            self.lista.setCurrentRow(nombres.index(elegir))
        elif nombres:
            self.lista.setCurrentRow(0)
        else:
            self._actual = self._guardado = None

    def _cargar(self, nombre: str) -> None:
        try:
            p = perfiles.cargar(nombre)
        except PerfilError as e:
            self._avisar(str(e))
            self._seleccionar_sin_eventos(self._actual)
            return
        self._actual, self._guardado = nombre, p
        self.formulario.set_perfil(p)
        self._al_editar()

    def _al_elegir_fila(self, fila: int) -> None:
        if self._cambiando_seleccion or fila < 0:
            return
        nombre = self.lista.item(fila).text().removeprefix(MARCA)
        if nombre == self._actual:
            return
        if not self._puede_salir_del_actual():
            self._seleccionar_sin_eventos(self._actual)
            return
        self._seleccionar_sin_eventos(nombre)   # guardar() pudo recargar la lista
        self._cargar(nombre)

    def _seleccionar_sin_eventos(self, nombre: str | None) -> None:
        self._cambiando_seleccion = True
        for i in range(self.lista.count()):
            if self.lista.item(i).text().removeprefix(MARCA) == nombre:
                self.lista.setCurrentRow(i)
        self._cambiando_seleccion = False

    def _al_editar(self) -> None:
        errores = self.errores_actuales()
        self.formulario.mostrar_errores(errores)
        sucio = self.sucio()
        self.boton_guardar.setEnabled(sucio and not errores)
        for i in range(self.lista.count()):
            item = self.lista.item(i)
            nombre = item.text().removeprefix(MARCA)
            item.setText((MARCA if sucio and nombre == self._actual else "") + nombre)
        self.previa.set_perfil(self.formulario.perfil())

    def _sincronizar_acciones(self) -> None:
        capa = plataforma.actual()
        try:
            capa.sincronizar(perfiles.cargar_todos())
        except OSError as e:
            self._avisar(f"No se pudieron actualizar las acciones de {capa.NOMBRE_MENU}: {e}")

    def _quitar_acciones(self) -> None:
        capa = plataforma.actual()
        try:
            capa.quitar()
        except OSError as e:
            self._avisar(f"No se pudieron quitar las acciones de {capa.NOMBRE_MENU}: {e}")

    # --- acciones ----------------------------------------------------------------
    def guardar(self) -> bool:
        if self.errores_actuales():
            return False
        p = self.formulario.perfil()
        try:
            if self._actual and p.nombre != self._actual:
                perfiles.renombrar(self._actual, p.nombre)
            perfiles.guardar(p)
        except PerfilError as e:
            self._avisar(str(e))
            return False
        self._sincronizar_acciones()
        self._actual, self._guardado = p.nombre, p
        self._recargar_lista(elegir=p.nombre)
        self._al_editar()
        return True

    def _puede_salir_del_actual(self) -> bool:
        if not self.sucio():
            return True
        decision = self._preguntar_descartar()
        if decision == "descartar":
            return True
        if decision == "guardar":
            if self.guardar():
                return True
            self._avisar("Corrige los errores antes de guardar.")
        return False

    def _salir_confirmado(self) -> bool:
        """Como _puede_salir_del_actual, pero tras confirmar deja el perfil como no sucio
        para que la recarga de la lista no vuelva a preguntar."""
        if not self._puede_salir_del_actual():
            return False
        self._actual = self._guardado = None
        return True

    def nuevo(self) -> None:
        if not self._salir_confirmado():
            return
        p = Perfil(perfiles.nombre_libre("perfil nuevo"))
        perfiles.guardar(p)
        self._sincronizar_acciones()
        self._actual = None
        self._recargar_lista(elegir=p.nombre)

    def duplicar(self) -> None:
        if not self._actual:
            return
        if not self._puede_salir_del_actual():
            return
        origen = self._actual   # tras guardar() pudo cambiar por un renombre
        try:
            copia = perfiles.duplicar(origen)
        except PerfilError as e:
            self._avisar(str(e))
            return
        self._actual = self._guardado = None
        self._sincronizar_acciones()
        self._recargar_lista(elegir=copia.nombre)

    def borrar(self) -> None:
        if not self._actual or not self._confirmar(f"¿Borrar el perfil «{self._actual}»?"):
            return
        perfiles.borrar(self._actual)
        self._actual = self._guardado = None
        if not perfiles.listar():
            perfiles.guardar(Perfil("cliente1"))
        self._sincronizar_acciones()
        self._recargar_lista(elegir=None)

    def exportar(self) -> None:
        if not self._actual:
            return
        ruta = self._pedir_ruta_exportar(f"{self._actual}.json")
        if ruta:
            try:
                perfiles.exportar(self._actual, ruta)
            except (PerfilError, color.ColorError, OSError) as e:
                self._avisar(str(e))

    def importar(self) -> None:
        ruta = self._pedir_ruta_importar()
        if not ruta:
            return
        try:
            p = perfiles.leer_exportado(ruta)
        except PerfilError as e:
            self._avisar(str(e))
            return
        if perfiles.existe(p.nombre):
            decision = self._preguntar_reemplazo(p.nombre)
            if decision == "cancelar":
                return
            if decision == "renombrar":
                p.nombre = perfiles.nombre_libre(p.nombre)
        if not self._salir_confirmado():
            return
        try:
            perfiles.guardar(p)
        except PerfilError as e:
            self._avisar(f"El perfil importado no es válido: {e.errores or e}")
            nombres = perfiles.listar()
            self._recargar_lista(elegir=nombres[0] if nombres else None)
            return
        self._sincronizar_acciones()
        self._recargar_lista(elegir=p.nombre)

    def desinstalar(self) -> None:
        """Quita acciones, perfiles (si se pide) y la app; luego cierra sin preguntar nada,
        porque «Guardar» volvería a crear los perfiles recién borrados."""
        borrar_perfiles = self._preguntar_desinstalar()
        if borrar_perfiles is None:
            return
        try:
            hecho = plataforma.actual().desinstalar(borrar_perfiles)
        except OSError as e:
            self._avisar(f"No se pudo terminar la desinstalación: {e}")
            return
        self._informar("\n".join(hecho))
        self._desinstalada = True
        self.close()

    def closeEvent(self, e):
        if self._desinstalada or self._puede_salir_del_actual():
            e.accept()
        else:
            e.ignore()
