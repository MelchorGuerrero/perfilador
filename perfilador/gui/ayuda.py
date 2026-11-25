# archivo: perfilador/gui/ayuda.py
"""Textos de las ayudas emergentes (tooltips) del formulario de perfil.

Se muestran al pasar el ratón por la etiqueta o el control. Se envuelven en HTML con un
ancho fijo para que Qt ajuste las líneas: ni una sola muy larga ni una columna estrecha.
"""

CAMPOS = {
    "carpeta_salida": "Nombre de la carpeta donde se guardan los resultados, junto a las fotos "
                      "originales. Si se deja vacío, se usa el nombre del perfil.",
    "mostrar_en_finder": "Muestra este perfil en el menú de clic derecho del gestor de archivos "
                         "(Nemo en Linux, Finder en macOS).",
    "formato": "Tipo de archivo de salida. <b>JPG</b>: fotos, archivos ligeros. <b>PNG</b>: sin "
               "pérdida, admite transparencia. <b>TIFF</b>: sin pérdida, para imprenta (admite "
               "CMYK). <b>WebP</b> y <b>HEIC</b>: más ligeros que JPG con la misma calidad.",
    "calidad": "Compresión con pérdida de JPG, WebP y HEIC: más calidad, más peso. Entre 85 y 90 "
               "la diferencia con el original casi no se nota.",
    "compresion_png": "PNG no pierde calidad nunca: 0 es rápido y pesa más; 9 es más lento y pesa "
                      "menos. La imagen es idéntica en todos los niveles.",
    "compresion_tiff": "Compresión sin pérdida del TIFF. LZW es la más compatible; ZIP suele pesar "
                       "algo menos; sin compresión es la opción más segura para programas antiguos.",
    "tamano": "Tamaño de salida. Lo que se hace con él depende del Encuadre. En cm o pulgadas se "
              "convierte a píxeles con el DPI. En <b>Limitar</b> puedes dejar un lado vacío para "
              "que quede libre.",
    "dpi": "Puntos por pulgada: indica a qué tamaño se imprime la imagen. No cambia los píxeles, "
           "salvo que el tamaño esté en cm o pulgadas. WebP y HEIC no lo guardan.",
    "dpi_origen": "Escribe el mismo DPI que tenga cada foto original (si no lo indica, no se "
                  "escribe ninguno).",
    "no_ampliar": "Si la foto es más pequeña que el tamaño pedido, no se agranda: agrandar "
                  "inventa píxeles y la imagen pierde nitidez.",
    "ancla": "Qué parte de la foto se conserva al recortar: por ejemplo, arriba conserva la parte "
             "superior y recorta por abajo.",
    "relleno": "Color del espacio vacío al encajar, o al recortar sin escalar una foto más pequeña "
               "que el cuadro. También es el fondo al quitar transparencias (por ejemplo, de un "
               "PNG transparente a JPG).",
    "icc": "Espacio de color de salida. <b>sRGB</b>: web y pantallas (el más seguro). <b>Adobe "
           "RGB</b> o <b>Display P3</b>: más colores, para pantallas de gama amplia o fotógrafos. "
           "<b>CMYK</b>: imprenta (solo JPG o TIFF).",
    "intento": "Cómo se adaptan los colores que no caben en el perfil de destino (por ejemplo, un "
               "verde muy saturado al pasar a CMYK).",
    "punto_negro": "Ajusta el negro más profundo del original al del destino, para que las sombras "
                   "no se vean grises ni pierdan detalle. Conviene dejarlo activado, sobre todo "
                   "al pasar a CMYK.",
    "metadatos": "Datos guardados dentro de la foto: cámara, fecha, ajustes y, en móviles, la "
                 "ubicación GPS donde se tomó.",
    "autor": "Se escribe en los datos EXIF de cada archivo como autor.",
    "copyright": "Se escribe en los datos EXIF de cada archivo como aviso de derechos.",
}

OPCIONES = {
    "formato": {
        "origen": "Cada imagen se guarda en su mismo formato. RAW sale en TIFF y BMP/GIF en PNG.",
        "jpeg": "Fotos para web, correo o redes. Siempre con extensión .jpg.",
        "png": "Sin pérdida y con transparencia. Pesa más que JPG en fotos.",
        "tiff": "Sin pérdida; para imprenta y archivo. Admite CMYK.",
        "webp": "Más ligero que JPG con la misma calidad; admite transparencia.",
        "heic": "Formato de los iPhone: muy ligero, pero no todos los programas lo abren.",
    },
    "encuadre": {
        "origen": "No cambia el tamaño: la imagen sale con sus píxeles originales.",
        "recortar": "Escala la foto hasta cubrir Ancho × Alto y recorta lo que sobra de un lado. "
                    "Sale con el tamaño exacto, sin bordes.",
        "recortar_sin_escalar": "Corta un cuadro de Ancho × Alto a tamaño real, quitando ancho y "
                                "alto a la vez. No reduce la foto.",
        "encajar": "Escala la foto para que quepa entera y rellena el hueco con el color de "
                   "relleno. Sale con el tamaño exacto, sin recortar nada.",
        "limitar": "Escala la foto para que quepa en Ancho × Alto, sin recortar ni rellenar: "
                   "conserva la proporción original.",
    },
    "intento": {
        "perceptual": "Comprime todos los colores para que quepan, manteniendo la relación entre "
                      "ellos. Cambia un poco todos los colores, pero los degradados se ven "
                      "naturales. Recomendado para fotos.",
        "relativo": "Deja exactos los colores que caben y ajusta solo los que no, al más cercano. "
                    "Más fiel, pero puede aplanar zonas muy saturadas. Útil para logotipos y "
                    "colores corporativos.",
    },
    "compresion_tiff": {
        "ninguna": "Archivos más grandes, máxima compatibilidad.",
        "lzw": "Sin pérdida; la más compatible con programas de diseño e imprenta.",
        "zip": "Sin pérdida; suele pesar algo menos que LZW.",
    },
    "metadatos": {
        "conservar": "Copia todos los datos de la foto, incluida la ubicación GPS.",
        "quitar_gps": "Copia los datos de la foto pero quita dónde se tomó. Recomendado para "
                      "publicar.",
        "quitar_todo": "No copia ningún dato de la foto (solo autor y copyright si los indicas).",
    },
    "icc": {
        "origen": "No convierte el color: cada imagen conserva su propio perfil ICC.",
    },
}


ANCHO = 340   # px; sin ancho fijo Qt ajusta las ayudas a una columna muy estrecha


def html(texto: str) -> str:
    return f'<p><table width="{ANCHO}"><tr><td>{texto}</td></tr></table></p>'
