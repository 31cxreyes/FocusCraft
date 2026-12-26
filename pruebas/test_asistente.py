"""El asistente de primera vez usa las mismas clases en JS y CSS."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
JS = (RAIZ / "ui" / "app.js").read_text(encoding="utf-8")
CSS = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")


class AsistenteClases(unittest.TestCase):
    def test_paso_visible_usa_activa(self):
        self.assertIn('s.classList.toggle("activa"', JS)
        self.assertRegex(CSS, r"\.wz-paso\.activa\s*\{[^}]*display:\s*flex")
        self.assertNotRegex(CSS, r"\.wz-paso\.activo\s*\{")

    def test_indicador_usa_actual_y_hecho(self):
        self.assertIn('li.className = "hecho"', JS)
        self.assertIn('li.className = "actual"', JS)
        self.assertIn(".wizard-pasos li.actual", CSS)
        self.assertIn(".wizard-pasos li.hecho", CSS)
        self.assertNotRegex(CSS, r"\.wizard-pasos li\s*\{[^}]*width:\s*8px")

    def test_pasos_del_html_existen(self):
        html = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
        for paso in ("modo", "jugador", "java", "version", "cargador", "ajustes", "instalar"):
            self.assertIn(f'data-paso="{paso}"', html)
        self.assertIn('id="wz-jugador"', html)

    def test_listas_del_asistente_tienen_estilo(self):
        self.assertIn('b.className = `version${', JS)
        self.assertIn(".version {", CSS)
        self.assertIn(".version.elegida", CSS)
        self.assertIn('`wz-cargador${W.d.cargador === c.id ? " elegido" : ""}`', JS)
        self.assertIn(".wz-cargador.elegido", CSS)
        self.assertIn('f.className = "wz-resumen-fila"', JS)
        self.assertIn(".wz-resumen-fila", CSS)


class ImportarZip(unittest.TestCase):
    def test_zip_espera_version_y_confirmacion(self):
        html = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="pack-confirmar"', html)
        self.assertIn("packZipPendiente = archivo", JS)
        self.assertIn("confirmarPackZip", JS)
        self.assertIn('$("pack-mc").focus()', JS)
        # el archivo no se sube dentro del change del input
        inicio = JS.index("async function importarPack")
        fin = JS.index("async function confirmarPackZip")
        cuerpo = JS[inicio:fin]
        self.assertNotIn("body: archivo", cuerpo)
        self.assertIn("packZipPendiente = archivo", cuerpo)

    def test_mrpack_sigue_subiendo_al_elegirlo(self):
        inicio = JS.index("async function importarPack")
        fin = JS.index("async function confirmarPackZip")
        cuerpo = JS[inicio:fin]
        self.assertIn("await subirPack(archivo)", cuerpo)


if __name__ == "__main__":
    unittest.main()
