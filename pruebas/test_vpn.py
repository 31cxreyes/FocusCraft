"""Pruebas de la desconexión de VPN (WARP / Proton) sin tocar el sistema real."""

from __future__ import annotations

import base64
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import vpn


class EntornoLimpio(unittest.TestCase):
    def test_quita_cualquier_proxy(self):
        entorno = {
            "HTTP_PROXY": "http://127.0.0.1:40000",
            "https_proxy": "http://127.0.0.1:40000",
            "NO_PROXY": "localhost",
            "FOCUSCODE_PROXY": "http://127.0.0.1:40000",
            "PATH": r"C:\Windows",
        }
        with mock.patch.dict(vpn.os.environ, entorno, clear=True):
            ambiente = vpn._entorno_limpio()
        self.assertEqual(ambiente, {"PATH": r"C:\Windows"})


class Warp(unittest.TestCase):
    CLI = Path(r"C:\Program Files\Cloudflare\Cloudflare WARP\warp-cli.exe")

    def test_sin_cli_no_hace_nada(self):
        with mock.patch.object(vpn, "_warp_cli", return_value=None), \
             mock.patch.object(vpn, "_correr") as correr:
            self.assertEqual(vpn._desconectar_warp(), ([], []))
        correr.assert_not_called()

    def test_desconectado_no_llama_disconnect(self):
        with mock.patch.object(vpn, "_warp_cli", return_value=self.CLI), \
             mock.patch.object(vpn, "_correr",
                               return_value=(0, "Status update: Disconnected")) as correr:
            self.assertEqual(vpn._desconectar_warp(), ([], []))
        correr.assert_called_once_with([self.CLI, "status"], limite=10)

    def test_conectado_desconecta(self):
        def correr(orden, limite=15):
            if orden[1] == "status":
                return 0, "Status update: Connected"
            if orden[1] == "disconnect":
                return 0, "Success"
            raise AssertionError(orden)

        with mock.patch.object(vpn, "_warp_cli", return_value=self.CLI), \
             mock.patch.object(vpn, "_correr", side_effect=correr) as ejecutar:
            hechos, fallos = vpn._desconectar_warp()
        self.assertEqual(hechos, ["WARP desconectado"])
        self.assertEqual(fallos, [])
        self.assertEqual([llamada[0][0][1] for llamada in ejecutar.call_args_list],
                         ["status", "disconnect"])

    def test_sin_demonio_no_reporta_fallo(self):
        with mock.patch.object(vpn, "_warp_cli", return_value=self.CLI), \
             mock.patch.object(vpn, "_correr", return_value=(1, "Unable to connect")):
            self.assertEqual(vpn._desconectar_warp(), ([], []))

    def test_falla_disconnect(self):
        def correr(orden, limite=15):
            if orden[1] == "status":
                return 0, "Status update: Connected"
            return 1, "No se pudo desconectar\nError 42"

        with mock.patch.object(vpn, "_warp_cli", return_value=self.CLI), \
             mock.patch.object(vpn, "_correr", side_effect=correr):
            hechos, fallos = vpn._desconectar_warp()
        self.assertEqual(hechos, [])
        self.assertEqual(len(fallos), 1)
        self.assertIn("WARP", fallos[0])
        self.assertIn("Error 42", fallos[0])


class ProtonInterpretacion(unittest.TestCase):
    def test_ausente(self):
        self.assertEqual(vpn._interpretar_proton({"ausente": True}), ([], []))

    def test_ya_desconectado(self):
        self.assertEqual(
            vpn._interpretar_proton({"ok": True, "ya": True, "boton": "Conectar"}),
            ([], []))

    def test_desconectado_ahora(self):
        self.assertEqual(
            vpn._interpretar_proton({"ok": True, "ya": False, "boton": "Conectar"}),
            (["Proton VPN desconectado"], []))

    def test_error_del_guion(self):
        hechos, fallos = vpn._interpretar_proton(
            {"ok": False, "motivo": "Proton VPN no confirmó la desconexión"})
        self.assertEqual(hechos, [])
        self.assertEqual(fallos, ["Proton VPN no confirmó la desconexión"])

    def test_error_sin_motivo(self):
        _, fallos = vpn._interpretar_proton({"ok": False})
        self.assertEqual(len(fallos), 1)
        self.assertIn("Proton VPN", fallos[0])


