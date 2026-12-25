"""Mundos: leerlos sin abrir el juego, respaldarlos, duplicarlos e importarlos.

El nombre real de un mundo no esta en el nombre de la carpeta: esta dentro de
level.dat, en NBT comprimido. Aqui se lee de verdad, y si el archivo esta roto
el mundo igual aparece, marcado como danado en vez de desaparecer.

Toda operacion que recibe un nombre de carpeta pasa por `_carpeta_valida`:
un nombre de mundo es un nombre, nunca una ruta.
"""

from __future__ import annotations

import re
import shutil
import time
import zipfile
from pathlib import Path

from . import nbt

MODOS = {0: "Supervivencia", 1: "Creativo", 2: "Aventura", 3: "Espectador"}
LIMITE_DESCOMPRIMIDO = 8 * 1024 ** 3      # 8 GB, corta bombas zip
_INVALIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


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
        try:
            if archivo.is_file():
                total += archivo.stat().st_size
        except OSError:
            pass
    return total


def _carpeta_valida(saves: Path, carpeta: str) -> Path:
    """Devuelve saves/<carpeta> solo si es un nombre simple dentro de saves."""
    nombre = str(carpeta or "")
    if (not nombre or nombre in (".", "..") or "/" in nombre or "\\" in nombre
            or ":" in nombre or "\x00" in nombre or nombre != nombre.strip()
            or nombre.endswith(".")):
        raise ValueError("nombre de mundo invalido")
    raiz = Path(saves).resolve()
    origen = (Path(saves) / nombre).resolve()
    if origen.parent != raiz:
        raise ValueError("nombre de mundo invalido")
    return Path(saves) / nombre


def _nombre_seguro(nombre: str, defecto: str = "Mundo") -> str:
    limpio = _INVALIDOS.sub("", str(nombre or "")).strip().rstrip(". ")
    limpio = limpio[:64]
    return limpio or defecto


def ruta_mundo(instancia_juego: Path, carpeta: str) -> Path:
    """Ruta validada de un mundo dentro de la instancia (para abrir su carpeta)."""
    return _carpeta_valida(Path(instancia_juego) / "saves", carpeta)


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
        base["jugado"] = _fecha(datos.get("LastPlayed") or 0)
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
    mundos = []
    for p in saves.iterdir():
        if not p.is_dir():
            continue
        try:
            mundos.append(leer_mundo(p))
        except OSError:
            continue
    mundos.sort(key=lambda m: m["jugado"], reverse=True)
    return mundos


def respaldar(instancia_juego: Path, carpeta: str, destino: Path) -> dict:
    saves = Path(instancia_juego) / "saves"
    origen = _carpeta_valida(saves, carpeta)
    if not origen.is_dir():
        raise FileNotFoundError(carpeta)

    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    marca = time.strftime("%Y%m%d-%H%M")
    archivo = destino / f"{origen.name}-{marca}.zip"

    with zipfile.ZipFile(archivo, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for pieza in origen.rglob("*"):
            if pieza.is_file():
                z.write(pieza, pieza.relative_to(origen))

    return {"archivo": str(archivo), "mb": round(archivo.stat().st_size / 1048576, 1)}


def _limpio_zip(nombre: str) -> str:
    texto = nombre.replace("\\", "/")
    while texto.startswith("./"):
        texto = texto[2:]
    return texto


def importar(instancia_juego: Path, archivo_zip: Path, nombre: str | None = None) -> dict:
    """Acepta un zip con level.dat en la raiz o dentro de una sola carpeta."""
    saves = Path(instancia_juego) / "saves"
    saves.mkdir(parents=True, exist_ok=True)
    raiz_saves = saves.resolve()

    with zipfile.ZipFile(archivo_zip) as z:
        nombres = [_limpio_zip(n) for n in z.namelist() if not n.endswith("/")]
        if not nombres:
            raise ValueError("el zip esta vacio")

        # el mundo puede venir en la raiz o dentro de una carpeta
        candidatos = sorted((n for n in nombres
                             if n == "level.dat" or n.endswith("/level.dat")),
                            key=len)
        if not candidatos:
            raise ValueError("el zip no contiene un mundo (falta level.dat)")
        prefijo = candidatos[0][: -len("level.dat")]

        base = _nombre_seguro(nombre or (Path(prefijo).name if prefijo else "Mundo"))
        destino = saves / base
        contador = 2
        while destino.exists():
            destino = saves / f"{base}-{contador}"
            contador += 1
        destino.mkdir(parents=True)
        raiz_destino = destino.resolve()

        total = 0
        for miembro in z.infolist():
            if miembro.is_dir():
                continue
            limpio = _limpio_zip(miembro.filename)
            # rutas con unidad (C:/...) o absolutas no tienen lugar aqui
            if not limpio or Path(limpio).is_absolute() or Path(limpio).drive:
                continue
            if prefijo and not limpio.startswith(prefijo):
                continue
            relativo = limpio[len(prefijo):]
            if not relativo:
                continue
            salida = (raiz_destino / relativo).resolve()
            if raiz_destino not in salida.parents:
                continue
            salida.parent.mkdir(parents=True, exist_ok=True)
            with z.open(miembro) as fuente, open(salida, "wb") as meta:
                while True:
                    trozo = fuente.read(1 << 20)
                    if not trozo:
                        break
                    total += len(trozo)
                    if total > LIMITE_DESCOMPRIMIDO:
                        meta.close()
                        shutil.rmtree(destino, ignore_errors=True)
                        raise ValueError("el mundo descomprimido pasa de 8 GB")
                    meta.write(trozo)

    return leer_mundo(destino)


def duplicar(instancia_juego: Path, carpeta: str) -> dict:
    saves = Path(instancia_juego) / "saves"
    origen = _carpeta_valida(saves, carpeta)
    if not origen.is_dir():
        raise FileNotFoundError(carpeta)

    base = f"{origen.name} copia"
    destino = saves / base
    contador = 2
    while destino.exists():
        destino = saves / f"{base} {contador}"
        contador += 1

    shutil.copytree(origen, destino)
    return leer_mundo(destino)


def borrar(instancia_juego: Path, carpeta: str, basura: Path) -> None:
    saves = Path(instancia_juego) / "saves"
    origen = _carpeta_valida(saves, carpeta)
    if not origen.is_dir():
        raise FileNotFoundError(carpeta)
    basura = Path(basura)
    basura.mkdir(parents=True, exist_ok=True)
    destino = basura / f"{origen.name}-{int(time.time())}"
    contador = 2
    while destino.exists():
        destino = basura / f"{origen.name}-{int(time.time())}-{contador}"
        contador += 1
    shutil.move(str(origen), str(destino))
