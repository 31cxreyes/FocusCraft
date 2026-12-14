"""Estado vivo: latido del servidor y procesos del juego.

El latido es un Server List Ping de verdad (handshake + status), no un ping de
red cualquiera. Asi la interfaz puede mostrar version, protocolo y jugadores
reales del servidor.
"""

from __future__ import annotations

import json
import socket
import struct
import subprocess
import time

PROTOCOLO_POR_DEFECTO = 777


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


def _leer_varint(sock: socket.socket) -> int:
    valor = 0
    for paso in range(5):
        byte = sock.recv(1)
        if not byte:
            raise ConnectionError("conexion cortada")
        valor |= (byte[0] & 0x7F) << (7 * paso)
        if not byte[0] & 0x80:
            return valor
    raise ValueError("varint demasiado largo")


def _leer_exacto(sock: socket.socket, cuantos: int) -> bytes:
    trozos = bytearray()
    while len(trozos) < cuantos:
        parte = sock.recv(cuantos - len(trozos))
        if not parte:
            raise ConnectionError("conexion cortada")
        trozos += parte
    return bytes(trozos)


def _texto(valor: str) -> bytes:
    crudo = valor.encode("utf-8")
    return _varint(len(crudo)) + crudo


def latido(host: str, puerto: int = 25565, protocolo: int = PROTOCOLO_POR_DEFECTO,
           limite: float = 4.0) -> dict:
    """Devuelve estado del servidor. Si algo falla, devuelve online=False."""
    inicio = time.perf_counter()
    try:
        with socket.create_connection((host, puerto), timeout=limite) as sock:
            sock.settimeout(limite)

            # handshake -> estado de lista
            cuerpo = (
                _varint(0x00)
                + _varint(protocolo)
                + _texto(host)
                + struct.pack(">H", puerto)
                + _varint(0x01)
            )
            sock.sendall(_varint(len(cuerpo)) + cuerpo)
            sock.sendall(_varint(1) + _varint(0x00))

            _leer_varint(sock)          # longitud del paquete
            _leer_varint(sock)          # id del paquete
            largo = _leer_varint(sock)
            datos = json.loads(_leer_exacto(sock, largo).decode("utf-8", "replace"))

        version = datos.get("version", {})
        jugadores = datos.get("players", {})
        return {
            "online": True,
            "ms": int((time.perf_counter() - inicio) * 1000),
            "version": version.get("name", ""),
            "protocolo": version.get("protocol", 0),
            "jugadores": jugadores.get("online", 0),
            "maximo": jugadores.get("max", 0),
            "descripcion": _plano(datos.get("description", "")),
        }
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as fallo:
        return {
            "online": False,
            "ms": int((time.perf_counter() - inicio) * 1000),
            "error": type(fallo).__name__,
        }


def _plano(descripcion) -> str:
    """El motd viene como texto o como arbol de componentes; lo dejamos plano."""
    if isinstance(descripcion, str):
        return descripcion
    if isinstance(descripcion, dict):
        partes = [descripcion.get("text", "")]
        for extra in descripcion.get("extra", []):
            partes.append(_plano(extra))
        return "".join(partes)
    if isinstance(descripcion, list):
        return "".join(_plano(x) for x in descripcion)
    return ""


class Procesos:
    """Recuerda que perfiles estan corriendo y con que PID."""

    def __init__(self) -> None:
        self.vivos: dict[str, subprocess.Popen] = {}

    def guardar(self, ident: str, proceso: subprocess.Popen) -> None:
        self.vivos[ident] = proceso

    def estado(self, ident: str) -> dict:
        proceso = self.vivos.get(ident)
        if proceso is None:
            return {"corriendo": False}
        codigo = proceso.poll()
        if codigo is not None:
            del self.vivos[ident]
            return {"corriendo": False, "codigo": codigo}
        return {"corriendo": True, "pid": proceso.pid, "desde": proceso.pid}

    def matar(self, ident: str) -> bool:
        proceso = self.vivos.get(ident)
        if proceso is None or proceso.poll() is not None:
            return False
        proceso.terminate()
        return True
