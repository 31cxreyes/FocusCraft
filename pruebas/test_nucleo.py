"""Pruebas del motor que no tocan red ni disco del juego."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo.mojang import _rellenar, _valores, permitido, uuid_offline


class PruebaUUID(unittest.TestCase):
    def test_determinista(self):
        uno = uuid_offline("F")
        otro = uuid_offline("F")
        self.assertEqual(uno, otro)

    def test_formato(self):
        valor = uuid_offline("F")
        self.assertEqual(len(valor), 36)
        self.assertEqual(valor[14], "3", "debe ser UUID tipo 3")
        self.assertIn(valor[19], "89ab", "variante RFC")

    def test_distintos_nombres(self):
        self.assertNotEqual(uuid_offline("F"), uuid_offline("Otro"))


class PruebaReglas(unittest.TestCase):
    def test_sin_reglas_permite(self):
        self.assertTrue(permitido(None))
        self.assertTrue(permitido([]))

    def test_os_linux_descarta(self):
        reglas = [{"action": "allow", "os": {"name": "linux"}}]
        self.assertFalse(permitido(reglas))

    def test_os_windows_permite(self):
        reglas = [{"action": "allow", "os": {"name": "windows"}}]
        self.assertTrue(permitido(reglas))

    def test_arquitectura_x86_descarta(self):
        reglas = [{"action": "allow", "os": {"arch": "x86"}}]
        self.assertFalse(permitido(reglas))

    def test_denegacion_explicita(self):
        reglas = [
            {"action": "allow"},
            {"action": "disallow", "os": {"name": "windows"}},
        ]
        self.assertFalse(permitido(reglas))


class PruebaValores(unittest.TestCase):
    def test_valor_en_texto(self):
        self.assertEqual(_valores({"value": "-XX:x"}), ["-XX:x"])

    def test_valor_en_lista(self):
        self.assertEqual(_valores({"value": ["-a", "-b"]}), ["-a", "-b"])

    def test_valor_ausente(self):
        self.assertEqual(_valores({}), [])

    def test_reemplazo(self):
        texto = _rellenar("-Ddir=${natives_directory}/java", {"natives_directory": "C:/x"})
        self.assertEqual(texto, "-Ddir=C:/x/java")


if __name__ == "__main__":
    unittest.main()
