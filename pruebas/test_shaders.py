"""Pruebas del interruptor de shaders: config de Oculus y deteccion del pack."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import shaders


class Interruptor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.juego = Path(self.tmp.name) / "juego"
        self.juego.mkdir(parents=True)
        shaders.carpeta(self.juego)

    def tearDown(self):
        self.tmp.cleanup()

    def _pack(self, nombre="ComplementaryReimagined_r5.10.1.zip"):
        (shaders.carpeta(self.juego) / nombre).write_bytes(b"zip")

    def test_sin_pack_esta_apagado(self):
        estado = shaders.leer(self.juego)
        self.assertFalse(estado["activo"])
        self.assertEqual(estado["instalado"], "")

    def test_activar_escribe_la_config(self):
        self._pack()
        estado = shaders.activar(self.juego, True)
        self.assertTrue(estado["activo"])
        self.assertIn("ComplementaryReimagined_r5.10.1.zip", estado["pack"])
        props = (self.juego / "config" / shaders.CONFIG).read_text(encoding="utf-8")
        self.assertIn("shaderPack=ComplementaryReimagined_r5.10.1.zip", props)
        self.assertIn("enableShaders=true", props)
        iris = (self.juego / "config" / shaders.CONFIG_IRIS).read_text(encoding="utf-8")
        self.assertIn("shaderPack=ComplementaryReimagined_r5.10.1.zip", iris)

    def test_apagar_vacia_el_nombre(self):
        self._pack()
        shaders.activar(self.juego, True)
        estado = shaders.activar(self.juego, False)
        self.assertFalse(estado["activo"])
        props = (self.juego / "config" / shaders.CONFIG).read_text(encoding="utf-8")
        self.assertIn("shaderPack=\n", props + "\n")
        self.assertTrue(estado["instalado"])

    def test_activar_sin_pack_falla(self):
        with self.assertRaises(shaders.FalloShaders):
            shaders.activar(self.juego, True)

    def test_no_toca_otras_claves(self):
        ruta = self.juego / "config" / shaders.CONFIG
        ruta.parent.mkdir(parents=True)
        ruta.write_text("shaderPack=\ncolorSpace=SRGB\nmaxShadowRenderDistance=32\n",
                        encoding="utf-8")
        self._pack()
        shaders.activar(self.juego, True)
        props = ruta.read_text(encoding="utf-8")
        self.assertIn("colorSpace=SRGB", props)
        self.assertIn("maxShadowRenderDistance=32", props)

    def test_sincronizar_apagado_no_baja_nada(self):
        estado = shaders.sincronizar(self.juego, False)
        self.assertFalse(estado["activo"])
        self.assertEqual(estado["disponibles"], [])

    def test_resumen(self):
        self.assertEqual(shaders.resumen(self.juego), "apagados")
        self._pack()
        self.assertIn("instalado", shaders.resumen(self.juego))


class Importar(unittest.TestCase):
    def setUp(self):
        import zipfile
        self.tmp = tempfile.TemporaryDirectory()
        self.juego = Path(self.tmp.name) / "juego"
        self.juego.mkdir(parents=True)
        shaders.carpeta(self.juego)
        self.zip = Path(self.tmp.name) / "Mi Pack.zip"
        with zipfile.ZipFile(self.zip, "w") as z:
            z.writestr("MiPack/shaders/gbuffers_terrain.fsh", "void main(){}")
            z.writestr("MiPack/shaders/block.properties", "block.1=minecraft:stone")
            z.writestr("MiPack/fancy.txt", "hola")

    def tearDown(self):
        self.tmp.cleanup()

    def test_importa_y_activa(self):
        estado = shaders.importar(self.juego, self.zip)
        self.assertEqual(estado["pack"], "Mi Pack.zip")
        self.assertTrue(estado["activado"])
        self.assertTrue((shaders.carpeta(self.juego) / "Mi Pack.zip").is_file())
        leido = shaders.leer(self.juego)
        self.assertTrue(leido["activo"])
        self.assertEqual(leido["pack"], "Mi Pack.zip")

    def test_no_duplica_nombre(self):
        shaders.importar(self.juego, self.zip)
        segundo = shaders.importar(self.juego, self.zip)
        self.assertEqual(segundo["pack"], "Mi Pack-2.zip")

    def test_rechaza_zip_sin_shaders(self):
        import zipfile
        otro = Path(self.tmp.name) / "otro.zip"
        with zipfile.ZipFile(otro, "w") as z:
            z.writestr("leeme.txt", "nada")
        with self.assertRaises(shaders.FalloShaders):
            shaders.importar(self.juego, otro)
        self.assertEqual(shaders.packs(self.juego), [])

    def test_rechaza_zip_invalido(self):
        falso = Path(self.tmp.name) / "falso.zip"
        falso.write_bytes(b"no soy un zip")
        with self.assertRaises(shaders.FalloShaders):
            shaders.importar(self.juego, falso)

    def test_rechaza_rutas_peligrosas(self):
        import zipfile
        malo = Path(self.tmp.name) / "malo.zip"
        with zipfile.ZipFile(malo, "w") as z:
            z.writestr("shaders/../../evil.fsh", "x")
        with self.assertRaises(shaders.FalloShaders):
            shaders.importar(self.juego, malo)

    def test_sin_activar(self):
        estado = shaders.importar(self.juego, self.zip, activar_ahora=False)
        self.assertFalse(estado["activado"])
        self.assertIn("Mi Pack.zip", estado["disponibles"])


if __name__ == "__main__":
    unittest.main()
