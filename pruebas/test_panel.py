"""Pruebas del panel del servidor: fases, duración y arranque del agente."""

from __future__ import annotations

import http.client
import json
import os
import subprocess
import sys
import tempfile

if not os.environ.get("VESPERA_DATOS"):
    os.environ["VESPERA_DATOS"] = tempfile.mkdtemp(prefix="vespera-pruebas-")
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import panel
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
        self.assertEqual(popen.call_args.kwargs["creationflags"], control.CREACION_AGENTE)

    def test_agente_sale_despegado_del_panel(self):
        self.assertTrue(control.CREACION_AGENTE & getattr(subprocess, "DETACHED_PROCESS", 0))
        self.assertTrue(control.CREACION_AGENTE & getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))

    def test_matar_agente_verifica_que_no_quede_ninguno(self):
        with mock.patch.object(control.subprocess, "run") as correr, \
             mock.patch.object(control.salud, "agente_corriendo",
                               side_effect=[True, True, False]) as vivo, \
             mock.patch.object(control.time, "sleep"):
            self.assertTrue(control._matar_agente())
        self.assertEqual(correr.call_args[0][0], ["taskkill", "/IM", "playitd.exe", "/T", "/F"])
        self.assertEqual(vivo.call_count, 3)

    def test_matar_agente_falla_si_sigue_vivo(self):
        with mock.patch.object(control.subprocess, "run"), \
             mock.patch.object(control.salud, "agente_corriendo", return_value=True) as vivo, \
             mock.patch.object(control.time, "sleep") as dormir:
            self.assertFalse(control._matar_agente())
        self.assertEqual(vivo.call_count, 40)
        self.assertEqual(dormir.call_count, 40)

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


class BuscarExterno(unittest.TestCase):
    def tearDown(self):
        control._externo_cache.update(cuando=0.0, valor=None)

    def _resultado(self, stdout):
        return mock.Mock(stdout=stdout, stderr="", returncode=0)

    def test_parsea_varios_pids_y_ordena_por_inicio(self):
        salida = "20001 1700000010\n19200 1700000000\n"
        with mock.patch.object(control.os, "name", "nt"), \
             mock.patch.object(control.subprocess, "run",
                               return_value=self._resultado(salida)) as correr:
            datos = control._buscar_externo(forzar=True)
        self.assertEqual(datos, {"pid": 19200, "inicio": 1700000000,
                                 "pids": [19200, 20001]})
        orden = correr.call_args[0][0]
        self.assertEqual(orden[0], control.entorno.powershell())
        guion = orden[-1]
        for pieza in ("servidor-create", "user_jvm_args.txt", "win_args.txt",
                      "nogui", "\\datos\\java\\*", "Win32_Process"):
            self.assertIn(pieza, guion)

    def test_un_solo_pid(self):
        with mock.patch.object(control.os, "name", "nt"), \
             mock.patch.object(control.subprocess, "run",
                               return_value=self._resultado("19200 0\n")):
            datos = control._buscar_externo(forzar=True)
        self.assertEqual(datos, {"pid": 19200, "inicio": 0, "pids": [19200]})

    def test_sin_java_devuelve_none(self):
        with mock.patch.object(control.os, "name", "nt"), \
             mock.patch.object(control.subprocess, "run",
                               return_value=self._resultado("")):
            self.assertIsNone(control._buscar_externo(forzar=True))

    def test_fuera_de_windows_no_busca(self):
        with mock.patch.object(control.os, "name", "posix"), \
             mock.patch.object(control.subprocess, "run") as correr:
            self.assertIsNone(control._buscar_externo(forzar=True))
        correr.assert_not_called()


