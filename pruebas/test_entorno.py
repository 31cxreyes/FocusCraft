"""Pruebas del entorno limpio para los procesos que lanza el panel."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import entorno


class SinProxy(unittest.TestCase):
    def test_quita_proxies_en_cualquier_caja(self):
        base = {
            "HTTP_PROXY": "http://127.0.0.1:40000",
            "https_proxy": "http://127.0.0.1:40000",
            "ALL_PROXY": "socks5://127.0.0.1:40000",
            "NO_PROXY": "localhost",
            "PROXY": "http://127.0.0.1:40000",
            "FTPS_PROXY": "http://127.0.0.1:40000",
            "PATH": "C:\\Windows",
            "LOCALAPPDATA": "C:\\Users\\usuario\\AppData\\Local",
        }
        limpio = entorno.sin_proxy(base)
        self.assertEqual(limpio, {
            "PATH": "C:\\Windows",
            "LOCALAPPDATA": "C:\\Users\\usuario\\AppData\\Local",
        })

    def test_no_modifica_el_original(self):
        base = {"HTTP_PROXY": "http://127.0.0.1:40000", "PATH": "C:\\Windows"}
        entorno.sin_proxy(base)
        self.assertIn("HTTP_PROXY", base)

    def test_sin_base_usa_os_environ(self):
        with mock.patch.dict(entorno.os.environ, {
            "HTTP_PROXY": "http://127.0.0.1:40000",
            "PATH": "C:\\Windows",
        }, clear=True):
            limpio = entorno.sin_proxy()
        self.assertEqual(limpio, {"PATH": "C:\\Windows"})

    def test_claves_proxy_conocidas(self):
        for clave in entorno.CLAVES_PROXY:
            self.assertNotIn(clave.lower(), {
                k.lower() for k in entorno.sin_proxy({clave: "x"}).keys()
            })


class Ventana(unittest.TestCase):
    def test_creacion_sin_ventana_es_entero(self):
        self.assertIsInstance(entorno.creacion_sin_ventana(), int)

    def test_powershell_es_ruta_absoluta(self):
        ruta = entorno.powershell()
        self.assertTrue(ruta)
        self.assertTrue(ruta.lower().endswith(".exe"))
        self.assertTrue(Path(ruta).is_absolute())


if __name__ == "__main__":
    unittest.main()