class ProtonGuion(unittest.TestCase):
    def test_guion_solo_usa_ui_automation(self):
        guion = vpn.GUION_PROTON
        for pieza in ("UIAutomationClient", "UIAutomationTypes",
                      "ConnectionCardConnectButton", "WinUIDesktopWin32WindowClass",
                      "InvokePattern", "ConvertTo-Json"):
            self.assertIn(pieza, guion)
        bajo = guion.lower()
        for prohibido in ("stop-process", "stop-service", "taskkill", "kill", "sc.exe"):
            self.assertNotIn(prohibido, bajo)

    def test_guion_encuentra_oculta_y_restaura_la_ventana(self):
        guion = vpn.GUION_PROTON
        for pieza in ("EnumWindows", "GetWindowThreadProcessId", "ShowWindow",
                      "SetForegroundWindow", "IsWindowVisible", "GetWindowRect",
                      "ConnectionCardDisconnectButton", "ProtectionTitle",
                      "ConnectionCardConnectButton", "TogglePattern"):
            self.assertIn(pieza, guion)
        self.assertIn("ShowWindow($hwnd, 9)", guion)
        self.assertIn("ShowWindow($hwnd, 0)", guion)
        self.assertIn("$opened = -not $win.Visible", guion)

    def test_guion_no_usa_legacy_accessible(self):
        self.assertNotIn("LegacyIAccessiblePattern", vpn.GUION_PROTON)
        self.assertNotIn("LegacyIAccessible", vpn.GUION_PROTON)

    def test_guion_confirma_por_estado_y_boton(self):
        guion = vpn.GUION_PROTON
        self.assertIn("function Test-Desconectado", guion)
        self.assertIn("function Wait-Disconnected", guion)
        self.assertIn("function Find-ConnectionButton", guion)
        self.assertIn("$confirmado = Wait-Disconnected $hwnd 25", guion)

    def test_modulo_sin_cierres_de_procesos_ni_servicios(self):
        fuente = Path(vpn.__file__).read_text(encoding="utf-8").lower()
        for prohibido in ("taskkill", "stop-process", "stop-service", "sc.exe", "sc stop"):
            self.assertNotIn(prohibido, fuente)

    def test_invoca_powershell_sta_con_guion_codificado(self):
        respuesta = json.dumps({"ok": True, "ya": False, "boton": "Conectar"})
        with mock.patch.object(vpn.os, "name", "nt"), \
             mock.patch.object(vpn, "_correr", return_value=(0, respuesta)) as correr:
            hechos, fallos = vpn._desconectar_proton()
        self.assertEqual(hechos, ["Proton VPN desconectado"])
        self.assertEqual(fallos, [])
        orden = correr.call_args[0][0]
        self.assertEqual(orden[0], vpn.powershell())
        self.assertIn("-STA", orden)
        self.assertIn("-EncodedCommand", orden)
        codificado = orden[orden.index("-EncodedCommand") + 1]
        guion = base64.b64decode(codificado).decode("utf-16-le")
        self.assertEqual(guion, vpn.GUION_PROTON)

    def test_tolera_texto_antes_del_json(self):
        salida = "ruido inicial\n" + json.dumps({"ok": True, "ya": True})
        with mock.patch.object(vpn.os, "name", "nt"), \
             mock.patch.object(vpn, "_correr", return_value=(0, salida)):
            self.assertEqual(vpn._desconectar_proton(), ([], []))

    def test_salida_invalida_es_fallo(self):
        with mock.patch.object(vpn.os, "name", "nt"), \
             mock.patch.object(vpn, "_correr", return_value=(1, "sin json")):
            hechos, fallos = vpn._desconectar_proton()
        self.assertEqual(hechos, [])
        self.assertEqual(len(fallos), 1)
        self.assertIn("Proton VPN", fallos[0])

    def test_fuera_de_windows_no_hace_nada(self):
        with mock.patch.object(vpn.os, "name", "posix"), \
             mock.patch.object(vpn, "_correr") as correr:
            self.assertEqual(vpn._desconectar_proton(), ([], []))
        correr.assert_not_called()


