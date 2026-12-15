"""Registro de Minecraft: la cola de los logs, para leerlos desde el launcher.

Tres fuentes, todas de solo lectura:

    juego     datos/instancias/<id>/juego/logs/latest.log     lo que pasa en partida
    arranque  datos/instancias/<id>/juego/logs/arranque.log   stdout del proceso
    servidor  datos/cache/servidor.log                        el dedicado

Se lee solo el final del archivo (64 KB) y se devuelven las ultimas lineas, asi
un log de 40 MB no cuesta nada. Nunca se escribe ni se bloquea el archivo: el
juego puede estar escribiendo mientras esto lee.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

LINEAS = 300
TOPE_BYTES = 64 * 1024


class FalloRegistro(Exception):
    pass


NOMBRES = {"juego": "latest.log", "arranque": "arranque.log"}


def _ruta(raiz: Path, ident: str, fuente: str) -> Path:
    raiz = Path(raiz)
    if fuente == "servidor":
        return raiz / "cache" / "servidor.log"
    if fuente not in NOMBRES:
        raise FalloRegistro("esa fuente no existe")
    return raiz / "instancias" / ident / "juego" / "logs" / NOMBRES[fuente]


def _cola(ruta: Path, lineas: int) -> list[str]:
    if not ruta.is_file():
        return []
    try:
        with open(ruta, "rb") as f:
            f.seek(0, os.SEEK_END)
            tamano = f.tell()
            f.seek(max(0, tamano - TOPE_BYTES))
            crudo = f.read()
    except OSError:
        return []
    texto = crudo.decode("utf-8", "replace")
    # si cortamos a mitad de una linea, la primera no sirve
    if tamano > TOPE_BYTES and "\n" in texto:
        texto = texto.split("\n", 1)[1]
    return texto.splitlines()[-lineas:]


def _meta(ruta: Path) -> dict:
    if not ruta.is_file():
        return {"existe": False, "bytes": 0, "modificado": 0, "ruta": str(ruta)}
    datos = ruta.stat()
    return {
        "existe": True,
        "bytes": datos.st_size,
        "modificado": int(datos.st_mtime),
        "ruta": str(ruta),
    }


def leer(raiz: Path, ident: str, fuente: str = "juego",
         lineas: int = LINEAS) -> dict:
    ruta = _ruta(raiz, ident, fuente)
    lineas = max(1, min(2000, int(lineas)))
    cola = _cola(ruta, lineas)
    meta = _meta(ruta)
    return {
        "fuente": fuente,
        "lineas": cola,
        "cuenta": len(cola),
        "vacias": sum(1 for l in cola if not l.strip()),
        "meta": meta,
        "servidor": fuente == "servidor",
        "ahora": int(time.time()),
    }


def resumen(datos: dict) -> str:
    meta = datos.get("meta") or {}
    if not meta.get("existe"):
        return "todavía no hay registro"
    cuenta = datos.get("cuenta", 0)
    cuando = int(meta.get("modificado") or 0)
    if not cuando:
        return f"{cuenta} líneas"
    minutos = max(0, int((time.time() - cuando) / 60))
    if minutos < 1:
        edad = "recién"
    elif minutos < 60:
        edad = f"hace {minutos} min"
    else:
        edad = f"hace {minutos // 60} h"
    return f"{cuenta} líneas · {edad}"
