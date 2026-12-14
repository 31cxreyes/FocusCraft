"""Java: encontrar el que ya esta en el equipo y bajar el que falte.

Cada version de Minecraft pide un Java distinto. Este modulo mira todas las
instalaciones conocidas, lee su version real, y si falta la que hace falta la
descarga de Adoptium (Temurin, licencia libre) dentro de datos/java.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ADOPTIUM = ("https://api.adoptium.net/v3/binary/latest/{mayor}/ga/"
            "windows/x64/jre/hotspot/normal/eclipse")
AGENTE = "FocusCraft/1.0"


# --------------------------------------------------------------------------
# donde puede haber un Java
# --------------------------------------------------------------------------
def _candidatos(raiz: Path) -> list[Path]:
    exe = "java.exe" if sys.platform == "win32" else "java"

    bases = [
        Path(raiz) / "java",
        Path(os.environ.get("APPDATA", "")) / ".minecraft" / "java",
    ]
    for variable, carpeta in (
        ("ProgramFiles", "Java"),
        ("ProgramFiles", "Eclipse Adoptium"),
        ("ProgramFiles", "Microsoft"),
        ("ProgramFiles", "Amazon Corretto"),
        ("ProgramFiles", "Zulu"),
        ("LOCALAPPDATA", "Programs"),
    ):
        base = os.environ.get(variable)
        if base:
            bases.append(Path(base) / carpeta)

    vistos: list[Path] = []
    for base in bases:
        if not base.is_dir():
            continue
        directos = list(base.glob(f"*/bin/{exe}"))
        hondos = list(base.glob(f"*/*/bin/{exe}"))
        vistos.extend(p for p in directos + hondos if p.is_file())

    en_path = shutil.which("java")
    if en_path:
        vistos.append(Path(en_path))

    unicos, ya = [], set()
    for ruta in vistos:
        clave = str(ruta).lower()
        if clave not in ya:
            ya.add(clave)
            unicos.append(ruta)
    return unicos


def _por_nombre(ruta: Path) -> int:
    texto = str(ruta).lower()
    if re.search(r"(?:jre|jdk|java)[-_]?1\.(\d+)", texto):
        return int(re.search(r"(?:jre|jdk|java)[-_]?1\.(\d+)", texto).group(1))
    encontrado = re.search(r"(?:jre|jdk|java|temurin)[-_]?(\d+)", texto)
    return int(encontrado.group(1)) if encontrado else 0


def _preguntar(ruta: Path) -> int:
    try:
        salida = subprocess.run([str(ruta), "-version"], capture_output=True, text=True,
                                timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return 0
    texto = (salida.stderr or "") + (salida.stdout or "")
    version = re.search(r'version "(\d+)(?:\.(\d+))?', texto)
    if not version:
        return 0
    mayor = int(version.group(1))
    if mayor == 1 and version.group(2):
        return int(version.group(2))       # 1.8.0_401 -> 8
    return mayor


def _cache(raiz: Path) -> Path:
    carpeta = Path(raiz) / "cache"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta / "java.json"


def detectar(raiz: Path, refrescar: bool = False) -> list[dict]:
    """Lista de Java utilizables, con su version mayor."""
    raiz = Path(raiz)
    archivo = _cache(raiz)
    guardado: dict = {}
    if archivo.exists() and not refrescar:
        try:
            guardado = json.loads(archivo.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            guardado = {}

    salida, cambios = [], False
    for ruta in _candidatos(raiz):
        clave = str(ruta)
        sello = ruta.stat().st_mtime
        registro = guardado.get(clave)
        if registro and registro.get("sello") == sello and not refrescar:
            mayor = registro.get("mayor", 0)
        else:
            mayor = _por_nombre(ruta) or _preguntar(ruta)
            guardado[clave] = {"sello": sello, "mayor": mayor}
            cambios = True
        if mayor:
            salida.append({
                "ruta": clave,
                "mayor": mayor,
                "origen": "datos" if str(raiz) in clave else "sistema",
            })

    if cambios:
        try:
            archivo.write_text(json.dumps(guardado), encoding="utf-8")
        except OSError:
            pass

    salida.sort(key=lambda j: (-j["mayor"], j["origen"]))
    return salida


def elegir(raiz: Path, mayor: int) -> dict | None:
    """El Java mas cercano a la version pedida (prefiere el exacto)."""
    disponibles = detectar(raiz)
    exactos = [j for j in disponibles if j["mayor"] == mayor]
    if exactos:
        propios = [j for j in exactos if j["origen"] == "datos"]
        return propios[0] if propios else exactos[0]

    # de 1.17 en adelante un Java mas nuevo suele servir; antes no
    if mayor >= 16:
        superiores = [j for j in disponibles if j["mayor"] > mayor]
        if superiores:
            return sorted(superiores, key=lambda j: j["mayor"])[0]
    return None


# --------------------------------------------------------------------------
# descargar el que falte
# --------------------------------------------------------------------------
def instalar(raiz: Path, mayor: int, progreso=None) -> dict:
    """Baja un Temurin JRE de Adoptium y lo deja en datos/java."""
    raiz = Path(raiz)
    destino = raiz / "java" / f"temurin-{mayor}"
    if (destino / "bin" / ("java.exe" if sys.platform == "win32" else "java")).exists():
        return {"ruta": str(destino), "mayor": mayor, "ya_estaba": True}

    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = raiz / "cache" / f"temurin-{mayor}.zip"
    temporal.parent.mkdir(parents=True, exist_ok=True)

    url = ADOPTIUM.format(mayor=mayor)
    peticion = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(peticion, timeout=120) as respuesta, open(temporal, "wb") as salida:
        total = int(respuesta.headers.get("Content-Length") or 0)
        leido = 0
        while True:
            bloque = respuesta.read(1 << 18)
            if not bloque:
                break
            salida.write(bloque)
            leido += len(bloque)
            if progreso and total:
                progreso(leido, total)

    with zipfile.ZipFile(temporal) as z:
        z.extractall(destino)

    # el zip trae una sola carpeta dentro; se aplana
    hijos = [p for p in destino.iterdir() if p.is_dir()]
    if hijos and not (destino / "bin").exists():
        interior = hijos[0]
        for pieza in interior.iterdir():
            pieza.rename(destino / pieza.name)
        interior.rmdir()

    temporal.unlink(missing_ok=True)

    ejecutable = destino / "bin" / ("java.exe" if sys.platform == "win32" else "java")
    if not ejecutable.exists():
        raise RuntimeError("el Java descargado no quedo armado (falta bin/java)")
    return {"ruta": str(destino), "mayor": mayor, "ya_estaba": False}


def tiempo() -> str:
    return time.strftime("%Y-%m-%d")
