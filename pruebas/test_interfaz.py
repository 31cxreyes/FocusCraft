"""Pruebas de perfiles y del protocolo de latido, sin red ni juego."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo.estado import _varint
from nucleo.perfiles import Perfiles


class PruebaPerfiles(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.perfiles = Perfiles(Path(self.temporal.name))

    def tearDown(self):
        self.temporal.cleanup()

    def test_por_defecto_trae_diosesmc(self):
        self.assertIn("diosesmc", self.perfiles.guardados)
        self.assertEqual(self.perfiles.guardados["diosesmc"]["version"], "26.3")

    def test_crear_y_obtener(self):
        perfil = self.perfiles.crear("Prueba Shaders", "26.3")
        self.assertEqual(perfil["nombre"], "Prueba Shaders")
        self.assertEqual(self.perfiles.obtener(perfil["id"])["version"], "26.3")

    def test_nombre_repetido_no_se_pisa(self):
        uno = self.perfiles.crear("Mismo", "26.3")
        otro = self.perfiles.crear("Mismo", "26.4")
        self.assertNotEqual(uno["id"], otro["id"])

    def test_ram_se_recorta(self):
        self.perfiles.ajustar("diosesmc", {"ram": 999999})
        self.assertEqual(self.perfiles.obtener("diosesmc")["ram"], 32768)
        self.perfiles.ajustar("diosesmc", {"ram": 1})
        self.assertEqual(self.perfiles.obtener("diosesmc")["ram"], 1024)

    def test_ram_no_numerica_se_ignora(self):
        antes = self.perfiles.obtener("diosesmc")["ram"]
        self.perfiles.ajustar("diosesmc", {"ram": "mucha"})
        self.assertEqual(self.perfiles.obtener("diosesmc")["ram"], antes)

    def test_carpeta_del_perfil_se_crea(self):
        destino = self.perfiles.carpeta("nuevo")
        self.assertTrue(destino.is_dir())
        self.assertEqual(destino.name, "juego")

    def test_borrar(self):
        self.perfiles.crear("Temporal", "26.3")
        self.perfiles.borrar("temporal")
        self.assertNotIn("temporal", self.perfiles.guardados)

    def test_persistencia(self):
        self.perfiles.ajustar("diosesmc", {"ram": 8192})
        otra = Perfiles(Path(self.temporal.name))
        self.assertEqual(otra.obtener("diosesmc")["ram"], 8192)

    def test_servidor_viejo_se_migra(self):
        self.perfiles.ajustar("diosesmc", {"servidor": "diosesmc.net"})
        otra = Perfiles(Path(self.temporal.name))
        self.assertEqual(otra.obtener("diosesmc")["servidor"], "mc.diosesmc.net")


class PruebaVarint(unittest.TestCase):
    def test_valores_conocidos(self):
        self.assertEqual(_varint(0), b"\x00")
        self.assertEqual(_varint(1), b"\x01")
        self.assertEqual(_varint(127), b"\x7f")
        self.assertEqual(_varint(128), b"\x80\x01")
        self.assertEqual(_varint(255), b"\xff\x01")
        self.assertEqual(_varint(2097151), b"\xff\xff\x7f")

    def test_protocolo_777(self):
        # 777 = 0b1100001001 -> dos bytes
        self.assertEqual(_varint(777), b"\x89\x06")


if __name__ == "__main__":
    unittest.main()
