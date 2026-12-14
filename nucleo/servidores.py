"""Servidores del jugador: la lista que Minecraft guarda en servers.dat.

Ese archivo es NBT comprimido o crudo. Se lee para mostrar la lista real dentro
del launcher y se escribe cuando el jugador agrega uno nuevo, sin abrir el juego.

Las direcciones se guardan como 'host' o 'host:puerto'. La funcion normalizar()
tambien arregla el error tipico de pegar 'host25565' sin los dos puntos.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import nbt

ARCHIVO = "servers.dat"
PUERTO = 25565

_ETIQUETA = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_HOST_UNIDO = re.compile(r"^([A-Za-z0-9.-]+\.[A-Za-z]{2,})(\d{1,5})$")


def _validar_host(host: str) -> None:
    if not host or len(host) > 253:
        raise ValueError("direccion de servidor invalida")
    if host.startswith(".") or host.endswith(".") or ".." in host:
        raise ValueError("direccion de servidor invalida")
    for etiqueta in host.split("."):
        if not _ETIQUETA.match(etiqueta):
            raise ValueError("direccion de servidor invalida")


def normalizar(direccion: str) -> str:
    """Devuelve 'host:puerto' y corrige lo que suele escribir la gente.

    Acepta 'mc.ejemplo.net', 'mc.ejemplo.net:25565', 'mc.ejemplo.net25565'
    (sin los dos puntos) y 'https://mc.ejemplo.net:25565/'.
    """
    texto = "".join(str(direccion).split())
    if not texto:
        raise ValueError("direccion vacia")
    if "://" in texto:
        texto = texto.split("://", 1)[1]
    if "@" in texto:
        texto = texto.rsplit("@", 1)[1]
    texto = texto.split("/", 1)[0]
    if not texto:
        raise ValueError("direccion vacia")

    # 'mc.ejemplo.net25565' -> 'mc.ejemplo.net:25565'
    if ":" not in texto:
        unido = _HOST_UNIDO.match(texto)
        if unido:
            puerto = int(unido.group(2))
            if not 1 <= puerto <= 65535:
                raise ValueError("puerto invalido")
            texto = f"{unido.group(1)}:{puerto}"

    # Un host sin puerto se guarda tal cual: Minecraft consulta el SRV
    # (_minecraft._tcp.host) y, si se le pone ':25565', ese registro se salta.
    if ":" not in texto:
        host = texto.rstrip(".")
        if not host:
            raise ValueError("falta el host")
        try:
            host = host.encode("idna").decode("ascii")
        except UnicodeError as fallo:
            raise ValueError("direccion de servidor invalida") from fallo
        _validar_host(host)
        return host

    host, _, puerto_texto = texto.rpartition(":")
    host = host.strip().rstrip(".")
    if not host:
        raise ValueError("falta el host")
    if not puerto_texto.isdigit():
        raise ValueError("puerto invalido")
    puerto = int(puerto_texto)
    if not 1 <= puerto <= 65535:
        raise ValueError("puerto invalido")

    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError as fallo:
        raise ValueError("direccion de servidor invalida") from fallo
    _validar_host(host)
    return f"{host}:{puerto}"


def _clave(direccion: str) -> str:
    """'host' y 'host:25565' cuentan como el mismo servidor para comparar."""
    limpia = normalizar(direccion)
    if ":" in limpia:
        host, _, puerto = limpia.rpartition(":")
    else:
        host, puerto = limpia, str(PUERTO)
    return f"{host.lower()}:{puerto}"


def _misma(uno: str, otro: str) -> bool:
    try:
        return _clave(uno) == _clave(otro)
    except ValueError:
        return uno.strip().lower() == otro.strip().lower()


def leer(juego: Path, reparar: bool = False) -> list[dict]:
    archivo = Path(juego) / ARCHIVO
    if not archivo.exists():
        return []

    try:
        datos = nbt.leer_archivo(archivo)
    except (ValueError, OSError, EOFError):
        return []

    crudos = datos.get("servers", [])
    if not isinstance(crudos, list):
        return []

    salida = []
    cambios = False
    for servidor in crudos:
        if not isinstance(servidor, dict):
            continue
        ip = str(servidor.get("ip", ""))
        if reparar:
            try:
                limpia = normalizar(ip)
            except ValueError:
                limpia = ip
            if limpia != ip:
                ip = limpia
                cambios = True

        icono = servidor.get("icon")
        salida.append({
            "nombre": str(servidor.get("name", "")),
            "ip": ip,
            "icono": bool(icono),
            "icono_datos": icono if isinstance(icono, str) else None,
            "oculto": bool(servidor.get("hidden", 0)),
            "acepta_texturas": servidor.get("acceptTextures"),
        })

    if reparar and cambios:
        _escribir(juego, salida)
    return salida


def _escribir(juego: Path, servidores: list[dict]) -> None:
    items = []
    for servidor in servidores:
        campos = {
            "name": (nbt.STRING, servidor["nombre"]),
            "ip": (nbt.STRING, servidor["ip"]),
        }
        if servidor.get("icono_datos"):
            campos["icon"] = (nbt.STRING, str(servidor["icono_datos"]))
        if servidor.get("oculto"):
            campos["hidden"] = (nbt.BYTE, 1)
        if servidor.get("acepta_texturas") is not None:
            campos["acceptTextures"] = (nbt.BYTE, 1 if servidor["acepta_texturas"] else 0)
        items.append(campos)

    datos = {"servers": (nbt.LIST, (nbt.COMPOUND, items))}
    nbt.escribir_archivo(Path(juego) / ARCHIVO, datos)


def agregar(juego: Path, nombre: str, direccion: str) -> dict:
    limpia = normalizar(direccion)
    servidores = leer(juego, reparar=True)
    if any(_misma(s["ip"], limpia) for s in servidores):
        raise ValueError("ese servidor ya esta en la lista")

    servidores.append({
        "nombre": nombre.strip() or limpia,
        "ip": limpia,
        "icono": False,
        "icono_datos": None,
        "oculto": False,
    })
    _escribir(juego, servidores)
    return {"nombre": nombre.strip() or limpia, "ip": limpia}


def borrar(juego: Path, direccion: str) -> bool:
    servidores = leer(juego, reparar=True)
    restantes = [s for s in servidores if not _misma(s["ip"], direccion)]
    if len(restantes) == len(servidores):
        return False
    _escribir(juego, restantes)
    return True


def unir(direccion: str) -> tuple[str, int]:
    """'host' o 'host:puerto' -> ('host', puerto); 25565 si falta."""
    limpia = normalizar(direccion)
    if ":" in limpia:
        host, _, puerto = limpia.rpartition(":")
        return host, int(puerto)
    return limpia, PUERTO
