# archivo: perfilador/gui/formulario.py
"""Formulario de edición de un perfil."""
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QDoubleValidator
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QColorDialog, QComboBox, QFileDialog,
                               QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QRadioButton, QSpinBox, QToolButton,
                               QVBoxLayout, QWidget)

from perfilador import color, imagen
from perfilador.geometria import ANCLAS
from perfilador.gui import ayuda
from perfilador.perfiles import ORIGEN, Perfil

IGUAL = "Igual al origen"
FORMATOS = [(ORIGEN, IGUAL), ("jpeg", "JPG"), ("png", "PNG"), ("tiff", "TIFF"), ("webp", "WebP"),
            ("heic", "HEIC")]
UNIDADES = [("px", "px"), ("cm", "cm"), ("in", "pulgadas")]
ENCUADRES = [(ORIGEN, IGUAL), ("recortar", "Recortar para llenar"),
             ("recortar_sin_escalar", "Recortar sin escalar"), ("encajar", "Encajar con relleno"),
             ("limitar", "Limitar")]
INTENTOS = [("perceptual", "Perceptual"), ("relativo", "Colorimétrico relativo")]
TIFF = [("ninguna", "Sin compresión"), ("lzw", "LZW"), ("zip", "ZIP")]
METADATOS = [("conservar", "Conservar todo"), ("quitar_gps", "Quitar solo la ubicación GPS"),
             ("quitar_todo", "Quitar todo")]
_CON_CALIDAD = ("jpeg", "webp", "heic", ORIGEN)


def _combo(opciones, campo: str | None = None) -> QComboBox:
    c = QComboBox()
    for clave, texto in opciones:
        c.addItem(texto, clave)
        _ayuda_opcion(c, c.count() - 1, campo, clave)
    return c


def _ayuda_opcion(combo: QComboBox, i: int, campo: str | None, clave) -> None:
    texto = ayuda.OPCIONES.get(campo, {}).get(clave)
    if texto:
        combo.setItemData(i, ayuda.html(texto), Qt.ItemDataRole.ToolTipRole)


def _elegir(combo: QComboBox, clave) -> None:
    i = combo.findData(clave)
    combo.setCurrentIndex(max(i, 0))


def _numero(texto: str) -> float | None:
    texto = texto.strip().replace(",", ".")
    if not texto:
        return None
    try:
        return float(texto)
    except ValueError:
        return 0.0      # la validación lo marcará como error


