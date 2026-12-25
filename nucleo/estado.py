"""Estado vivo: latido del servidor y procesos del juego.

El latido es un Server List Ping de verdad (handshake + status), no un ping de
red cualquiera. Asi la interfaz puede mostrar version, protocolo y jugadores
reales del servidor.
"""

from __future__ import annotations

import hashlib
import json
import os
import socket
import struct
import subprocess
import threading
import time
import zlib

from . import dns

PROTOCOLO_POR_DEFECTO = 777
TTL_MODO = 600

_modos: dict[tuple[str, int], tuple[float, dict]] = {}
_reescritas: dict[str, tuple[float, tuple[str, int, bool]]] = {}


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


def partir(direccion: str) -> tuple[str, int | None]:
    """'host' -> (host, None); 'host:puerto' -> (host, puerto)."""
    texto = (direccion or "").strip()
    if texto.startswith("["):                      # [::1]:25565
        host, _, resto = texto[1:].partition("]")
        if resto.startswith(":") and resto[1:].isdigit():
            return host, int(resto[1:])
        return host, None
    if texto.count(":") == 1:
        host, _, puerto = texto.partition(":")
        if puerto.isdigit() and host:
            return host, int(puerto)
    return texto, None


def resolver(direccion: str) -> tuple[str, int, bool]:
    """Host, puerto y si hubo SRV. Sin puerto explicito manda el SRV."""
    host, puerto = partir(direccion)
    if not host:
        raise ValueError("direccion vacia")
    if puerto is not None:
        return host, puerto, False

    guardado = _reescritas.get(host.lower())
    if guardado and time.time() < guardado[0]:
        return guardado[1]

    registro = dns.srv(host)
    salida = (registro[0], registro[1], True) if registro else (host, 25565, False)
    _reescritas[host.lower()] = (time.time() + 300, salida)
    return salida


def latido(direccion: str, protocolo: int = PROTOCOLO_POR_DEFECTO,
           limite: float = 4.0) -> dict:
    """Estado del servidor. Si algo falla, devuelve online=False."""
    inicio = time.perf_counter()
    try:
        host, puerto, via_srv = resolver(direccion)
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
            "srv": via_srv,
        }
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as fallo:
        return {
            "online": False,
            "ms": int((time.perf_counter() - inicio) * 1000),
            "error": type(fallo).__name__,
        }


# --------------------------------------------------------------------------
# modalidad: el servidor pide cuenta o deja entrar sin ella
# --------------------------------------------------------------------------
def _uuid_libre(nombre: str) -> bytes:
    """El mismo UUID que calcula el cliente sin sesion (v3 sobre OfflinePlayer)."""
    crudo = bytearray(hashlib.md5(("OfflinePlayer:" + nombre).encode("utf-8")).digest())
    crudo[6] = (crudo[6] & 0x0F) | 0x30
    crudo[8] = (crudo[8] & 0x3F) | 0x80
    return bytes(crudo)


def _inicio_sesion(protocolo: int, nombre: str = "FocusCraft") -> bytes:
    """Login Start con el nombre real del jugador. Cada version agrega campos."""
    nombre = (nombre or "FocusCraft")[:16]
    cuerpo = _varint(0x00) + _texto(nombre)
    if protocolo >= 761:
        cuerpo += _uuid_libre(nombre)
    elif protocolo >= 759:
        cuerpo += b"\x00\x00"               # sin firma, sin uuid
    return _varint(len(cuerpo)) + cuerpo


def _varint_bytes(datos: bytes, pos: int = 0) -> tuple[int, int]:
    valor = 0
    for paso in range(5):
        if pos >= len(datos):
            raise ValueError("varint cortado")
        byte = datos[pos]
        pos += 1
        valor |= (byte & 0x7F) << (7 * paso)
        if not byte & 0x80:
            return valor, pos
    raise ValueError("varint demasiado largo")


def _paquete(sock: socket.socket) -> bytes:
    return _leer_exacto(sock, _leer_varint(sock))


def _texto_de(datos: bytes, pos: int) -> str:
    largo, pos = _varint_bytes(datos, pos)
    return datos[pos:pos + largo].decode("utf-8", "replace")


def modalidad(direccion: str, protocolo: int = PROTOCOLO_POR_DEFECTO,
              limite: float = 4.0, nombre: str = "Jugador",
              forzar: bool = False) -> dict:
    """Entra al estado de login y mira que responde el servidor.

    Encryption Request  -> exige cuenta con sesion para ese nombre.
    Login Success       -> acepta el nombre tal cual (sin sesion).

    Algunos servidores mixtos alternan entre las dos respuestas, asi que el
    resultado es una pista fuerte, no una garantia: se puede reintentar.
    """
    nombre = (nombre or "Jugador")[:16]
    llave = ((direccion or "").strip().lower(), protocolo, nombre.lower())
    ahora = time.time()
    if not forzar:
        guardado = _modos.get(llave)
        if guardado and ahora < guardado[0]:
            return guardado[1]

    inicio = time.perf_counter()
    salida: dict
    try:
        host, puerto, via_srv = resolver(direccion)
        with socket.create_connection((host, puerto), timeout=limite) as sock:
            sock.settimeout(limite)
            cuerpo = (
                _varint(0x00)
                + _varint(protocolo)
                + _texto(host)
                + struct.pack(">H", puerto)
                + _varint(0x02)             # estado: login
            )
            sock.sendall(_varint(len(cuerpo)) + cuerpo)
            sock.sendall(_inicio_sesion(protocolo, nombre))

            comprimido = False
            modo, motivo = "desconocido", ""
            for _ in range(6):
                datos = _paquete(sock)
                if comprimido:
                    descomprimido, pos = _varint_bytes(datos)
                    datos = datos[pos:] if not descomprimido else zlib.decompress(datos[pos:])
                ident, pos = _varint_bytes(datos)

                if ident == 0x01:
                    modo = "premium"
                    break
                if ident == 0x02:
                    modo = "libre"
                    break
                if ident == 0x03:
                    comprimido = True
                    continue
                if ident == 0x00:
                    motivo = _plano_texto(_texto_de(datos, pos))
                    break

        salida = {
            "modo": modo,
            "motivo": motivo,
            "host": host,
            "puerto": puerto,
            "srv": via_srv,
            "nombre": nombre,
            "ms": int((time.perf_counter() - inicio) * 1000),
        }
    except (OSError, ValueError, zlib.error) as fallo:
        salida = {
            "modo": "desconocido",
            "motivo": type(fallo).__name__,
            "ms": int((time.perf_counter() - inicio) * 1000),
        }

    _modos[llave] = (time.time() + TTL_MODO, salida)
    return salida


