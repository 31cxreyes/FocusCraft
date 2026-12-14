"""Pruebas de la sonda de modalidad y del resolver SRV (sin salir a internet)."""

from __future__ import annotations

import json
import socket
import struct
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import dns, estado


def _varint(valor: int) -> bytes:
    salida = bytearray()
    while True:
        byte = valor & 0x7F
        valor >>= 7
        if valor:
            salida.append(byte | 0x80)
        else:
            salida.append(byte)
            return bytes(salida)


def _texto(valor: str) -> bytes:
    crudo = valor.encode("utf-8")
    return _varint(len(crudo)) + crudo


def _leer(sock: socket.socket, cuantos: int) -> bytes:
    datos = bytearray()
    while len(datos) < cuantos:
        parte = sock.recv(cuantos - len(datos))
        if not parte:
            raise ConnectionError("cortado")
        datos += parte
    return bytes(datos)


def _leer_varint(sock: socket.socket) -> int:
    valor, paso = 0, 0
    while True:
        byte = _leer(sock, 1)[0]
        valor |= (byte & 0x7F) << (7 * paso)
        paso += 1
        if not byte & 0x80:
            return valor


def _leer_varint_bytes(datos: bytes, pos: int = 0) -> tuple[int, int]:
    valor, paso = 0, 0
    while True:
        byte = datos[pos]
        pos += 1
        valor |= (byte & 0x7F) << (7 * paso)
        paso += 1
        if not byte & 0x80:
            return valor, pos


class ServidorFalso:
    """Acepta una conexion, consume handshake+login y responde lo que se le diga."""

    def __init__(self, respuesta: bytes):
        self.respuesta = respuesta
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.puerto = self.sock.getsockname()[1]
        self.hilo = threading.Thread(target=self._atender, daemon=True)
        self.hilo.start()

    def _atender(self) -> None:
        try:
            cliente, _ = self.sock.accept()
        except OSError:
            return
        with cliente:
            cliente.settimeout(3.0)
            try:
                for _ in range(2):
                    _leer(cliente, _leer_varint(cliente))
                cliente.sendall(self.respuesta)
            except OSError:
                pass

    def cerrar(self) -> None:
        self.sock.close()


class PruebaPartir(unittest.TestCase):
    def test_host_pelado(self):
        self.assertEqual(estado.partir("diosesmc.net"), ("diosesmc.net", None))

    def test_host_con_puerto(self):
        self.assertEqual(estado.partir("mc.diosesmc.net:25566"),
                         ("mc.diosesmc.net", 25566))

    def test_ipv6(self):
        self.assertEqual(estado.partir("[::1]:25565"), ("::1", 25565))
        self.assertEqual(estado.partir("[::1]"), ("::1", None))

    def test_basura_no_revienta(self):
        self.assertEqual(estado.partir("host:abc"), ("host:abc", None))


class PruebaSonda(unittest.TestCase):
    def setUp(self):
        estado.olvidar()

    def test_premium(self):
        falso = ServidorFalso(_varint(3) + _varint(0x01) + b"\x00\x00")
        try:
            salida = estado.modalidad(f"127.0.0.1:{falso.puerto}", 777)
        finally:
            falso.cerrar()
        self.assertEqual(salida["modo"], "premium")

    def test_libre(self):
        cuerpo = _varint(0x02) + bytes(16) + _texto("FocusCraft")
        falso = ServidorFalso(_varint(len(cuerpo)) + cuerpo)
        try:
            salida = estado.modalidad(f"127.0.0.1:{falso.puerto}", 777)
        finally:
            falso.cerrar()
        self.assertEqual(salida["modo"], "libre")

    def test_desconexion_con_motivo(self):
        texto = json.dumps({"text": "You are not whitelisted"})
        cuerpo = _varint(0x00) + _texto(texto)
        falso = ServidorFalso(_varint(len(cuerpo)) + cuerpo)
        try:
            salida = estado.modalidad(f"127.0.0.1:{falso.puerto}", 777)
        finally:
            falso.cerrar()
        self.assertEqual(salida["modo"], "desconocido")
        self.assertIn("whitelist", salida["motivo"])

    def test_sin_servidor(self):
        salida = estado.modalidad("127.0.0.1:1", 777, limite=0.5)
        self.assertEqual(salida["modo"], "desconocido")

    def test_login_start_por_version(self):
        viejo = estado._inicio_sesion(47)
        nuevo = estado._inicio_sesion(767)
        self.assertLess(len(viejo), len(nuevo))
        self.assertTrue(nuevo.endswith(estado._uuid_libre("FocusCraft")))
        otro = estado._inicio_sesion(767, "31cxreyes")
        self.assertTrue(otro.endswith(estado._uuid_libre("31cxreyes")))
        self.assertNotEqual(estado._uuid_libre("uno"), estado._uuid_libre("dos"))