class FormularioPerfil(QWidget):
    cambiado = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cargando = False
        self.errores: dict[str, QLabel] = {}
        raiz = QVBoxLayout(self)

        g = QGroupBox("General")
        self._f_general = f = QFormLayout(g)
        self.nombre = QLineEdit()
        self.carpeta_salida = QLineEdit()
        self.carpeta_salida.setPlaceholderText("igual que el nombre")
        self.mostrar_en_finder = QCheckBox("Mostrar en el menú de clic derecho")
        self._fila(f, "Nombre", self.nombre, "nombre")
        self._fila(f, "Carpeta de salida", self.carpeta_salida, "carpeta_salida")
        f.addRow("", self.mostrar_en_finder)
        raiz.addWidget(g)

        g = QGroupBox("Formato y tamaño")
        self._f_formato = f = QFormLayout(g)
        self.formato = _combo(FORMATOS, "formato")
        self.calidad = QSpinBox(minimum=1, maximum=100)
        self.compresion_png = QSpinBox(minimum=0, maximum=9)
        self.compresion_tiff = _combo(TIFF, "compresion_tiff")
        self.ancho, self.alto = QLineEdit(), QLineEdit()
        for campo in (self.ancho, self.alto):
            campo.setValidator(QDoubleValidator(0.0, 100000.0, 3))
            campo.setPlaceholderText("libre")
        self.unidad = _combo(UNIDADES)
        self.dpi = QSpinBox(minimum=1, maximum=4800)
        self.dpi_origen = QCheckBox(IGUAL)
        self.no_ampliar = QCheckBox("No ampliar imágenes más pequeñas")
        self._fila(f, "Formato", self.formato, "formato")
        self._fila(f, "Calidad", self.calidad, "calidad")
        self._fila(f, "Compresión PNG", self.compresion_png, "compresion_png")
        self._fila(f, "Compresión TIFF", self.compresion_tiff, "compresion_tiff")
        tam = QHBoxLayout()
        tam.addWidget(QLabel("Ancho"))
        tam.addWidget(self.ancho)
        tam.addWidget(QLabel("Alto"))
        tam.addWidget(self.alto)
        tam.addWidget(self.unidad)
        self._fila_tamano = f.rowCount()
        self._fila(f, "Tamaño", tam, "ancho", extra_error="alto")
        fila_dpi = QHBoxLayout()
        fila_dpi.addWidget(self.dpi, 1)
        fila_dpi.addWidget(self.dpi_origen)
        self._fila(f, "DPI", fila_dpi, "dpi")
        self._fila_no_ampliar = f.rowCount()
        f.addRow("", self.no_ampliar)
        raiz.addWidget(g)

        g = QGroupBox("Encuadre")
        self._f_encuadre = f = QFormLayout(g)
        self.grupo_encuadre = QButtonGroup(self)
        caja = QGridLayout()
        self.radios_encuadre: dict[str, QRadioButton] = {}
        for i, (clave, texto) in enumerate(ENCUADRES):
            r = QRadioButton(texto)
            r.setToolTip(ayuda.html(ayuda.OPCIONES["encuadre"][clave]))
            self.radios_encuadre[clave] = r
            self.grupo_encuadre.addButton(r)
            caja.addWidget(r, i // 2, i % 2)
        f.addRow("Modo", caja)
        self.grupo_ancla = QButtonGroup(self)
        rejilla = QGridLayout()
        self.botones_ancla: dict[str, QToolButton] = {}
        for i, clave in enumerate(ANCLAS):
            b = QToolButton(checkable=True)
            b.setToolTip(clave)
            b.setFixedSize(22, 22)
            self.botones_ancla[clave] = b
            self.grupo_ancla.addButton(b)
            rejilla.addWidget(b, i // 3, i % 3)
        self._contenedor_ancla = QWidget()
        self._contenedor_ancla.setLayout(rejilla)
        f.addRow("Ancla", self._contenedor_ancla)
        rel = QHBoxLayout()
        self.relleno = QLineEdit()
        self.relleno.setMaxLength(7)
        self.boton_relleno = QPushButton("Elegir…")
        rel.addWidget(self.relleno)
        rel.addWidget(self.boton_relleno)
        self._fila(f, "Color de relleno", rel, "relleno")
        raiz.addWidget(g)

        g = QGroupBox("Color")
        self._f_color = f = QFormLayout(g)
        fila_icc = QHBoxLayout()
        self.icc = QComboBox()
        self.boton_importar_icc = QPushButton("Importar .icc…")
        self.boton_icc_imagen = QPushButton("Desde imagen…")
        self.boton_icc_imagen.setToolTip("Añade el perfil ICC incrustado en una imagen")
        fila_icc.addWidget(self.icc, 1)
        fila_icc.addWidget(self.boton_importar_icc)
        fila_icc.addWidget(self.boton_icc_imagen)
        self.info_icc = QLabel()
        self.intento = _combo(INTENTOS, "intento")
        self.punto_negro = QCheckBox("Compensación de punto negro")
        self._fila(f, "Perfil ICC", fila_icc, "icc")
        f.addRow("", self.info_icc)
        f.addRow("Intento", self.intento)
        f.addRow("", self.punto_negro)
        raiz.addWidget(g)

        g = QGroupBox("Metadatos")
        f = QFormLayout(g)
        self.metadatos = _combo(METADATOS, "metadatos")
        self.autor, self.copyright = QLineEdit(), QLineEdit()
        f.addRow("EXIF", self.metadatos)
        f.addRow("Autor", self.autor)
        f.addRow("Copyright", self.copyright)
        self._f_metadatos = f
        raiz.addWidget(g)
        raiz.addStretch(1)
        self._poner_ayudas()

        self.recargar_icc()
        for w in (self.nombre, self.carpeta_salida, self.ancho, self.alto, self.relleno,
                  self.autor, self.copyright):
            w.textChanged.connect(self._al_cambiar)
        for w in (self.formato, self.compresion_tiff, self.unidad, self.icc, self.intento,
                  self.metadatos):
            w.currentIndexChanged.connect(self._al_cambiar)
        for w in (self.calidad, self.compresion_png, self.dpi):
            w.valueChanged.connect(self._al_cambiar)
        for w in (self.mostrar_en_finder, self.no_ampliar, self.punto_negro, self.dpi_origen):
            w.toggled.connect(self._al_cambiar)
        self.grupo_encuadre.buttonToggled.connect(self._al_cambiar)
        self.grupo_ancla.buttonToggled.connect(self._al_cambiar)
        self.boton_relleno.clicked.connect(self._elegir_relleno)
        self.boton_importar_icc.clicked.connect(self._importar_icc)
        self.boton_icc_imagen.clicked.connect(self._icc_desde_imagen)
        self.set_perfil(Perfil("perfil"))

    # --- construcción -------------------------------------------------------
    def _poner_ayudas(self) -> None:
        """Ayuda emergente en la etiqueta de cada fila y en sus controles."""
        def poner(clave, form, campo, *otros):
            texto = ayuda.html(ayuda.CAMPOS[clave])
            for w in (campo, *otros):
                w.setToolTip(texto)
            if form is not None:
                etiqueta = self._etiqueta_de(form, campo)
                if etiqueta is not None:
                    etiqueta.setToolTip(texto)

        poner("carpeta_salida", self._f_general, self.carpeta_salida)
        poner("mostrar_en_finder", None, self.mostrar_en_finder)
        poner("formato", self._f_formato, self.formato)
        poner("calidad", self._f_formato, self.calidad)
        poner("compresion_png", self._f_formato, self.compresion_png)
        poner("compresion_tiff", self._f_formato, self.compresion_tiff)
        poner("tamano", self._f_formato, self.ancho, self.alto, self.unidad)
        poner("dpi", self._f_formato, self.dpi)
        poner("dpi_origen", None, self.dpi_origen)
        poner("no_ampliar", None, self.no_ampliar)
        poner("ancla", self._f_encuadre, self._contenedor_ancla)
        poner("relleno", self._f_encuadre, self.relleno, self.boton_relleno)
        poner("icc", self._f_color, self.icc)
        poner("intento", self._f_color, self.intento)
        poner("punto_negro", None, self.punto_negro)
        poner("metadatos", self._f_metadatos, self.metadatos)
        poner("autor", self._f_metadatos, self.autor)
        poner("copyright", self._f_metadatos, self.copyright)

    @staticmethod
    def _etiqueta_de(form: QFormLayout, widget: QWidget) -> QWidget | None:
        """Etiqueta de la fila del formulario que contiene `widget` (directo o anidado)."""
        def contiene(item) -> bool:
            if item.widget() is widget:
                return True
            lay = item.layout()
            return lay is not None and any(contiene(lay.itemAt(i)) for i in range(lay.count()))

        for fila in range(form.rowCount()):
            campo = form.itemAt(fila, QFormLayout.ItemRole.FieldRole)
            if campo is not None and contiene(campo):
                etiqueta = form.itemAt(fila, QFormLayout.ItemRole.LabelRole)
                return etiqueta.widget() if etiqueta else None
        return None

    def _fila(self, form: QFormLayout, etiqueta: str, campo, clave: str, extra_error=None):
        caja = QVBoxLayout()
        if isinstance(campo, QWidget):
            caja.addWidget(campo)
        else:
            caja.addLayout(campo)
        for k in filter(None, (clave, extra_error)):
            err = QLabel()
            err.setStyleSheet("color: #c0392b;")
            err.setVisible(False)
            self.errores[k] = err
            caja.addWidget(err)
        form.addRow(etiqueta, caja)

    def recargar_icc(self, elegir: str | None = None) -> None:
        actual = elegir or self.icc.currentData()
        self.icc.blockSignals(True)
        self.icc.clear()
        self.icc.addItem(IGUAL, ORIGEN)
        _ayuda_opcion(self.icc, 0, "icc", ORIGEN)
        self.icc.addItem(color.descripcion(color.SRGB), color.SRGB)
        for nombre in color.listar_icc():
            try:
                texto = f"{color.descripcion(nombre)} ({color.espacio(nombre)})"
            except color.ColorError:
                texto = f"{nombre} (no válido)"
            self.icc.addItem(texto, nombre)
        _elegir(self.icc, actual or color.SRGB)
        self.icc.blockSignals(False)
        self._actualizar_info_icc()

    # --- datos ---------------------------------------------------------------
    def set_perfil(self, p: Perfil) -> None:
        self._cargando = True
        try:
            self.nombre.setText(p.nombre)
            self.carpeta_salida.setText(p.carpeta_salida or "")
            self.mostrar_en_finder.setChecked(p.mostrar_en_finder)
            _elegir(self.formato, p.formato)
            self.calidad.setValue(p.calidad)
            self.compresion_png.setValue(p.compresion_png)
            _elegir(self.compresion_tiff, p.compresion_tiff)
            self.ancho.setText("" if p.ancho is None else f"{p.ancho:g}")
            self.alto.setText("" if p.alto is None else f"{p.alto:g}")
            _elegir(self.unidad, p.unidad)
            self.dpi_origen.setChecked(p.dpi == ORIGEN)
            self.dpi.setValue(72 if p.dpi == ORIGEN else p.dpi)
            self.no_ampliar.setChecked(p.no_ampliar)
            self.radios_encuadre.get(p.encuadre, self.radios_encuadre["limitar"]).setChecked(True)
            self.botones_ancla.get(p.ancla, self.botones_ancla["centro"]).setChecked(True)
            self.relleno.setText(p.relleno)
            self.recargar_icc(elegir=p.icc)
            if self.icc.currentData() != p.icc:      # ICC que ya no está en la biblioteca
                self.icc.addItem(f"{p.icc} (no encontrado)", p.icc)
                _elegir(self.icc, p.icc)
            _elegir(self.intento, p.intento)
            self.punto_negro.setChecked(p.punto_negro)
            _elegir(self.metadatos, p.metadatos)
            self.autor.setText(p.autor or "")
            self.copyright.setText(p.copyright or "")
        finally:
            self._cargando = False
        self._actualizar_visibilidad()
        self._actualizar_info_icc()

    def perfil(self) -> Perfil:
        encuadre = next((k for k, r in self.radios_encuadre.items() if r.isChecked()), "limitar")
        ancla = next((k for k, b in self.botones_ancla.items() if b.isChecked()), "centro")
        return Perfil(
            nombre=self.nombre.text(),
            carpeta_salida=self.carpeta_salida.text().strip() or None,
            mostrar_en_finder=self.mostrar_en_finder.isChecked(),
            formato=self.formato.currentData(),
            ancho=_numero(self.ancho.text()),
            alto=_numero(self.alto.text()),
            unidad=self.unidad.currentData(),
            no_ampliar=self.no_ampliar.isChecked(),
            encuadre=encuadre,
            ancla=ancla,
            relleno=self.relleno.text().strip().upper(),
            dpi=ORIGEN if self.dpi_origen.isChecked() else self.dpi.value(),
            icc=self.icc.currentData(),
            intento=self.intento.currentData(),
            punto_negro=self.punto_negro.isChecked(),
            calidad=self.calidad.value(),
            compresion_png=self.compresion_png.value(),
            compresion_tiff=self.compresion_tiff.currentData(),
            metadatos=self.metadatos.currentData(),
            autor=self.autor.text().strip() or None,
            copyright=self.copyright.text().strip() or None,
        )

    def mostrar_errores(self, errores: dict[str, str]) -> None:
        for clave, etiqueta in self.errores.items():
            etiqueta.setText(errores.get(clave, ""))
            etiqueta.setVisible(clave in errores)

    # --- comportamiento ------------------------------------------------------
    def _al_cambiar(self, *_):
        self._actualizar_visibilidad()
        self._actualizar_info_icc()
        if not self._cargando:
            self.cambiado.emit()

    def _actualizar_visibilidad(self) -> None:
        fmt = self.formato.currentData()
        self._f_formato.setRowVisible(1, fmt in _CON_CALIDAD)
        self._f_formato.setRowVisible(2, fmt in ("png", ORIGEN))
        self._f_formato.setRowVisible(3, fmt in ("tiff", ORIGEN))
        encuadre = next((k for k, r in self.radios_encuadre.items() if r.isChecked()), "limitar")
        self._f_formato.setRowVisible(self._fila_tamano, encuadre != ORIGEN)
        self._f_formato.setRowVisible(self._fila_no_ampliar,
                                      encuadre not in (ORIGEN, "recortar_sin_escalar"))
        self._f_encuadre.setRowVisible(1, encuadre in ("recortar", "recortar_sin_escalar"))
        self._f_encuadre.setRowVisible(2, encuadre in ("encajar", "recortar_sin_escalar"))
        self.dpi.setEnabled(not self.dpi_origen.isChecked())
        icc_origen = self.icc.currentData() == ORIGEN
        self._f_color.setRowVisible(2, not icc_origen)
        self._f_color.setRowVisible(3, not icc_origen)

    def _actualizar_info_icc(self) -> None:
        nombre = self.icc.currentData()
        if nombre == ORIGEN:
            self.info_icc.setText("Sin conversión: se conserva el perfil de cada imagen")
            return
        try:
            self.info_icc.setText(f"Espacio de color: {color.espacio(nombre)}")
        except (color.ColorError, TypeError):
            self.info_icc.setText("")

    def _elegir_relleno(self) -> None:
        c = QColorDialog.getColor(QColor(self.relleno.text() or "#FFFFFF"), self)
        if c.isValid():
            self.relleno.setText(c.name().upper())

    def _pedir_archivo_icc(self) -> Path | None:
        ruta, _ = QFileDialog.getOpenFileName(self, "Importar perfil ICC", "",
                                              "Perfiles ICC (*.icc *.icm)")
        return Path(ruta) if ruta else None

    def _pedir_imagen_icc(self) -> Path | None:
        patrones = " ".join(f"*{e}" for e in sorted(imagen.EXT_IMAGEN - imagen.EXT_RAW))
        ruta, _ = QFileDialog.getOpenFileName(self, "Perfil ICC de una imagen", "",
                                              f"Imágenes ({patrones})")
        return Path(ruta) if ruta else None

    def _importar_icc(self) -> None:
        self._añadir_icc(self._pedir_archivo_icc(), color.importar_icc)

    def _icc_desde_imagen(self) -> None:
        self._añadir_icc(self._pedir_imagen_icc(), imagen.importar_icc_de)

    def _añadir_icc(self, ruta: Path | None, importar) -> None:
        if not ruta:
            return
        try:
            nombre = importar(ruta)
        except (color.ColorError, imagen.ImagenError, OSError) as e:
            self.errores["icc"].setText(str(e))
            self.errores["icc"].setVisible(True)
            return
        self.errores["icc"].setVisible(False)
        self.recargar_icc(elegir=nombre)
        self._al_cambiar()
