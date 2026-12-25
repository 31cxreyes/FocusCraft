"""Pruebas de lo nuevo del launcher: asistentes, cargadores, musica y servidor de prueba."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile

if not os.environ.get("VESPERA_DATOS"):
    os.environ["VESPERA_DATOS"] = tempfile.mkdtemp(prefix="vespera-pruebas-")
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from nucleo import cargadores, dedicado, instancias, musica  # noqa: E402


def _cargar_herramienta(nombre: str, archivo: str):
    ruta = RAIZ / "herramientas" / archivo
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class PruebasInstancias(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_nueva_instalacion_no_configurada(self):
        lib = instancias.Instancias(self.datos)
        self.assertFalse(lib.ajustes["configurado"])
        self.assertEqual(lib.ajustes["modo"], "guiado")
        self.assertEqual(lib.lista(), [])

    def test_instalacion_vieja_con_instancias_queda_configurada(self):
        (self.datos / "instancias.json").write_text(json.dumps({
            "ajustes": {"jugador": "F"},
            "instancias": {"create": {"nombre": "Create", "version": "1.20.1-forge-47.4.28", "ram": 6144}},
        }), encoding="utf-8")
        lib = instancias.Instancias(self.datos)
        self.assertTrue(lib.ajustes["configurado"])
        item = lib.lista()[0]
        self.assertEqual(item["mc"], "1.20.1")
        self.assertEqual(item["cargador"], "forge")
        self.assertEqual(item["cargador_version"], "47.4.28")

    def test_configurado_explicito_en_false_se_respeta(self):
        (self.datos / "instancias.json").write_text(json.dumps({
            "ajustes": {"configurado": False},
            "instancias": {"x": {"nombre": "X", "version": "1.20.1"}},
        }), encoding="utf-8")
        lib = instancias.Instancias(self.datos)
        self.assertFalse(lib.ajustes["configurado"])

    def test_ajustes_no_dict_se_repara(self):
        (self.datos / "instancias.json").write_text(json.dumps({"ajustes": "roto", "instancias": []}),
                                                     encoding="utf-8")
        lib = instancias.Instancias(self.datos)
        self.assertIsInstance(lib.ajustes, dict)
        self.assertEqual(lib.lista(), [])

    def test_archivo_corrupto_se_aparta(self):
        self.datos.mkdir(exist_ok=True)
        (self.datos / "instancias.json").write_text("{no es json", encoding="utf-8")
        lib = instancias.Instancias(self.datos)
        self.assertEqual(lib.lista(), [])
        apartados = list(self.datos.glob("instancias.json.corrupto-*"))
        self.assertEqual(len(apartados), 1)

    def test_derivacion_de_cargadores_legados(self):
        casos = {
            "neoforge-21.1.219": ("", "neoforge", "21.1.219"),
            "1.20.1-forge-47.4.28": ("1.20.1", "forge", "47.4.28"),
            "1.20.1-fabric-0.15.11": ("1.20.1", "fabric", "0.15.11"),
            "1.20.1-quilt-0.26.0": ("1.20.1", "quilt", "0.26.0"),
            "1.20.1": ("1.20.1", "", ""),
        }
        lib = instancias.Instancias(self.datos)
        for version, esperado in casos.items():
            item = lib._completar("x", {"nombre": "X", "version": version})
            self.assertEqual((item["mc"], item["cargador"], item["cargador_version"]), esperado, version)

    def test_crear_y_ajustar_guardan_cargador(self):
        lib = instancias.Instancias(self.datos)
        item = lib.crear("Mi Mundo", "1.20.1-forge-47.4.32", cargador="forge",
                         cargador_version="47.4.32", mc="1.20.1", ram=6144)
        self.assertEqual(item["cargador"], "forge")
        self.assertEqual(item["mc"], "1.20.1")
        self.assertEqual(lib.ajustes["ultima"], item["id"])
        nuevo = lib.ajustar(item["id"], {"ram": 8192, "shaders": True})
        self.assertEqual(nuevo["ram"], 8192)
        self.assertTrue(nuevo["shaders"])
        self.assertEqual(instancias._carpeta_ident("Mi..Mundo/../x"), "mimundox")

    def test_cambiar_ajustes_modo_y_tunel(self):
        lib = instancias.Instancias(self.datos)
        lib.cambiar_ajustes({"modo": "experto", "configurado": True, "tunel": "tunel.ejemplo.net"})
        self.assertEqual(lib.ajustes["modo"], "experto")
        self.assertTrue(lib.ajustes["configurado"])
        self.assertEqual(lib.ajustes["tunel"], "tunel.ejemplo.net")


class PruebasCargadores(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_prefijo_neoforge_y_moderno(self):
        self.assertEqual(cargadores._prefijo_neoforge("1.20.1"), "20.1.")
        self.assertEqual(cargadores._prefijo_neoforge("1.21"), "21.0.")
        self.assertFalse(cargadores._neoforge_moderno("1.20.1"))
        self.assertTrue(cargadores._neoforge_moderno("1.21.1"))

    def test_ident_por_cargador(self):
        self.assertEqual(cargadores.ident("1.20.1", "vanilla"), "1.20.1")
        self.assertEqual(cargadores.ident("1.20.1", "forge", "47.4.32"), "1.20.1-forge-47.4.32")
        self.assertEqual(cargadores.ident("1.21.1", "neoforge", "21.1.219"), "neoforge-21.1.219")
        self.assertEqual(cargadores.ident("1.20.1", "neoforge", "47.1.106"), "1.20.1-forge-47.1.106")
        self.assertEqual(cargadores.ident("1.20.1", "fabric", "0.16.0"), "1.20.1-fabric-0.16.0")
        self.assertEqual(cargadores.ident("1.20.1", "quilt", "0.26.0"), "1.20.1-quilt-0.26.0")
        with self.assertRaises(ValueError):
            cargadores.ident("1.20.1", "raro", "1")

    def test_maven_ordena_y_corta(self):
        xml = "<metadata><versioning><versions>" + "".join(
            f"<version>1.20.1-47.4.{n}</version>" for n in (1, 10, 2, 32)
        ) + "<version>1.19.2-43.2.0</version></versions></versioning></metadata>"
        with mock.patch.object(cargadores, "_traer_texto", return_value=xml):
            versiones = cargadores.versiones_forge(self.datos, "1.20.1")
        self.assertEqual(versiones, ["47.4.32", "47.4.10", "47.4.2", "47.4.1"])

    def test_meta_loader_fabric_y_quilt(self):
        datos = [
            {"loader": {"version": "0.17.0-beta.1", "stable": False}},
            {"loader": {"version": "0.16.10", "stable": True}},
            {"loader": {"version": "0.16.9", "stable": True}},
            {"loader": {"version": "", "stable": True}},
            "basura",
        ]
        with mock.patch.object(cargadores, "_traer_json", return_value=datos):
            versiones, estable = cargadores.versiones_fabric(self.datos, "1.20.1")
        self.assertEqual(versiones, ["0.17.0-beta.1", "0.16.10", "0.16.9"])
        self.assertEqual(estable, "0.16.10")

    def test_listar_completo_y_fallback(self):
        respuestas = {
            cargadores.FORGE_META: "<metadata><versions><version>1.20.1-47.4.32</version></versions></metadata>",
            cargadores.NEOFORGE_LEGACY_META: "<metadata><versions><version>1.20.1-47.1.106</version></versions></metadata>",
            cargadores.FABRIC_META + "/1.20.1": json.dumps([{"loader": {"version": "0.16.10", "stable": True}}]),
            cargadores.QUILT_META + "/1.20.1": json.dumps([{"loader": {"version": "0.26.0", "stable": True}}]),
        }

        def falso(raiz, url, refrescar=False):
            if url in respuestas:
                return respuestas[url]
            raise OSError("sin red")

        with mock.patch.object(cargadores, "_traer_texto", side_effect=falso):
            lista = cargadores.listar(self.datos, "1.20.1")
        por_id = {c["id"]: c for c in lista}
        self.assertEqual(por_id["vanilla"]["versiones"], ["1.20.1"])
        self.assertEqual(por_id["forge"]["recomendada"], "47.4.32")
        self.assertEqual(por_id["neoforge"]["recomendada"], "47.1.106")
        self.assertEqual(por_id["fabric"]["recomendada"], "0.16.10")
        self.assertEqual(por_id["quilt"]["recomendada"], "0.26.0")

    def test_listar_sin_version_falla(self):
        with self.assertRaises(ValueError):
            cargadores.listar(self.datos, "  ")

    def test_seguro_rechaza_rutas(self):
        self.assertEqual(cargadores._seguro("1.20.1-forge_47.4.32"), "1.20.1-forge_47.4.32")
        for malo in ("", "..", "../x", "a/b"):
            if malo == "a/b":
                self.assertEqual(cargadores._seguro(malo), "ab")
            else:
                with self.assertRaises(ValueError):
                    cargadores._seguro(malo)


class PruebasMusica(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos = Path(self.tmp.name)
        musica._TTL_BUSCADO.clear()
        musica._TTL_RESUELTO.clear()

    def tearDown(self):
        self.tmp.cleanup()

    def test_normalizar_entrada(self):
        cancion = musica._normalizar_entrada({
            "id": "dQw4w9WgXcQ", "title": "T" * 300, "channel": "Canal", "duration": "212.7",
        })
        self.assertEqual(cancion["id"], "dQw4w9WgXcQ")
        self.assertEqual(cancion["duracion"], 212)
        self.assertEqual(len(cancion["titulo"]), 200)
        self.assertEqual(cancion["miniatura"], "https://i.ytimg.com/vi/dQw4w9WgXcQ/mqdefault.jpg")
        self.assertIsNone(musica._normalizar_entrada({"id": "corto", "title": "x"}))
        self.assertIsNone(musica._normalizar_entrada("texto"))
        self.assertEqual(musica._normalizar_entrada({"id": "abcdefghijk"})["duracion"], 0)

    def test_buscar_filtra_directos_y_pide_de_mas(self):
        entradas = [
            {"id": "live0000001", "title": "Radio", "duration": None, "live_status": "is_live"},
            {"id": "upcom000001", "title": "Estreno", "live_status": "is_upcoming"},
            {"id": "song0000001", "title": "Tema 1", "channel": "A", "duration": 180},
            {"id": "song0000002", "title": "Tema 2", "channel": "B", "duration": 200},
            {"id": "song0000003", "title": "Tema 3", "channel": "C", "duration": 220},
        ]
        llamadas = []

        def falso(datos, argumentos, limite=30.0):
            llamadas.append(argumentos)
            return 0, json.dumps({"entries": entradas}), ""

        with mock.patch.object(musica, "_correr", side_effect=falso):
            resultado = musica.buscar(self.datos, "lofi", limite=2)
        self.assertEqual([c["id"] for c in resultado], ["song0000001", "song0000002"])
        self.assertIn("ytsearch4:lofi", llamadas[0])
        # segunda vez sale de cache y no llama a yt-dlp
        with mock.patch.object(musica, "_correr", side_effect=AssertionError("no deberia")):
            otra = musica.buscar(self.datos, "lofi", limite=2)
        self.assertEqual(otra, resultado)

    def test_buscar_vacio_y_error(self):
        with self.assertRaises(ValueError):
            musica.buscar(self.datos, "   ")
        with mock.patch.object(musica, "_correr", return_value=(1, "", "ERROR: no hay red")):
            with self.assertRaises(ValueError) as ctx:
                musica.buscar(self.datos, "consulta", limite=3)
        self.assertIn("no hay red", str(ctx.exception))

    def test_resolver_rechaza_hls(self):
        with mock.patch.object(musica, "_correr",
                               return_value=(0, "https://manifest.googlevideo.com/api/manifest/hls_playlist/x\n", "")):
            with self.assertRaises(ValueError):
                musica.resolver(self.datos, "dQw4w9WgXcQ")
        self.assertNotIn("dQw4w9WgXcQ", musica._TTL_RESUELTO)

    def test_resolver_ok_y_cache(self):
        enlace = "https://rr1---sn.googlevideo.com/videoplayback?expire=1"
        with mock.patch.object(musica, "_correr", return_value=(0, enlace + "\n", "")) as falso:
            r = musica.resolver(self.datos, "dQw4w9WgXcQ")
            self.assertEqual(r["url"], enlace)
            self.assertFalse(r["cacheado"])
            r2 = musica.resolver(self.datos, "dQw4w9WgXcQ")
            self.assertTrue(r2["cacheado"])
            self.assertEqual(falso.call_count, 1)
        with self.assertRaises(ValueError):
            musica.resolver(self.datos, "mal-id")
        with self.assertRaises(ValueError):
            musica.resolver(self.datos, "", "https://ejemplo.com/video")
        with self.assertRaises(ValueError):
            musica.resolver(self.datos, "", "https://www.youtube.com/watch?v=")

    def test_resolver_desde_url(self):
        enlace = "https://rr1---sn.googlevideo.com/videoplayback?expire=2"
        with mock.patch.object(musica, "_correr", return_value=(0, enlace + "\n", "")):
            r = musica.resolver(self.datos, "", "https://youtu.be/dQw4w9WgXcQ")
        self.assertEqual(r["id"], "dQw4w9WgXcQ")

    def test_resolver_reintenta_si_la_sonda_rechaza(self):
        enlaces = iter([
            "https://rr1---sn.googlevideo.com/videoplayback?expire=3",
            "https://rr1---sn.googlevideo.com/videoplayback?expire=4",
        ])
        sondas = []

        def sonda(url):
            sondas.append(url)
            return url.endswith("expire=4")

        with mock.patch.object(musica, "_correr", side_effect=lambda *a, **k: (0, next(enlaces) + "\n", "")), \
                mock.patch.object(musica, "_url_reproducible", side_effect=sonda):
            r = musica.resolver(self.datos, "dQw4w9WgXcY")
        self.assertEqual(r["url"], "https://rr1---sn.googlevideo.com/videoplayback?expire=4")
        self.assertEqual(len(sondas), 2)
        self.assertEqual(musica._TTL_RESUELTO["dQw4w9WgXcY"][1], r["url"])

    def test_resolver_falla_si_todas_las_sondas_rechazan(self):
        enlace = "https://rr1---sn.googlevideo.com/videoplayback?expire=5"
        with mock.patch.object(musica, "_correr", return_value=(0, enlace + "\n", "")) as falso, \
                mock.patch.object(musica, "_url_reproducible", return_value=False):
            with self.assertRaises(ValueError):
                musica.resolver(self.datos, "dQw4w9WgXcZ")
        self.assertEqual(falso.call_count, musica.INTENTOS_RESOLVER)
        self.assertNotIn("dQw4w9WgXcZ", musica._TTL_RESUELTO)

    def test_sonda_audio_pide_range_abierto_y_filtra_tipo(self):
        class Respuesta:
            def __init__(self, status, tipo):
                self.status = status
                self.headers = {"Content-Type": tipo}

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        vistas = []

        def falso_urlopen(peticion, timeout=0):
            vistas.append((peticion.get_header("Range"), timeout))
            return Respuesta(206, "audio/mp4")

        with mock.patch.object(musica.urllib.request, "urlopen", side_effect=falso_urlopen):
            self.assertTrue(musica._url_reproducible("https://ejemplo.invalid/a"))
        self.assertEqual(vistas[0][0], "bytes=0-")
        with mock.patch.object(musica.urllib.request, "urlopen",
                               return_value=Respuesta(200, "text/plain")):
            self.assertFalse(musica._url_reproducible("https://ejemplo.invalid/a"))

    def test_listas_guardar_leer_y_limpiar(self):
        self.assertEqual(musica.listas(self.datos), {"favoritos": [], "listas": []})
        limpio = musica.guardar_listas(self.datos, {
            "favoritos": [{"id": "abcdefghijk", "titulo": "Fav"}, {"id": "malo"}],
            "listas": [
                {"nombre": "Chill", "canciones": [{"id": "abcdefghijk", "titulo": "Uno", "canal": "Canal", "duracion": 95}]},
                {"nombre": "", "canciones": []},
                {"nombre": "Vacia"},
                "basura",
            ],
        })
        self.assertEqual(len(limpio["favoritos"]), 1)
        self.assertEqual(len(limpio["listas"]), 2)
        self.assertEqual(limpio["listas"][0]["nombre"], "Chill")
        leido = musica.listas(self.datos)
        self.assertEqual(leido["favoritos"][0]["id"], "abcdefghijk")
        self.assertEqual(leido["listas"][0]["canciones"][0]["titulo"], "Uno")
        self.assertEqual(leido["listas"][0]["canciones"][0]["canal"], "Canal")
        self.assertEqual(leido["listas"][0]["canciones"][0]["duracion"], 95)
        self.assertTrue((self.datos / "musica" / "listas.json").exists())

    def test_listas_corruptas_o_invalidas(self):
        carpeta = self.datos / "musica"
        carpeta.mkdir(parents=True)
        (carpeta / "listas.json").write_text("{roto", encoding="utf-8")
        self.assertEqual(musica.listas(self.datos), {"favoritos": [], "listas": []})
        with self.assertRaises(ValueError):
            musica.guardar_listas(self.datos, {"favoritos": "no"})
        with self.assertRaises(ValueError):
            musica.guardar_listas(self.datos, [])

    def test_ultimo_error(self):
        self.assertEqual(
            musica._ultimo_error("WARNING: algo\nERROR: video privado\n\n"),
            "ERROR: video privado",
        )


class PruebasServidorPrueba(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _cargar_herramienta("jugar_servidor", "jugar-servidor.py")

    def test_mostrar_arriba_no_falla(self):
        # el latido real trae version como texto y jugadores como enteros
        with mock.patch.object(self.mod, "decir") as decir:
            self.mod._mostrar_arriba({"online": True, "version": "1.20.1", "jugadores": 2, "maximo": 8})
        texto = " ".join(str(a) for a in decir.call_args[0])
        self.assertIn("2/8", texto)

    def test_servidor_arriba_tragar_errores(self):
        with mock.patch.object(self.mod.estado, "latido", side_effect=OSError("boom")):
            self.assertFalse(self.mod.servidor_arriba()["online"])

    def test_enviar_stop_limpio(self):
        class Falso:
            def __init__(self):
                import io
                self.stdin = io.BytesIO()
                self.escrito = None
                self.wait = lambda timeout=None: 0
        proc = Falso()
        self.assertTrue(self.mod.enviar_stop(proc, espera=1))
        self.assertEqual(proc.stdin.getvalue(), b"stop\n")

    def test_esperar_listo_detecta_log_y_muerte(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "servidor.log"

            class Vivo:
                def __init__(self, codigo=None):
                    self.codigo = codigo
                    self.returncode = codigo

                def poll(self):
                    return self.codigo

            with mock.patch.object(dedicado, "listo", return_value=True):
                self.assertTrue(self.mod.esperar_listo(Vivo(), log, 1.0, decir_fn=lambda *a: None))
            self.assertFalse(self.mod.esperar_listo(Vivo(3), log, 1.0, decir_fn=lambda *a: None))
            with mock.patch.object(dedicado, "listo", return_value=False):
                self.assertFalse(self.mod.esperar_listo(Vivo(), log, 0.05, decir_fn=lambda *a: None))

    def test_probar_sale_sin_tocar_nada(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(self.mod, "servidor_arriba", return_value={"online": False}):
                with mock.patch.object(self.mod.dedicado, "arrancar", side_effect=AssertionError("no arrancar")):
                    with mock.patch.object(self.mod, "decir", lambda *a: None):
                        codigo = self.mod.main(["--datos", tmp, "--probar"])
            self.assertEqual(codigo, 1)

    def test_memoria_del_dedicado(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            with self.assertRaises(RuntimeError):
                dedicado.fijar_memoria(raiz, "4G")
            dedicado.configurar(raiz)
            r = dedicado.fijar_memoria(raiz, "4g")
            self.assertEqual(r["memoria"], "4G")
            texto = (dedicado.raiz_servidor(raiz) / "user_jvm_args.txt").read_text(encoding="utf-8")
            self.assertIn("-Xmx4G", texto)
            self.assertIn("-Xms2G", texto)
            for malo in ("", "0G", "4", "abc", "4GB", "9999G"):
                with self.assertRaises(ValueError):
                    dedicado.fijar_memoria(raiz, malo)


if __name__ == "__main__":
    unittest.main()