def nombre_libre(direccion: str, base: str, protocolo: int = PROTOCOLO_POR_DEFECTO,
                 limite: float = 4.0, intentos: int = 6) -> dict:
    """Busca un nombre que el servidor acepte sin sesion.

    Prueba base+numero dos veces: hay servidores que contestan distinto en
    conexiones seguidas, y un solo intento deja nombres buenos por fuera.
    """
    base = (base or "Jugador")[:16].strip() or "Jugador"
    probados: list[str] = []
    for pasada in range(2):
        for numero in range(1, intentos + 1):
            nombre = f"{base[:13]}{numero}"[:16]
            if nombre not in probados:
                probados.append(nombre)
            salida = modalidad(direccion, protocolo, limite, nombre,
                               forzar=pasada > 0)
            if salida["modo"] == "libre":
                return {**salida, "nombre": nombre, "probados": probados}
        time.sleep(0.4)
    return {"modo": "premium", "nombre": "", "probados": probados,
            "motivo": "no hay nombre libre"}


def _plano_texto(texto: str) -> str:
    """El motivo de desconexion llega como JSON con componentes."""
    try:
        return _plano(json.loads(texto))
    except (json.JSONDecodeError, TypeError):
        return texto


def olvidar(direccion: str = "") -> None:
    """Tira la cache de modalidad (y del SRV si no se pide nada concreto)."""
    if direccion:
        for llave in [k for k in _modos if k[0] == direccion.strip().lower()]:
            del _modos[llave]
        _reescritas.pop(direccion.strip().lower(), None)
        dns.olvidar(direccion)
    else:
        _modos.clear()
        _reescritas.clear()
        dns.olvidar()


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
    """Recuerda que instancias estan corriendo y con que PID.

    `reservar` aparta el nombre antes de que el hilo de arranque tenga el
    proceso: asi dos clics seguidos en Jugar no lanzan dos juegos.
    """

    def __init__(self) -> None:
        self.vivos: dict[str, subprocess.Popen] = {}
        self.reservados: set[str] = set()
        self.cerrojo = threading.Lock()

    def reservar(self, ident: str) -> bool:
        with self.cerrojo:
            if ident in self.reservados:
                return False
            proceso = self.vivos.get(ident)
            if proceso is not None and proceso.poll() is None:
                return False
            self.reservados.add(ident)
            return True

    def liberar(self, ident: str) -> None:
        with self.cerrojo:
            self.reservados.discard(ident)

    def guardar(self, ident: str, proceso: subprocess.Popen) -> None:
        with self.cerrojo:
            self.vivos[ident] = proceso
            self.reservados.discard(ident)

    def estado(self, ident: str) -> dict:
        with self.cerrojo:
            proceso = self.vivos.get(ident)
            reservado = ident in self.reservados
        if proceso is None:
            if reservado:
                return {"corriendo": True, "arrancando": True}
            return {"corriendo": False}
        codigo = proceso.poll()
        if codigo is not None:
            with self.cerrojo:
                if self.vivos.get(ident) is proceso:
                    del self.vivos[ident]
            return {"corriendo": False, "codigo": codigo}
        return {"corriendo": True, "pid": proceso.pid, "desde": proceso.pid}

    def matar(self, ident: str, espera: float = 6.0) -> bool:
        """Pide cerrar el juego como si el jugador cerrara la ventana.

        En Windows `terminate()` es un asesinato seco; primero se manda
        taskkill sin /F (WM_CLOSE) y solo si no sale en `espera` segundos se
        fuerza. Asi el mundo alcanza a guardarse.
        """
        with self.cerrojo:
            proceso = self.vivos.get(ident)
        if proceso is None or proceso.poll() is not None:
            return False
        if os.name == "nt":
            try:
                subprocess.run(["taskkill", "/PID", str(proceso.pid)],
                               capture_output=True, timeout=8,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except (OSError, subprocess.SubprocessError):
                pass
        else:
            try:
                proceso.terminate()
            except OSError:
                pass
        try:
            proceso.wait(timeout=max(0.1, espera))
            return True
        except subprocess.TimeoutExpired:
            pass
        try:
            proceso.kill()
        except OSError:
            return False
        return True