class NormalizarCual(unittest.TestCase):
    def test_vacios_y_ambos(self):
        for valor in (None, "", "ambos", "Ambos", "both", "las dos"):
            self.assertEqual(vpn.normalizar_cual(valor), "ambos")

    def test_proton(self):
        for valor in ("proton", "Proton", "proton vpn", "ProtonVPN"):
            self.assertEqual(vpn.normalizar_cual(valor), "proton")

    def test_cloudflare(self):
        for valor in ("cloudflare", "Cloudflare", "cloudflare warp", "WARP"):
            self.assertEqual(vpn.normalizar_cual(valor), "cloudflare")

    def test_desconocida(self):
        self.assertIsNone(vpn.normalizar_cual("nordvpn"))


class Apagar(unittest.TestCase):
    def test_ambos_por_defecto(self):
        with mock.patch.object(vpn, "_desconectar_warp",
                               return_value=(["WARP desconectado"], [])) as warp, \
             mock.patch.object(vpn, "_desconectar_proton",
                               return_value=(["Proton VPN desconectado"], [])) as proton:
            datos = vpn.apagar()
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["cual"], "ambos")
        self.assertEqual(datos["hechos"], ["WARP desconectado", "Proton VPN desconectado"])
        self.assertEqual(datos["fallos"], [])
        warp.assert_called_once_with()
        proton.assert_called_once_with()

    def test_solo_proton_no_toca_warp(self):
        with mock.patch.object(vpn, "_desconectar_warp") as warp, \
             mock.patch.object(vpn, "_desconectar_proton",
                               return_value=(["Proton VPN desconectado"], [])) as proton:
            datos = vpn.apagar("proton")
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["cual"], "proton")
        self.assertEqual(datos["hechos"], ["Proton VPN desconectado"])
        warp.assert_not_called()
        proton.assert_called_once_with()

    def test_solo_cloudflare_no_toca_proton(self):
        with mock.patch.object(vpn, "_desconectar_warp",
                               return_value=(["WARP desconectado"], [])) as warp, \
             mock.patch.object(vpn, "_desconectar_proton") as proton:
            datos = vpn.apagar("cloudflare")
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["cual"], "cloudflare")
        self.assertEqual(datos["hechos"], ["WARP desconectado"])
        warp.assert_called_once_with()
        proton.assert_not_called()

    def test_ambos_explicito(self):
        with mock.patch.object(vpn, "_desconectar_warp", return_value=([], [])) as warp, \
             mock.patch.object(vpn, "_desconectar_proton", return_value=([], [])) as proton:
            datos = vpn.apagar("ambos")
        self.assertEqual(datos["cual"], "ambos")
        warp.assert_called_once_with()
        proton.assert_called_once_with()

    def test_opcion_invalida_no_desconecta_nada(self):
        with mock.patch.object(vpn, "_desconectar_warp") as warp, \
             mock.patch.object(vpn, "_desconectar_proton") as proton:
            datos = vpn.apagar("nordvpn")
        self.assertFalse(datos["ok"])
        self.assertEqual(datos["hechos"], [])
        self.assertIn("nordvpn", datos["fallos"][0])
        warp.assert_not_called()
        proton.assert_not_called()

    def test_fallo_informa_pendiente(self):
        with mock.patch.object(vpn, "_desconectar_warp", return_value=([], [])), \
             mock.patch.object(vpn, "_desconectar_proton",
                               return_value=([], ["no pude desconectar Proton VPN"])):
            datos = vpn.apagar("ambos")
        self.assertFalse(datos["ok"])
        self.assertEqual(datos["fallos"], ["no pude desconectar Proton VPN"])


if __name__ == "__main__":
    unittest.main()
