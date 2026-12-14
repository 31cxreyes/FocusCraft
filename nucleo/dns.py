"""SRV minimo: Minecraft pregunta por _minecraft._tcp.<host> antes de conectar.

Cuando la gente guarda solo 'diosesmc.net', el juego consulta ese registro y
termina en 'mc.diosesmc.net:25565'. Si el launcher pinguea el host pelado sin
mirar el SRV, dice 'sin respuesta' aunque el servidor este arriba. Esto lo
arregla sin dependencias: consulta DNS por UDP y cachea el resultado.
"""

from __future__ import annotations

import ipaddress
import random
import socket
import struct
import time

RESOLVEDORES = ("1.1.1.1", "8.8.8.8", "9.9.9.9")
TTL_MIN, TTL_MAX = 60, 900
TIPO_SRV, CLASE_IN = 33, 1

_cache: dict[str, tuple[float, tuple[str, int] | None]] = {}


def _etiquetas(nombre: str) -> bytes:
    salida = bytearray()
    for parte in nombre.rstrip(".").split("."):
        if not parte:
            raise ValueError("nombre vacio")
        try:
            crudo = parte.encode("idna") if any(ord(c) > 127 for c in parte) else parte.encode("ascii")
        except UnicodeError as fallo:
            raise ValueError("nombre invalido") from fallo
        if len(crudo) > 63:
            raise ValueError("etiqueta demasiado larga")
        salida.append(len(crudo))
        salida += crudo
    salida.append(0)
    return bytes(salida)


def _consulta(nombre: str, ident: int) -> bytes:
    cabecera = struct.pack(">HHHHHH", ident, 0x0100, 1, 0, 0, 0)
    return cabecera + _etiquetas(nombre) + struct.pack(">HH", TIPO_SRV, CLASE_IN)


def _nombre(crudo: bytes, pos: int) -> tuple[str, int]:
    """Lee un nombre DNS (admite punteros de compresion). Devuelve texto y fin."""
    partes: list[str] = []
    fin: int | None = None
    saltos = 0
    while True:
        if pos >= len(crudo):
            raise ValueError("nombre truncado")
        largo = crudo[pos]
        if largo == 0:
            pos += 1
            if fin is None:
                fin = pos
            break
        if (largo & 0xC0) == 0xC0:
            if pos + 1 >= len(crudo):
                raise ValueError("puntero truncado")
            if fin is None:
                fin = pos + 2
            pos = ((largo & 0x3F) << 8) | crudo[pos + 1]
            saltos += 1
            if saltos > 16:
                raise ValueError("puntero circular")
            continue
        pos += 1
        partes.append(crudo[pos:pos + largo].decode("ascii", "replace"))
        pos += largo
    return ".".join(partes), fin if fin is not None else pos


def _registros(crudo: bytes) -> list[tuple[int, int, int, str]]:
    """Devuelve (prioridad, peso, puerto, destino) de cada SRV de la respuesta."""
    if len(crudo) < 12:
        raise ValueError("respuesta corta")
    _, banderas, preguntas, respuestas, _, _ = struct.unpack(">HHHHHH", crudo[:12])
    if banderas & 0x000F:
        raise ValueError("dns rcode")
    pos = 12
    for _ in range(preguntas):
        _, pos = _nombre(crudo, pos)
        pos += 4

    salida = []
    for _ in range(respuestas):
        _, pos = _nombre(crudo, pos)
        if pos + 10 > len(crudo):
            raise ValueError("registro truncado")
        tipo, _, _, largo = struct.unpack(">HHIH", crudo[pos:pos + 10])
        pos += 10
        datos = pos
        if tipo == TIPO_SRV and largo >= 7:
            prioridad, peso, puerto = struct.unpack(">HHH", crudo[datos:datos + 6])
            destino, _ = _nombre(crudo, datos + 6)
            destino = destino.rstrip(".")
            if destino and puerto:
                salida.append((prioridad, peso, puerto, destino))
        pos += largo
        if pos > len(crudo):
            raise ValueError("registro truncado")
    salida.sort(key=lambda r: (r[0], -r[1]))
    return salida


def srv(host: str, limite: float = 1.6) -> tuple[str, int] | None:
    """Destino real de un host de Minecraft, o None si no hay registro SRV."""
    host = (host or "").strip().rstrip(".").lower()
    if not host:
        return None
    try:
        ipaddress.ip_address(host)
        return None                     # una IP no tiene SRV
    except ValueError:
        pass

    ahora = time.time()
    guardado = _cache.get(host)
    if guardado and ahora < guardado[0]:
        return guardado[1]

    nombre = f"_minecraft._tcp.{host}"
    resultado: tuple[str, int] | None = None
    for servidor in RESOLVEDORES:
        try:
            ident = random.randint(0, 0xFFFF)
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                udp.settimeout(limite)
                udp.sendto(_consulta(nombre, ident), (servidor, 53))
                crudo, _ = udp.recvfrom(2048)
            if len(crudo) < 12 or struct.unpack(">H", crudo[:2])[0] != ident:
                continue
            registros = _registros(crudo)
            if registros:
                _, _, puerto, destino = registros[0]
                resultado = (destino, puerto)
                break
        except (OSError, ValueError):
            continue

    _cache[host] = (ahora + (TTL_MIN if resultado else TTL_MIN), resultado)
    return resultado


def olvidar(host: str | None = None) -> None:
    if host is None:
        _cache.clear()
    else:
        _cache.pop((host or "").strip().rstrip(".").lower(), None)
