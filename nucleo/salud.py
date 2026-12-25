"""Salud del servidor: una sola llamada que dice si el mundo esta arriba.

La interfaz lo muestra arriba del boton Jugar. Todo es de solo lectura: pinge
el puerto local, si hay tunel configurado pinge el tunel y mira si el agente
de playit esta corriendo, y lee la ultima linea del log. Nunca arranca ni
detiene nada.

Las direcciones salen de los ajustes de la instancia (servidor_local y tunel);
aqui no hay ninguna direccion personal clavada.
"""

from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

from . import estado

LOCAL = "localhost:25565"
AGENTE = "playitd.exe"
CACHE_SEGUNDOS = 5.0
_cache: dict[tuple[str, str], tuple[float, dict]] = {}


def agente_corriendo() -> bool:
    """True si el agente de playit está vivo."""
    return _proceso(AGENTE)


def _proceso(nombre: str) -> bool:
    if os.name != "nt":
        return False
    try:
        salida = subprocess.run(
            ["tasklist", "/fi", f"imagename eq {nombre}", "/nh"],
            capture_output=True, text=True, timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return nombre.lower() in (salida.stdout or "").lower()


def _ultima_linea(log: Path) -> str:
    if not Path(log).exists():
        return ""
    try:
        with open(log, "rb") as f:
            f.seek(0, os.SEEK_END)
            tamano = f.tell()
            f.seek(max(0, tamano - 8192))
            crudo = f.read().decode("utf-8", "replace")
    except OSError:
        return ""
    lineas = [l.strip() for l in crudo.splitlines() if l.strip()]
    return lineas[-1] if lineas else ""


def _hora(linea: str) -> str:
    encontrado = re.match(r"\[(\d{2}:\d{2}:\d{2})\]", linea)
    return encontrado.group(1) if encontrado else ""


def _ajustes_de(ajustes: dict | None) -> tuple[str, str]:
    datos = ajustes or {}
    local = str(datos.get("servidor_local") or LOCAL).strip() or LOCAL
    tunel = str(datos.get("tunel") or "").strip()
    return local, tunel


def panorama(raiz: Path, direccion: str | None = None, ajustes: dict | None = None,
             forzar: bool = False) -> dict:
    """Estado del mundo local, del tunel y del agente, sin bloquear mucho."""
    raiz = Path(raiz)
    local_dir, tunel = _ajustes_de(ajustes)
    if direccion:
        tunel = str(direccion).strip()

    llave = (local_dir, tunel)
    ahora = time.time()
    guardado = _cache.get(llave)
    if guardado and not forzar and ahora < guardado[0]:
        return dict(guardado[1])

    local = estado.latido(local_dir, limite=2.5)
    lejano = estado.latido(tunel, limite=2.5) if tunel else {"online": False}
    log = raiz / "cache" / "servidor.log"
    ultima = _ultima_linea(log)
    configurado = bool(tunel)
    datos = {
        "local": {
            "direccion": local_dir,
            "online": bool(local.get("online")),
            "jugadores": local.get("jugadores", 0),
            "maximo": local.get("maximo", 0),
            "ms": local.get("ms", 0),
        },
        "tunel": {
            "direccion": tunel,
            "configurado": configurado,
            "online": bool(lejano.get("online")),
            "ms": lejano.get("ms", 0),
        },
        "agente": {
            "corriendo": _proceso(AGENTE) if configurado else False,
            "configurado": configurado,
        },
        "log": {"linea": ultima[:160], "hora": _hora(ultima)},
        "revisado": int(ahora),
    }
    _cache[llave] = (ahora + CACHE_SEGUNDOS, datos)
    return dict(datos)


def resumen(datos: dict) -> str:
    local = datos.get("local") or {}
    if not local.get("online"):
        return "servidor apagado"
    texto = f"servidor arriba · {local.get('jugadores', 0)}/{local.get('maximo', 0)}"
    agente = datos.get("agente") or {}
    if agente.get("configurado", True) and not agente.get("corriendo"):
        texto += " · agente de playit apagado"
    return texto