class ServidorPorNombre:
    """Responde como los servidores mixtos: nombre tomado -> pide cuenta."""

    def __init__(self, tomados: set[str]):
        self.tomados = tomados
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.puerto = self.sock.getsockname()[1]
        self.vivo = True
        self.hilo = threading.Thread(target=self._atender, daemon=True)
        self.hilo.start()

    def _atender(self) -> None:
        while self.vivo:
            try:
                cliente, _ = self.sock.accept()
            except OSError:
                return
            with cliente:
                cliente.settimeout(3.0)
                try:
                    _leer(cliente, _leer_varint(cliente))      # handshake
                    datos = _leer(cliente, _leer_varint(cliente))
                    _, pos = _leer_varint_bytes(datos)
                    largo, pos = _leer_varint_bytes(datos, pos)
                    nombre = datos[pos:pos + largo].decode("utf-8", "replace")
                    if nombre in self.tomados:
                        cliente.sendall(_varint(3) + _varint(0x01) + b"\x00\x00")
                    else:
                        cuerpo = _varint(0x02) + bytes(16) + _texto(nombre)
                        cliente.sendall(_varint(len(cuerpo)) + cuerpo)
                except OSError:
                    pass

    def cerrar(self) -> None:
        self.vivo = False
        self.sock.close()


class PruebaNombreLibre(unittest.TestCase):
    def setUp(self):
        estado.olvidar()

    def test_encuentra_sufijo_libre(self):
        tomados = {"31cxreyes"}
        falso = ServidorPorNombre(tomados)
        try:
            salida = estado.nombre_libre(f"127.0.0.1:{falso.puerto}", "31cxreyes", 777)
        finally:
            falso.cerrar()
        self.assertEqual(salida["modo"], "libre")
        self.assertEqual(salida["nombre"], "31cxreyes1")

    def test_sin_nombre_libre(self):
        falso = ServidorPorNombre({"Jugador1", "Jugador2"})
        try:
            salida = estado.nombre_libre(f"127.0.0.1:{falso.puerto}", "Jugador",
                                         777, intentos=2)
        finally:
            falso.cerrar()
        self.assertEqual(salida["nombre"], "")


class PruebaDNS(unittest.TestCase):
    def test_consulta_valida(self):
        crudo = dns._consulta("_minecraft._tcp.ejemplo.net", 0x1234)
        self.assertEqual(len(crudo[:12]), 12)
        self.assertEqual(crudo[:2], b"\x12\x34")
        self.assertEqual(crudo[12], 10)            # largo de "_minecraft"
        self.assertTrue(crudo.endswith(struct.pack(">HH", 33, 1)))

    def test_nombre_con_puntero(self):
        # "mc" + puntero a "ejemplo.net" dentro del mismo mensaje
        crudo = b"\x02mc\xc0\x09" + b"\x00" * 4 + b"\x07ejemplo\x03net\x00"
        nombre, fin = dns._nombre(crudo, 0)
        self.assertEqual(nombre, "mc.ejemplo.net")
        self.assertEqual(fin, 5)

    def test_ip_no_busca_srv(self):
        self.assertIsNone(dns.srv("190.16.4.2"))

    def test_registros_de_respuesta(self):
        consulta = dns._consulta("_minecraft._tcp.x.net", 1)
        destino = b"\x02mc\x01x\x03net\x00"
        respuesta = (
            struct.pack(">HHHHHH", 1, 0x8180, 1, 1, 0, 0)
            + consulta[12:]
            + b"\xc0\x0c"
            + struct.pack(">HHIH", 33, 1, 60, 6 + len(destino))
            + struct.pack(">HHH", 1, 5, 25566)
            + destino
        )
        registros = dns._registros(respuesta)
        self.assertEqual(registros[0][2:], (25566, "mc.x.net"))


if __name__ == "__main__":
    unittest.main()
