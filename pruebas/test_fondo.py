"""Pruebas del fondo de pantalla: tipos, copia, estado y rutas seguras."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import fondo


class Tipos(unittest.TestCase):
    def test_imagenes(self):
        for nombre in ("a.png", "b.JPG", "c.jpeg", "d.webp", "e.gif", "f.bmp"):
            self.assertEqual(fondo.tipo_de(nombre), "imagen", nombre)

    def test_videos(self):
        for nombre in ("a.mp4", "b.MP4", "c.webm"):
            self.assertEqual(fondo.tipo_de(nombre), "video", nombre)

    def test_otros(self):
        for nombre in ("a.txt", "b.exe", "c.avi", "sin-extension"):
            self.assertEqual(fondo.tipo_de(nombre), "", nombre)


class Instalar(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.datos = Path(self.temporal.name)
        self.origen = Path(self.temporal.name) / "playa grande.png"
        self.origen.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 200)

    def tearDown(self):
        self.temporal.cleanup()

    def test_copia_y_estado(self):
        guardado = fondo.instalar(self.datos, self.origen)
        self.assertEqual(guardado["tipo"], "imagen")
        self.assertEqual(guardado["nombre"], "playa grande.png")
        ajustes = {"fondo": guardado}
        estado = fondo.estado(self.datos, ajustes)
        self.assertTrue(estado["existe"])
        self.assertEqual(estado["tipo"], "imagen")
        self.assertTrue(fondo.ruta(self.datos, estado["archivo"]).is_file())

    def test_reemplaza_al_anterior(self):
        primero = Path(self.temporal.name) / "uno.png"
        primero.write_bytes(b"1" * 100)
        fondo.instalar(self.datos, primero)
        segundo = Path(self.temporal.name) / "dos.mp4"
        segundo.write_bytes(b"2" * 100)
        fondo.instalar(self.datos, segundo)
        archivos = [p.name for p in (self.datos / "fondos").iterdir()]
        self.assertEqual(len(archivos), 1)
        self.assertTrue(archivos[0].endswith(".mp4"))

    def test_rechaza_extrano(self):
        feo = Path(self.temporal.name) / "notas.txt"
        feo.write_text("hola", encoding="utf-8")
        with self.assertRaises(fondo.FalloFondo):
            fondo.instalar(self.datos, feo)

    def test_rechaza_vacio(self):
        vacio = Path(self.temporal.name) / "vacio.png"
        vacio.write_bytes(b"")
        with self.assertRaises(fondo.FalloFondo):
            fondo.instalar(self.datos, vacio)

    def test_rechaza_inexistente(self):
        with self.assertRaises(fondo.FalloFondo):
            fondo.instalar(self.datos, Path(self.temporal.name) / "no-esta.png")

    def test_quitar(self):
        fondo.instalar(self.datos, self.origen)
        fondo.quitar(self.datos)
        self.assertEqual(list((self.datos / "fondos").iterdir()), [])
        self.assertFalse(fondo.estado(self.datos, {"fondo": {
            "archivo": "playa-grande.png", "tipo": "imagen"}})["existe"])


class Rutas(unittest.TestCase):
    def test_no_sale_de_la_carpeta(self):
        with tempfile.TemporaryDirectory() as temporal:
            datos = Path(temporal)
            for malo in ("../secreto.png", "..\\secreto.png", "sub/x.png"):
                with self.assertRaises(fondo.FalloFondo):
                    fondo.ruta(datos, malo)

    def test_sin_fondo(self):
        with tempfile.TemporaryDirectory() as temporal:
            estado = fondo.estado(Path(temporal), {})
            self.assertEqual(estado["tipo"], "")
            self.assertFalse(estado["existe"])


class Ajustes(unittest.TestCase):
    def test_guarda_y_saca_el_fondo(self):
        with tempfile.TemporaryDirectory() as temporal:
            from nucleo.instancias import Instancias
            datos = Path(temporal)
            instancias = Instancias(datos)
            instancias.cambiar_ajustes({"fondo": {
                "archivo": "playa.png", "nombre": "playa.png", "tipo": "imagen"}})
            self.assertEqual(Instancias(datos).ajustes["fondo"]["archivo"], "playa.png")
            instancias.cambiar_ajustes({"fondo": None})
            self.assertNotIn("fondo", Instancias(datos).ajustes)

    def test_ajustes_viejos_siguen_andando(self):
        with tempfile.TemporaryDirectory() as temporal:
            from nucleo.instancias import Instancias
            instancias = Instancias(Path(temporal))
            instancias.cambiar_ajustes({"jugador": "Ana"})
            self.assertEqual(Instancias(Path(temporal)).ajustes["jugador"], "Ana")

    def test_oscurecer_fondo_se_guarda_y_se_limita(self):
        with tempfile.TemporaryDirectory() as temporal:
            from nucleo.instancias import Instancias
            instancias = Instancias(Path(temporal))
            self.assertEqual(instancias.ajustes["oscurecer_fondo"], 0)
            instancias.cambiar_ajustes({"oscurecer_fondo": 45})
            self.assertEqual(Instancias(Path(temporal)).ajustes["oscurecer_fondo"], 45)
            instancias.cambiar_ajustes({"oscurecer_fondo": 999})
            self.assertEqual(instancias.ajustes["oscurecer_fondo"], 100)
            instancias.cambiar_ajustes({"oscurecer_fondo": -20})
            self.assertEqual(instancias.ajustes["oscurecer_fondo"], 0)
            instancias.cambiar_ajustes({"oscurecer_fondo": "raro"})
            self.assertEqual(instancias.ajustes["oscurecer_fondo"], 0)


if __name__ == "__main__":
    unittest.main()
