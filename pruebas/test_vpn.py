"""Pruebas del apagado de VPN (WARP / Proton) sin tocar el sistema real."""

from __future__ import annotations

import base64
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import vpn


class EstadoServicio(unittest.TestCase):
    def test_corriendo(self):
        with mock.patch.object(vpn, "_correr",
                               return_value=(0, "STATE : 4 RUNNING")):
            self.assertEqual(vpn._estado_servicio("CloudflareWARP"), "corriendo")

    def test_start_pending_cuenta_como_corriendo(self):
        with mock.patch.object(vpn, "_correr",
                               return_value=(0, "STATE : 2 START_PENDING")):
            self.assertEqual(vpn._estado_servicio("X"), "corriendo")

    def test_parando(self):
        with mock.patch.object(vpn, "_correr",
                               return_value=(0, "STATE : 3 STOP_PENDING")):
            self.assertEqual(vpn._estado_servicio("X"), "parando")

    def test_detenido(self):
        with mock.patch.object(vpn, "_correr",
                               return_value=(0, "STATE : 1 STOPPED")):
            self.assertEqual(vpn._estado_servicio("X"), "detenido")

    def test_ausente_si_sc_falla(self):
        with mock.patch.object(vpn, "_correr",
                               return_value=(1060, "no existe")):
            self.assertEqual(vpn._estado_servicio("X"), "ausente")


class PararServicio(unittest.TestCase):
    def test_ausente_o_detenido_no_llama_sc(self):
        for estado in ("ausente", "detenido"):
            with mock.patch.object(vpn, "_estado_servicio", return_value=estado), \
                 mock.patch.object(vpn, "_correr") as correr:
                self.assertTrue(vpn._parar_servicio("X"))
            correr.assert_not_called()

    def test_espera_hasta_detenerse(self):
        estados = iter(["corriendo", "corriendo", "detenido"])
        with mock.patch.object(vpn, "_estado_servicio",
                               side_effect=lambda _n: next(estados)), \
             mock.patch.object(vpn, "_correr", return_value=(0, "")) as correr, \
             mock.patch.object(vpn.time, "sleep"):
            self.assertTrue(vpn._parar_servicio("X", espera=5))
        correr.assert_called_once_with(["sc.exe", "stop", "X"], limite=10)

    def test_falla_si_no_se_detiene(self):
        with mock.patch.object(vpn, "_estado_servicio", return_value="corriendo"), \
             mock.patch.object(vpn, "_correr", return_value=(0, "")), \
             mock.patch.object(vpn.time, "sleep"):
            self.assertFalse(vpn._parar_servicio("X", espera=0))


class Elevar(unittest.TestCase):
    def test_un_solo_uac_con_servicios_y_procesos(self):
        with mock.patch.object(vpn, "_correr", return_value=(0, "")) as correr:
            self.assertTrue(vpn._elevar(
                ["CloudflareWARP", "ProtonVPN Service"],
                ["ProtonVPN.Client.exe", "Cloudflare WARP.exe"],
            ))
        correr.assert_called_once()
        orden = correr.call_args[0][0]
        self.assertEqual(orden[0], vpn.powershell())
        comando = " ".join(orden)
        self.assertIn("-Verb RunAs", comando)
        self.assertIn("-Wait", comando)
        self.assertIn("-WindowStyle Hidden", comando)
        self.assertIn("-EncodedCommand", comando)
        codificado = orden[orden.index("-Command") + 1]
        coincide = re.search(r"'-EncodedCommand','([^']+)'", codificado)
        self.assertIsNotNone(coincide)
        guion = base64.b64decode(coincide.group(1)).decode("utf-16-le")
        self.assertIn("CloudflareWARP", guion)
        self.assertIn("ProtonVPN Service", guion)
        self.assertIn("ProtonVPN.Client", guion)
        self.assertIn("Cloudflare WARP", guion)
        self.assertIn("Stop-Service", guion)
        self.assertIn("Stop-Process", guion)

    def test_falla_si_start_process_devuelve_error(self):
        with mock.patch.object(vpn, "_correr", return_value=(1, "cancelado")):
            self.assertFalse(vpn._elevar(["CloudflareWARP"], []))


def _correr_sin_procesos(orden, limite=15):
    if orden[0] == "taskkill":
        return 1, "no encontrado"
    return 0, ""


