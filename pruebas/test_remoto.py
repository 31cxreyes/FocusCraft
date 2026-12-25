"""Pruebas del acceso desde el telefono: token, cookie y puerta del backend."""

from __future__ import annotations

import json
import os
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

from nucleo import remoto


class TokenYOrigen(unittest.TestCase):
    def test_es_local(self):
        for host in ("127.0.0.1", "localhost", "::1", "127.0.0.5", "LOCALHOST"):
            self.assertTrue(remoto.es_local(host), host)
        for host in ("0.0.0.0", "192.168.0.128", "10.0.0.2", ""):
            self.assertFalse(remoto.es_local(host), host)

    def test_loopback_sin_clave(self):
        with tempfile.TemporaryDirectory() as caja:
            self.assertIsNone(remoto.preparar_token(Path(caja), "127.0.0.1"))
            self.assertFalse((Path(caja) / remoto.ARCHIVO_TOKEN).exists())

    def test_loopback_con_clave_explicita(self):
        self.assertEqual(remoto.preparar_token(Path("x"), "127.0.0.1", " miapikey "), "miapikey")

    def test_red_genera_y_reutiliza_token(self):
        with tempfile.TemporaryDirectory() as caja:
            primero = remoto.preparar_token(Path(caja), "0.0.0.0")
            self.assertTrue(primero and len(primero) >= 24)
            guardado = (Path(caja) / remoto.ARCHIVO_TOKEN).read_text(encoding="utf-8").strip()
            self.assertEqual(guardado, primero)
            self.assertEqual(remoto.preparar_token(Path(caja), "0.0.0.0"), primero)

    def test_entorno_y_pedido_mandan(self):
        with tempfile.TemporaryDirectory() as caja:
            self.assertEqual(
                remoto.preparar_token(Path(caja), "0.0.0.0", entorno="desde-entorno"),
                "desde-entorno",
            )
            self.assertEqual(
                remoto.preparar_token(Path(caja), "0.0.0.0", "pedido", "entorno"),
                "pedido",
            )

    def test_cookie_ida_y_vuelta(self):
        cabecera = remoto.cookie_para("clave-segura_123")
        self.assertIn("HttpOnly", cabecera)
        self.assertIn("SameSite=Lax", cabecera)
        self.assertTrue(remoto.autorizado(cabecera.split(";", 1)[0], {}, "", "clave-segura_123"))
        self.assertFalse(remoto.autorizado(cabecera, {}, "", "otra-clave"))
        self.assertFalse(remoto.autorizado("", {}, "", "clave-segura_123"))
        self.assertFalse(remoto.autorizado("cookie-rota", {}, "", "clave-segura_123"))

    def test_cabecera_query_y_sin_clave(self):
        self.assertTrue(remoto.autorizado("", {}, "  clave  ", "clave"))
        self.assertTrue(remoto.autorizado("", {"token": ["clave"]}, "", "clave"))
        self.assertTrue(remoto.autorizado("", {}, "", None))

    def test_direccion_telefono(self):
        with mock.patch.object(remoto, "ip_local", return_value="192.168.0.128"):
            self.assertEqual(
                remoto.direccion_telefono("0.0.0.0", 8765, "tok"),
                "http://192.168.0.128:8765/?token=tok",
            )
        self.assertEqual(remoto.direccion_telefono("127.0.0.1", 8765, "tok"), "")
        self.assertEqual(remoto.direccion_telefono("0.0.0.0", 8765, None), "")

    def test_prioriza_red_local_sobre_vpn(self):
        self.assertEqual(
            remoto._elegir_ip(["10.2.0.2", "192.168.0.128", "127.0.0.1"]),
            "192.168.0.128",
        )
        self.assertEqual(remoto._elegir_ip(["10.2.0.2", "172.20.1.4"]), "10.2.0.2")
        self.assertEqual(remoto._elegir_ip(["127.0.0.1", "169.254.1.1", "basura"]), "")


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class PuertaBackend(unittest.TestCase):
    """Levanta el Manejador real en un puerto libre y prueba la cookie."""

    @classmethod
    def setUpClass(cls):
        import servidor

        cls.servidor = servidor
        cls.anterior = servidor.TOKEN
        servidor.TOKEN = "clave-de-prueba"
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        cls.http.daemon_threads = True
        cls.hilo = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.hilo.start()
        cls.base = f"http://127.0.0.1:{cls.http.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.servidor.TOKEN = cls.anterior

    def abrir(self, ruta, datos=None, cabeceras=None):
        peticion = urllib.request.Request(self.base + ruta, data=datos, headers=cabeceras or {})
        abridor = urllib.request.build_opener(_SinRedireccion)
        try:
            with abridor.open(peticion, timeout=5) as respuesta:
                return respuesta.status, dict(respuesta.headers), respuesta.read()
        except urllib.error.HTTPError as fallo:
            try:
                return fallo.code, dict(fallo.headers), fallo.read()
            finally:
                fallo.close()

    def test_sin_clave_no_pasa(self):
        estado, _, cuerpo = self.abrir("/")
        self.assertEqual(estado, 401)
        estado, _, _ = self.abrir("/estilo.css")
        self.assertEqual(estado, 401)
        estado, _, _ = self.abrir("/api/no-existe", datos=b"{}",
                                  cabeceras={"Content-Type": "application/json"})
        self.assertEqual(estado, 401)
        self.assertIn(b"clave requerida", cuerpo)

    def test_enlace_deja_cookie_y_carga_la_ui(self):
        estado, cabeceras, _ = self.abrir("/?token=clave-de-prueba")
        self.assertEqual(estado, 302)
        self.assertEqual(cabeceras.get("Location"), "/")
        cookie = cabeceras.get("Set-Cookie", "")
        self.assertIn(remoto.COOKIE, cookie)
        estado, _, cuerpo = self.abrir("/", cabeceras={"Cookie": cookie.split(";", 1)[0]})
        self.assertEqual(estado, 200)
        self.assertIn(b"Vespera", cuerpo)

    def test_post_con_cookie_llega_al_router(self):
        estado, _, cuerpo = self.abrir(
            "/api/no-existe",
            datos=json.dumps({}).encode("utf-8"),
            cabeceras={"Content-Type": "application/json", "X-FocusCraft-Token": "clave-de-prueba"},
        )
        self.assertEqual(estado, 200)
        self.assertEqual(json.loads(cuerpo)["motivo"], "ruta desconocida")

    def test_token_malo_no_entra(self):
        estado, cabeceras, _ = self.abrir("/?token=otra")
        self.assertEqual(estado, 401)
        self.assertNotIn("Set-Cookie", cabeceras)


if __name__ == "__main__":
    unittest.main()
