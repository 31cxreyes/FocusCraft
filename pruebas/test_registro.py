"""Pruebas del visor de logs: cola del archivo, fuentes y resumen."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import registro


class Cola(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        self.logs = self.raiz / "instancias" / "create" / "juego" / "logs"
        self.logs.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _escribir(self, nombre, texto):
        ruta = self.logs / nombre
        ruta.write_text(texto, encoding="utf-8")
        return ruta

    def test_sin_archivo(self):
        datos = registro.leer(self.raiz, "create", "juego")
        self.assertEqual(datos["lineas"], [])
        self.assertFalse(datos["meta"]["existe"])

    def test_lee_la_cola(self):
        self._escribir("latest.log", "uno\ndos\ntres\ncuatro\n")
        datos = registro.leer(self.raiz, "create", "juego", lineas=2)
        self.assertEqual(datos["lineas"], ["tres", "cuatro"])
        self.assertEqual(datos["cuenta"], 2)

    def test_vacio_no_revienta(self):
        self._escribir("latest.log", "")
        datos = registro.leer(self.raiz, "create", "juego")
        self.assertEqual(datos["lineas"], [])
        self.assertTrue(datos["meta"]["existe"])

    def test_corta_la_primera_linea_partida(self):
        relleno = ("x" * 100 + "\n") * 2000
        ruta = self._escribir("latest.log", relleno + "ultima\n")
        datos = registro.leer(self.raiz, "create", "juego", lineas=1)
        self.assertEqual(datos["lineas"], ["ultima"])
        self.assertGreater(ruta.stat().st_size, registro.TOPE_BYTES)

    def test_servidor_va_a_cache(self):
        cache = self.raiz / "cache"
        cache.mkdir()
        (cache / "servidor.log").write_text("Done (12.5s)! For help\n", encoding="utf-8")
        datos = registro.leer(self.raiz, "create", "servidor")
        self.assertTrue(datos["servidor"])
        self.assertIn("Done", datos["lineas"][-1])

    def test_fuente_desconocida(self):
        with self.assertRaises(registro.FalloRegistro):
            registro.leer(self.raiz, "create", "otra")

    def test_lineas_limitadas(self):
        self._escribir("latest.log", "a\n" * 5000)
        datos = registro.leer(self.raiz, "create", "juego", lineas=999999)
        self.assertLessEqual(datos["cuenta"], 2000)


class Resumen(unittest.TestCase):
    def test_sin_archivo(self):
        self.assertEqual(registro.resumen({"meta": {"existe": False}}), "todavía no hay registro")

    def test_con_lineas(self):
        import time
        datos = {"cuenta": 42, "meta": {"existe": True, "modificado": int(time.time())}}
        self.assertIn("42", registro.resumen(datos))
        self.assertIn("recién", registro.resumen(datos))


if __name__ == "__main__":
    unittest.main()