class Apagar(unittest.TestCase):
    def test_todo_ya_apagado(self):
        with mock.patch.object(vpn, "_warp_cli", return_value=None), \
             mock.patch.object(vpn, "_correr", side_effect=_correr_sin_procesos), \
             mock.patch.object(vpn, "_estado_servicio", return_value="detenido"), \
             mock.patch.object(vpn, "_elevar") as elevar:
            datos = vpn.apagar(servicios=["CloudflareWARP"],
                               procesos=["ProtonVPN.Client.exe"])
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["hechos"], [])
        self.assertEqual(datos["fallos"], [])
        elevar.assert_not_called()

    def test_desconecta_warp_y_cierra_clientes(self):
        def correr(orden, limite=15):
            if orden[0] == "taskkill" and orden[2] == "ProtonVPN.Client.exe":
                return 0, "cerrado"
            if orden[0] == "taskkill":
                return 1, "no encontrado"
            return 0, "Success"

        cli = Path(r"C:\Program Files\Cloudflare\Cloudflare WARP\warp-cli.exe")
        with mock.patch.object(vpn, "_warp_cli", return_value=cli), \
             mock.patch.object(vpn, "_correr", side_effect=correr) as ejecutar, \
             mock.patch.object(vpn, "_estado_servicio", return_value="detenido"), \
             mock.patch.object(vpn, "_elevar") as elevar:
            datos = vpn.apagar(servicios=["CloudflareWARP"],
                               procesos=["ProtonVPN.Client.exe"])
        self.assertTrue(datos["ok"])
        self.assertIn("WARP desconectado", datos["hechos"])
        self.assertTrue(any("ProtonVPN.Client.exe" in h for h in datos["hechos"]))
        self.assertIn([cli, "disconnect"], [c[0][0] for c in ejecutar.call_args_list])
        self.assertIn(["taskkill", "/IM", "ProtonVPN.Client.exe", "/T", "/F"],
                      [c[0][0] for c in ejecutar.call_args_list])
        elevar.assert_not_called()

    def test_baja_servicio_sin_elevar(self):
        with mock.patch.object(vpn, "_warp_cli", return_value=None), \
             mock.patch.object(vpn, "_correr", side_effect=_correr_sin_procesos), \
             mock.patch.object(vpn, "_estado_servicio", return_value="corriendo"), \
             mock.patch.object(vpn, "_parar_servicio", return_value=True) as parar, \
             mock.patch.object(vpn, "_elevar") as elevar:
            datos = vpn.apagar(servicios=["CloudflareWARP"], procesos=[])
        self.assertTrue(datos["ok"])
        parar.assert_called_once_with("CloudflareWARP")
        elevar.assert_not_called()
        self.assertTrue(any("CloudflareWARP" in h for h in datos["hechos"]))

    def test_pide_uac_si_no_puede_bajar_el_servicio(self):
        estados = {"CloudflareWARP": "corriendo"}

        def elevar(servicios, procesos):
            estados["CloudflareWARP"] = "detenido"
            return True

        with mock.patch.object(vpn, "_warp_cli", return_value=None), \
             mock.patch.object(vpn, "_correr", side_effect=_correr_sin_procesos), \
             mock.patch.object(vpn, "_estado_servicio",
                               side_effect=lambda n: estados[n]), \
             mock.patch.object(vpn, "_parar_servicio", return_value=False), \
             mock.patch.object(vpn, "_elevar", side_effect=elevar) as pedir:
            datos = vpn.apagar(servicios=["CloudflareWARP"],
                               procesos=["ProtonVPN.Client.exe"])
        self.assertTrue(datos["ok"])
        pedir.assert_called_once_with(["CloudflareWARP"], ["ProtonVPN.Client.exe"])
        self.assertTrue(any("CloudflareWARP" in h for h in datos["hechos"]))

    def test_informa_servicio_pendiente(self):
        with mock.patch.object(vpn, "_warp_cli", return_value=None), \
             mock.patch.object(vpn, "_correr", side_effect=_correr_sin_procesos), \
             mock.patch.object(vpn, "_estado_servicio", return_value="corriendo"), \
             mock.patch.object(vpn, "_parar_servicio", return_value=False), \
             mock.patch.object(vpn, "_elevar", return_value=False):
            datos = vpn.apagar(servicios=["ProtonVPN Service"], procesos=[])
        self.assertFalse(datos["ok"])
        self.assertTrue(any("ProtonVPN Service" in f for f in datos["fallos"]))


if __name__ == "__main__":
    unittest.main()
