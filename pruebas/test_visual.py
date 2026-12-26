"""Regresion visual: capturas headless en 3 tamanos y chequeos de layout.

Se activa con VESPERA_VISUAL=1 (y requiere Edge + Node). Levanta un backend
falso con `mock_ui.py` para no tocar datos reales, recorre vistas/estados y
valida que no haya desbordes, errores JS, botones sin nombre ni roturas.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

try:
    from pruebas.mock_ui import iniciar
except ImportError:  # descubrimiento con -s pruebas
    from mock_ui import iniciar

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "pruebas" / "capturas_ui.mjs"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
NODE = shutil.which("node")

TAMANOS_ESPERADOS = {"escritorio", "compacto", "angosto"}
ESTADOS_CLAVE = {
    "inicio", "inicio-menu", "inicio-aviso-error", "instancias", "mundos",
    "servidores", "mods", "registro", "musica-buscar", "musica-cola",
    "musica-listas", "musica-spotify-vacio", "musica-spotify-error", "ajustes",
    "ajustes-actualizacion", "ajustes-descarga", "ajustes-actualizador-error",
    "ajustes-basico", "asistente-modo", "asistente-version",
    "asistente-instalar", "reproductor", "inicio-vacio",
}


@unittest.skipUnless(
    os.environ.get("VESPERA_VISUAL") == "1",
    "regresion visual desactivada (definir VESPERA_VISUAL=1)",
)
class RegresionVisual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not EDGE.is_file():
            raise unittest.SkipTest("Edge no esta instalado en esta maquina")
        if not NODE:
            raise unittest.SkipTest("node no esta en el PATH")
        cls.servidor, cls.url = iniciar()
        cls.salida = Path(tempfile.mkdtemp(prefix="vespera-visual-"))
        try:
            proceso = subprocess.run(
                [NODE, str(SCRIPT), cls.url, str(cls.salida), str(EDGE)],
                cwd=str(RAIZ), capture_output=True, text=True, timeout=300,
            )
        finally:
            cls.servidor.shutdown()
            cls.servidor.server_close()
        if proceso.returncode != 0:
            raise AssertionError(
                f"el script de capturas fallo ({proceso.returncode}): "
                f"{proceso.stdout}\n{proceso.stderr}"
            )
        cls.reporte = json.loads(
            (cls.salida / "reporte.json").read_text(encoding="utf-8")
        )

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "salida", None):
            shutil.rmtree(cls.salida, ignore_errors=True)

    def test_corrio_en_todos_los_tamanos_y_estados(self):
        estados = self.reporte["estados"]
        combinaciones = {(e["tamano"], e["estado"]) for e in estados}
        self.assertEqual({t for t, _ in combinaciones}, TAMANOS_ESPERADOS)
        vistas = {e for _, e in combinaciones}
        self.assertTrue(ESTADOS_CLAVE.issubset(vistas), ESTADOS_CLAVE - vistas)
        self.assertGreaterEqual(len(estados), len(TAMANOS_ESPERADOS) * len(ESTADOS_CLAVE))

    def test_sin_errores_de_javascript_ni_red(self):
        self.assertEqual(self.reporte["errores"], [])
        self.assertEqual(self.reporte["redFallida"], [])

    def test_sin_desbordes_ni_controles_rotos(self):
        for e in self.reporte["estados"]:
            with self.subTest(tamano=e["tamano"], estado=e["estado"]):
                self.assertFalse(e.get("error"), e.get("error"))
                self.assertFalse(e.get("overflowX"), "desborde horizontal de pagina")
                self.assertFalse(e.get("overflowContenido"), "desborde horizontal del contenido")
                self.assertGreater(e.get("altoVista", 0), 0, "la vista activa no tiene alto")
                self.assertEqual(e.get("botonesSinNombre", 0), 0, "botones sin texto accesible")
                self.assertEqual(e.get("botonesChicos", 0), 0, "controles tactiles < 24px")
                self.assertEqual(e.get("erroresNuevos"), [])
                self.assertEqual(e.get("redFallidaNueva"), [])

    def test_cada_estado_genera_una_captura_legible(self):
        for e in self.reporte["estados"]:
            with self.subTest(tamano=e["tamano"], estado=e["estado"]):
                png = Path(e["archivo"])
                self.assertTrue(png.is_file(), f"falta {png}")
                self.assertGreater(png.stat().st_size, 5000, f"captura demasiado chica: {png}")


if __name__ == "__main__":
    unittest.main()
