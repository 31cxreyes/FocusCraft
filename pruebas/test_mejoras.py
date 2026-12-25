"""Pruebas de regresion para las correcciones y mejoras de musica."""

from __future__ import annotations

import json
import os
import struct
import sys
import tempfile

if not os.environ.get("VESPERA_DATOS"):
    os.environ["VESPERA_DATOS"] = tempfile.mkdtemp(prefix="vespera-pruebas-")
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import instancias, mojang, musica, nbt
import panel
import servidor


class PruebasMojang(unittest.TestCase):
    def test_fusionar_deduplica_librerias_priorizando_hijo(self):
        padre = {
            "libraries": [
                {"name": "org.ow2.asm:asm:9.2"},
                {"name": "com.google.guava:guava:31.1-jre"},
            ]
        }
        hijo = {
            "libraries": [
                {"name": "org.ow2.asm:asm:9.7"},
                {"name": "net.fabricmc:fabric-loader:0.16.0"},
            ]
        }
        res = mojang._fusionar(padre, hijo)
        nombres = [l["name"] for l in res["libraries"]]
        self.assertEqual(
            nombres,
            [
                "com.google.guava:guava:31.1-jre",
                "org.ow2.asm:asm:9.7",
                "net.fabricmc:fabric-loader:0.16.0",
            ],
        )

    def test_rellenar_una_sola_pasada(self):
        texto = mojang._rellenar(
            "${a} ${b}",
            {"a": "${b}", "b": "REAL"},
        )
        self.assertEqual(texto, "${b} REAL")


class PruebasNBT(unittest.TestCase):
    def test_ida_y_vuelta_int_y_long_array(self):
        crudo = nbt.compuesto({
            "ints": (nbt.INT_ARRAY, [1, -2, 300000]),
            "longs": (nbt.LONG_ARRAY, [10**12, -10**12]),
            "nombre": (nbt.STRING, "Prueba"),
        })
        leido = nbt.leer(crudo)
        self.assertEqual(leido["ints"], [1, -2, 300000])
        self.assertEqual(leido["longs"], [10**12, -10**12])
        self.assertEqual(leido["nombre"], "Prueba")

    def test_rechaza_longitud_negativa(self):
        # Compound raiz -> INT_ARRAY "a" con longitud -1
        malo = b"\x0a\x00\x00" + b"\x0b\x00\x01a" + struct.pack(">i", -1) + b"\x00"
        with self.assertRaises(ValueError):
            nbt.leer(malo)

    def test_rechaza_anidamiento_excesivo(self):
        profundo = b"\x0a\x00\x00" + (b"\x0a\x00\x01x" * (nbt.MAX_PROFUNDIDAD + 5)) + b"\x00"
        with self.assertRaises(ValueError):
            nbt.leer(profundo)


class PruebasInstanciasSeguridad(unittest.TestCase):
    def test_ajustes_devuelve_copia_y_crear_tolera_dimensiones_invalidas(self):
        with tempfile.TemporaryDirectory() as caja:
            inst = instancias.Instancias(Path(caja))
            copia = inst.ajustes
            copia["jugador"] = "Intruso"
            self.assertNotEqual(inst.ajustes["jugador"], "Intruso")
            creada = inst.crear("Test", "1.21.4+build.1", mc="1.21.4", ancho="abc", alto=None)
            self.assertEqual(creada["ancho"], 1280)
            self.assertEqual(creada["alto"], 720)
            self.assertEqual(creada["version"], "1.21.4+build.1")