class PausaWatchdog(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos = Path(self.tmp.name)

    def tearDown(self):
        with control._cerrojo:
            control._reiniciando_desde = None
            control._reinicio_error = ""
        self.tmp.cleanup()

    def test_marcar_y_quitar_con_token_propio(self):
        ruta, token = control._marcar_pausa(self.datos)
        self.assertTrue(token)
        self.assertEqual(ruta, self.datos / "watchdog" / "pausa-panel.txt")
        self.assertEqual(ruta.read_text(encoding="utf-8"), token)
        control._quitar_pausa(ruta, token)
        self.assertFalse(ruta.exists())

    def test_no_quita_marca_ajena(self):
        ruta, token = control._marcar_pausa(self.datos)
        control._quitar_pausa(ruta, "otro-token")
        self.assertTrue(ruta.exists())
        self.assertEqual(ruta.read_text(encoding="utf-8"), token)

    def test_token_vacio_no_toca_archivo(self):
        ruta = control._marca_pausa(self.datos)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text("ajeno", encoding="utf-8")
        control._quitar_pausa(ruta, "")
        self.assertTrue(ruta.exists())

    def test_reinicio_en_hilo_quita_su_marca_aun_con_error(self):
        ruta, token = control._marcar_pausa(self.datos)
        control._reiniciando_desde = 1.0
        with mock.patch.object(control, "_buscar_externo", return_value=None), \
             mock.patch.object(control.latidos, "latido",
                               return_value={"online": False}), \
             mock.patch.object(control, "agente", side_effect=RuntimeError("boom")):
            control._reiniciar_en_hilo(self.datos, ruta, token)
        self.assertFalse(ruta.exists())
        self.assertIn("boom", control._reinicio_error)

    def test_reinicio_en_hilo_respeta_marca_de_otro(self):
        ruta, _token = control._marcar_pausa(self.datos)
        ruta.write_text("ajeno", encoding="utf-8")
        control._reiniciando_desde = 1.0
        with mock.patch.object(control, "_buscar_externo", return_value=None), \
             mock.patch.object(control.latidos, "latido",
                               return_value={"online": False}), \
             mock.patch.object(control, "agente", side_effect=RuntimeError("boom")):
            control._reiniciar_en_hilo(self.datos, ruta, "token-viejo")
        self.assertTrue(ruta.exists())
        self.assertEqual(ruta.read_text(encoding="utf-8"), "ajeno")


class EstadoDeseado(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datos = Path(self.tmp.name).resolve()
        self.watchdog = self.datos / "watchdog"
        self.watchdog.mkdir(parents=True)
        with control._cerrojo:
            control._reiniciando_desde = None

    def tearDown(self):
        with control._cerrojo:
            control._reiniciando_desde = None
        self.tmp.cleanup()

    def test_watchdog_presente_exige_absoluta_y_carpeta(self):
        self.assertTrue(control._watchdog_presente(self.datos))
        self.assertFalse(control._watchdog_presente(Path("datos")))
        self.assertFalse(control._watchdog_presente(self.datos / "fantasma"))

    def test_marcar_deseado_escribe_on_y_off(self):
        ruta = self.watchdog / "deseado.txt"
        control._marcar_deseado(self.datos, True)
        self.assertEqual(ruta.read_text(encoding="utf-8"), "on\n")
        control._marcar_deseado(self.datos, False)
        self.assertEqual(ruta.read_text(encoding="utf-8"), "off\n")

    def test_marcar_deseado_ignora_rutas_sin_watchdog(self):
        with mock.patch.object(Path, "write_text") as escribir:
            control._marcar_deseado(Path("datos"), True)
            self.assertFalse((Path("datos") / "watchdog" / "deseado.txt").is_absolute())
            control._marcar_deseado(self.datos / "fantasma", True)
        escribir.assert_not_called()
        self.assertFalse((self.datos / "fantasma" / "watchdog" / "deseado.txt").exists())

    def test_deseado_encendido_lee_variantes(self):
        ruta = self.watchdog / "deseado.txt"
        for texto in ("on", "ON\n", "1", "true", "si", "encendido"):
            ruta.write_text(texto, encoding="utf-8")
            self.assertTrue(control._deseado_encendido(self.datos), texto)
        for texto in ("off\n", "", "no", "0", "false", "cualquier cosa"):
            ruta.write_text(texto, encoding="utf-8")
            self.assertFalse(control._deseado_encendido(self.datos), texto)
        ruta.unlink()
        self.assertFalse(control._deseado_encendido(self.datos))

    def test_asegurar_vigilante_lanza_ensure_con_pythonw(self):
        guion = self.watchdog / "vigilante.py"
        guion.write_text("# guion de prueba\n", encoding="utf-8")
        with mock.patch.object(control.subprocess, "Popen") as popen:
            control._asegurar_vigilante(self.datos)
        popen.assert_called_once()
        orden = popen.call_args.args[0]
        self.assertEqual(Path(orden[0]).name.lower(), "pythonw.exe")
        self.assertEqual(orden[1], str(guion))
        self.assertEqual(orden[2], "--ensure")
        opciones = popen.call_args.kwargs
        self.assertEqual(opciones["stdin"], control.subprocess.DEVNULL)
        self.assertEqual(opciones["stdout"], control.subprocess.DEVNULL)
        self.assertEqual(opciones["stderr"], control.subprocess.DEVNULL)
        self.assertEqual(opciones["creationflags"], control.CREACION_AGENTE)

    def test_asegurar_vigilante_no_lanza_si_falta_guion_o_watchdog(self):
        with mock.patch.object(control.subprocess, "Popen") as popen:
            control._asegurar_vigilante(self.datos)
            control._asegurar_vigilante(Path("datos"))
        popen.assert_not_called()

    def test_asegurar_vigilante_tolera_error_de_lanzamiento(self):
        guion = self.watchdog / "vigilante.py"
        guion.write_text("# guion de prueba\n", encoding="utf-8")
        with mock.patch.object(control.subprocess, "Popen", side_effect=OSError("sin permisos")):
            control._asegurar_vigilante(self.datos)

    def test_soltar_agente_solo_si_deseado_off_y_sin_reinicio(self):
        with mock.patch.object(control, "_matar_agente") as matar:
            control._marcar_deseado(self.datos, False)
            control._soltar_agente_si_apagado(self.datos)
            matar.assert_called_once_with()

            matar.reset_mock()
            control._marcar_deseado(self.datos, True)
            control._soltar_agente_si_apagado(self.datos)
            matar.assert_not_called()

            control._marcar_deseado(self.datos, False)
            control._reiniciando_desde = 1.0
            control._soltar_agente_si_apagado(self.datos)
            matar.assert_not_called()

    def test_soltar_agente_ignora_sin_watchdog(self):
        with mock.patch.object(control, "_matar_agente") as matar:
            control._soltar_agente_si_apagado(Path("datos"))
            control._soltar_agente_si_apagado(self.datos / "fantasma")
        matar.assert_not_called()

    def test_apagar_agente_al_terminar_suelta_cuando_muere(self):
        proceso = mock.MagicMock()
        with mock.patch.object(control, "_vivo", side_effect=[True, False, False]), \
             mock.patch.object(control.time, "time", side_effect=[0.0, 1.0]), \
             mock.patch.object(control.time, "sleep") as dormir, \
             mock.patch.object(control, "_soltar_agente_si_apagado") as soltar:
            control._apagar_agente_al_terminar(self.datos, proceso)
        dormir.assert_called_once_with(0.4)
        soltar.assert_called_once_with(self.datos)

    def test_apagar_agente_al_terminar_no_suelta_si_sigue_vivo(self):
        proceso = mock.MagicMock()
        with mock.patch.object(control, "_vivo", side_effect=[True, True, True]), \
             mock.patch.object(control.time, "time", side_effect=[0.0, 1.0, 100.0]), \
             mock.patch.object(control.time, "sleep") as dormir, \
             mock.patch.object(control, "_soltar_agente_si_apagado") as soltar:
            control._apagar_agente_al_terminar(self.datos, proceso)
        dormir.assert_called_once_with(0.4)
        soltar.assert_not_called()

    def test_apagar_agente_al_terminar_ignora_sin_watchdog(self):
        with mock.patch.object(control, "_vivo") as vivo, \
             mock.patch.object(control, "_soltar_agente_si_apagado") as soltar:
            control._apagar_agente_al_terminar(Path("datos"), mock.MagicMock())
        vivo.assert_not_called()
        soltar.assert_not_called()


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
        control._juegos.vivos.clear()

    def test_jugar_abre_directo_al_servidor_local(self):
        ficha = {"version": "1.20.1-forge-47.4.28", "ram": 6144, "ancho": 1280,
                 "alto": 720, "shaders": False, "graficos": ""}
        inst = mock.MagicMock()
        inst.obtener.return_value = ficha
        inst.ajustes = {"jugador": "31cxreyes", "cuenta": "offline"}
        inst.juego.return_value = Path("juego")
        version = mock.MagicMock()
        falso = mock.MagicMock(pid=4321)
        falso.poll.return_value = None
        version.lanzar.return_value = falso
        with mock.patch.object(control.instancias, "Instancias", return_value=inst), \
             mock.patch.object(control.java, "elegir", return_value={"ruta": "java"}), \
             mock.patch.object(control.mojang.Version, "preparar", return_value=version), \
             mock.patch.object(control.shaders, "sincronizar"), \
             mock.patch.object(control.servidores, "preparar_lanzamiento",
                               return_value="localhost") as preparar:
            datos = control.jugar(Path("datos"))
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["accion"], "jugando")
        self.assertEqual(datos["servidor"], "localhost")
        self.assertEqual(datos["pid"], 4321)
        preparar.assert_called_once_with(Path("juego"), "localhost")
        self.assertEqual(version.lanzar.call_args.kwargs["servidor"], "localhost")
        self.assertIsNone(version.lanzar.call_args.kwargs["sesion"])
        self.assertEqual(version.lanzar.call_args.args[0], "31cxreyes")

    def test_jugar_no_duplica_si_ya_corre(self):
        falso = mock.MagicMock(pid=99)
        falso.poll.return_value = None
        control._juegos.guardar("create", falso)
        with mock.patch.object(control.instancias, "Instancias") as clase:
            datos = control.jugar(Path("datos"))
        self.assertFalse(datos["ok"])
        self.assertIn("corriendo", datos["motivo"])
        clase.assert_not_called()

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

    def test_detener_externo_apaga_todos_los_pids(self):
        externo = {"pid": 9, "inicio": 0, "pids": [9, 10]}
        with mock.patch.object(control, "_buscar_externo", return_value=externo), \
             mock.patch.object(control, "_parar_externo",
                               return_value={"ok": True, "via": "ctrl-c"}) as parar, \
             mock.patch.object(control, "_matar") as matar:
            datos = control.detener(Path("datos"))
        self.assertTrue(datos["ok"])
        self.assertEqual([llamada[0] for llamada in parar.call_args_list],
                         [(Path("datos"), 9), (Path("datos"), 10)])
        matar.assert_not_called()

    def test_detener_externo_forzar_mata_todos_los_pids(self):
        externo = {"pid": 9, "inicio": 0, "pids": [9, 10]}
        with mock.patch.object(control, "_buscar_externo", return_value=externo), \
             mock.patch.object(control, "_matar", return_value=True) as matar:
            datos = control.detener(Path("datos"), forzar=True)
        self.assertTrue(datos["ok"])
        self.assertEqual([llamada[0][0] for llamada in matar.call_args_list], [9, 10])

    def test_detener_externo_informa_si_uno_no_se_apaga(self):
        externo = {"pid": 9, "inicio": 0, "pids": [9, 10]}
        with mock.patch.object(control, "_buscar_externo", return_value=externo), \
             mock.patch.object(control, "_parar_externo",
                               side_effect=[{"ok": True},
                                            {"ok": False, "motivo": "sin consola"}]):
            datos = control.detener(Path("datos"))
        self.assertFalse(datos["ok"])
        self.assertEqual(datos["pid"], 10)
        self.assertIn("sin consola", datos["motivo"])
        self.assertIsNone(control._apagando_desde)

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
             mock.patch.object(control, "_marcar_pausa",
                               return_value=(Path("marca.txt"), "tok")) as marcar, \
             mock.patch.object(control.threading, "Thread") as hilo:
            datos = control.reiniciar(Path("datos"))
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["accion"], "reiniciando")
        self.assertIsNotNone(control._reiniciando_desde)
        marcar.assert_called_once_with(Path("datos"))
        hilo.assert_called_once()
        self.assertEqual(hilo.call_args.kwargs["target"], control._reiniciar_en_hilo)
        self.assertEqual(hilo.call_args.kwargs["args"],
                         (Path("datos"), Path("marca.txt"), "tok"))
        hilo.return_value.start.assert_called_once_with()

    def test_reiniciar_quita_marca_si_el_hilo_no_arranca(self):
        with mock.patch.object(control.dedicado, "instalado", return_value=True), \
             mock.patch.object(control, "_marcar_pausa",
                               return_value=(Path("marca.txt"), "tok")), \
             mock.patch.object(control, "_quitar_pausa") as quitar, \
             mock.patch.object(control.threading, "Thread") as hilo:
            hilo.return_value.start.side_effect = RuntimeError("sin hilo")
            datos = control.reiniciar(Path("datos"))
        self.assertFalse(datos["ok"])
        self.assertIn("sin hilo", datos["motivo"])
        quitar.assert_called_once_with(Path("marca.txt"), "tok")
        self.assertIsNone(control._reiniciando_desde)

    def test_reinicio_completo_apaga_levanta_tunel_y_prende(self):
        control._reiniciando_desde = 1.0
        with mock.patch.object(control, "_buscar_externo",
                               side_effect=[{"pid": 9, "inicio": 0}, None]), \
             mock.patch.object(control.latidos, "latido",
                               return_value={"online": False}) as latido, \
             mock.patch.object(control, "detener",
                               return_value={"ok": True, "accion": "deteniendo"}) as detener, \
             mock.patch.object(control, "_esperar_apagado", return_value=True) as esperar, \
             mock.patch.object(control, "_matar") as matar, \
             mock.patch.object(control, "agente",
                               return_value={"ok": True}) as agente, \
             mock.patch.object(control, "iniciar",
                               return_value={"ok": True}) as iniciar:
            control._reiniciar_en_hilo(Path("datos"))
        detener.assert_called_once()
        esperar.assert_called_once_with(9, control.ESPERA_APAGADO)
        matar.assert_not_called()
        agente.assert_called_once_with(Path("datos"), reiniciar=True)
        iniciar.assert_called_once_with(Path("datos"), _interno=True, _tunel=False)
        latido.assert_called_once()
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

    def test_reinicio_fuerza_java_que_queda_tras_espera(self):
        control._reiniciando_desde = 1.0
        restantes = {"pid": 9, "inicio": 0, "pids": [9, 10]}
        with mock.patch.object(control, "_buscar_externo",
                               side_effect=[restantes, restantes]), \
             mock.patch.object(control.latidos, "latido",
                               return_value={"online": False}), \
             mock.patch.object(control, "detener",
                               return_value={"ok": True, "accion": "deteniendo"}), \
             mock.patch.object(control, "_esperar_apagado",
                               side_effect=[False, True]) as esperar, \
             mock.patch.object(control, "_matar", return_value=True) as matar, \
             mock.patch.object(control, "agente",
                               return_value={"ok": True}) as agente, \
             mock.patch.object(control, "iniciar",
                               return_value={"ok": True}) as iniciar:
            control._reiniciar_en_hilo(Path("datos"))
        self.assertEqual([c[0][0] for c in matar.call_args_list], [9, 10])
        self.assertEqual(esperar.call_args_list,
                         [mock.call(9, control.ESPERA_APAGADO),
                          mock.call([9, 10], 15.0)])
        agente.assert_called_once_with(Path("datos"), reiniciar=True)
        iniciar.assert_called_once_with(Path("datos"), _interno=True, _tunel=False)
        self.assertEqual(control._reinicio_error, "")

    def test_reinicio_forzado_tras_fallo_de_parada_guardada(self):
        control._reiniciando_desde = 1.0
        restantes = {"pid": 9, "inicio": 0, "pids": [9]}
        with mock.patch.object(control, "_buscar_externo",
                               side_effect=[restantes, restantes]), \
             mock.patch.object(control.latidos, "latido",
                               return_value={"online": False}), \
             mock.patch.object(control, "detener",
                               return_value={"ok": False, "motivo": "trabado"}), \
             mock.patch.object(control, "_esperar_apagado", return_value=True) as esperar, \
             mock.patch.object(control, "_matar", return_value=True) as matar, \
             mock.patch.object(control, "agente",
                               return_value={"ok": True}) as agente, \
             mock.patch.object(control, "iniciar",
                               return_value={"ok": True}) as iniciar:
            control._reiniciar_en_hilo(Path("datos"))
        matar.assert_called_once_with(9)
        esperar.assert_called_once_with([9], 15.0)
        agente.assert_called_once_with(Path("datos"), reiniciar=True)
        iniciar.assert_called_once_with(Path("datos"), _interno=True, _tunel=False)
        self.assertEqual(control._reinicio_error, "")

    def test_reinicio_falla_si_el_puerto_sigue_arriba_sin_proceso(self):
        control._reiniciando_desde = 1.0
        with mock.patch.object(control, "_buscar_externo",
                               side_effect=[{"pid": 9, "inicio": 0}, None]), \
             mock.patch.object(control.latidos, "latido",
                               return_value={"online": True}), \
             mock.patch.object(control, "detener",
                               return_value={"ok": False, "motivo": "trabado"}), \
             mock.patch.object(control, "_esperar_apagado") as esperar, \
             mock.patch.object(control, "_matar") as matar, \
             mock.patch.object(control, "agente") as agente, \
             mock.patch.object(control, "iniciar") as iniciar:
            control._reiniciar_en_hilo(Path("datos"))
        self.assertIn("trabado", control._reinicio_error)
        esperar.assert_not_called()
        matar.assert_not_called()
        agente.assert_not_called()
        iniciar.assert_not_called()
        self.assertIsNone(control._reiniciando_desde)

    def test_reinicio_falla_si_no_termina_de_apagarse(self):
        control._reiniciando_desde = 1.0
        restantes = {"pid": 9, "inicio": 0, "pids": [9]}
        with mock.patch.object(control, "_buscar_externo",
                               side_effect=[restantes, restantes]), \
             mock.patch.object(control.latidos, "latido",
                               return_value={"online": True}), \
             mock.patch.object(control, "detener",
                               return_value={"ok": True}), \
             mock.patch.object(control, "_esperar_apagado",
                               side_effect=[False, False]) as esperar, \
             mock.patch.object(control, "_matar", return_value=True) as matar, \
             mock.patch.object(control, "agente") as agente, \
             mock.patch.object(control, "iniciar") as iniciar:
            control._reiniciar_en_hilo(Path("datos"))
        self.assertIn("no terminó de apagarse", control._reinicio_error)
        matar.assert_called_once_with(9)
        self.assertEqual(esperar.call_count, 2)
        agente.assert_not_called()
        iniciar.assert_not_called()
        self.assertIsNone(control._reiniciando_desde)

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

    def test_vpn_y_reiniciar_apaga_vpn_elegida_y_reinicia(self):
        with mock.patch.object(control.vpn, "apagar",
                               return_value={"ok": True, "cual": "proton",
                                             "hechos": ["Proton VPN desconectado"],
                                             "fallos": []}) as apagar, \
             mock.patch.object(control, "reiniciar",
                               return_value={"ok": True, "accion": "reiniciando"}) as reiniciar:
            datos = control.vpn_y_reiniciar(Path("datos"), "proton")
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["accion"], "reiniciando")
        self.assertEqual(datos["vpn"]["cual"], "proton")
        self.assertEqual(datos["vpn"]["hechos"], ["Proton VPN desconectado"])
        self.assertNotIn("motivo", datos)
        apagar.assert_called_once_with("proton")
        reiniciar.assert_called_once_with(Path("datos"))

    def test_vpn_y_reiniciar_por_defecto_ambos(self):
        with mock.patch.object(control.vpn, "apagar",
                               return_value={"ok": True, "cual": "ambos",
                                             "hechos": [], "fallos": []}) as apagar, \
             mock.patch.object(control, "reiniciar",
                               return_value={"ok": True, "accion": "reiniciando"}):
            control.vpn_y_reiniciar(Path("datos"))
        apagar.assert_called_once_with("ambos")

    def test_vpn_y_reiniciar_rechaza_opcion_desconocida(self):
        with mock.patch.object(control, "reiniciar") as reiniciar:
            datos = control.vpn_y_reiniciar(Path("datos"), "nordvpn")
        self.assertFalse(datos["ok"])
        self.assertEqual(datos["accion"], "")
        self.assertFalse(datos["vpn"]["ok"])
        self.assertIn("nordvpn", datos["motivo"])
        self.assertEqual(datos["vpn"], {"ok": False, "cual": "nordvpn",
                                        "hechos": [], "fallos": [datos["motivo"]]})
        reiniciar.assert_not_called()

    def test_vpn_y_reiniciar_informa_fallo_con_detalle_vpn(self):
        with mock.patch.object(control.vpn, "apagar",
                               return_value={"ok": False, "cual": "ambos",
                                             "hechos": ["WARP desconectado"],
                                             "fallos": ["no pude desconectar Proton VPN"]}), \
             mock.patch.object(control, "reiniciar",
                               return_value={"ok": False, "motivo": "falta instalar el dedicado"}):
            datos = control.vpn_y_reiniciar(Path("datos"), "ambos")
        self.assertFalse(datos["ok"])
        self.assertIn("falta instalar", datos["motivo"])
        self.assertIn("WARP desconectado", datos["motivo"])
        self.assertIn("no pude desconectar Proton VPN", datos["motivo"])


