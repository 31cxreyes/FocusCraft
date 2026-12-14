"""Pruebas de instancias, NBT, mundos y servidores. Todo en carpetas temporales."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import mundos, nbt, servidores
from nucleo.instancias import Instancias


class PruebaNBT(unittest.TestCase):
    def test_ida_y_vuelta(self):
        original = {
            "nombre": (nbt.STRING, "Mundo de prueba"),
            "semilla": (nbt.LONG, 1234567890123),
            "jugadores": (nbt.INT, 3),
            "lista": (nbt.LIST, (nbt.STRING, ["uno", "dos"])),
        }
        leido = nbt.leer(nbt.compuesto(original))
        self.assertEqual(leido["nombre"], "Mundo de prueba")
        self.assertEqual(leido["semilla"], 1234567890123)
        self.assertEqual(leido["lista"], ["uno", "dos"])

    def test_archivo_comprimido(self):
        with tempfile.TemporaryDirectory() as temporal:
            ruta = Path(temporal) / "level.dat"
            nbt.escribir_archivo(ruta, {"Data": (nbt.COMPOUND, {
                "LevelName": (nbt.STRING, "Casa"),
            })})
            self.assertEqual(nbt.leer_archivo(ruta)["Data"]["LevelName"], "Casa")

    def test_archivo_roto(self):
        with self.assertRaises(ValueError):
            nbt.leer(b"no soy nbt")


class PruebaMundos(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.juego = Path(self.temporal.name)
        self.saves = self.juego / "saves"
        self.saves.mkdir()

    def tearDown(self):
        self.temporal.cleanup()

    def _mundo(self, carpeta: str, nombre: str, modo: int = 0):
        destino = self.saves / carpeta
        destino.mkdir()
        nbt.escribir_archivo(destino / "level.dat", {"Data": (nbt.COMPOUND, {
            "LevelName": (nbt.STRING, nombre),
            "GameType": (nbt.INT, modo),
            "LastPlayed": (nbt.LONG, 1797000000000),
            "Version": (nbt.COMPOUND, {"Name": (nbt.STRING, "26.3")}),
        })})
        return destino

    def test_lista_lee_el_nombre_real(self):
        self._mundo("abc", "Mi castillo")
        lista = mundos.listar(self.juego)
        self.assertEqual(len(lista), 1)
        self.assertEqual(lista[0]["nombre"], "Mi castillo")
        self.assertEqual(lista[0]["version"], "26.3")
        self.assertEqual(lista[0]["modo"], "Supervivencia")

    def test_mundo_roto_no_desaparece(self):
        (self.saves / "roto").mkdir()
        lista = mundos.listar(self.juego)
        self.assertEqual(len(lista), 1)
        self.assertTrue(lista[0]["roto"])

    def test_respaldo_y_duplicado(self):
        self._mundo("abc", "Original")
        respaldo = mundos.respaldar(self.juego, "abc", Path(self.temporal.name) / "respaldos")
        self.assertTrue(Path(respaldo["archivo"]).exists())

        copia = mundos.duplicar(self.juego, "abc")
        self.assertEqual(copia["nombre"], "Original")
        self.assertTrue((self.saves / copia["carpeta"]).is_dir())

    def test_borrar_manda_a_papelera(self):
        self._mundo("abc", "Original")
        basura = Path(self.temporal.name) / "papelera"
        mundos.borrar(self.juego, "abc", basura)
        self.assertFalse((self.saves / "abc").exists())
        self.assertEqual(len(list(basura.iterdir())), 1)

    def test_importar_zip(self):
        origen = self._mundo("abc", "Importado")
        import shutil
        archivo = Path(self.temporal.name) / "mundo.zip"
        shutil.make_archive(str(archivo.with_suffix("")), "zip", root_dir=origen)
        shutil.rmtree(origen)

        mundo = mundos.importar(self.juego, archivo.with_suffix(".zip"), "Traido")
        self.assertEqual(mundo["nombre"], "Importado")
        self.assertTrue((self.saves / "Traido").is_dir())


class PruebaServidores(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.juego = Path(self.temporal.name)

    def tearDown(self):
        self.temporal.cleanup()

    def test_agregar_y_leer(self):
        servidores.agregar(self.juego, "Dioses", "mc.diosesmc.net")
        lista = servidores.leer(self.juego)
        self.assertEqual(len(lista), 1)
        self.assertEqual(lista[0]["ip"], "mc.diosesmc.net:25565")

    def test_no_duplica(self):
        servidores.agregar(self.juego, "Dioses", "mc.diosesmc.net:25565")
        with self.assertRaises(ValueError):
            servidores.agregar(self.juego, "Otra vez", "mc.diosesmc.net")

    def test_borrar(self):
        servidores.agregar(self.juego, "Dioses", "mc.diosesmc.net")
        self.assertTrue(servidores.borrar(self.juego, "mc.diosesmc.net:25565"))
        self.assertEqual(servidores.leer(self.juego), [])

    def test_sin_archivo(self):
        self.assertEqual(servidores.leer(self.juego), [])

    def test_separa_host_y_puerto(self):
        self.assertEqual(servidores.unir("mc.diosesmc.net"), ("mc.diosesmc.net", 25565))
        self.assertEqual(servidores.unir("localhost:19132"), ("localhost", 19132))


class PruebaInstancias(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.instancias = Instancias(Path(self.temporal.name))

    def tearDown(self):
        self.temporal.cleanup()

    def test_crear_y_obtener(self):
        nueva = self.instancias.crear("Con shaders", "26.3")
        self.assertEqual(nueva["nombre"], "Con shaders")
        self.assertEqual(nueva["destino"]["tipo"], "menu")

    def test_ids_unicos(self):
        uno = self.instancias.crear("Igual", "26.3")
        otro = self.instancias.crear("Igual", "26.4")
        self.assertNotEqual(uno["id"], otro["id"])

    def test_destino_valido(self):
        nueva = self.instancias.crear("Prueba", "26.3")
        self.instancias.ajustar(nueva["id"], {"destino": {"tipo": "servidor",
                                                          "valor": "mc.diosesmc.net:25565"}})
        self.assertEqual(self.instancias.obtener(nueva["id"])["destino"]["tipo"], "servidor")

    def test_destino_invalido_se_ignora(self):
        nueva = self.instancias.crear("Prueba", "26.3")
        self.instancias.ajustar(nueva["id"], {"destino": {"tipo": "asalto", "valor": "x"}})
        self.assertEqual(self.instancias.obtener(nueva["id"])["destino"]["tipo"], "menu")

    def test_ram_se_recorta(self):
        self.instancias.ajustar("diosesmc", {"ram": 99999})
        self.assertEqual(self.instancias.obtener("diosesmc")["ram"], 32768)

    def test_ajustes_jugador(self):
        self.instancias.cambiar_ajustes({"jugador": "VegettaFan"})
        self.assertEqual(self.instancias.ajustes["jugador"], "VegettaFan")

    def test_borrar_mueve_la_carpeta(self):
        nueva = self.instancias.crear("Temporal", "26.3")
        carpeta = Path(nueva["carpeta"])
        (carpeta / "archivo.txt").write_text("hola", encoding="utf-8")
        self.instancias.borrar(nueva["id"])
        self.assertFalse(carpeta.exists())
        self.assertTrue(any((Path(self.temporal.name) / "papelera").iterdir()))


if __name__ == "__main__":
    unittest.main()
