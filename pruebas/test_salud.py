"""Pruebas del panel de salud: lectura del log y resumen sin red."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import salud


class Log(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        (self.raiz / "cache").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_sin_log(self):
        self.assertEqual(salud._ultima_linea(self.raiz / "cache" / "servidor.log"), "")
        self.assertEqual(salud._hora(""), "")

    def test_lee_la_ultima_linea(self):
        log = self.raiz / "cache" / "servidor.log"
        log.write_text("[17:19:15] [Server thread/INFO]: 31cxreyes joined the game\n"
                       "[17:20:02] [Server thread/INFO]: Done (42.580s)! For help, type \"help\"\n",
                       encoding="utf-8")
        ultima = salud._ultima_linea(log)
        self.assertIn("Done (42.580s)", ultima)
        self.assertEqual(salud._hora(ultima), "17:20:02")

    def test_log_grande_solo_mira_el_final(self):
        log = self.raiz / "cache" / "servidor.log"
        relleno = "[00:00:00] [Server thread/INFO]: ruido\n" * 4000
        log.write_text(relleno + "[18:00:00] [Server thread/INFO]: lee joined the game\n",
                       encoding="utf-8")
        self.assertIn("lee joined", salud._ultima_linea(log))


class Resumen(unittest.TestCase):
    def test_apagado(self):
        self.assertEqual(salud.resumen({"local": {"online": False}}), "servidor apagado")

    def test_arriba(self):
        texto = salud.resumen({
            "local": {"online": True, "jugadores": 2, "maximo": 8},
            "agente": {"corriendo": True},
        })
        self.assertEqual(texto, "servidor arriba · 2/8")

    def test_arriba_sin_agente(self):
        texto = salud.resumen({
            "local": {"online": True, "jugadores": 0, "maximo": 8},
            "agente": {"corriendo": False},
        })
        self.assertIn("agente de playit apagado", texto)


if __name__ == "__main__":
    unittest.main()