class PanelBackend(unittest.TestCase):
    def setUp(self):
        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), panel.Manejador)
        self.hilo = threading.Thread(target=self.servidor.serve_forever, daemon=True)
        self.hilo.start()
        self.addCleanup(self.servidor.server_close)
        self.addCleanup(self.servidor.shutdown)

    def _post_vpn_crudo(self, texto):
        return self._post_crudo("/api/vpn-reiniciar", texto)

    def _post_crudo(self, ruta, texto):
        conexion = http.client.HTTPConnection(
            "127.0.0.1", self.servidor.server_address[1], timeout=5)
        try:
            conexion.request("POST", ruta,
                             body=texto,
                             headers={"Content-Type": "application/json"})
            respuesta = conexion.getresponse()
            return respuesta.status, json.loads(respuesta.read())
        finally:
            conexion.close()

    def _post_json(self, ruta, cuerpo):
        return self._post_crudo(ruta, json.dumps(cuerpo))

    def _post_vpn(self, cuerpo):
        return self._post_vpn_crudo(json.dumps(cuerpo))

    def test_json_malformado_no_desconecta_ni_reinicia(self):
        for crudo in ("{", "no es json", "[]", "\"proton\""):
            with mock.patch.object(panel.control, "vpn_y_reiniciar") as vpn, \
                 mock.patch.object(panel.control, "reiniciar") as reiniciar:
                codigo, datos = self._post_vpn_crudo(crudo)
            self.assertEqual(codigo, 400)
            self.assertFalse(datos["ok"])
            self.assertIn("motivo", datos)
            vpn.assert_not_called()
            reiniciar.assert_not_called()

    def test_reenvia_cual_al_control(self):
        with mock.patch.object(panel.control, "vpn_y_reiniciar",
                               return_value={"ok": True, "accion": "reiniciando",
                                             "vpn": {"ok": True, "cual": "proton",
                                                     "hechos": [], "fallos": []}}) as vpn:
            codigo, datos = self._post_vpn({"cual": "proton"})
        self.assertEqual(codigo, 200)
        self.assertTrue(datos["ok"])
        vpn.assert_called_once_with(panel.DATOS, "proton")

    def test_sin_cual_usa_ambos(self):
        with mock.patch.object(panel.control, "vpn_y_reiniciar",
                               return_value={"ok": True, "accion": "reiniciando",
                                             "vpn": {"ok": True, "cual": "ambos",
                                                     "hechos": [], "fallos": []}}) as vpn:
            codigo, datos = self._post_vpn({})
        self.assertEqual(codigo, 200)
        self.assertTrue(datos["ok"])
        vpn.assert_called_once_with(panel.DATOS, "ambos")

    def test_opcion_invalida_no_reinicia(self):
        with mock.patch.object(panel.control, "reiniciar") as reiniciar:
            codigo, datos = self._post_vpn({"cual": "nordvpn"})
        self.assertEqual(codigo, 200)
        self.assertFalse(datos["ok"])
        self.assertEqual(datos["accion"], "")
        self.assertIn("nordvpn", datos["motivo"])
        reiniciar.assert_not_called()

    def test_jugar_llama_a_control(self):
        with mock.patch.object(panel.control, "jugar",
                               return_value={"ok": True, "accion": "jugando",
                                             "instancia": "create", "pid": 123}) as jugar:
            codigo, datos = self._post_json("/api/jugar", {})
        self.assertEqual(codigo, 200)
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["accion"], "jugando")
        jugar.assert_called_once_with(panel.DATOS)

    def test_jugar_json_malformado_no_lanza(self):
        with mock.patch.object(panel.control, "jugar") as jugar:
            codigo, datos = self._post_crudo("/api/jugar", "{no es json")
        self.assertEqual(codigo, 400)
        self.assertFalse(datos["ok"])
        jugar.assert_not_called()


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
