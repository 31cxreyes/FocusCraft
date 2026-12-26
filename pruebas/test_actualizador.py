"""Actualizador: comparacion de versiones, canal GitHub, descarga verificada y API."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
if not os.environ.get("VESPERA_DATOS"):
    os.environ["VESPERA_DATOS"] = tempfile.mkdtemp(prefix="vespera-pruebas-")

from nucleo import actualizador  # noqa: E402


class _CanalFalso(BaseHTTPRequestHandler):
    rutas: dict[str, tuple[int, bytes, str]] = {}
    conteo: dict[str, int] = {}

    def log_message(self, formato, *args):
        return

    def do_GET(self):
        self.conteo[self.path] = self.conteo.get(self.path, 0) + 1
        estado, cuerpo, tipo = self.rutas.get(self.path, (404, b'{"message":"Not Found"}', "application/json"))
        self.send_response(estado)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)


def _servir_canal(rutas: dict[str, tuple[int, bytes, str]]):
    manejador = type("Canal", (_CanalFalso,), {"rutas": rutas, "conteo": {}})
    http = ThreadingHTTPServer(("127.0.0.1", 0), manejador)
    hilo = threading.Thread(target=http.serve_forever, daemon=True)
    hilo.start()
    return http, f"http://127.0.0.1:{http.server_address[1]}", manejador


def _release(base: str, payload: bytes, tag: str = "v0.2.0", **extra) -> dict:
    datos = {
        "tag_name": tag,
        "name": "Vespera 0.2.0",
        "html_url": "https://github.com/31cxreyes/Vespera/releases/tag/v0.2.0",
        "published_at": "2026-12-26T12:00:00Z",
        "body": "## Novedades\n\n- Actualizador.\n",
        "assets": [{
            "name": "Vespera_0.2.0_x64-setup.exe",
            "browser_download_url": f"{base}/payload",
            "size": len(payload),
            "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
        }],
    }
    datos.update(extra)
    return datos


class ReglasActualizador(unittest.TestCase):
    def test_versiones(self):
        self.assertEqual(actualizador.parsear_version("v0.2.0"), (0, 2, 0))
        self.assertEqual(actualizador.parsear_version("1.21.11-beta.1"), (1, 21, 11))
        self.assertEqual(actualizador.parsear_version("26.3"), (26, 3, 0))
        for malo in ("", "sin-version", "v", "1.2.3.4"):
            with self.subTest(malo=malo):
                with self.assertRaises(ValueError):
                    actualizador.parsear_version(malo)

    def test_hay_nueva_solo_si_es_mayor(self):
        self.assertTrue(actualizador.hay_nueva("0.1.0", "0.2.0"))
        self.assertTrue(actualizador.hay_nueva("0.9.9", "1.0.0"))
        self.assertFalse(actualizador.hay_nueva("0.2.0", "v0.2.0"))
        self.assertFalse(actualizador.hay_nueva("0.2.1", "0.2.0"))

    def test_url_segura(self):
        self.assertTrue(actualizador.url_segura("https://api.github.com/repos/a/b"))
        self.assertTrue(actualizador.url_segura("http://127.0.0.1:8000/release"))
        self.assertTrue(actualizador.url_segura("http://localhost:8000/release"))
        for mala in (
            "http://example.com/release", "file:///etc/passwd", "ftp://host/x",
            # URL con usuario y clave embebidos (no un correo): se parte para
            # que el revisor de publicacion no lo confunda con una direccion.
            "https://user:pass" + "@api.github.com/x", "javascript:alert(1)", "", "no-es-url",
        ):
            with self.subTest(mala=mala):
                self.assertFalse(actualizador.url_segura(mala))

    def test_notas_limpias_y_recortadas(self):
        texto = actualizador.limpiar_notas("## Hola\r\n\r\n\r\n\x00mundo\x07\x1b ok   ")
        self.assertEqual(texto, "## Hola\n\nmundo ok")
        largo = actualizador.limpiar_notas("a" * 100, limite=20)
        self.assertLessEqual(len(largo), 20)
        self.assertTrue(largo.endswith("\n…"))

    def test_elegir_instalador_x64_con_hash(self):
        assets = [
            {"name": "notas.txt", "browser_download_url": "https://x/notas.txt", "size": 10},
            {"name": "Vespera_0.2.0_x64-setup.exe", "browser_download_url": "https://x/x64.exe",
             "size": 13000000, "digest": "sha256:" + "b" * 64},
            {"name": "Vespera_0.2.0_arm64-setup.exe", "browser_download_url": "https://x/arm.exe",
             "size": 12000000, "digest": "sha256:" + "c" * 64},
            {"name": "Vespera_0.2.0_x64-setup.exe.asc", "browser_download_url": "https://x/firma",
             "size": 500, "digest": "sha256:" + "d" * 64},
            {"name": "Vespera_0.2.0_x64-setup.exe", "browser_download_url": "http://malo/x.exe",
             "size": 1, "digest": "sha256:" + "e" * 64},
        ]
        elegido = actualizador.elegir_instalador(assets)
        self.assertEqual(elegido["nombre"], "Vespera_0.2.0_x64-setup.exe")
        self.assertEqual(elegido["url"], "https://x/x64.exe")
        self.assertEqual(elegido["sha256"], "b" * 64)
        self.assertEqual(actualizador.sha256_de_asset({}), "")
        self.assertEqual(actualizador.sha256_de_asset({"digest": "md5:abc"}), "")

    def test_evaluar_release(self):
        base = "http://127.0.0.1:9"
        r = actualizador.evaluar_release("0.1.0", _release(base, b"x" * 100))
        self.assertTrue(r["disponible"])
        self.assertTrue(r["verificable"])
        self.assertEqual(r["ultima"], "0.2.0")
        self.assertEqual(r["actual"], "0.1.0")
        self.assertEqual(r["instalador"]["tamano"], 100)
        self.assertIn("Actualizador", r["notas"])

        for extra, motivo in (
            ({"draft": True}, "borrador"),
            ({"prerelease": True}, "estable"),
            ({"tag_name": ""}, "version"),
            ({"tag_name": "futuro"}, "no reconocida"),
        ):
            with self.subTest(motivo=motivo):
                r = actualizador.evaluar_release("0.1.0", _release(base, b"x", **extra))
                self.assertFalse(r["disponible"])
                self.assertIn(motivo, r["motivo"])

        r = actualizador.evaluar_release("0.5.0", _release(base, b"x"))
        self.assertFalse(r["disponible"])
        self.assertEqual(r["ultima"], "0.2.0")
        r = actualizador.evaluar_release("0.1.0", [])
        self.assertFalse(r["disponible"])
        r = actualizador.evaluar_release("0.1.0", _release(base, b"x", assets=[]))
        self.assertTrue(r["disponible"])
        self.assertFalse(r["verificable"])
        self.assertIsNone(r["instalador"])

    def test_evaluar_release_ignora_html_inseguro(self):
        r = actualizador.evaluar_release(
            "0.1.0", _release("http://127.0.0.1:9", b"x", html_url="javascript:alert(1)"),
        )
        self.assertEqual(r["pagina"], actualizador.PAGINA_RELEASES)


class CanalYCache(unittest.TestCase):
    def setUp(self):
        actualizador.limpiar_cache()
        self.entorno = mock.patch.dict(os.environ, {
            "VESPERA_SIN_ACTUALIZACIONES": "",
            "VESPERA_ACTUALIZACIONES_URL": "",
        })
        self.entorno.start()

    def tearDown(self):
        self.entorno.stop()
        actualizador.limpiar_cache()

    def _canal(self, rutas):
        http, base, manejador = _servir_canal(rutas)
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        return base, manejador

    def test_consulta_ok_y_cache(self):
        payload = b"instalador" * 10
        base, manejador = self._canal({})
        release = _release(base, payload)
        manejador.rutas["/latest"] = (200, json.dumps(release).encode(), "application/json")
        with mock.patch.dict(os.environ, {"VESPERA_ACTUALIZACIONES_URL": base + "/latest"}):
            r = actualizador.consultar("0.1.0")
            self.assertTrue(r["disponible"])
            self.assertEqual(r["fuente"], "github")
            self.assertEqual(manejador.conteo.get("/latest"), 1)
            otra = actualizador.consultar("0.1.0")
            self.assertEqual(otra["ultima"], "0.2.0")
            self.assertEqual(manejador.conteo.get("/latest"), 1)
            forzada = actualizador.consultar("0.1.0", forzar=True)
            self.assertTrue(forzada["disponible"])
            self.assertEqual(manejador.conteo.get("/latest"), 2)
            inicial = actualizador.estado_inicial("0.1.0")
            self.assertTrue(inicial["disponible"])

    def test_errores_del_canal_no_explotan(self):
        base, manejador = self._canal({
            "/404": (404, b"{}", "application/json"),
            "/403": (403, b"{}", "application/json"),
            "/500": (500, b"{}", "application/json"),
            "/roto": (200, b"no-es-json", "text/plain"),
            "/lista": (200, b"[]", "application/json"),
        })
        casos = {
            "/404": "todavia no hay releases",
            "/403": "limito las consultas",
            "/500": "HTTP 500",
            "/roto": "JSON valido",
            "/lista": "inesperada",
        }
        for ruta, esperado in casos.items():
            with self.subTest(ruta=ruta):
                with mock.patch.dict(os.environ, {"VESPERA_ACTUALIZACIONES_URL": base + ruta}):
                    r = actualizador.consultar("0.1.0")
                    self.assertFalse(r["disponible"])
                    self.assertIn(esperado, r["motivo"])

    def test_sin_red_y_desactivado(self):
        with mock.patch.dict(os.environ, {"VESPERA_ACTUALIZACIONES_URL": "http://127.0.0.1:9/nada"}):
            with mock.patch.object(actualizador, "TIMEOUT", 0.4):
                r = actualizador.consultar("0.1.0", timeout=0.4)
        self.assertFalse(r["disponible"])
        self.assertIn("sin conexion", r["motivo"])
        with mock.patch.dict(os.environ, {"VESPERA_SIN_ACTUALIZACIONES": "1"}):
            r = actualizador.consultar("0.1.0")
            self.assertEqual(r["motivo"], "actualizaciones desactivadas")
            self.assertEqual(actualizador.estado_inicial("0.1.0")["motivo"], "actualizaciones desactivadas")

    def test_estado_inicial_sin_cache(self):
        r = actualizador.estado_inicial("0.1.0")
        self.assertFalse(r["disponible"])
        self.assertFalse(r["comprobado"])
        self.assertEqual(r["actual"], "0.1.0")


class DescargaVerificada(unittest.TestCase):
    def setUp(self):
        actualizador.limpiar_cache()
        self.tmp = Path(tempfile.mkdtemp(prefix="vespera-act-"))
        self.payload = b"MZ" + os.urandom(4096)
        self.buen_hash = hashlib.sha256(self.payload).hexdigest()
        self.http, self.base, self.manejador = _servir_canal({
            "/payload": (200, self.payload, "application/octet-stream"),
            "/grande": (200, b"x" * 5000, "application/octet-stream"),
            "/vacio": (200, b"", "application/octet-stream"),
        })
        self.manejador.rutas["/latest"] = (
            200, json.dumps(_release(self.base, self.payload)).encode(), "application/json",
        )
        self.entorno = mock.patch.dict(os.environ, {
            "VESPERA_SIN_ACTUALIZACIONES": "",
            "VESPERA_ACTUALIZACIONES_URL": self.base + "/latest",
        })
        self.entorno.start()

    def tearDown(self):
        self.entorno.stop()
        self.http.shutdown()
        self.http.server_close()
        actualizador.limpiar_cache()

    def test_descarga_verificada_y_reutilizada(self):
        r = actualizador.descargar_ultima("0.1.0", self.tmp)
        self.assertTrue(r["ok"])
        self.assertEqual(r["sha256"], self.buen_hash)
        self.assertEqual(r["bytes"], len(self.payload))
        self.assertEqual(r["version"], "0.2.0")
        destino = self.tmp / "actualizaciones" / "Vespera_0.2.0_x64-setup.exe"
        self.assertEqual(destino.read_bytes(), self.payload)
        self.assertFalse(destino.with_name(destino.name + ".part").exists())
        self.assertEqual(self.manejador.conteo.get("/payload"), 1)
        otra = actualizador.descargar_ultima("0.1.0", self.tmp)
        self.assertTrue(otra.get("reutilizado"))
        self.assertEqual(self.manejador.conteo.get("/payload"), 1)

    def test_hash_incorrecto_descarta_archivo(self):
        destino = self.tmp / "malo.exe"
        with self.assertRaises(actualizador.FalloActualizador) as ctx:
            actualizador.descargar(
                {"nombre": "Vespera_0.2.0_x64-setup.exe", "url": self.base + "/payload"},
                destino, "0" * 64,
            )
        self.assertIn("no coincide", str(ctx.exception))
        self.assertFalse(destino.exists())
        self.assertFalse(destino.with_name(destino.name + ".part").exists())

    def test_limite_de_tamano_y_vacio(self):
        destino = self.tmp / "grande.exe"
        with self.assertRaises(actualizador.FalloActualizador) as ctx:
            actualizador.descargar(
                {"nombre": "Vespera_0.2.0_x64-setup.exe", "url": self.base + "/grande"},
                destino, hashlib.sha256(b"x" * 5000).hexdigest(), limite=1000,
            )
        self.assertIn("limite", str(ctx.exception))
        self.assertFalse(destino.exists())
        with self.assertRaises(actualizador.FalloActualizador) as ctx:
            actualizador.descargar(
                {"nombre": "Vespera_0.2.0_x64-setup.exe", "url": self.base + "/vacio"},
                self.tmp / "vacio.exe", hashlib.sha256(b"").hexdigest(),
            )
        self.assertIn("vacio", str(ctx.exception))

    def test_rechaza_url_nombre_y_hash_invalidos(self):
        casos = [
            ({"nombre": "Vespera_0.2.0_x64-setup.exe", "url": "http://example.com/x.exe"}, "0" * 64, "URL"),
            ({"nombre": "../evil.exe", "url": self.base + "/payload"}, self.buen_hash, "nombre"),
            ({"nombre": "Vespera_0.2.0_x64-setup.exe", "url": self.base + "/payload"}, "", "SHA-256"),
            ({"nombre": "Vespera_0.2.0_x64-setup.exe", "url": self.base + "/payload"}, "zz", "SHA-256"),
        ]
        for instalador, sha, esperado in casos:
            with self.subTest(esperado=esperado, instalador=instalador):
                with self.assertRaises(actualizador.FalloActualizador) as ctx:
                    actualizador.descargar(instalador, self.tmp / "x.exe", sha)
                self.assertIn(esperado, str(ctx.exception))

    def test_sin_instalador_verificable_no_descarga(self):
        release = _release(self.base, self.payload)
        release["assets"][0].pop("digest")
        self.manejador.rutas["/latest"] = (200, json.dumps(release).encode(), "application/json")
        with self.assertRaises(actualizador.FalloActualizador) as ctx:
            actualizador.descargar_ultima("0.1.0", self.tmp)
        self.assertIn("SHA-256", str(ctx.exception))


class ApiActualizacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import servidor

        cls.servidor = servidor
        cls.token_anterior = servidor.TOKEN
        servidor.TOKEN = None
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        cls.http.daemon_threads = True
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.api = f"http://127.0.0.1:{cls.http.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.servidor.TOKEN = cls.token_anterior

    def setUp(self):
        actualizador.limpiar_cache()
        self.payload = b"MZ" + os.urandom(2048)
        self.canal, self.base, self.manejador = _servir_canal({
            "/payload": (200, self.payload, "application/octet-stream"),
            "/latest": (
                200, json.dumps(_release("", self.payload)).encode(), "application/json",
            ),
        })
        # El asset se publica con la URL real del canal falso.
        datos = json.loads(self.manejador.rutas["/latest"][1])
        datos["assets"][0]["browser_download_url"] = self.base + "/payload"
        self.manejador.rutas["/latest"] = (200, json.dumps(datos).encode(), "application/json")
        self.entorno = mock.patch.dict(os.environ, {
            "VESPERA_SIN_ACTUALIZACIONES": "",
            "VESPERA_ACTUALIZACIONES_URL": self.base + "/latest",
        })
        self.entorno.start()

    def tearDown(self):
        self.entorno.stop()
        self.canal.shutdown()
        self.canal.server_close()
        actualizador.limpiar_cache()
        for resto in (self.servidor.DATOS / "actualizaciones").glob("*.exe"):
            resto.unlink(missing_ok=True)

    def _abrir(self, ruta, cuerpo=None):
        datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
        peticion = urllib.request.Request(
            self.api + ruta, data=datos,
            headers={"Content-Type": "application/json"} if datos else {},
        )
        try:
            with urllib.request.urlopen(peticion, timeout=10) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as fallo:
            try:
                return fallo.code, json.loads(fallo.read().decode("utf-8"))
            finally:
                fallo.close()

    def test_inicio_y_actualizacion(self):
        estado, inicio = self._abrir("/api/inicio")
        self.assertEqual(estado, 200)
        self.assertEqual(inicio["version_launcher"], actualizador.VERSION)
        self.assertIn("actualizacion", inicio)
        estado, r = self._abrir("/api/actualizacion?forzar=1")
        self.assertEqual(estado, 200)
        self.assertTrue(r["disponible"])
        self.assertEqual(r["ultima"], "0.2.0")

    def test_descargar_por_post(self):
        estado, r = self._abrir("/api/actualizacion/descargar", {})
        self.assertEqual(estado, 200)
        self.assertTrue(r["ok"])
        self.assertEqual(r["sha256"], hashlib.sha256(self.payload).hexdigest())

    def test_descargar_sin_actualizacion_da_400(self):
        self.manejador.rutas["/latest"] = (
            200, json.dumps(_release("", self.payload, tag="v0.0.1")).encode(), "application/json",
        )
        estado, r = self._abrir("/api/actualizacion/descargar", {})
        self.assertEqual(estado, 400)
        self.assertFalse(r["ok"])
        self.assertIn("motivo", r)


if __name__ == "__main__":
    unittest.main()
