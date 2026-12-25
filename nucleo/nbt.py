"""NBT: el formato binario de Minecraft, solo lo necesario.

Minecraft guarda el nombre de un mundo, la lista de servidores y las partidas
en archivos NBT comprimidos con gzip. Sin leerlos, un launcher no puede mostrar
nada real: tendria que abrir el juego para saber que mundos existen.

Implementa lectura y escritura de los doce tipos de etiqueta. Se usa para
level.dat (lectura) y servers.dat (lectura y escritura).
"""

from __future__ import annotations

import gzip
import struct
from pathlib import Path

FIN = 0x00
BYTE = 0x01
SHORT = 0x02
INT = 0x03
LONG = 0x04
FLOAT = 0x05
DOUBLE = 0x06
BYTE_ARRAY = 0x07
STRING = 0x08
LIST = 0x09
COMPOUND = 0x0A
INT_ARRAY = 0x0B
LONG_ARRAY = 0x0C

MAX_PROFUNDIDAD = 128
MAX_ELEMENTOS = 1_000_000


# --------------------------------------------------------------------------
# lectura
# --------------------------------------------------------------------------
class Lector:
    def __init__(self, crudo: bytes):
        self.crudo = crudo
        self.pos = 0

    def _tomar(self, cuantos: int) -> bytes:
        if cuantos < 0 or self.pos + cuantos > len(self.crudo):
            raise ValueError("NBT truncado o longitud invalida")
        trozo = self.crudo[self.pos:self.pos + cuantos]
        self.pos += cuantos
        return trozo

    def _numero(self, formato: str):
        tam = struct.calcsize(formato)
        return struct.unpack(formato, self._tomar(tam))[0]

    def _cantidad(self) -> int:
        cuantos = self._numero(">i")
        if cuantos < 0 or cuantos > MAX_ELEMENTOS:
            raise ValueError(f"longitud NBT invalida: {cuantos}")
        return cuantos

    def _texto(self) -> str:
        largo = self._numero(">H")
        return self._tomar(largo).decode("utf-8", "replace")

    def etiqueta(self, tipo: int, profundidad: int = 0):
        if profundidad > MAX_PROFUNDIDAD:
            raise ValueError("NBT demasiado anidado")
        if tipo == BYTE:
            return self._numero(">b")
        if tipo == SHORT:
            return self._numero(">h")
        if tipo == INT:
            return self._numero(">i")
        if tipo == LONG:
            return self._numero(">q")
        if tipo == FLOAT:
            return self._numero(">f")
        if tipo == DOUBLE:
            return self._numero(">d")
        if tipo == BYTE_ARRAY:
            return self._tomar(self._cantidad())
        if tipo == STRING:
            return self._texto()
        if tipo == LIST:
            dentro = self._numero(">b")
            cuantos = self._cantidad()
            return [self.etiqueta(dentro, profundidad + 1) for _ in range(cuantos)]
        if tipo == COMPOUND:
            salida = {}
            while True:
                clase = self._numero(">b")
                if clase == FIN:
                    return salida
                nombre = self._texto()
                salida[nombre] = self.etiqueta(clase, profundidad + 1)
        if tipo == INT_ARRAY:
            cuantos = self._cantidad()
            return list(struct.unpack(f">{cuantos}i", self._tomar(4 * cuantos)))
        if tipo == LONG_ARRAY:
            cuantos = self._cantidad()
            return list(struct.unpack(f">{cuantos}q", self._tomar(8 * cuantos)))
        raise ValueError(f"tipo NBT desconocido: {tipo}")


def leer(crudo: bytes) -> dict:
    """Lee un NBT comprimido o crudo y devuelve el compuesto raiz."""
    if crudo[:2] == b"\x1f\x8b":
        crudo = gzip.decompress(crudo)
    lector = Lector(crudo)
    tipo = lector._numero(">b")
    if tipo != COMPOUND:
        raise ValueError("la raiz no es un compuesto")
    lector._texto()  # nombre de la raiz, casi siempre vacio
    return lector.etiqueta(COMPOUND)


def leer_archivo(ruta: Path) -> dict:
    return leer(Path(ruta).read_bytes())


# --------------------------------------------------------------------------
# escritura
# --------------------------------------------------------------------------
def _texto(valor: str) -> bytes:
    crudo = valor.encode("utf-8")
    return struct.pack(">H", len(crudo)) + crudo


def _cuerpo(tipo: int, valor) -> bytes:
    if tipo == BYTE:
        return struct.pack(">b", valor)
    if tipo == SHORT:
        return struct.pack(">h", valor)
    if tipo == INT:
        return struct.pack(">i", valor)
    if tipo == LONG:
        return struct.pack(">q", valor)
    if tipo == FLOAT:
        return struct.pack(">f", valor)
    if tipo == DOUBLE:
        return struct.pack(">d", valor)
    if tipo == STRING:
        return _texto(valor)
    if tipo == BYTE_ARRAY:
        return struct.pack(">i", len(valor)) + valor
    if tipo == INT_ARRAY:
        return struct.pack(">i", len(valor)) + struct.pack(f">{len(valor)}i", *valor)
    if tipo == LONG_ARRAY:
        return struct.pack(">i", len(valor)) + struct.pack(f">{len(valor)}q", *valor)
    if tipo == COMPOUND:
        trozos = bytearray()
        for clave, (clase, contenido) in valor.items():
            trozos += struct.pack(">b", clase) + _texto(clave) + _cuerpo(clase, contenido)
        return bytes(trozos) + b"\x00"
    if tipo == LIST:
        clase, items = valor
        trozos = bytearray(struct.pack(">b", clase) + struct.pack(">i", len(items)))
        for item in items:
            trozos += _cuerpo(clase, item)
        return bytes(trozos)
    raise ValueError(f"no escribo el tipo {tipo}")


def compuesto(datos: dict) -> bytes:
    """Convierte un dict de tuplas (tipo, valor) en un NBT sin comprimir."""
    return b"\x0a\x00\x00" + _cuerpo(COMPOUND, datos)


def escribir_archivo(ruta: Path, datos: dict) -> None:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    crudo = gzip.compress(compuesto(datos), 9)
    temporal = ruta.with_suffix(ruta.suffix + ".tmp")
    temporal.write_bytes(crudo)
    temporal.replace(ruta)
