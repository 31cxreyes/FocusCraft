"""Pruebas de la integración Spotify+ (metadatos públicos y audio mapeado)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from nucleo import musica, spotify  # noqa: E402

TRACK = {"id": "4cOdK2wGLETKBW3PvgPWqT", "name": "Track", "title": "Track",
         "uri": "spotify:track:4cOdK2wGLETKBW3PvgPWqT"}


def _embed_json(entidad: dict) -> str:
    return ('<html><script id="__NEXT_DATA__" type="application/json">'
            + json.dumps({"props": {"pageProps": {"state": {"data": {"entity": entidad}}}}})
            + "</script></html>")


class PruebasSpotify(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos = Path(self.tmp.name)
        spotify._cache.clear()
        spotify._cache_busqueda.clear()

    def tearDown(self):
        self.tmp.cleanup()

    def test_parsear_enlaces_y_uris(self):
        self.assertEqual(spotify.parsear("https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT"),
                         ("track", "4cOdK2wGLETKBW3PvgPWqT"))
        self.assertEqual(spotify.parsear("https://open.spotify.com/intl-es/album/4aawyAB9vmqN3uQ7FjRGTy?si=x"),
                         ("album", "4aawyAB9vmqN3uQ7FjRGTy"))
        self.assertEqual(spotify.parsear("spotify:playlist:37i9dQZF1DXcBWIGoYBM5M"),
                         ("playlist", "37i9dQZF1DXcBWIGoYBM5M"))
        self.assertIsNone(spotify.parsear("daft punk"))
        self.assertIsNone(spotify.parsear("https://open.spotify.com/track/corto"))
        self.assertIsNone(spotify.parsear(""))

    def test_resolver_embed_track_y_cache(self):
        entidad = {
            "type": "track", "name": "Never Gonna Give You Up", "title": "Never Gonna Give You Up",
            "uri": "spotify:track:4cOdK2wGLETKBW3PvgPWqT",
            "artists": [{"name": "Rick Astley"}], "duration": 213560, "isExplicit": False,
            "audioPreview": {"url": "https://p.scdn.co/preview.mp3"},
            "visualIdentity": {"image": [{"url": "https://img/64.jpg", "maxWidth": 64},
                                         {"url": "https://img/640.jpg", "maxWidth": 640}]},
        }
        with mock.patch.object(spotify, "_pedir_embed", return_value=_embed_json(entidad)) as pedir:
            r = spotify.resolver_embed("track", "4cOdK2wGLETKBW3PvgPWqT")
            self.assertEqual(r["tipo"], "track")
            self.assertEqual(r["nombre"], "Never Gonna Give You Up")
            self.assertEqual(r["descripcion"], "Rick Astley")
            self.assertEqual(r["portada"], "https://img/640.jpg")
            self.assertEqual(r["canciones"][0]["duracion_ms"], 213560)
            self.assertEqual(pedir.call_count, 1)
            otra = spotify.resolver_embed("track", "4cOdK2wGLETKBW3PvgPWqT")
            self.assertEqual(otra, r)
            self.assertEqual(pedir.call_count, 1)

    def test_resolver_embed_playlist(self):
        entidad = {
            "type": "playlist", "name": "Top", "subtitle": "Spotify",
            "uri": "spotify:playlist:37i9dQZF1DXcBWIGoYBM5M",
            "coverArt": {"sources": [{"url": "https://img/pl.jpg", "width": 300}]},
            "trackList": [
                {"uri": "spotify:track:aaaaaaaaaaaaaaaaaaaaaa", "title": "Uno", "subtitle": "A",
                 "duration": 1000, "isExplicit": False},
                {"uri": "spotify:track:aaaaaaaaaaaaaaaaaaaaaa", "title": "Uno", "subtitle": "A",
                 "duration": 1000},
                {"uri": "spotify:track:bbbbbbbbbbbbbbbbbbbbbb", "title": "Dos", "subtitle": "B",
                 "duration": 2000, "isExplicit": True},
            ],
        }
        with mock.patch.object(spotify, "_pedir_embed", return_value=_embed_json(entidad)):
            r = spotify.resolver_embed("playlist", "37i9dQZF1DXcBWIGoYBM5M")
        self.assertEqual(r["portada"], "https://img/pl.jpg")
        self.assertEqual([c["titulo"] for c in r["canciones"]], ["Uno", "Dos"])
        self.assertEqual(r["canciones"][0]["portada"], "https://img/pl.jpg")
        self.assertTrue(r["canciones"][1]["explicit"])

    def test_embed_inexistente(self):
        with mock.patch.object(spotify, "_pedir_embed", side_effect=ValueError("Spotify no encontró ese contenido")):
            with self.assertRaises(ValueError):
                spotify.resolver_embed("track", "4cOdK2wGLETKBW3PvgPWqT")

    def test_busqueda_por_texto_usa_credenciales(self):
        respuesta = {
            "tracks": {"items": [{
                "id": "4cOdK2wGLETKBW3PvgPWqT", "name": "Tema", "uri": "spotify:track:4cOdK2wGLETKBW3PvgPWqT",
                "artists": [{"name": "Artista"}], "duration_ms": 1234, "explicit": False,
                "album": {"images": [{"url": "https://img/a.jpg", "width": 300}]},
            }]},
            "artists": {"items": [{"id": "0gxyHStUsqpMadRV0Di1Qt", "name": "Rick", "genres": ["pop"],
                                   "uri": "spotify:artist:0gxyHStUsqpMadRV0Di1Qt",
                                   "images": [{"url": "https://img/r.jpg", "width": 320}]}]},
            "albums": {"items": []}, "playlists": {"items": []},
        }
        with mock.patch.object(spotify, "_credenciales_api", return_value=("cid", "sec")), \
                mock.patch.object(spotify, "_token_client_credentials", return_value="tok") as tok, \
                mock.patch.object(spotify, "_api_get", return_value=respuesta):
            r = spotify.resolver(self.datos, "tema")
        tok.assert_called_once_with("cid", "sec")
        self.assertEqual(r["tipo"], "busqueda")
        self.assertEqual([x["tipo"] for x in r["resultados"]], ["track", "artist"])
        self.assertEqual(r["resultados"][0]["canciones"][0]["artista"], "Artista")
        self.assertEqual(r["resultados"][1]["descripcion"], "pop")

    def test_busqueda_sin_cuota_usa_respaldo(self):
        error = urllib.error.HTTPError("https://api.spotify.com", 429, "Too Many Requests", {}, None)
        respaldo = {
            "tipo": "busqueda", "id": "", "nombre": "algo", "descripcion": "resultados web",
            "portada": "", "canciones": [],
            "resultados": [{"tipo": "track", "id": "a" * 22, "nombre": "Tema", "directo": True,
                            "canciones": [{"id": "a" * 22, "titulo": "Tema", "artista": "Art"}]}],
        }
        with mock.patch.object(spotify, "_credenciales_api", return_value=("", "")), \
                mock.patch.object(spotify, "_token_anonimo", return_value="tok"), \
                mock.patch.object(spotify, "_api_get", side_effect=error), \
                mock.patch.object(spotify, "_buscar_itunes", return_value=respaldo["resultados"]):
            r = spotify.resolver(self.datos, "algo")
        self.assertEqual(r["descripcion"], "resultados web")
        self.assertTrue(r["resultados"][0]["directo"])
        self.assertEqual(r["resultados"][0]["canciones"][0]["titulo"], "Tema")

    def test_buscar_itunes_convierte_y_deduplica(self):
        payload = {"resultCount": 3, "results": [
            {"trackId": 1, "trackName": "Hola Bebé", "artistName": "Kidd Keo",
             "trackTimeMillis": 159159, "trackExplicitness": "explicit",
             "artworkUrl100": "https://is1.mzstatic.com/image/thumb/x/100x100bb.jpg",
             "previewUrl": "https://p.scdn.co/p.mp3"},
            {"trackId": 2, "trackName": "Hola Bebé", "artistName": "Kidd Keo",
             "trackTimeMillis": 159159, "artworkUrl100": "https://is1.mzstatic.com/image/thumb/x/100x100bb.jpg"},
            {"trackId": 3, "trackName": "", "artistName": "X"},
            {"trackId": 4, "trackName": "Otra", "artistName": "Artista",
             "trackTimeMillis": "mal", "artworkUrl100": ""},
        ]}
        class Falsa:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return json.dumps(payload).encode()
        with mock.patch.object(spotify.urllib.request, "urlopen", return_value=Falsa()):
            items = spotify._buscar_itunes("kidd keo")
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["nombre"], "Hola Bebé")
        self.assertTrue(items[0]["directo"])
        cancion = items[0]["canciones"][0]
        self.assertEqual(len(cancion["id"]), 22)
        self.assertEqual(cancion["duracion_ms"], 159159)
        self.assertTrue(cancion["explicit"])
        self.assertIn("/600x600bb.", cancion["portada"])
        self.assertEqual(items[1]["canciones"][0]["duracion_ms"], 0)

    def test_resolver_audio_mapea_y_cachea(self):
        pista = {"id": "4cOdK2wGLETKBW3PvgPWqT", "titulo": "Tema", "artista": "Artista",
                 "duracion_ms": 200000, "portada": "https://img/p.jpg"}
        candidatos = [
            {"id": "aaaaaaaaaaa", "titulo": "Tema", "canal": "YT", "duracion": 100, "miniatura": "x"},
            {"id": "bbbbbbbbbbb", "titulo": "Tema", "canal": "YT", "duracion": 200, "miniatura": "x"},
        ]
        with mock.patch.object(musica, "buscar", return_value=candidatos) as buscar:
            r = spotify.resolver_audio(self.datos, [pista, pista, {"id": "mal"}], limite=5)
            self.assertEqual(len(r["canciones"]), 1)
            self.assertEqual(r["canciones"][0]["id"], "bbbbbbbbbbb")
            self.assertEqual(r["canciones"][0]["titulo"], "Tema")
            self.assertEqual(r["canciones"][0]["duracion"], 200)
            self.assertEqual(r["fallos"], [])
            # segunda vez sale de cache sin volver a buscar en YouTube
            r2 = spotify.resolver_audio(self.datos, [pista], limite=5)
            self.assertEqual(r2["canciones"], r["canciones"])
            self.assertEqual(buscar.call_count, 1)

    def test_resolver_audio_sin_pistas(self):
        with self.assertRaises(ValueError):
            spotify.resolver_audio(self.datos, [], limite=5)
        with self.assertRaises(ValueError):
            spotify.resolver_audio(self.datos, [{"id": "mal"}], limite=5)


if __name__ == "__main__":
    unittest.main()
