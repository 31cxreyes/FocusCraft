"""Sistema de diseno: tokens, cobertura de clases CSS y estados de componentes."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CSS = (RAIZ / "ui" / "estilo.css").read_text(encoding="utf-8")
HTML = (RAIZ / "ui" / "index.html").read_text(encoding="utf-8")
MODULOS = RAIZ / "ui" / "js"


def leer_js() -> str:
    return "\n".join(
        p.read_text(encoding="utf-8") for p in sorted(MODULOS.glob("*.js"))
    )


JS = leer_js()

# Clases que marcan estado en el DOM y no necesitan regla propia (se manejan
# desde el elemento o desde reglas por ancestro como body.modo-basico).
ESTADOS_SIN_REGLA = {"fondo-oscuro", "modo-experto"}


def sin_comentarios(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def clases_css(css: str) -> set[str]:
    return set(re.findall(r"\.([A-Za-z_][\w-]*)", sin_comentarios(css)))


def clases_html(html: str) -> set[str]:
    clases: set[str] = set()
    for m in re.finditer(r'class="([^"]*)"', html):
        clases.update(x for x in m.group(1).split() if re.fullmatch(r"[A-Za-z_][\w-]*", x))
    return clases


def clases_js(js: str) -> set[str]:
    clases: set[str] = set()
    for m in re.finditer(r'class="([^"]*)"', js):
        clases.update(x for x in m.group(1).split() if re.fullmatch(r"[A-Za-z_][\w-]*", x))
    for m in re.finditer(r'className\s*=\s*["\'`]([^"\'`]*)["\'`]', js):
        texto = re.sub(r"\$\{[^}]*\}", " ", m.group(1))
        clases.update(x for x in texto.split() if re.fullmatch(r"[A-Za-z_][\w-]*", x))
    for m in re.finditer(r"classList\.(?:add|remove|toggle|contains)\(([^)]*)\)", js):
        argumentos = m.group(1).split(",")
        for literal in re.findall(r'["\'`]([^"\'`]+)["\'`]', argumentos[0]):
            clases.update(x for x in literal.split() if re.fullmatch(r"[A-Za-z_][\w-]*", x))
    return clases


def tokens_definidos(css: str) -> set[str]:
    return set(re.findall(r"(--[\w-]+)\s*:", sin_comentarios(css)))


def tokens_usados(css: str) -> set[str]:
    return set(re.findall(r"var\((--[\w-]+)", sin_comentarios(css)))


class TokensDeDiseno(unittest.TestCase):
    def test_tokens_obligatorios(self):
        definidos = tokens_definidos(CSS)
        for token in (
            "--fondo", "--fondo-2", "--fondo-3", "--panel", "--panel-solido",
            "--texto", "--texto-2", "--suave", "--linea", "--linea-fuerte",
            "--acento", "--acento-2", "--acento-tinta", "--peligro", "--ok", "--aviso",
            "--serif", "--ui", "--mono", "--t-hero",
            "--e-1", "--e-2", "--e-3", "--e-4", "--e-5", "--e-6", "--e-7",
            "--radio-sm", "--radio", "--radio-lg", "--radio-pill",
            "--sombra", "--sombra-alta", "--foco",
            "--rapido", "--medio", "--curva",
            "--z-contenido", "--z-barras", "--z-player", "--z-menu", "--z-modal",
        ):
            self.assertIn(token, definidos, f"falta el token {token}")

    def test_no_hay_variables_sin_definir(self):
        faltan = tokens_usados(CSS) - tokens_definidos(CSS)
        self.assertFalse(faltan, f"var() sin definir: {sorted(faltan)}")

    def test_paleta_oscura_calida_sin_azules_por_defecto(self):
        prohibidos = re.findall(
            r"#(?:6366f1|818cf8|4f46e5|3b82f6|2563eb|8b5cf6|a855f7|c084fc|ec4899)\b",
            CSS, flags=re.I,
        )
        self.assertFalse(prohibidos, f"colores por defecto prohibidos: {prohibidos}")
        self.assertNotRegex(CSS, r"(?i)\b(?:indigo|purple|magenta|violet)-\d{3}\b")

    def test_z_index_usa_tokens(self):
        for selector, token in (
            (r"\.barra-superior\s*\{[^}]*z-index:\s*var\(--z-barras\)", ".barra-superior"),
            (r"\.contenido\s*\{[^}]*z-index:\s*var\(--z-contenido\)", ".contenido"),
            (r"\.player-bar\s*\{[^}]*z-index:\s*var\(--z-player\)", ".player-bar"),
            (r"\.jugar-menu\s*\{[^}]*z-index:\s*var\(--z-menu\)", ".jugar-menu"),
            (r"\.wizard\s*\{[^}]*z-index:\s*var\(--z-modal\)", ".wizard"),
        ):
            self.assertRegex(sin_comentarios(CSS), selector, token)


class CoberturaDeClases(unittest.TestCase):
    def test_toda_clase_visible_en_html_o_js_tiene_regla_css(self):
        css = clases_css(CSS)
        usadas = (clases_html(HTML) | clases_js(JS)) - ESTADOS_SIN_REGLA
        faltan = sorted(c for c in usadas if c not in css)
        self.assertFalse(faltan, f"clases usadas sin regla CSS: {faltan}")

    def test_reglas_que_faltaban_antes(self):
        for clase in (
            "ln", "ln-info", "ln-warn", "ln-error", "m-spotify-vacio",
            "pack-zip", "lista-instancias", "campo-buscar", "wz-cuenta-fila",
            "fondo-propio",
        ):
            self.assertIn(f".{clase}", CSS)

    def test_niveles_de_log_coinciden_con_js(self):
        for nivel in ("ln-error", "ln-warn", "ln-info"):
            self.assertIn(f'return "{nivel}"', JS)
            self.assertRegex(CSS, rf"\.{nivel}\s*\{{[^}}]*color:")
        self.assertRegex(CSS, r"\.ln\s*\{[^}]*display:\s*block")


class EstadosDeComponentes(unittest.TestCase):
    def test_foco_visible_global_y_en_controles(self):
        limpio = sin_comentarios(CSS)
        self.assertRegex(limpio, r":focus-visible\s*\{[^}]*outline:\s*2px solid var\(--acento\)")
        for selector in (
            r"input:focus-visible,\s*select:focus-visible,\s*textarea:focus-visible",
            r"\.p-btn:focus-visible",
            r"\.mini:focus-visible",
            r"\.wz-opcion:focus-visible",
            r"\.m-btn:focus-visible",
            r"\.enlace:focus-visible",
            r"\.interruptor input:focus-visible \+ \.interruptor-pista",
        ):
            self.assertRegex(limpio, selector)

    def test_botones_primarios_y_secundarios_con_estados(self):
        for selector in (
            r"\.jugar:hover", r"\.jugar:active", r"\.jugar:disabled",
            r"\.jugar-flecha:hover", r"\.jugar-flecha:active",
            r"\.mini:hover", r"\.mini:active", r"\.mini:disabled",
            r"\.fantasma:hover", r"\.fantasma:disabled",
            r"\.tarjeta-acciones button:hover", r"\.tarjeta-acciones button:disabled",
            r"\.mini\.peligro:hover", r"\.mini\.activo",
        ):
            self.assertRegex(CSS, selector)

    def test_listas_tabs_y_asistente_con_estados(self):
        for selector in (
            r"\.sb-item:hover", r"\.sb-item\.activo", r"\.sb-item:focus-visible",
            r"\.item-instancia:hover", r"\.item-instancia\.activo", r"\.item-instancia:focus-visible",
            r"\.m-tab:hover", r"\.m-tab\.activa",
            r"\.m-btn:hover", r"\.m-btn:disabled", r"\.m-btn\.fav\.activo",
            r"\.m-playlist\.abierta\s+\.m-lista-tracks",
            r"\.wz-opcion:hover", r"\.wz-opcion\.elegida",
            r"\.wz-cargador:hover", r"\.wz-cargador\.elegido", r"\.wz-cargador:disabled",
            r"\.version:hover", r"\.version\.elegida",
            r"\.cerrar:hover", r"\.interruptor input:checked \+ \.interruptor-pista",
            r"\.p-btn:hover", r"\.p-btn:disabled", r"\.player-bar\[hidden\]",
        ):
            self.assertRegex(CSS, selector)

    def test_placeholder_y_seleccion_tematizados(self):
        self.assertRegex(CSS, r"::placeholder\s*\{[^}]*color:\s*var\(--tenue\)")
        self.assertRegex(CSS, r"::selection\s*\{[^}]*background:")
        self.assertRegex(CSS, r"input\[type=\"range\"\]\s*\{[^}]*accent-color:\s*var\(--acento\)")


class ModulosDeInterfaz(unittest.TestCase):
    def test_app_js_unico_ya_no_existe(self):
        self.assertFalse((RAIZ / "ui" / "app.js").exists())
        self.assertNotIn("app.js", HTML)

    def test_indice_carga_los_modulos_en_orden(self):
        srcs = re.findall(r'<script src="([^"]+)"></script>', HTML)
        esperados = [f"js/{p.name}" for p in sorted(MODULOS.glob("*.js"))]
        self.assertEqual(srcs, esperados)
        self.assertGreaterEqual(len(srcs), 8)
        self.assertEqual(srcs[-1], "js/13-arranque.js")
        for src in srcs:
            self.assertTrue((RAIZ / "ui" / src).is_file(), src)
        self.assertEqual(len(re.findall(r"<script", HTML)), len(srcs), "hay scripts inline")

    def test_modulos_con_cabecera_y_tamano_razonable(self):
        for modulo in sorted(MODULOS.glob("*.js")):
            texto = modulo.read_text(encoding="utf-8")
            lineas = texto.splitlines()
            with self.subTest(modulo=modulo.name):
                self.assertTrue(lineas[0].startswith("// Vespera"), lineas[0])
                self.assertTrue(texto.endswith("\n"))
                self.assertLess(len(lineas), 1100, "modulo demasiado grande")

    def test_declaraciones_sin_duplicados_entre_modulos(self):
        vistos: dict[str, str] = {}
        for modulo in sorted(MODULOS.glob("*.js")):
            texto = modulo.read_text(encoding="utf-8")
            for m in re.finditer(r"^(?:async )?function (\w+)\(", texto, flags=re.M):
                nombre = m.group(1)
                self.assertNotIn(nombre, vistos, f"{nombre} repetida en {modulo.name} y {vistos.get(nombre)}")
                vistos[nombre] = modulo.name
            for m in re.finditer(r"^(?:const|let|var) (\w+)\s*=", texto, flags=re.M):
                nombre = m.group(1)
                self.assertNotIn(nombre, vistos, f"{nombre} repetida en {modulo.name} y {vistos.get(nombre)}")
                vistos[nombre] = modulo.name
        self.assertGreater(len(vistos), 100)

    def test_arranque_unico_al_final(self):
        apariciones = re.findall(r"^iniciar\(\);\s*$", JS, flags=re.M)
        self.assertEqual(len(apariciones), 1)
        arranque = (MODULOS / "13-arranque.js").read_text(encoding="utf-8")
        self.assertTrue(arranque.rstrip().endswith("iniciar();"))
        inicio = (MODULOS / "01-nucleo.js").read_text(encoding="utf-8")
        self.assertIn("const S = {", inicio)
        self.assertIn("function mostrarDrawer(", inicio)


class Iconografia(unittest.TestCase):
    def test_iconos_de_navegacion_son_svg_consistentes(self):
        nav = re.search(r'<nav class="sb".*?</nav>', HTML, flags=re.S)
        self.assertIsNotNone(nav)
        wraps = re.findall(r'<span class="sb-icono" aria-hidden="true">(.*?)</span>', nav.group(0), flags=re.S)
        self.assertGreaterEqual(len(wraps), 6)
        for wrap in wraps:
            svgs = re.findall(r"<svg[^>]*>", wrap)
            self.assertEqual(len(svgs), 1)
            svg = svgs[0]
            self.assertIn('viewBox="0 0 24 24"', svg)
            self.assertIn('stroke="currentColor"', svg)
            self.assertIn('stroke-width="1.7"', svg)

    def test_marca_es_svg_propio(self):
        marca = re.search(r'<svg class="marca-simbolo"[^>]*>', HTML)
        self.assertIsNotNone(marca)
        self.assertIn('viewBox="0 0 32 32"', marca.group(0))
        self.assertIn('aria-hidden="true"', marca.group(0))


class SitioPublico(unittest.TestCase):
    def test_web_tiene_archivos_y_sin_pasos_de_build(self):
        web = RAIZ / "web"
        for nombre in ("index.html", "estilo.css", "app.js", "ventana.png", "favicon.png", "logo.svg"):
            self.assertTrue((web / nombre).is_file(), nombre)
        html = (web / "index.html").read_text(encoding="utf-8")
        self.assertIn('<script src="app.js"></script>', html)
        self.assertIn('<link rel="stylesheet" href="estilo.css">', html)
        self.assertRegex(html, r"NOT AN OFFICIAL MINECRAFT PRODUCT")
        self.assertEqual(len(re.findall(r"<script", html)), 1, "hay scripts inline en la web")
        self.assertNotRegex(html, r"<script[^>]+src=\"https?://", "la web no debe cargar JS de terceros")

    def test_web_ids_usados_por_app_js_existen_en_html(self):
        html = (RAIZ / "web" / "index.html").read_text(encoding="utf-8")
        app = (RAIZ / "web" / "app.js").read_text(encoding="utf-8")
        ids = set(re.findall(r'getElementById\("([^"]+)"\)', app))
        self.assertGreaterEqual(len(ids), 3)
        for ident in sorted(ids):
            self.assertIn(f'id="{ident}"', html, ident)
        for atributo in ("data-version", "data-archivo", "data-peso", "data-descargar"):
            self.assertIn(atributo, html)
            self.assertIn(atributo, app)
        self.assertIn("31cxreyes/Vespera", app)
        self.assertIn("api.github.com", app)

    def test_web_y_launcher_no_comparten_hoja_de_estilo(self):
        web_css = (RAIZ / "web" / "estilo.css").read_text(encoding="utf-8")
        self.assertIn("--fondo: #120e18", web_css)
        self.assertIn("--acento: #e8a15a", web_css)
        self.assertIn("@media (max-width: 680px)", web_css)
        self.assertNotIn("indigo", web_css.lower())


if __name__ == "__main__":
    unittest.main()