class PruebasHTTPDureza(unittest.TestCase):
    def test_reservar_fase_es_atomica(self):
        clave = "test-reserva-atomica"
        servidor.fases.pop(clave, None)
        try:
            self.assertTrue(servidor._reservar_fase(clave, ("instalando",), "instalando", "a"))
            self.assertFalse(servidor._reservar_fase(clave, ("instalando",), "instalando", "b"))
            servidor._fase(clave, "listo", "ok")
            self.assertTrue(servidor._reservar_fase(clave, ("instalando",), "instalando", "c"))
        finally:
            servidor.fases.pop(clave, None)

    def test_panel_rechaza_origen_externo_y_cuerpo_gigante(self):
        http = ThreadingHTTPServer(("127.0.0.1", 0), panel.Manejador)
        http.daemon_threads = True
        threading.Thread(target=http.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{http.server_address[1]}"
        try:
            req = urllib.request.Request(
                base + "/api/detener",
                data=b"{}",
                headers={"Content-Type": "application/json", "Origin": "https://evil.example"},
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx.exception.code, 403)
            ctx.exception.close()

            req2 = urllib.request.Request(
                base + "/api/detener",
                data=b"{}",
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": str(panel.CUERPO_MAX + 10),
                },
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx2:
                urllib.request.urlopen(req2, timeout=5)
            self.assertEqual(ctx2.exception.code, 400)
            ctx2.exception.close()
        finally:
            http.shutdown()
            http.server_close()

    def test_servidor_rechaza_query_token_en_post(self):
        anterior = servidor.TOKEN
        servidor.TOKEN = "secreto-test"
        http = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        http.daemon_threads = True
        threading.Thread(target=http.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{http.server_address[1]}"
        try:
            req = urllib.request.Request(
                base + "/api/no-existe?token=secreto-test",
                data=b"{}",
                headers={"Content-Type": "application/json"},
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx.exception.code, 401)
            ctx.exception.close()
        finally:
            http.shutdown()
            http.server_close()
            servidor.TOKEN = anterior


class PruebasMusicaAvanzada(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos = Path(self.tmp.name)
        musica._TTL_BUSCADO.clear()
        musica._TTL_RESUELTO.clear()
        musica._TTL_SUGERENCIAS.clear()

    def tearDown(self):
        self.tmp.cleanup()

    def test_parsear_duracion(self):
        self.assertEqual(musica._parsear_duracion("3:45"), 225)
        self.assertEqual(musica._parsear_duracion("1:02:03"), 3723)
        self.assertEqual(musica._parsear_duracion("EN DIRECTO"), 0)

    def test_extraer_renderer_lockup_filtra_live(self):
        vivo = {
            "lockupViewModel": {
                "contentId": "aaaaaaaaaaa",
                "contentType": "LOCKUP_CONTENT_TYPE_VIDEO",
                "contentImage": {
                    "thumbnailViewModel": {
                        "overlays": [{
                            "thumbnailBottomOverlayViewModel": {
                                "badges": [{"thumbnailBadgeViewModel": {
                                    "badgeStyle": "THUMBNAIL_OVERLAY_BADGE_STYLE_LIVE",
                                    "text": "EN DIRECTO",
                                }}]
                            }
                        }]
                    }
                },
            }
        }
        normal = {
            "lockupViewModel": {
                "contentId": "bbbbbbbbbbb",
                "contentType": "LOCKUP_CONTENT_TYPE_VIDEO",
                "metadata": {
                    "lockupMetadataViewModel": {
                        "title": {"content": "Cancion X"},
                        "metadata": {
                            "contentMetadataViewModel": {
                                "metadataRows": [{"metadataParts": [{"text": {"content": "Artista Y"}}]}]
                            }
                        },
                    }
                },
                "contentImage": {
                    "thumbnailViewModel": {
                        "overlays": [{
                            "thumbnailBottomOverlayViewModel": {
                                "badges": [{"thumbnailBadgeViewModel": {"text": "4:12"}}]
                            }
                        }]
                    }
                },
            }
        }
        self.assertIsNone(musica._extraer_renderer(vivo))
        extraida = musica._extraer_renderer(normal)
        self.assertEqual(extraida["id"], "bbbbbbbbbbb")
        self.assertEqual(extraida["titulo"], "Cancion X")
        self.assertEqual(extraida["canal"], "Artista Y")
        self.assertEqual(extraida["duracion"], 252)

    def test_sugerencias_innertube_y_filtro_evitar(self):
        fake = {
            "contents": {
                "twoColumnWatchNextResults": {
                    "playlist": {
                        "playlist": {
                            "contents": [
                                {"playlistPanelVideoRenderer": {"videoId": "seed0000001", "title": {"simpleText": "Seed"}, "lengthText": {"simpleText": "3:00"}}},
                                {"playlistPanelVideoRenderer": {"videoId": "rel00000001", "title": {"simpleText": "Sug 1"}, "longBylineText": {"runs": [{"text": "A"}]}, "lengthText": {"simpleText": "3:10"}}},
                                {"playlistPanelVideoRenderer": {"videoId": "rel00000002", "title": {"simpleText": "Sug 2"}, "longBylineText": {"runs": [{"text": "B"}]}, "lengthText": {"simpleText": "2:50"}}},
                            ]
                        }
                    }
                }
            }
        }
        with mock.patch.object(musica, "_innertube", return_value=fake):
            res = musica.sugerencias(self.datos, "seed0000001", evitar=["rel00000001"], limite=5)
        self.assertEqual([c["id"] for c in res], ["rel00000002"])

    def test_buscar_pasa_separador_doble_guion_a_ytdlp(self):
        llamadas = []

        def falso(datos, args, limite=30.0):
            llamadas.append(args)
            return 0, json.dumps({"entries": [{"id": "song0000001", "title": "Ok", "duration": 100}]}), ""

        with mock.patch.object(musica, "_correr", side_effect=falso):
            musica.buscar(self.datos, "--help test", limite=2)
        self.assertIn("--", llamadas[0])
        self.assertLess(llamadas[0].index("--"), llamadas[0].index("ytsearch4:--help test"))

    def test_importar_playlist_valida_dominio_y_avisa_privada(self):
        with self.assertRaises(ValueError):
            musica.importar_playlist(self.datos, "https://ejemplo.com/playlist?list=PL123456")
        with mock.patch.object(musica, "_correr", return_value=(1, "", "ERROR: Private playlist")):
            with self.assertRaises(ValueError) as ctx:
                musica.importar_playlist(self.datos, "https://www.youtube.com/playlist?list=LL")
        self.assertIn("privada", str(ctx.exception).lower())

    def test_importar_playlist_innertube_ok(self):
        fake = {
            "header": {"playlistHeaderRenderer": {"title": {"simpleText": "Mis Favoritas"}}},
            "contents": {
                "items": [
                    {"playlistVideoRenderer": {"videoId": "fav00000001", "title": {"runs": [{"text": "Fav 1"}]}, "lengthSeconds": "185"}},
                    {"playlistVideoRenderer": {"videoId": "fav00000002", "title": {"runs": [{"text": "Fav 2"}]}, "lengthSeconds": "210"}},
                ]
            },
        }
        with mock.patch.object(musica, "_innertube", return_value=fake):
            res = musica.importar_playlist(self.datos, "https://www.youtube.com/playlist?list=PLabcd1234")
        self.assertEqual(res["titulo"], "Mis Favoritas")
        self.assertEqual(res["total"], 2)
        self.assertEqual([c["id"] for c in res["canciones"]], ["fav00000001", "fav00000002"])

    def test_podar_cache(self):
        cache = {"vieja": (1.0, "x"), "a": (9999999999.0, "1"), "b": (9999999998.0, "2")}
        musica._podar_cache(cache, 1)
        self.assertEqual(list(cache.keys()), ["a"])


if __name__ == "__main__":
    unittest.main()
