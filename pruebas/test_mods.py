"""Mods locales, importacion de packs y modo de desarrollo, sin red."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import desarrollo, instancias, modpacks, mods, shaders


class ModsLocales(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.juego = Path(self.tmp.name) / "juego"
        self.juego.mkdir()
        carpeta = mods.carpeta(self.juego)
        (carpeta / "sodium.jar").write_bytes(b"jar")
        (carpeta / "iris.jar").write_bytes(b"jar")

    def tearDown(self):
        self.tmp.cleanup()

    def test_lista_jars(self):
        lista = mods.listar(self.juego)
        nombres = [m["archivo"] for m in lista]
        self.assertEqual(nombres, ["iris.jar", "sodium.jar"])
        self.assertTrue(all(m["activo"] for m in lista))

    def test_apagar_y_prender(self):
        mods.activar(self.juego, "sodium.jar", False)
        lista = {m["archivo"]: m for m in mods.listar(self.juego)}
        self.assertIn("sodium.jar.disabled", lista)
        self.assertFalse(lista["sodium.jar.disabled"]["activo"])
        mods.activar(self.juego, "sodium.jar.disabled", True)
        self.assertTrue((mods.carpeta(self.juego) / "sodium.jar").is_file())

    def test_quitar(self):
        mods.quitar(self.juego, "iris.jar")
        self.assertEqual([m["archivo"] for m in mods.listar(self.juego)], ["sodium.jar"])

    def test_nombre_invalido(self):
        with self.assertRaises(mods.FalloMods):
            mods.quitar(self.juego, "../fuera.jar")

    def test_vanilla_no_instala(self):
        with self.assertRaises(mods.FalloMods):
            mods.instalar(self.juego, "sodium", "1.20.1", "vanilla")


class Packs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        self.datos = self.raiz / "datos"
        self.datos.mkdir()
        self.lib = instancias.Instancias(self.datos)

    def tearDown(self):
        self.tmp.cleanup()

    def _mrpack(self) -> Path:
        ruta = self.raiz / "demo.mrpack"
        indice = {
            "formatVersion": 1,
            "game": "minecraft",
            "name": "Pack Demo",
            "dependencies": {"minecraft": "1.20.1", "fabric-loader": "0.16.0"},
            "files": [],
        }
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("modrinth.index.json", json.dumps(indice))
            z.writestr("overrides/mods/hola.jar", b"jar")
            z.writestr("overrides/config/hola.txt", "ok")
        return ruta

    def test_inspecciona_mrpack(self):
        info = modpacks.inspeccionar(self._mrpack())
        self.assertEqual(info["tipo"], "mrpack")
        self.assertEqual(info["mc"], "1.20.1")
        self.assertEqual(info["cargador"], "fabric")

    def test_importa_mrpack_sin_descargas(self):
        with mock.patch.object(modpacks.catalogo, "existe", return_value=True):
            resultado = modpacks.importar(self.datos, self._mrpack(), self.lib)
        inst = resultado["instancia"]
        juego = self.lib.juego(inst["id"])
        self.assertTrue((juego / "mods" / "hola.jar").is_file())
        self.assertEqual((juego / "config" / "hola.txt").read_text(encoding="utf-8"), "ok")
        self.assertEqual(inst["cargador"], "fabric")

    def test_zip_generico_pide_version(self):
        ruta = self.raiz / "suelto.zip"
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("mods/uno.jar", b"jar")
        with self.assertRaises(modpacks.FalloModpack):
            modpacks.importar(self.datos, ruta, self.lib)

    def test_zip_generico_con_version(self):
        ruta = self.raiz / "suelto.zip"
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("mods/uno.jar", b"jar")
        with mock.patch.object(modpacks.catalogo, "existe", return_value=True), \
                mock.patch.object(modpacks.cargadores, "listar", return_value=[
                    {"id": "fabric", "recomendada": "0.16.0"}
                ]):
            resultado = modpacks.importar(
                self.datos, ruta, self.lib, mc_zip="1.20.1", cargador_zip="fabric")
        juego = self.lib.juego(resultado["instancia"]["id"])
        self.assertTrue((juego / "mods" / "uno.jar").is_file())

    def test_curseforge_sin_jars_se_rechaza(self):
        ruta = self.raiz / "cf.zip"
        manifiesto = {
            "name": "CF",
            "minecraft": {"version": "1.20.1", "modLoaders": [{"id": "forge-47.4.28", "primary": True}]},
            "files": [{"projectID": 1, "fileID": 2}],
        }
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("manifest.json", json.dumps(manifiesto))
        with self.assertRaises(modpacks.FalloModpack) as ctx:
            modpacks.importar(self.datos, ruta, self.lib)
        self.assertIn("clave de API", str(ctx.exception))

    def test_ruta_peligrosa(self):
        ruta = self.raiz / "malo.mrpack"
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr("modrinth.index.json", json.dumps({
                "name": "x", "dependencies": {"minecraft": "1.20.1"}, "files": [],
            }))
            z.writestr("../fuera.txt", "no")
        with self.assertRaises(modpacks.FalloModpack):
            modpacks.inspeccionar(ruta)


class Desarrollo(unittest.TestCase):
    def test_apagado_por_defecto(self):
        with mock.patch.dict(os.environ, {"VESPERA_DEV": ""}, clear=False):
            self.assertFalse(desarrollo.activo(Path("/no-existe"), argv=["servidor.py"]))

    def test_flag_dev(self):
        self.assertTrue(desarrollo.activo(None, argv=["servidor.py", "--dev"]))

    def test_archivo_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            datos = Path(tmp)
            (datos / "dev.flag").write_text("1", encoding="utf-8")
            with mock.patch.dict(os.environ, {"VESPERA_DEV": ""}, clear=False):
                self.assertTrue(desarrollo.activo(datos, argv=["servidor.py"]))


class ShadersCombinacion(unittest.TestCase):
    def test_vanilla_no_soporta(self):
        info = shaders.requisito("vanilla", "1.21.1")
        self.assertFalse(info["ok"])
        self.assertIn("Vanilla", info["texto"])

    def test_fabric_pide_iris(self):
        info = shaders.requisito("fabric", "1.21.1")
        self.assertTrue(info["ok"])
        self.assertEqual(info["motor"], "iris")
        self.assertEqual(shaders.mods_necesarios("fabric", "1.21.1"), ["iris", "sodium"])

    def test_forge_solo_1201(self):
        self.assertTrue(shaders.requisito("forge", "1.20.1")["ok"])
        self.assertFalse(shaders.requisito("forge", "1.18.2")["ok"])


class Duplicar(unittest.TestCase):
    def test_copia_carpeta_y_ajustes(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = instancias.Instancias(Path(tmp))
            origen = lib.crear("Base", "1.20.1", mc="1.20.1", ram=4096)
            juego = lib.juego(origen["id"])
            (juego / "mods").mkdir(exist_ok=True)
            (juego / "mods" / "a.jar").write_bytes(b"x")
            lib.ajustar(origen["id"], {"jvm_args": "-XX:+UseZGC"})
            copia = lib.duplicar(origen["id"])
            self.assertNotEqual(copia["id"], origen["id"])
            self.assertEqual(copia["ram"], 4096)
            self.assertEqual(copia["jvm_args"], "-XX:+UseZGC")
            self.assertTrue((lib.juego(copia["id"]) / "mods" / "a.jar").is_file())


if __name__ == "__main__":
    unittest.main()
