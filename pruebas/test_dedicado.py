"""Pruebas del servidor dedicado: filtro de mods y configuracion escrita."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import dedicado


class FiltroDeMods(unittest.TestCase):
    def test_jar_de_cliente(self):
        for nombre in ("embeddium-0.3.31+mc1.20.1.jar",
                       "Jade-1.20.1-Forge-11.13.3.jar", "e4mc-forge-6.2.3.jar",
                       "Falling leaves 1_20_1-1.0.jar",
                       "GEODE-v1.0.5-RP1.118.0-mc1.18-26.4.jar",
                       "JustEnoughResources-1.20.1-1.4.0.247.jar"):
            self.assertTrue(dedicado.es_cliente(Path(nombre)), nombre)

    def test_jar_compartido(self):
        for nombre in ("create-1.20.1-6.0.8.jar", "waystones-forge-1.20.1-14.1.21.jar",
                       "jei-1.20.1-forge-15.75.0.244.jar",
                       "modernfix-forge-5.28.9+mc1.20.1.jar", "canary-mc1.20.1-0.3.3.jar",
                       "AdvancedLootInfo-forge-1.20.1-2.6.0.jar",
                       "AdvancedCoreInfo-forge-1.20.1-1.6.0.jar",
                       "jecalculation-forge-1.20.1-4.0.4.jar"):
            self.assertFalse(dedicado.es_cliente(Path(nombre)), nombre)


class Sincronizar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        self.mods = self.raiz / "instancias" / "create" / "juego" / "mods"
        self.mods.mkdir(parents=True)
        for nombre in ("create-1.20.1-6.0.8.jar", "jei-1.20.1-forge-15.75.jar",
                       "Jade-1.20.1-Forge-11.13.3.jar"):
            (self.mods / nombre).write_bytes(b"jar")

    def tearDown(self):
        self.tmp.cleanup()

    def test_copia_solo_compartidos(self):
        r = dedicado.sincronizar(self.raiz, "create")
        self.assertEqual(r["mods"], 2)
        destino = self.raiz / dedicado.CARPETA / "mods"
        self.assertEqual([p.name for p in destino.glob("*.jar")],
                         ["create-1.20.1-6.0.8.jar", "jei-1.20.1-forge-15.75.jar"])
        self.assertEqual(r["cliente"], ["Jade-1.20.1-Forge-11.13.3.jar"])

    def test_saca_sobrantes(self):
        destino = self.raiz / dedicado.CARPETA / "mods"
        destino.mkdir(parents=True)
        (destino / "viejo.jar").write_bytes(b"x")
        r = dedicado.sincronizar(self.raiz, "create")
        self.assertEqual(r["sobrantes"], ["viejo.jar"])
        self.assertFalse((destino / "viejo.jar").exists())


class Configuracion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        self.dir = self.raiz / dedicado.CARPETA
        self.dir.mkdir(parents=True)
        (self.dir / "libraries" / "net" / "minecraftforge" / "forge"
         / f"{dedicado.MC}-{dedicado.FORGE}").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_escribe_propiedades_y_eula(self):
        dedicado.configurar(self.raiz)
        props = (self.dir / "server.properties").read_text(encoding="utf-8")
        self.assertIn("online-mode=false", props)
        self.assertIn(f"server-port={dedicado.PUERTO}", props)
        self.assertIn("allow-flight=true", props)
        self.assertEqual((self.dir / "eula.txt").read_text(encoding="utf-8"),
                         "eula=true\n")

    def test_memoria_y_lanzador(self):
        dedicado.configurar(self.raiz)
        jvm = (self.dir / "user_jvm_args.txt").read_text(encoding="utf-8")
        self.assertIn(f"-Xmx{dedicado.MEMORIA}", jvm)
        guion = (self.dir / "iniciar.bat").read_text(encoding="utf-8")
        self.assertIn("win_args.txt", guion)
        self.assertIn("nogui", guion)

    def test_instalado_mira_win_args(self):
        self.assertFalse(dedicado.instalado(self.dir))
        (self.dir / "libraries" / "net" / "minecraftforge" / "forge"
         / f"{dedicado.MC}-{dedicado.FORGE}" / "win_args.txt").write_text("x")
        self.assertTrue(dedicado.instalado(self.dir))

    def test_resumen(self):
        dedicado.configurar(self.raiz)
        r = dedicado.resumen(self.raiz)
        self.assertEqual(r["puerto"], dedicado.PUERTO)
        self.assertFalse(r["instalado"])


class Arranque(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        (self.raiz / "cache").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def _argumentos(self, entrada):
        with mock.patch.object(dedicado, "comando", return_value=["java", "nogui"]), \
             mock.patch.object(dedicado.subprocess, "Popen") as popen:
            popen.return_value = mock.MagicMock()
            proceso = dedicado.arrancar(self.raiz, entrada=entrada)
        proceso.salida.close()
        return popen.call_args.kwargs

    def test_entrada_deja_tubo_para_stop(self):
        self.assertEqual(self._argumentos(True)["stdin"], dedicado.subprocess.PIPE)

    def test_sin_entrada_no_hay_consola(self):
        self.assertEqual(self._argumentos(False)["stdin"], dedicado.subprocess.DEVNULL)

    def test_sin_ventana(self):
        banderas = self._argumentos(True)["creationflags"]
        self.assertEqual(banderas, getattr(dedicado.subprocess, "CREATE_NO_WINDOW", 0))


if __name__ == "__main__":
    unittest.main()
