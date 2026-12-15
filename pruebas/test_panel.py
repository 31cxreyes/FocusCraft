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

    def test_externo_deja_forzar(self):
        foto = self._foto(latido=latido(True, 1, 8, 15),
                          externo={"pid": 9, "inicio": AHORA - 120})
        self.assertEqual(foto["fase"], "arriba")
        self.assertTrue(foto["externo"])
        self.assertFalse(foto["propio"])
        self.assertEqual(foto["uptime_texto"], "2 min")
        self.assertFalse(foto["puede"]["apagar"])
        self.assertTrue(foto["puede"]["forzar"])

    def test_deteniendo(self):
        foto = self._foto(latido=latido(True, 0, 8, 10), propio_pid=123,
                          iniciado=AHORA - 50, apagando=True)
        self.assertEqual(foto["fase"], "deteniendo")
        self.assertFalse(foto["puede"]["apagar"])

    def test_sin_instalar_no_prende(self):
        foto = self._foto(instalado=False)
        self.assertFalse(foto["puede"]["prender"])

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

    def test_detener_propio_manda_stop(self):
        falso = mock.MagicMock(pid=777)
        falso.poll.return_value = None
        control._proceso = falso
        datos = control.detener(Path("datos"))
        self.assertTrue(datos["ok"])
        self.assertTrue(datos["propio"])
        falso.stdin.write.assert_called_once_with(b"stop\n")
        self.assertIsNotNone(control._apagando_desde)

    def test_detener_externo_pide_forzar(self):
        with mock.patch.object(control, "_buscar_externo",
                               return_value={"pid": 9, "inicio": 0}), \
             mock.patch.object(control, "_matar", return_value=True) as matar:
            sin = control.detener(Path("datos"))
            self.assertFalse(sin["ok"])
            self.assertTrue(sin["externo"])
            matar.assert_not_called()
            con = control.detener(Path("datos"), forzar=True)
        self.assertTrue(con["ok"])
        self.assertTrue(con["forzado"])
        matar.assert_called_once_with(9)


if __name__ == "__main__":
    unittest.main()
