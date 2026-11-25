# archivo: tests/test_lote.py
from pathlib import Path

from imagenes import foto
from perfilador import lote
from perfilador.perfiles import Perfil

P = Perfil("cliente1", ancho=50, alto=50)


def _rel(raiz: Path, rutas) -> list[str]:
    return sorted(str(Path(r).relative_to(raiz)) for r in rutas)


def test_archivos_sueltos_van_a_subcarpeta(tmp_path):
    a = foto(tmp_path / "Fotos" / "a.png")
    b = foto(tmp_path / "Fotos" / "b.jpg")
    r = lote.procesar(P, [a, b], trabajadores=1)
    assert r.correctas == 2 and r.errores == []
    assert r.carpetas == [tmp_path / "Fotos" / "cliente1"]
    assert _rel(tmp_path, (tmp_path / "Fotos" / "cliente1").iterdir()) == [
        "Fotos/cliente1/a.jpg", "Fotos/cliente1/b.jpg"]


def test_carpeta_replica_subcarpetas_en_hermana(tmp_path):
    foto(tmp_path / "Fotos" / "a.png")
    foto(tmp_path / "Fotos" / "viaje" / "b.png")
    foto(tmp_path / "Fotos" / ".oculta" / "c.png")
    (tmp_path / "Fotos" / "notas.txt").write_text("x")
    (tmp_path / "Fotos" / ".DS_Store").write_bytes(b"x")
    r = lote.procesar(P, [tmp_path / "Fotos"], trabajadores=1)
    salida = tmp_path / "Fotos (cliente1)"
    assert r.carpetas == [salida] and r.total == 2
    assert _rel(tmp_path, salida.rglob("*.jpg")) == [
        "Fotos (cliente1)/a.jpg", "Fotos (cliente1)/viaje/b.jpg"]


def test_carpeta_de_salida_existente(tmp_path):
    a = foto(tmp_path / "Fotos" / "a.png")
    (tmp_path / "Fotos" / "cliente1").mkdir()
    (tmp_path / "Fotos" / "cliente1 (2)").mkdir()
    r = lote.procesar(P, [a], trabajadores=1)
    assert r.carpetas == [tmp_path / "Fotos" / "cliente1 (3)"]


def test_colision_de_nombres(tmp_path):
    a = foto(tmp_path / "F" / "foto.png")
    b = foto(tmp_path / "F" / "foto.jpg")
    c = foto(tmp_path / "F" / "foto.tif")
    lote.procesar(P, [a, b, c], trabajadores=1)
    assert sorted(p.name for p in (tmp_path / "F" / "cliente1").iterdir()) == [
        "foto-2.jpg", "foto-3.jpg", "foto.jpg"]


def test_carpeta_salida_del_perfil(tmp_path):
    a = foto(tmp_path / "F" / "a.png")
    r = lote.procesar(Perfil("cliente1", carpeta_salida="entrega"), [a], trabajadores=1)
    assert r.carpetas == [tmp_path / "F" / "entrega"]


def test_imagen_danada_no_detiene_el_lote(tmp_path):
    a = foto(tmp_path / "F" / "a.png")
    malo = tmp_path / "F" / "malo.jpg"
    malo.write_bytes(b"roto")
    r = lote.procesar(P, [a, malo], trabajadores=1)
    assert r.correctas == 1 and [e[0] for e in r.errores] == [malo]
    errores = (tmp_path / "F" / "cliente1" / "errores.txt").read_text()
    assert str(malo) in errores


def test_progreso(tmp_path):
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(3)]
    vistos = []
    lote.procesar(P, rutas, progreso=lambda h, t, r: vistos.append((h, t)), trabajadores=1)
    assert vistos == [(1, 3), (2, 3), (3, 3)]


def test_cancelar(tmp_path):
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(5)]
    vistos = []
    r = lote.procesar(P, rutas, progreso=lambda h, t, ruta: vistos.append(h),
                      cancelado=lambda: len(vistos) >= 2, trabajadores=1)
    assert r.cancelado and r.correctas == 2
    assert len(list((tmp_path / "F" / "cliente1").iterdir())) == 2


def test_en_paralelo(tmp_path):
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(6)]
    r = lote.procesar(P, rutas, trabajadores=2)
    assert r.correctas == 6 and len(list((tmp_path / "F" / "cliente1").iterdir())) == 6


