"""El punto de entrada empaquetado despacha el launcher."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

if not os.environ.get("VESPERA_DATOS"):
    os.environ["VESPERA_DATOS"] = tempfile.mkdtemp(prefix="vespera-pruebas-")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import backend


class Despacho(unittest.TestCase):
    def setUp(self):
        self._argv = sys.argv[:]

    def tearDown(self):
        sys.argv = self._argv

    def test_launcher_por_defecto(self):
        with mock.patch("servidor.main", return_value=0) as main:
            codigo = backend.main(["--puerto", "0"])
        self.assertEqual(codigo, 0)
        main.assert_called_once_with()
        self.assertEqual(sys.argv[1:], ["--puerto", "0"])

    def test_modo_launcher_explicito(self):
        with mock.patch("servidor.main", return_value=0) as main:
            codigo = backend.main(["launcher", "--puerto", "0", "--dev"])
        self.assertEqual(codigo, 0)
        main.assert_called_once_with()
        self.assertEqual(sys.argv[1:], ["--puerto", "0", "--dev"])


if __name__ == "__main__":
    unittest.main()
