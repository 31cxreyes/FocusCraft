"""Pruebas de la eleccion de grafica: clasificacion, nivel y resumen.

No tocan el registro: `aplicar` y `limpiar` quedan fuera a proposito.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import gpu

LISTA = [
    {"id": "intel-r-graphics", "nombre": "Intel(R) Graphics", "tipo": "integrada",
     "vram_gb": 2.0, "vendedor": "Intel(R)", "driver": "32.0"},
    {"id": "nvidia-geforce-rtx-4050-laptop-gpu",
     "nombre": "NVIDIA GeForce RTX 4050 Laptop GPU", "tipo": "dedicada",
     "vram_gb": 4.0, "vendedor": "NVIDIA", "driver": "31.0"},
]


class Clasificar(unittest.TestCase):
    def test_dedicadas(self):
        for nombre in ("NVIDIA GeForce RTX 4050 Laptop GPU", "AMD Radeon RX 7600",
                       "Intel Arc A770", "NVIDIA Quadro T2000"):
            self.assertEqual(gpu.clasificar(nombre), "dedicada", nombre)

    def test_integradas(self):
        for nombre in ("Intel(R) Graphics", "Intel UHD Graphics 620",
                       "AMD Radeon Graphics", "Intel Iris Xe Graphics"):
            self.assertEqual(gpu.clasificar(nombre), "integrada", nombre)

    def test_otra(self):
        self.assertEqual(gpu.clasificar("Microsoft Basic Display Adapter"), "otra")


class Identificadores(unittest.TestCase):
    def test_sin_espacios_ni_parentesis(self):
        ident = gpu._id("NVIDIA GeForce RTX 4050 Laptop GPU")
        self.assertEqual(ident, "nvidia-geforce-rtx-4050-laptop-gpu")

    def test_colapsa_separadores(self):
        self.assertEqual(gpu._id("Intel(R)  Graphics"), "intel-r-graphics")

    def test_largo(self):
        self.assertLessEqual(len(gpu._id("x" * 200)), 60)


class Nivel(unittest.TestCase):
    def test_dedicada_es_alto(self):
        self.assertEqual(gpu.nivel("nvidia-geforce-rtx-4050-laptop-gpu", LISTA), gpu.ALTO)

    def test_integrada_es_ahorro(self):
        self.assertEqual(gpu.nivel("intel-r-graphics", LISTA), gpu.AHORRO)

    def test_desconocida_falla(self):
        with self.assertRaises(gpu.FalloGpu):
            gpu.nivel("radeon-falsa", LISTA)

    def test_vacia_falla(self):
        with self.assertRaises(gpu.FalloGpu):
            gpu.nivel("", LISTA)


class Nombres(unittest.TestCase):
    def test_nombre_conocido(self):
        self.assertEqual(gpu.nombre_de("intel-r-graphics", LISTA), "Intel(R) Graphics")

    def test_nombre_desconocido(self):
        self.assertEqual(gpu.nombre_de("nada", LISTA), "")

    def test_lista_vacia(self):
        self.assertEqual(gpu.nombre_de("x", []), "")


class Resumen(unittest.TestCase):
    def test_sin_graficas(self):
        self.assertEqual(gpu.resumen([]), "no se detectaron gráficas")

    def test_automatico_alto(self):
        self.assertIn("alto rendimiento", gpu.resumen(LISTA, "", gpu.ALTO))

    def test_automatico_ahorro(self):
        self.assertIn("ahorro", gpu.resumen(LISTA, "", gpu.AHORRO))

    def test_automatico_neutro(self):
        self.assertIn("decide Windows", gpu.resumen(LISTA, "", 0))

    def test_elegida(self):
        texto = gpu.resumen(LISTA, "nvidia-geforce-rtx-4050-laptop-gpu", gpu.ALTO)
        self.assertIn("RTX 4050", texto)
        self.assertIn("dedicada", texto)

    def test_elegida_que_ya_no_esta(self):
        self.assertIn("decide Windows", gpu.resumen(LISTA, "vieja", 0))


class Vram(unittest.TestCase):
    """WMI informa 4 GB en placas de 6; el registro tiene el dato bueno."""

    def _leer(self, registro: dict[str, int]) -> list[dict]:
        crudo = ('[{"Name":"NVIDIA GeForce RTX 4050 Laptop GPU",'
                 '"DriverVersion":"32.0","AdapterRAM":4293918720}]')
        salida = type("S", (), {"stdout": crudo, "returncode": 0})()
        original_run, original_reg = gpu.subprocess.run, gpu._vram_registro
        gpu.subprocess.run = lambda *a, **k: salida
        gpu._vram_registro = lambda: registro
        try:
            return gpu._desde_windows()
        finally:
            gpu.subprocess.run, gpu._vram_registro = original_run, original_reg

    def test_usa_el_registro_cuando_esta(self):
        lista = self._leer({"nvidia geforce rtx 4050 laptop gpu": 6141 * 1024 * 1024})
        self.assertEqual(lista[0]["vram_gb"], 6.0)

    def test_cae_a_wmi_si_no_hay_registro(self):
        lista = self._leer({})
        self.assertEqual(lista[0]["vram_gb"], 4.0)

    def test_nombre_viene_del_equipo(self):
        lista = self._leer({})
        self.assertEqual(lista[0]["nombre"], "NVIDIA GeForce RTX 4050 Laptop GPU")


if __name__ == "__main__":
    unittest.main()
