"""Servidores del jugador: la lista que Minecraft guarda en servers.dat.

Ese archivo es NBT comprimido. Se lee para mostrar la lista real dentro del
launcher y se escribe cuando el jugador agrega uno nuevo, sin abrir el juego.
"""

from __future__ import annotations

from pathlib import Path

from . import nbt

ARCHIVO = "servers.dat"


def _normalizar(direccion: str) -> str:
    direccion = direccion.strip()
    if not direccion:
        raise ValueError("direccion vacia")
    if ":" not in direccion:
        return f"{direccion}:25565"
    return direccion


def leer(juego: Path) -> list[dict]:
    archivo = Path(juego) / ARCHIVO
    if not archivo.exists():
        return []

    try:
        datos = nbt.leer_archivo(archivo)
    except (ValueError, OSError, EOFError):
        return []

    salida = []
    for servidor in datos.get("servers", []):
        if not isinstance(servidor, dict):
            continue
        salida.append({
            "nombre": str(servidor.get("name", "")),
            "ip": str(servidor.get("ip", "")),
            "icono": bool(servidor.get("icon")),
        })
    return salida


def _escribir(juego: Path, servidores: list[dict]) -> None:
    items = []
    for servidor in servidores:
        campos = {
            "name": (nbt.STRING, servidor["nombre"]),
            "ip": (nbt.STRING, servidor["ip"]),
        }
        if servidor.get("icono_datos"):
            campos["icon"] = (nbt.STRING, servidor["icono_datos"])
        items.append(campos)

    datos = {"servers": (nbt.LIST, (nbt.COMPOUND, items))}
    nbt.escribir_archivo(Path(juego) / ARCHIVO, datos)


def agregar(juego: Path, nombre: str, direccion: str) -> dict:
    servidores = leer(juego)
    limpia = _normalizar(direccion)
    if any(s["ip"].lower() == limpia.lower() for s in servidores):
        raise ValueError("ese servidor ya esta en la lista")

    servidores.append({"nombre": nombre.strip() or limpia, "ip": limpia})
    _escribir(juego, servidores)
    return {"nombre": nombre.strip() or limpia, "ip": limpia}


def borrar(juego: Path, direccion: str) -> bool:
    servidores = leer(juego)
    restantes = [s for s in servidores if s["ip"].lower() != direccion.lower()]
    if len(restantes) == len(servidores):
        return False
    _escribir(juego, restantes)
    return True


def unir(direccion: str) -> tuple[str, int]:
    """'host:puerto' -> ('host', 25565) por defecto."""
    limpia = _normalizar(direccion)
    host, _, puerto = limpia.rpartition(":")
    try:
        return host, int(puerto)
    except ValueError:
        return limpia, 25565