def test_sin_imagenes_no_crea_carpetas(tmp_path):
    (tmp_path / "F").mkdir()
    (tmp_path / "F" / "x.txt").write_text("x")
    r = lote.procesar(P, [tmp_path / "F" / "x.txt"], trabajadores=1)
    assert r.total == 0 and r.carpetas == []
    assert sorted(p.name for p in (tmp_path / "F").iterdir()) == ["x.txt"]


def _trabajo_que_muere(perfil, origen, destino):
    """Módulo de nivel (importable con spawn): mata el proceso con una imagen concreta."""
    import os
    if origen.name == "muere.png":
        os._exit(1)
    return lote._trabajo(perfil, origen, destino)


def test_proceso_de_trabajo_muerto_no_aborta_el_lote(tmp_path, monkeypatch):
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(3)]
    rutas.append(foto(tmp_path / "F" / "muere.png"))
    monkeypatch.setattr(lote, "_trabajo", _trabajo_que_muere)
    r = lote.procesar(P, rutas, trabajadores=2)
    assert r.total == 4 and r.errores
    assert r.correctas + len(r.errores) == 4
    assert "falló" in r.errores[0][1]
    assert (tmp_path / "F" / "cliente1" / "errores.txt").exists()


def test_cancelar_en_paralelo(tmp_path):
    rutas = [foto(tmp_path / "F" / f"{i}.png") for i in range(8)]
    vistos = []
    r = lote.procesar(P, rutas, progreso=lambda h, t, ruta: vistos.append(h),
                      cancelado=lambda: len(vistos) >= 1, trabajadores=2)
    assert r.cancelado
    assert r.correctas + len(r.errores) < r.total
    salida = tmp_path / "F" / "cliente1"
    assert len([p for p in salida.iterdir() if p.suffix == ".jpg"]) == r.correctas


def test_carpeta_de_salida_no_creable_no_lanza(tmp_path):
    import os
    import pytest
    if os.geteuid() == 0:
        pytest.skip("root ignora los permisos")
    from imagenes import foto
    from perfilador import lote
    from perfilador.perfiles import Perfil
    padre = tmp_path / "ro"
    a = foto(padre / "a.png")
    b = foto(padre / "b.png")
    padre.chmod(0o555)
    try:
        r = lote.procesar(Perfil("p", ancho=20, alto=20), [a, b], trabajadores=1)
    finally:
        padre.chmod(0o755)
    assert r.total == 2 and r.correctas == 0 and r.carpetas == []
    assert len(r.errores) == 2
    assert all(m.startswith("No se pudo crear la carpeta de salida") for _, m in r.errores)


def test_texto_resumen():
    from perfilador.lote import Resumen, texto_resumen
    r = Resumen(total=50, correctas=48, errores=[("a", "x"), ("b", "y")])
    assert texto_resumen(r, "cliente1") == "48 imágenes → cliente1 (2 errores)"
    assert texto_resumen(Resumen(total=1, correctas=1), "c") == "1 imagen → c"
    assert texto_resumen(Resumen(total=3, correctas=1, cancelado=True), "c") == \
        "1 imagen → c · cancelado"


def test_formato_origen_conserva_extensiones(tmp_path):
    a = foto(tmp_path / "F" / "foto.png")
    b = foto(tmp_path / "F" / "foto.jpg")
    c = foto(tmp_path / "F" / "otra.gif")
    p = Perfil("cliente1", formato="origen", encuadre="origen", ancho=None, alto=None)
    r = lote.procesar(p, [a, b, c], trabajadores=1)
    assert r.correctas == 3
    assert _rel(tmp_path, (tmp_path / "F" / "cliente1").iterdir()) == [
        "F/cliente1/foto.jpg", "F/cliente1/foto.png", "F/cliente1/otra.png"]


def test_formato_origen_raw_va_a_tiff(tmp_path):
    raw = tmp_path / "F" / "a.nef"
    raw.parent.mkdir()
    raw.write_bytes(b"raw")
    tareas = lote.planificar(Perfil("c", formato="origen"), [raw])
    assert tareas[0].destino.name == "a.tif"


def test_jpeg_siempre_sale_con_extension_jpg(tmp_path):
    a = foto(tmp_path / "F" / "a.jpeg")
    b = foto(tmp_path / "F" / "b.JPEG")
    for formato in ("jpeg", "origen"):
        tareas = lote.planificar(Perfil("c", formato=formato), [a, b])
        assert [t.destino.name for t in tareas] == ["a.jpg", "b.jpg"]
