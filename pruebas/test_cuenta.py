"""Pruebas de la cuenta de Microsoft con respuestas simuladas (sin red)."""

from __future__ import annotations

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import cuenta as modulo
from nucleo.cuenta import Cuenta, FalloCuenta

PERFIL = {"id": "b0bf73c75df8480c8bcb1b1495282148", "name": "31cxreyes"}


def _respuestas(con_items=True):
    def falso(metodo, url, cuerpo=None, cabeceras=None, forma=False, limite=20.0):
        if "user.auth.xboxlive.com" in url:
            return {"Token": "xbl-token",
                    "DisplayClaims": {"xui": [{"uhs": "uhs-1", "xid": "12345"}]}}
        if "xsts.auth.xboxlive.com" in url:
            return {"Token": "xsts-token"}
        if "login_with_xbox" in url:
            assert cuerpo["identityToken"] == "XBL3.0 x=uhs-1;xsts-token"
            return {"access_token": "mc-token", "expires_in": 86400}
        if "entitlements/mcstore" in url:
            return {"items": [{"name": "product_minecraft"}] if con_items else []}
        if "minecraft/profile" in url:
            assert cabeceras["Authorization"] == "Bearer mc-token"
            return PERFIL
        if url.endswith("/token"):
            return {"access_token": "ms-nuevo", "refresh_token": "refresco-nuevo"}
        raise AssertionError(f"url inesperada: {url}")
    return falso


class PruebaCuenta(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.datos = Path(self.temporal.name)
        self._env = mock.patch.dict("os.environ", {
            "VESPERA_MS_CLIENT_ID": "",
            "FOCUSCRAFT_MS_CLIENT_ID": "",
        })
        self._env.start()

    def tearDown(self):
        self._env.stop()
        self.temporal.cleanup()

    def test_vacia(self):
        c = Cuenta(self.datos)
        self.assertEqual(c.estado, "fuera")
        self.assertIsNone(c.sesion())
        self.assertEqual(c.resumen()["perfil"], {})

    def test_entrar_guarda_perfil_y_token(self):
        c = Cuenta(self.datos)
        with mock.patch.object(modulo, "_http", _respuestas()):
            c._entrar("ms-token", "refresco")
        self.assertEqual(c.estado, "listo")
        self.assertEqual(c.perfil["nombre"], "31cxreyes")
        self.assertEqual(c.xuid, "12345")
        sesion = c.sesion()
        self.assertEqual(sesion["nombre"], "31cxreyes")
        self.assertEqual(sesion["uuid"], "b0bf73c7-5df8-480c-8bcb-1b1495282148")
        self.assertEqual(sesion["token"], "mc-token")
        self.assertEqual(sesion["tipo"], "msa")

        otra = Cuenta(self.datos)               # se relee del disco
        self.assertEqual(otra.estado, "listo")
        self.assertEqual(otra.perfil["nombre"], "31cxreyes")

    def test_sin_derechos(self):
        c = Cuenta(self.datos)
        with mock.patch.object(modulo, "_http", _respuestas(con_items=False)):
            with self.assertRaises(FalloCuenta):
                c._entrar("ms-token", "refresco")
        self.assertEqual(c.estado, "fuera")

    def test_renueva_token_vencido(self):
        c = Cuenta(self.datos)
        c.perfil = dict(PERFIL)
        c.ms_refresh = "refresco-viejo"
        c.mc_token = "viejo"
        c.mc_expira = time.time() - 10
        with mock.patch.object(modulo, "_http", _respuestas()):
            token = c.token()
        self.assertEqual(token, "mc-token")     # el de la cadena simulada
        self.assertEqual(c.ms_refresh, "refresco-nuevo")

    def test_salir_limpia(self):
        c = Cuenta(self.datos)
        with mock.patch.object(modulo, "_http", _respuestas()):
            c._entrar("ms-token", "refresco")
        self.assertTrue((self.datos / "cuenta.json").exists())
        c.salir()
        self.assertEqual(c.estado, "fuera")
        self.assertFalse((self.datos / "cuenta.json").exists())
        self.assertIsNone(c.sesion())

    def test_archivo_corrupto(self):
        (self.datos / "cuenta.json").write_text("{no es json", encoding="utf-8")
        c = Cuenta(self.datos)
        self.assertEqual(c.estado, "fuera")

    def test_cliente_desde_archivo(self):
        (self.datos / "cliente_ms.txt").write_text("abc-123\n", encoding="utf-8")
        c = Cuenta(self.datos)
        self.assertEqual(c.cliente, "abc-123")
        self.assertTrue(c.resumen()["configurada"])

    def test_cliente_ignora_comentarios(self):
        (self.datos / "cliente_ms.txt").write_text(
            "# pega el guid\n\nabc-123\n", encoding="utf-8")
        c = Cuenta(self.datos)
        self.assertEqual(c.cliente, "abc-123")

    def test_cliente_desde_entorno_vespera(self):
        with mock.patch.dict("os.environ", {"VESPERA_MS_CLIENT_ID": "desde-entorno"}):
            c = Cuenta(self.datos)
        self.assertEqual(c.cliente, "desde-entorno")

    def test_sin_cliente_no_revienta(self):
        c = Cuenta(self.datos)
        c.cliente = ""
        salida = c.iniciar()
        self.assertEqual(salida["estado"], "error")
        self.assertIn("id de aplicación", salida["motivo"])

    def test_resumen_no_expone_token(self):
        c = Cuenta(self.datos)
        with mock.patch.object(modulo, "_http", _respuestas()):
            c._entrar("ms-token", "refresco")
        texto = json.dumps(c.resumen())
        self.assertNotIn("mc-token", texto)
        self.assertNotIn("refresco", texto)


if __name__ == "__main__":
    unittest.main()
