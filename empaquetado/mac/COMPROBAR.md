# Comprobación manual en un Mac

Lo que la CI no puede ver. Hazlo con el `.dmg` recién descargado, en un Mac con Apple Silicon.

1. [ ] Abrir el `.dmg` y, sin copiarla, abrir Perfilador desde ahí (clic derecho → Abrir): tras
       el aviso de Gatekeeper, el editor avisa «Mueve Perfilador.app a la carpeta
       Aplicaciones…» y no instala acciones. Cerrarla.
2. [ ] Arrastrar Perfilador a Aplicaciones y abrirla desde allí (clic derecho → Abrir si macOS
       lo pide): el editor abre sin aviso.
3. [ ] En Finder, clic derecho sobre una imagen y sobre una carpeta → Acciones rápidas:
       salen «Perfilador: cliente1» y «Perfilador…». (Si no, Ajustes → Privacidad y
       seguridad → Extensiones → Finder.)
4. [ ] Procesar archivos sueltos y una carpeta con subcarpetas: salida en «<carpeta>
       (cliente1)» y en «cliente1/», con los nombres esperados.
5. [ ] Un HEIC del iPhone y un RAW de cámara se procesan.
6. [ ] Perfil CMYK (FOGRA39): el JPEG abre en Vista Previa y «Inspector» muestra el perfil.
7. [ ] Al terminar llega la notificación; en un lote de 10+ imágenes la ventana de progreso
       ofrece «Abrir carpeta».
8. [ ] Renombrar y borrar un perfil en el editor actualiza las Acciones rápidas.
9. [ ] Lote grande (100+ imágenes): la ventana de progreso avanza y «Cancelar» lo detiene.
10. [ ] El último: en el editor, Finder → «Desinstalar Perfilador…» con la casilla de perfiles
        marcada. Desaparecen las Acciones rápidas del menú de Finder, Perfilador.app de
        Aplicaciones y la carpeta `~/Library/Application Support/Perfilador`, y la app se cierra.
