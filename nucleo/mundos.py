"""Mundos: leerlos sin abrir el juego, respaldarlos, duplicarlos e importarlos.

El nombre real de un mundo no esta en el nombre de la carpeta: esta dentro de
level.dat, en NBT comprimido. Aqui se lee de verdad, y si el archivo esta roto
el mundo igual aparece, marcado como danado en vez de desaparecer.
"""

from __future__ import annotations

import shutil
import time
import zipfile
from pathlib import Path

from . import nbt

MODOS = {0: "Supervivencia", 1: "Creativo", 2: "Aventura", 3: "Espectador"}


def _fecha(ms: int) -> str:
    if not ms:
        return ""
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(ms / 1000))
    except (OSError, ValueError, OverflowError):
        return ""


def _peso(carpeta: Path) -> int:
    total = 0
    for archivo in carpeta.rglob("*"):
        if archivo.is_file():
            total += archivo.stat().st_size
    return total


def leer_mundo(carpeta: Path) -> dict:
    """Datos de un mundo a partir de su level.dat."""
    carpeta = Path(carpeta)
    base = {
        "carpeta": carpeta.name,
        "ruta": str(carpeta),
        "nombre": carpeta.name,
        "version": "",
        "jugado": "",
        "modo": "",
        "peso_mb": round(_peso(carpeta) / 1048576, 1),
        "icono": (carpeta / "icon.png").exists(),
        "roto": False,
    }

    archivo = carpeta / "level.dat"
    if not archivo.exists():
        base["roto"] = True
        base["nombre"] = f"{carpeta.name} (sin level.dat)"
        return base

    try:
        datos = nbt.leer_archivo(archivo).get("Data", {})
        base["nombre"] = str(datos.get("LevelName") or carpeta.name)
        base["version"] = str(datos.get("Version", {}).get("Name", ""))
        base["jugado"] = _fecha(datos.get("LastPlayed") or datos.get("LastPlayed", 0))
        base["modo"] = MODOS.get(datos.get("GameType", 0), "")
        if datos.get("hardcore"):
            base["modo"] = f"{base['modo']} · extremo".strip(" ·")
    except (ValueError, KeyError, OSError, EOFError, IndexError):
        base["roto"] = True

    return base


def listar(instancia_juego: Path) -> list[dict]:
    saves = Path(instancia_juego) / "saves"
    if not saves.is_dir():
        return []
    mundos = [leer_mundo(p) for p in sorted(saves.iterdir()) if p.is_dir()]
    mundos.sort(key=lambda m: m["jugado"], reverse=True)
    return mundos


def respaldar(instancia_juego: Path, carpeta: str, destino: Path) -> dict:
    origen = Path(instancia_juego) / "saves" / carpeta
    if not origen.is_dir():
        raise FileNotFoundError(carpeta)

    destino.mkdir(parents=True, exist_ok=True)
    marca = time.strftime("%Y%m%d-%H%M")
    archivo = destino / f"{carpeta}-{marca}.zip"

    with zipfile.ZipFile(archivo, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for pieza in origen.rglob("*"):
            if pieza.is_file():
                z.write(pieza, pieza.relative_to(origen))

    return {"archivo": str(archivo), "mb": round(archivo.stat().st_size / 1048576, 1)}


def importar(instancia_juego: Path, archivo_zip: Path, nombre: str | None = None) -> dict:
    """Acepta un zip con level.dat en la raiz o dentro de una sola carpeta."""
    saves = Path(instancia_juego) / "saves"
    saves.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(archivo_zip) as z:
        nombres = [n.replace("\\", "/").lstrip("./")
                   for n in z.namelist() if not n.endswith("/")]
        if not nombres:
            raise ValueError("el zip esta vacio")

        # el mundo puede venir en la raiz o dentro de una carpeta
        candidatos = sorted((n for n in nombres
                             if n == "level.dat" or n.endswith("/level.dat")),
                            key=len)
        if not candidatos:
            raise ValueError("el zip no contiene un mundo (falta level.dat)")
        prefijo = candidatos[0][: -len("level.dat")]

        destino = saves / (nombre or (Path(prefijo).name if prefijo else "Mundo"))
        destino = Path(str(destino).rstrip("/\\"))
        contador = 2
        while destino.exists():
            destino = saves / f"{destino.name}-{contador}"
            contador += 1
        destino.mkdir(parents=True)

        for miembro in z.infolist():
            if miembro.is_dir():
                continue
            limpio = miembro.filename.replace("\\", "/").lstrip("./")
            if prefijo and not limpio.startswith(prefijo):
                continue
            relativo = limpio[len(prefijo):]
            if not relativo or ".." in Path(relativo).parts:
                continue
            salida = destino / relativo
            salida.parent.mkdir(parents=True, exist_ok=True)
            with z.open(miembro) as fuente, open(salida, "wb") as meta:
                shutil.copyfileobj(fuente, meta)

    return leer_mundo(destino)


def duplicar(instancia_juego: Path, carpeta: str) -> dict:
    saves = Path(instancia_juego) / "saves"
    origen = saves / carpeta
    if not origen.is_dir():
        raise FileNotFoundError(carpeta)

    base = f"{carpeta} copia"
    destino = saves / base
    contador = 2
    while destino.exists():
        destino = saves / f"{base} {contador}"
        contador += 1

    shutil.copytree(origen, destino)
    return leer_mundo(destino)


def borrar(instancia_juego: Path, carpeta: str, basura: Path) -> None:
    origen = Path(instancia_juego) / "saves" / carpeta
    if not origen.is_dir():
        raise FileNotFoundError(carpeta)
    basura.mkdir(parents=True, exist_ok=True)
    destino = basura / f"{carpeta}-{int(time.time())}"
    shutil.move(str(origen), str(destino))
