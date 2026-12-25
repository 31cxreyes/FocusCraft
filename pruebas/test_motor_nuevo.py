"""Pruebas de instancias, NBT, mundos y servidores. Todo en carpetas temporales."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import mundos, nbt, servidores
from nucleo.instancias import Instancias


class PruebaNBT(unittest.TestCase):
    def test_ida_y_vuelta(self):
        original = {
            "nombre": (nbt.STRING, "Mundo de prueba"),
            "semilla": (nbt.LONG, 1234567890123),
            "jugadores": (nbt.INT, 3),
            "lista": (nbt.LIST, (nbt.STRING, ["uno", "dos"])),
        }
        leido = nbt.leer(nbt.compuesto(original))
        self.assertEqual(leido["nombre"], "Mundo de prueba")
        self.assertEqual(leido["semilla"], 1234567890123)
        self.assertEqual(leido["lista"], ["uno", "dos"])

    def test_archivo_comprimido(self):
        with tempfile.TemporaryDirectory() as temporal:
            ruta = Path(temporal) / "level.dat"
            nbt.escribir_archivo(ruta, {"Data": (nbt.COMPOUND, {
                "LevelName": (nbt.STRING, "Casa"),
            })})
            self.assertEqual(nbt.leer_archivo(ruta)["Data"]["LevelName"], "Casa")

    def test_archivo_roto(self):
        with self.assertRaises(ValueError):
            nbt.leer(b"no soy nbt")


class PruebaMundos(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.juego = Path(self.temporal.name)
        self.saves = self.juego / "saves"
        self.saves.mkdir()

    def tearDown(self):
        self.temporal.cleanup()

    def _mundo(self, carpeta: str, nombre: str, modo: int = 0):
        destino = self.saves / carpeta
        destino.mkdir()
        nbt.escribir_archivo(destino / "level.dat", {"Data": (nbt.COMPOUND, {
            "LevelName": (nbt.STRING, nombre),
            "GameType": (nbt.INT, modo),
            "LastPlayed": (nbt.LONG, 1797000000000),
            "Version": (nbt.COMPOUND, {"Name": (nbt.STRING, "26.3")}),
        })})
        return destino

    def test_lista_lee_el_nombre_real(self):
        self._mundo("abc", "Mi castillo")
        lista = mundos.listar(self.juego)
        self.assertEqual(len(lista), 1)
        self.assertEqual(lista[0]["nombre"], "Mi castillo")
        self.assertEqual(lista[0]["version"], "26.3")
        self.assertEqual(lista[0]["modo"], "Supervivencia")

    def test_mundo_roto_no_desaparece(self):
        (self.saves / "roto").mkdir()
        lista = mundos.listar(self.juego)
        self.assertEqual(len(lista), 1)
        self.assertTrue(lista[0]["roto"])

    def test_respaldo_y_duplicado(self):
        self._mundo("abc", "Original")
        respaldo = mundos.respaldar(self.juego, "abc", Path(self.temporal.name) / "respaldos")
        self.assertTrue(Path(respaldo["archivo"]).exists())

        copia = mundos.duplicar(self.juego, "abc")
        self.assertEqual(copia["nombre"], "Original")
        self.assertTrue((self.saves / copia["carpeta"]).is_dir())

    def test_borrar_manda_a_papelera(self):
        self._mundo("abc", "Original")
        basura = Path(self.temporal.name) / "papelera"
        mundos.borrar(self.juego, "abc", basura)
        self.assertFalse((self.saves / "abc").exists())
        self.assertEqual(len(list(basura.iterdir())), 1)

    def test_importar_zip(self):
        origen = self._mundo("abc", "Importado")
        import shutil
        archivo = Path(self.temporal.name) / "mundo.zip"
        shutil.make_archive(str(archivo.with_suffix("")), "zip", root_dir=origen)
        shutil.rmtree(origen)

        mundo = mundos.importar(self.juego, archivo.with_suffix(".zip"), "Traido")
        self.assertEqual(mundo["nombre"], "Importado")
        self.assertTrue((self.saves / "Traido").is_dir())


class PruebaServidores(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.juego = Path(self.temporal.name)

    def tearDown(self):
        self.temporal.cleanup()

    def test_agregar_y_leer(self):
        servidores.agregar(self.juego, "Dioses", "mc.diosesmc.net")
        lista = servidores.leer(self.juego)
        self.assertEqual(len(lista), 1)
        # sin puerto se guarda sin puerto: asi Minecraft puede usar el SRV
        self.assertEqual(lista[0]["ip"], "mc.diosesmc.net")

    def test_no_duplica(self):
        servidores.agregar(self.juego, "Dioses", "mc.diosesmc.net:25565")
        with self.assertRaises(ValueError):
            servidores.agregar(self.juego, "Otra vez", "mc.diosesmc.net")

    def test_borrar(self):
        servidores.agregar(self.juego, "Dioses", "mc.diosesmc.net")
        self.assertTrue(servidores.borrar(self.juego, "mc.diosesmc.net:25565"))
        self.assertEqual(servidores.leer(self.juego), [])

    def test_sin_archivo(self):
        self.assertEqual(servidores.leer(self.juego), [])

    def test_separa_host_y_puerto(self):
        self.assertEqual(servidores.unir("mc.diosesmc.net"), ("mc.diosesmc.net", 25565))
        self.assertEqual(servidores.unir("localhost:19132"), ("localhost", 19132))

    def test_normaliza_puerto_pegado(self):
        self.assertEqual(servidores.normalizar("diosesmc.net25565"),
                         "diosesmc.net:25565")
        self.assertEqual(servidores.normalizar("https://diosesmc.net:25565/"),
                         "diosesmc.net:25565")
        self.assertEqual(servidores.normalizar("  diosesmc.net  "),
                         "diosesmc.net")
        self.assertEqual(servidores.unir("diosesmc.net"), ("diosesmc.net", 25565))

    def test_rechaza_direccion_invalida(self):
        for mala in ("", "diosesmc.net:abc", "diosesmc.net:70000",
                     "diosesmc.net:", "https://", "**"):
            with self.assertRaises(ValueError):
                servidores.normalizar(mala)

    def test_agregar_corrige_puerto_pegado(self):
        servidores.agregar(self.juego, "Prueba", "diosesmc.net25565")
        self.assertEqual(servidores.leer(self.juego)[0]["ip"],
                         "diosesmc.net:25565")

    def _oculta_quickplay(self, ip: str = "localhost") -> None:
        """Simula la entrada oculta que Quick Play escribe por su cuenta."""
        nbt.escribir_archivo(self.juego / "servers.dat", {
            "servers": (nbt.LIST, (nbt.COMPOUND, [{
                "name": (nbt.STRING, "Minecraft Server"),
                "ip": (nbt.STRING, ip),
                "hidden": (nbt.BYTE, 1),
            }])),
        })

    def test_repara_ip_y_conserva_icono(self):
        nbt.escribir_archivo(self.juego / "servers.dat", {
            "servers": (nbt.LIST, (nbt.COMPOUND, [{
                "name": (nbt.STRING, "Dioses"),
                "ip": (nbt.STRING, "diosesmc.net25565"),
                "icon": (nbt.STRING, "icono-en-base64"),
            }])),
        })
        lista = servidores.leer(self.juego, reparar=True)
        self.assertEqual(lista[0]["ip"], "diosesmc.net:25565")
        self.assertEqual(lista[0]["icono_datos"], "icono-en-base64")

        guardada = servidores.leer(self.juego)
        self.assertEqual(guardada[0]["nombre"], "Dioses")
        self.assertEqual(guardada[0]["ip"], "diosesmc.net:25565")
        self.assertEqual(guardada[0]["icono_datos"], "icono-en-base64")
        self.assertFalse(guardada[0]["oculto"])

    def test_oculta_de_quickplay_no_aparece_y_agregar_la_reemplaza(self):
        self._oculta_quickplay("localhost")
        self.assertEqual(servidores.leer(self.juego), [])

        agregado = servidores.agregar(self.juego, "focuscraft", "localhost")
        self.assertEqual(agregado, {"nombre": "focuscraft", "ip": "localhost"})
        lista = servidores.leer(self.juego)
        self.assertEqual([(s["nombre"], s["ip"]) for s in lista],
                         [("focuscraft", "localhost")])

        datos = nbt.leer_archivo(self.juego / "servers.dat")
        self.assertEqual(len(datos["servers"]), 1)
        self.assertEqual(datos["servers"][0]["name"], "focuscraft")
        self.assertEqual(datos["servers"][0]["ip"], "localhost")
        self.assertNotIn("hidden", datos["servers"][0])

    def test_registro_sobrevive_a_que_el_juego_pise_servers_dat(self):
        servidores.agregar(self.juego, "focuscraft", "localhost")
        servidores.agregar(self.juego, "Focus", "cried-opening.tun.ply.gg")
        # una partida abierta vuelca su lista vieja encima
        self._oculta_quickplay("localhost")

        lista = servidores.leer(self.juego)
        self.assertEqual([s["nombre"] for s in lista], ["focuscraft", "Focus"])

        reparada = servidores.leer(self.juego, reparar=True)
        self.assertEqual([s["ip"] for s in reparada],
                         ["localhost", "cried-opening.tun.ply.gg"])
        datos = nbt.leer_archivo(self.juego / "servers.dat")
        self.assertEqual([s["name"] for s in datos["servers"]],
                         ["focuscraft", "Focus"])
        self.assertTrue(all("hidden" not in s for s in datos["servers"]))

    def test_cerrar_sesion_suma_lo_agregado_en_el_juego(self):
        servidores.agregar(self.juego, "focuscraft", "localhost")
        # el juego arranca: queda la foto de lo que habia
        self.assertEqual(servidores.preparar_lanzamiento(self.juego, "localhost"),
                         "localhost")
        # dentro del juego se agrega "Nuevo" y el juego guarda su lista
        nbt.escribir_archivo(self.juego / "servers.dat", {
            "servers": (nbt.LIST, (nbt.COMPOUND, [
                {"name": (nbt.STRING, "focuscraft"),
                 "ip": (nbt.STRING, "localhost")},
                {"name": (nbt.STRING, "Nuevo"),
                 "ip": (nbt.STRING, "mc.ejemplo.net")},
                {"name": (nbt.STRING, "Minecraft Server"),
                 "ip": (nbt.STRING, "otro:25565"),
                 "hidden": (nbt.BYTE, 1)},
            ])),
        })
        lista = servidores.cerrar_sesion(self.juego)
        self.assertEqual([s["nombre"] for s in lista], ["focuscraft", "Nuevo"])
        datos = nbt.leer_archivo(self.juego / "servers.dat")
        self.assertEqual([s["name"] for s in datos["servers"]],
                         ["focuscraft", "Nuevo"])
        self.assertFalse((self.juego / "servidores.lanzamiento.json").exists())

    def test_no_revive_el_servidor_que_se_quito_mientras_jugaba(self):
        servidores.agregar(self.juego, "focuscraft", "localhost")
        servidores.agregar(self.juego, "Focus", "cried-opening.tun.ply.gg")
        servidores.preparar_lanzamiento(self.juego, "localhost")
        # el jugador quita "Focus" desde el launcher con la partida abierta
        self.assertTrue(servidores.borrar(self.juego, "cried-opening.tun.ply.gg"))
        # el juego guarda su lista vieja con los dos
        nbt.escribir_archivo(self.juego / "servers.dat", {
            "servers": (nbt.LIST, (nbt.COMPOUND, [
                {"name": (nbt.STRING, "focuscraft"),
                 "ip": (nbt.STRING, "localhost")},
                {"name": (nbt.STRING, "Focus"),
                 "ip": (nbt.STRING, "cried-opening.tun.ply.gg")},
            ])),
        })
        lista = servidores.cerrar_sesion(self.juego)
        self.assertEqual([s["nombre"] for s in lista], ["focuscraft"])
        datos = nbt.leer_archivo(self.juego / "servers.dat")
        self.assertEqual([s["name"] for s in datos["servers"]], ["focuscraft"])

    def test_quickplay_usa_la_ip_exacta_guardada(self):
        servidores.agregar(self.juego, "focuscraft", "localhost")
        servidores.agregar(self.juego, "Dioses", "mc.diosesmc.net:25565")
        self.assertEqual(servidores.preparar_lanzamiento(self.juego, "localhost"),
                         "localhost")
        self.assertEqual(
            servidores.preparar_lanzamiento(self.juego, "mc.diosesmc.net"),
            "mc.diosesmc.net:25565")
        self.assertEqual(
            servidores.preparar_lanzamiento(self.juego, "otro.ejemplo.net"),
            "otro.ejemplo.net")
        datos = nbt.leer_archivo(self.juego / "servers.dat")
        self.assertEqual([s["ip"] for s in datos["servers"]],
                         ["localhost", "mc.diosesmc.net:25565"])


class PruebaInstancias(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.instancias = Instancias(Path(self.temporal.name))

    def tearDown(self):
        self.temporal.cleanup()

    def test_crear_y_obtener(self):
        nueva = self.instancias.crear("Con shaders", "26.3")
        self.assertEqual(nueva["nombre"], "Con shaders")
        self.assertEqual(nueva["destino"]["tipo"], "menu")

    def test_ids_unicos(self):
        uno = self.instancias.crear("Igual", "26.3")
        otro = self.instancias.crear("Igual", "26.4")
        self.assertNotEqual(uno["id"], otro["id"])

    def test_destino_valido(self):
        nueva = self.instancias.crear("Prueba", "26.3")
        self.instancias.ajustar(nueva["id"], {"destino": {"tipo": "servidor",
                                                          "valor": "mc.diosesmc.net:25565"}})
        self.assertEqual(self.instancias.obtener(nueva["id"])["destino"]["tipo"], "servidor")
        self.assertEqual(self.instancias.obtener(nueva["id"])["destino"]["valor"],
                         "mc.diosesmc.net:25565")

    def test_destino_servidor_no_pierde_los_dos_puntos(self):
        # el bug: el limpiador de nombres convertia 'host:25565' en 'host25565'
        nueva = self.instancias.crear("Pro", "1.21.11")
        self.instancias.ajustar(nueva["id"], {"destino": {"tipo": "servidor",
                                                          "valor": "diosesmc.net:25565"}})
        self.assertEqual(self.instancias.obtener(nueva["id"])["destino"]["valor"],
                         "diosesmc.net:25565")

    def test_destino_servidor_sin_puerto_se_conserva(self):
        # sin puerto, Minecraft consulta el SRV; no hay que agregarle :25565
        nueva = self.instancias.crear("Dioses", "1.21.11")
        self.instancias.ajustar(nueva["id"], {"destino": {"tipo": "servidor",
                                                          "valor": "diosesmc.net"}})
        self.assertEqual(self.instancias.obtener(nueva["id"])["destino"]["valor"],
                         "diosesmc.net")

    def test_repara_destino_viejo_al_cargar(self):
        ruta = Path(self.temporal.name) / "instancias.json"
        ruta.write_text(json.dumps({
            "ajustes": {"jugador": "Jugador", "ultima": "pro"},
            "instancias": {"pro": {
                "nombre": "Pro", "version": "1.21.11", "ram": 2048,
                "ancho": 1280, "alto": 720, "creada": 1,
                "destino": {"tipo": "servidor", "valor": "diosesmc.net25565"},
                "nota": "",
            }},
        }), encoding="utf-8")
        store = Instancias(Path(self.temporal.name))
        self.assertEqual(store.obtener("pro")["destino"]["valor"],
                         "diosesmc.net:25565")

    def test_destino_invalido_se_ignora(self):
        nueva = self.instancias.crear("Prueba", "26.3")
        self.instancias.ajustar(nueva["id"], {"destino": {"tipo": "asalto", "valor": "x"}})
        self.assertEqual(self.instancias.obtener(nueva["id"])["destino"]["tipo"], "menu")

    def test_ram_se_recorta(self):
        nueva = self.instancias.crear("Ram", "26.3")
        self.instancias.ajustar(nueva["id"], {"ram": 99999})
        self.assertEqual(self.instancias.obtener(nueva["id"])["ram"], 32768)

    def test_ajustes_jugador(self):
        self.instancias.cambiar_ajustes({"jugador": "VegettaFan"})
        self.assertEqual(self.instancias.ajustes["jugador"], "VegettaFan")

    def test_borrar_mueve_la_carpeta(self):
        nueva = self.instancias.crear("Temporal", "26.3")
        carpeta = Path(nueva["carpeta"])
        (carpeta / "archivo.txt").write_text("hola", encoding="utf-8")
        self.instancias.borrar(nueva["id"])
        self.assertFalse(carpeta.exists())
        self.assertTrue(any((Path(self.temporal.name) / "papelera").iterdir()))


if __name__ == "__main__":
    unittest.main()
