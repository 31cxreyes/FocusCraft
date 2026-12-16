"""Pruebas del panel del servidor: fases, duración y arranque del agente."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import control

AHORA = 1_800_000_000.0


def latido(online=False, jugadores=0, maximo=0, ms=0):
    return {
        "online": online,
        "jugadores": jugadores,
        "maximo": maximo,
        "ms": ms,
        "version": "1.20.1" if online else "",
        "descripcion": "FocusCraft - Create 1.20.1" if online else "",
    }


class Duracion(unittest.TestCase):
    def test_segundos(self):
        self.assertEqual(control.duracion(0), "0 s")
        self.assertEqual(control.duracion(45), "45 s")

    def test_minutos(self):
        self.assertEqual(control.duracion(60), "1 min")
        self.assertEqual(control.duracion(3599), "59 min")

    def test_horas(self):
        self.assertEqual(control.duracion(3600), "1 h")
        self.assertEqual(control.duracion(3660), "1 h 1 min")
        self.assertEqual(control.duracion(7200), "2 h")

    def test_negativo(self):
        self.assertEqual(control.duracion(-50), "0 s")


class Fases(unittest.TestCase):
    def _foto(self, **extra):
        base = dict(latido=latido(), propio_pid=None, externo=None,
                    apagando=False, iniciado=None, lineas=[], agente=True,
                    instalado=True, ahora=AHORA)
        base.update(extra)
        return control.componer(**base)

    def test_apagado(self):
        foto = self._foto()
        self.assertEqual(foto["fase"], "apagado")
        self.assertTrue(foto["puede"]["prender"])
        self.assertFalse(foto["puede"]["apagar"])
        self.assertTrue(foto["puede"]["reiniciar"])
        self.assertTrue(foto["puede"]["vpn"])
        self.assertFalse(foto["reiniciando"])
        self.assertFalse(foto["arriba"])

    def test_arrancando_propio(self):
        foto = self._foto(propio_pid=123, iniciado=AHORA - 12)
        self.assertEqual(foto["fase"], "arrancando")
        self.assertEqual(foto["pid"], 123)
        self.assertTrue(foto["propio"])
        self.assertTrue(foto["puede"]["apagar"])
        self.assertFalse(foto["puede"]["forzar"])
        self.assertEqual(foto["uptime"], 0)

    def test_arriba_con_jugadores(self):
        foto = self._foto(latido=latido(True, 2, 8, 20),
                          propio_pid=123, iniciado=AHORA - 3605)
        self.assertEqual(foto["fase"], "arriba")
        self.assertEqual(foto["jugadores"], 2)
        self.assertEqual(foto["maximo"], 8)
        self.assertEqual(foto["uptime_texto"], "1 h")
        self.assertTrue(foto["puede"]["apagar"])
        self.assertTrue(foto["puede"]["reiniciar"])

    def test_externo_ahora_se_puede_apagar(self):
        foto = self._foto(latido=latido(True, 1, 8, 15),
                          externo={"pid": 9, "inicio": AHORA - 120})
        self.assertEqual(foto["fase"], "arriba")
        self.assertTrue(foto["externo"])
        self.assertFalse(foto["propio"])
        self.assertEqual(foto["uptime_texto"], "2 min")
        self.assertTrue(foto["puede"]["apagar"])
        self.assertTrue(foto["puede"]["forzar"])
        self.assertTrue(foto["puede"]["reiniciar"])

    def test_deteniendo(self):
        foto = self._foto(latido=latido(True, 0, 8, 10), propio_pid=123,
                          iniciado=AHORA - 50, apagando=True)
        self.assertEqual(foto["fase"], "deteniendo")
        self.assertFalse(foto["puede"]["apagar"])
        self.assertFalse(foto["puede"]["reiniciar"])
        self.assertFalse(foto["puede"]["vpn"])

    def test_reiniciando_no_deja_acciones(self):
        foto = self._foto(reiniciando=True)
        self.assertEqual(foto["fase"], "arrancando")
        self.assertTrue(foto["reiniciando"])
        for accion in ("prender", "apagar", "reiniciar", "vpn"):
            self.assertFalse(foto["puede"][accion])

    def test_error_reinicio_se_expone(self):
        foto = self._foto(error_reinicio="se cortó")
        self.assertEqual(foto["error_reinicio"], "se cortó")

    def test_sin_instalar_no_prende(self):
        foto = self._foto(instalado=False)
        self.assertFalse(foto["puede"]["prender"])
        self.assertFalse(foto["puede"]["reiniciar"])
        self.assertFalse(foto["puede"]["vpn"])

    def test_agente_apagado(self):
        foto = self._foto(agente=False)
        self.assertFalse(foto["agente"])


class Resumen(unittest.TestCase):
    def test_fases(self):
        self.assertIn("apagado", control.resumen({"fase": "apagado"}))
        self.assertIn("arrancando", control.resumen({"fase": "arrancando"}))
        self.assertIn("deteniendo", control.resumen({"fase": "deteniendo"}))

    def test_externo(self):
        texto = control.resumen({
            "fase": "arriba", "jugadores": 1, "maximo": 8, "ms": 20,
            "externo": True,
        })
        self.assertIn("1/8", texto)
        self.assertIn("fuera del panel", texto)


class Agente(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos = Path(self.tmp.name)
        self.playit = self.datos / "playit"
        self.playit.mkdir()
        (self.playit / "playitd.exe").write_bytes(b"")
        self.secreto_dir = self.datos / "local" / "playit_gg"
        self.secreto_dir.mkdir(parents=True)
        (self.secreto_dir / "playit.toml").write_text("secret = 'x'\n", encoding="utf-8")
        control._agente_cache.update(cuando=0.0, valor=False)

    def tearDown(self):
        control._agente_cache.update(cuando=0.0, valor=False)
        self.tmp.cleanup()

    def test_ya_corriendo_no_lanza(self):
        with mock.patch.object(control, "_agente_vivo", return_value=True) as vivo, \
             mock.patch.object(control.subprocess, "Popen") as popen:
            datos = control.agente(self.datos)
        self.assertEqual(datos["accion"], "ya")
        popen.assert_not_called()
        vivo.assert_called_once_with(forzar=True)

    def test_arranca_con_secreto(self):
        with mock.patch.object(control, "_agente_vivo", return_value=False), \
             mock.patch.dict(control.os.environ, {"LOCALAPPDATA": str(self.secreto_dir.parent)}), \
             mock.patch.object(control.subprocess, "Popen") as popen:
            datos = control.agente(self.datos)
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["accion"], "arrancando")
        orden = popen.call_args[0][0]
        self.assertIn("--secret-path", orden)
        self.assertIn(str(self.secreto_dir / "playit.toml"), orden)
        self.assertIn("--log-path", orden)

    def test_arranca_sin_proxies_heredados(self):
        entorno = {
            "LOCALAPPDATA": str(self.secreto_dir.parent),
            "HTTP_PROXY": "http://127.0.0.1:40000",
            "https_proxy": "http://127.0.0.1:40000",
            "ALL_PROXY": "socks5://127.0.0.1:40000",
            "NO_PROXY": "localhost",
            "PATH": "C:\\Windows",
        }
        with mock.patch.object(control, "_agente_vivo", return_value=False), \
             mock.patch.dict(control.os.environ, entorno, clear=True), \
             mock.patch.object(control.subprocess, "Popen") as popen:
            datos = control.agente(self.datos)
        self.assertTrue(datos["ok"])
        ambiente = popen.call_args.kwargs["env"]
        self.assertNotIn("HTTP_PROXY", ambiente)
        self.assertNotIn("https_proxy", ambiente)
        self.assertNotIn("ALL_PROXY", ambiente)
        self.assertNotIn("NO_PROXY", ambiente)
        self.assertEqual(ambiente["PATH"], "C:\\Windows")

    def test_reiniciar_cierra_el_viejo_y_lanza_otro(self):
        with mock.patch.object(control, "_matar_agente", return_value=True) as matar, \
             mock.patch.dict(control.os.environ, {"LOCALAPPDATA": str(self.secreto_dir.parent)}), \
             mock.patch.object(control.subprocess, "Popen") as popen:
            datos = control.agente(self.datos, reiniciar=True)
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["accion"], "arrancando")
        matar.assert_called_once_with()
        popen.assert_called_once()

    def test_reiniciar_si_no_puede_cerrar_el_viejo(self):
        with mock.patch.object(control, "_matar_agente", return_value=False), \
             mock.patch.object(control.subprocess, "Popen") as popen:
            datos = control.agente(self.datos, reiniciar=True)
        self.assertFalse(datos["ok"])
        self.assertIn("playit", datos["motivo"])
        popen.assert_not_called()

    def test_sin_playitd(self):
        (self.playit / "playitd.exe").unlink()
        with mock.patch.object(control, "_agente_vivo", return_value=False):
            datos = control.agente(self.datos)
        self.assertFalse(datos["ok"])
        self.assertIn("playitd", datos["motivo"])

    def test_sin_secreto(self):
        (self.secreto_dir / "playit.toml").unlink()
        with mock.patch.object(control, "_agente_vivo", return_value=False), \
             mock.patch.dict(control.os.environ, {"LOCALAPPDATA": str(self.secreto_dir.parent)}):
            datos = control.agente(self.datos)
        self.assertFalse(datos["ok"])
        self.assertIn("configurado", datos["motivo"])


class Acciones(unittest.TestCase):
    def tearDown(self):
        with control._cerrojo:
            control._proceso = None
            control._iniciado = None
            control._apagando_desde = None
            control._reiniciando_desde = None
            control._reinicio_error = ""
        control._externo_cache.update(cuando=0.0, valor=None)
        control._agente_cache.update(cuando=0.0, valor=False)

    def test_iniciar_usa_entrada(self):
        falso = mock.MagicMock(pid=4321)
        falso.poll.return_value = None
        with mock.patch.object(control, "agente", return_value={"ok": True}), \
             mock.patch.object(control, "_buscar_externo", return_value=None), \
             mock.patch.object(control.latidos, "latido", return_value={"online": False}), \
             mock.patch.object(control.dedicado, "arrancar", return_value=falso) as arrancar:
            datos = control.iniciar(Path("datos"))
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["accion"], "arrancando")
        self.assertEqual(control._proceso, falso)
        self.assertTrue(arrancar.call_args.kwargs.get("entrada"))

    def test_iniciar_no_duplica(self):
        with mock.patch.object(control, "agente", return_value={"ok": True}) as agente, \
             mock.patch.object(control, "_buscar_externo", return_value={"pid": 9, "inicio": 0}), \
             mock.patch.object(control.dedicado, "arrancar") as arrancar:
            datos = control.iniciar(Path("datos"))
        self.assertFalse(datos["ok"])
        self.assertTrue(datos["externo"])
        arrancar.assert_not_called()
        agente.assert_called_once()

    def test_iniciar_bloqueado_durante_reinicio(self):
        control._reiniciando_desde = 1.0
        with mock.patch.object(control, "agente") as agente, \
             mock.patch.object(control.dedicado, "arrancar") as arrancar:
            datos = control.iniciar(Path("datos"))
        self.assertFalse(datos["ok"])
        self.assertIn("reinicio", datos["motivo"])
        agente.assert_not_called()
        arrancar.assert_not_called()

    def test_iniciar_interno_pasa_durante_reinicio(self):
        control._reiniciando_desde = 1.0
        with mock.patch.object(control, "agente") as agente, \
             mock.patch.object(control, "_buscar_externo", return_value=None), \
             mock.patch.object(control.latidos, "latido", return_value={"online": False}), \
             mock.patch.object(control.dedicado, "arrancar", return_value=mock.MagicMock(pid=55)):
            datos = control.iniciar(Path("datos"), _interno=True, _tunel=False)
        self.assertTrue(datos["ok"])
        agente.assert_not_called()

    def test_detener_propio_manda_stop(self):
        falso = mock.MagicMock(pid=777)
        falso.poll.return_value = None
        control._proceso = falso
        datos = control.detener(Path("datos"))
        self.assertTrue(datos["ok"])
        self.assertTrue(datos["propio"])
        falso.stdin.write.assert_called_once_with(b"stop\n")
        self.assertIsNotNone(control._apagando_desde)

    def test_detener_externo_apaga_guardando(self):
        with mock.patch.object(control, "_buscar_externo",
                               return_value={"pid": 9, "inicio": 0}), \
             mock.patch.object(control, "_parar_externo",
                               return_value={"ok": True, "via": "ctrl-c"}) as parar, \
             mock.patch.object(control, "_matar") as matar:
            datos = control.detener(Path("datos"))
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["accion"], "deteniendo")
        self.assertTrue(datos["externo"])
        self.assertFalse(datos["propio"])
        parar.assert_called_once_with(Path("datos"), 9)
        matar.assert_not_called()
        self.assertIsNotNone(control._apagando_desde)

    def test_detener_externo_sin_guardado_informa(self):
        with mock.patch.object(control, "_buscar_externo",
                               return_value={"pid": 9, "inicio": 0}), \
             mock.patch.object(control, "_parar_externo",
                               return_value={"ok": False, "motivo": "sin consola"}):
            datos = control.detener(Path("datos"))
        self.assertFalse(datos["ok"])
        self.assertTrue(datos["externo"])
        self.assertEqual(datos["pid"], 9)
        self.assertIn("sin consola", datos["motivo"])
        self.assertIsNone(control._apagando_desde)

    def test_detener_externo_forzar_mata(self):
        with mock.patch.object(control, "_buscar_externo",
                               return_value={"pid": 9, "inicio": 0}), \
             mock.patch.object(control, "_matar", return_value=True) as matar:
            datos = control.detener(Path("datos"), forzar=True)
        self.assertTrue(datos["ok"])
        self.assertTrue(datos["forzado"])
        matar.assert_called_once_with(9)

    def test_detener_sin_proceso_ni_puerto_ya_apagado(self):
        with mock.patch.object(control, "_buscar_externo", return_value=None), \
             mock.patch.object(control.latidos, "latido", return_value={"online": False}):
            datos = control.detener(Path("datos"))
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["accion"], "ya-apagado")

    def test_reiniciar_sin_instalar(self):
        with mock.patch.object(control.dedicado, "instalado", return_value=False):
            datos = control.reiniciar(Path("datos"))
        self.assertFalse(datos["ok"])
        self.assertIn("dedicado", datos["motivo"])

    def test_reiniciar_ya_en_marcha(self):
        control._reiniciando_desde = 1.0
        with mock.patch.object(control.dedicado, "instalado", return_value=True), \
             mock.patch.object(control.threading, "Thread") as hilo:
            datos = control.reiniciar(Path("datos"))
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["accion"], "ya")
        hilo.assert_not_called()

    def test_reiniciar_lanza_hilo(self):
        with mock.patch.object(control.dedicado, "instalado", return_value=True), \
             mock.patch.object(control.threading, "Thread") as hilo:
            datos = control.reiniciar(Path("datos"))
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["accion"], "reiniciando")
        self.assertIsNotNone(control._reiniciando_desde)
        hilo.assert_called_once()
        self.assertEqual(hilo.call_args.kwargs["target"], control._reiniciar_en_hilo)
        hilo.return_value.start.assert_called_once_with()

    def test_reinicio_completo_apaga_levanta_tunel_y_prende(self):
        control._reiniciando_desde = 1.0
        with mock.patch.object(control, "_buscar_externo",
                               return_value={"pid": 9, "inicio": 0}), \
             mock.patch.object(control.latidos, "latido",
                               return_value={"online": True}), \
             mock.patch.object(control, "detener",
                               return_value={"ok": True, "accion": "deteniendo"}) as detener, \
             mock.patch.object(control, "_esperar_apagado", return_value=True) as esperar, \
             mock.patch.object(control, "agente",
                               return_value={"ok": True}) as agente, \
             mock.patch.object(control, "iniciar",
                               return_value={"ok": True}) as iniciar:
            control._reiniciar_en_hilo(Path("datos"))
        detener.assert_called_once()
        esperar.assert_called_once_with(9, control.ESPERA_APAGADO)
        agente.assert_called_once_with(Path("datos"), reiniciar=True)
        iniciar.assert_called_once_with(Path("datos"), _interno=True, _tunel=False)
        self.assertIsNone(control._reiniciando_desde)
        self.assertEqual(control._reinicio_error, "")

    def test_reinicio_sin_servidor_solo_levanta(self):
        control._reiniciando_desde = 1.0
        with mock.patch.object(control, "_buscar_externo", return_value=None), \
             mock.patch.object(control.latidos, "latido",
                               return_value={"online": False}), \
             mock.patch.object(control, "detener") as detener, \
             mock.patch.object(control, "agente",
                               return_value={"ok": True}) as agente, \
             mock.patch.object(control, "iniciar",
                               return_value={"ok": True}) as iniciar:
            control._reiniciar_en_hilo(Path("datos"))
        detener.assert_not_called()
        agente.assert_called_once_with(Path("datos"), reiniciar=True)
        iniciar.assert_called_once_with(Path("datos"), _interno=True, _tunel=False)
        self.assertIsNone(control._reiniciando_desde)

    def test_reinicio_falla_si_no_puede_apagar(self):
        control._reiniciando_desde = 1.0
        with mock.patch.object(control, "_buscar_externo",
                               return_value={"pid": 9, "inicio": 0}), \
             mock.patch.object(control.latidos, "latido",
                               return_value={"online": True}), \
             mock.patch.object(control, "detener",
                               return_value={"ok": False, "motivo": "trabado"}), \
             mock.patch.object(control, "_esperar_apagado") as esperar, \
             mock.patch.object(control, "agente") as agente, \
             mock.patch.object(control, "iniciar") as iniciar:
            control._reiniciar_en_hilo(Path("datos"))
        self.assertIn("trabado", control._reinicio_error)
        esperar.assert_not_called()
        agente.assert_not_called()
        iniciar.assert_not_called()
        self.assertIsNone(control._reiniciando_desde)

    def test_reinicio_falla_si_no_termina_de_apagarse(self):
        control._reiniciando_desde = 1.0
        with mock.patch.object(control, "_buscar_externo",
                               return_value={"pid": 9, "inicio": 0}), \
             mock.patch.object(control.latidos, "latido",
                               return_value={"online": True}), \
             mock.patch.object(control, "detener",
                               return_value={"ok": True}), \
             mock.patch.object(control, "_esperar_apagado", return_value=False), \
             mock.patch.object(control, "agente") as agente, \
             mock.patch.object(control, "iniciar") as iniciar:
            control._reiniciar_en_hilo(Path("datos"))
        self.assertIn("no terminó de apagarse", control._reinicio_error)
        agente.assert_not_called()
        iniciar.assert_not_called()

    def test_reinicio_falla_si_no_puede_volver_a_prender(self):
        control._reiniciando_desde = 1.0
        with mock.patch.object(control, "_buscar_externo", return_value=None), \
             mock.patch.object(control.latidos, "latido",
                               return_value={"online": False}), \
             mock.patch.object(control, "agente", return_value={"ok": True}), \
             mock.patch.object(control, "iniciar",
                               return_value={"ok": False, "motivo": "puerto ocupado"}):
            control._reiniciar_en_hilo(Path("datos"))
        self.assertIn("puerto ocupado", control._reinicio_error)
        self.assertIsNone(control._reiniciando_desde)

    def test_vpn_y_reiniciar_apaga_vpn_y_reinicia(self):
        with mock.patch.object(control.vpn, "apagar",
                               return_value={"ok": True, "hechos": ["WARP desconectado"],
                                             "fallos": []}) as apagar, \
             mock.patch.object(control, "reiniciar",
                               return_value={"ok": True, "accion": "reiniciando"}) as reiniciar:
            datos = control.vpn_y_reiniciar(Path("datos"))
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["accion"], "reiniciando")
        self.assertEqual(datos["vpn"]["hechos"], ["WARP desconectado"])
        self.assertNotIn("motivo", datos)
        apagar.assert_called_once_with()
        reiniciar.assert_called_once_with(Path("datos"))

    def test_vpn_y_reiniciar_informa_fallo_con_detalle_vpn(self):
        with mock.patch.object(control.vpn, "apagar",
                               return_value={"ok": False, "hechos": ["WARP desconectado"],
                                             "fallos": ["no pude detener ProtonVPN Service"]}), \
             mock.patch.object(control, "reiniciar",
                               return_value={"ok": False, "motivo": "falta instalar el dedicado"}):
            datos = control.vpn_y_reiniciar(Path("datos"))
        self.assertFalse(datos["ok"])
        self.assertIn("falta instalar", datos["motivo"])
        self.assertIn("WARP desconectado", datos["motivo"])
        self.assertIn("ProtonVPN Service", datos["motivo"])


class ParadaExterna(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        raiz = Path(self.tmp.name) / "proy"
        (raiz / "nucleo").mkdir(parents=True)
        (raiz / "nucleo" / "control.py").write_text("", encoding="utf-8")
        (raiz / "herramientas" / "parada").mkdir(parents=True)
        self.guion = raiz / "herramientas" / "parar-suave.py"
        self.guion.write_text("", encoding="utf-8")
        self.agente = raiz / "herramientas" / "parada" / "agente.jar"
        self.agente.write_bytes(b"")
        self.datos = Path(self.tmp.name) / "datos"
        jdk = self.datos / "java" / "jdk-17" / "bin" / "java.exe"
        jdk.parent.mkdir(parents=True)
        jdk.write_bytes(b"")
        self.raiz = raiz

    def tearDown(self):
        self.tmp.cleanup()

    def _correr(self, resultados):
        return [mock.Mock(returncode=codigo) for codigo in resultados]

    def test_ctrl_c_que_apaga_el_proceso(self):
        with mock.patch.object(control, "__file__", str(self.raiz / "nucleo" / "control.py")), \
             mock.patch.object(control, "_python_consola", return_value="python.exe"), \
             mock.patch.object(control.latidos, "latido", return_value={"online": True}), \
             mock.patch.object(control, "_esperar_fin", return_value=True), \
             mock.patch.object(control.subprocess, "run",
                               side_effect=self._correr([0])) as correr:
            datos = control._parar_externo(self.datos, 4321)
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["via"], "ctrl-c")
        orden = correr.call_args[0][0]
        self.assertEqual(orden[0], "python.exe")
        self.assertEqual(Path(orden[1]).resolve(), self.guion.resolve())
        self.assertEqual(orden[2], "4321")

    def test_ctrl_c_ignorado_cae_al_agente_attach(self):
        with mock.patch.object(control, "__file__", str(self.raiz / "nucleo" / "control.py")), \
             mock.patch.object(control, "_python_consola", return_value="python.exe"), \
             mock.patch.object(control.latidos, "latido", return_value={"online": True}), \
             mock.patch.object(control, "_esperar_fin", side_effect=[False, True]), \
             mock.patch.object(control.subprocess, "run",
                               side_effect=self._correr([0, 0])) as correr:
            datos = control._parar_externo(self.datos, 4321)
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["via"], "attach")
        self.assertEqual(correr.call_count, 2)
        segunda = correr.call_args_list[1][0][0]
        self.assertIn("jdk.attach", segunda)
        self.assertIn("Cargador", segunda)
        self.assertIn("4321", segunda)
        self.assertEqual(Path(segunda[-1]).resolve(), self.agente.resolve())

    def test_sin_parar_suave_usa_attach_directo(self):
        self.guion.unlink()
        with mock.patch.object(control, "__file__", str(self.raiz / "nucleo" / "control.py")), \
             mock.patch.object(control.latidos, "latido", return_value={"online": True}), \
             mock.patch.object(control, "_esperar_fin", return_value=True), \
             mock.patch.object(control.subprocess, "run",
                               side_effect=self._correr([0])) as correr:
            datos = control._parar_externo(self.datos, 4321)
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["via"], "attach")
        self.assertEqual(correr.call_count, 1)

    def test_attach_falla(self):
        self.guion.unlink()
        with mock.patch.object(control, "__file__", str(self.raiz / "nucleo" / "control.py")), \
             mock.patch.object(control.latidos, "latido", return_value={"online": True}), \
             mock.patch.object(control.subprocess, "run",
                               side_effect=self._correr([1])):
            datos = control._parar_externo(self.datos, 4321)
        self.assertFalse(datos["ok"])
        self.assertIn("forzar", datos["motivo"])

    def test_attach_no_logra_que_muera(self):
        self.guion.unlink()
        with mock.patch.object(control, "__file__", str(self.raiz / "nucleo" / "control.py")), \
             mock.patch.object(control.latidos, "latido", return_value={"online": True}), \
             mock.patch.object(control, "_esperar_fin", return_value=False), \
             mock.patch.object(control.subprocess, "run",
                               side_effect=self._correr([0])):
            datos = control._parar_externo(self.datos, 4321)
        self.assertFalse(datos["ok"])
        self.assertIn("sigue vivo", datos["motivo"])

    def test_esperar_fin(self):
        with mock.patch.object(control, "_pid_vivo", side_effect=[True, True, False]), \
             mock.patch.object(control.time, "sleep"):
            self.assertTrue(control._esperar_fin(4321, 5))
        with mock.patch.object(control, "_pid_vivo", return_value=True):
            self.assertFalse(control._esperar_fin(4321, 0))
        with mock.patch.object(control, "_pid_vivo", return_value=False):
            self.assertTrue(control._esperar_fin(4321, 0))


if __name__ == "__main__":
    unittest.main()
