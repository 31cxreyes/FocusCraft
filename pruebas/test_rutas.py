"""Rutas de datos del jugador y migracion desde la carpeta del programa."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import rutas


class CarpetaDatos(unittest.TestCase):
    def test_override_gana(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"VESPERA_DATOS": tmp}, clear=False):
                self.assertEqual(rutas.carpeta_datos_usuario(), Path(tmp))

    @unittest.skipUnless(os.name == "nt", "APPDATA es de Windows")
    def test_windows_usa_appdata(self):
        with mock.patch.dict(os.environ, {"VESPERA_DATOS": "", "FOCUSCRAFT_DATOS": "",
                                          "APPDATA": r"C:\Users\usuario\AppData\Roaming"},
                             clear=False):
            self.assertEqual(
                rutas.carpeta_datos_usuario(),
                Path(r"C:\Users\usuario\AppData\Roaming") / "Vespera",
            )

    @unittest.skipUnless(os.name != "nt", "XDG es de Unix")
    def test_linux_usa_xdg(self):
        with mock.patch.dict(os.environ, {"VESPERA_DATOS": "", "FOCUSCRAFT_DATOS": "",
                                          "XDG_DATA_HOME": "/tmp/xdg-vespera"},
                             clear=False):
            self.assertEqual(
                rutas.carpeta_datos_usuario(),
                Path("/tmp/xdg-vespera") / "Vespera",
            )


class Migracion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        self.viejo = self.raiz / "programa" / "datos"
        self.nuevo = self.raiz / "appdata" / "Vespera"
        self.viejo.mkdir(parents=True)
        (self.viejo / "instancias.json").write_text('{"instancias":{}}', encoding="utf-8")
        (self.viejo / "instancias").mkdir()
        (self.viejo / "instancias" / "mundo.txt").write_text("hola", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_copia_y_deja_el_origen(self):
        origen = rutas.migrar_datos_viejos(self.nuevo, [self.viejo])
        self.assertEqual(origen, self.viejo)
        self.assertTrue((self.nuevo / "instancias.json").is_file())
        self.assertEqual((self.nuevo / "instancias" / "mundo.txt").read_text(encoding="utf-8"), "hola")
        self.assertTrue((self.viejo / "instancias.json").is_file())
        self.assertTrue((self.nuevo / rutas.MARCA_MIGRACION).is_file())

    def test_no_pisa_datos_existentes(self):
        self.nuevo.mkdir(parents=True)
        (self.nuevo / "instancias.json").write_text('{"ya":true}', encoding="utf-8")
        origen = rutas.migrar_datos_viejos(self.nuevo, [self.viejo])
        self.assertIsNone(origen)
        self.assertEqual((self.nuevo / "instancias.json").read_text(encoding="utf-8"), '{"ya":true}')
        self.assertTrue((self.viejo / "instancias.json").is_file())

    def test_carpeta_vacia_no_cuenta_como_datos(self):
        vacia = self.raiz / "vacia"
        vacia.mkdir()
        self.assertFalse(rutas._parece_datos(vacia))
        self.assertTrue(rutas._parece_datos(self.viejo))

    def test_preparar_migra_si_no_hay_override(self):
        programa = self.raiz / "programa"
        with mock.patch.dict(os.environ, {"VESPERA_DATOS": "", "FOCUSCRAFT_DATOS": ""}, clear=False):
            with mock.patch.object(rutas, "carpeta_datos_usuario", return_value=self.nuevo):
                destino = rutas.preparar_datos(programa)
        self.assertEqual(destino, self.nuevo)
        self.assertTrue((self.nuevo / "instancias.json").is_file())
        self.assertTrue((self.viejo / "instancias.json").is_file())

    def test_override_no_migra(self):
        with mock.patch.dict(os.environ, {"VESPERA_DATOS": str(self.nuevo)}, clear=False):
            destino = rutas.preparar_datos(self.raiz / "programa")
        self.assertEqual(destino, self.nuevo)
        self.assertFalse((self.nuevo / "instancias.json").exists())


class RaizPrograma(unittest.TestCase):
    def test_desarrollo_es_el_repo(self):
        raiz = rutas.raiz_programa()
        self.assertTrue((raiz / "servidor.py").is_file())
        self.assertTrue((raiz / "nucleo").is_dir())


if __name__ == "__main__":
    unittest.main()
