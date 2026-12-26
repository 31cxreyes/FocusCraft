"""El asistente de primera vez usa las mismas clases en JS y CSS."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
JS = "\n".join(
    p.read_text(encoding="utf-8") for p in sorted((RAIZ / "ui" / "js").glob("*.js"))
)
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


class ReproductorBotones(unittest.TestCase):
    def test_botones_de_control_tienen_icono_visible(self):
        html = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
        for ident in ("player-aleatorio", "player-prev", "player-play", "player-next"):
            self.assertIn(f'id="{ident}"', html)
        self.assertRegex(CSS, r"\.p-btn\s*\{[^}]*display:\s*inline-flex[^}]*width:\s*34px[^}]*height:\s*34px")
        self.assertRegex(CSS, r"\.p-btn svg\s*\{[^}]*width:\s*18px[^}]*height:\s*18px")
        self.assertRegex(CSS, r"\.player-controles\s*\{[^}]*display:\s*flex")
        self.assertIn('.p-play svg { width: 20px; height: 20px; }', CSS)
        self.assertRegex(CSS, r"\.p-btn\.p-texto\s*\{[^}]*width:\s*auto")

    def test_el_boton_play_cambia_entre_pausa_y_reproducir(self):
        self.assertIn('$("player-play").innerHTML = M.sonando ? SVG_PAUSE : SVG_PLAY;', JS)
        self.assertIn('$("player-play").title = M.sonando ? "Pausar" : "Reproducir";', JS)

    def test_vistas_de_musica_tienen_estilos(self):
        for regla in (
            r"\.m-track\s*\{",
            r"\.m-portada\s*\{",
            r"\.m-info\s*\{",
            r"\.m-btn\s*\{",
            r"\.m-playlist\.abierta\s+\.m-lista-tracks\s*\{[^}]*display:\s*block",
            r"\.m-lista-tracks\s*\{[^}]*display:\s*none",
            r"\.m-spotify-card\s*\{",
            r"\.m-spotify-ficha\s*\{",
            r"\.jugar-menu-item\s*\{",
            r"\.jugar-menu-meta\s*\{",
        ):
            self.assertRegex(CSS, regla)


if __name__ == "__main__":
    unittest.main()
