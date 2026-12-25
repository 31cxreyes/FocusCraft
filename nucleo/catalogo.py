"""Catalogo de versiones: lo que el jugador puede instalar.

No hay version fija. Se lee el manifiesto oficial de Mojang, se guarda una
copia para poder abrir el launcher sin internet, y se traduce cada version a
el Java que necesita.

La copia local dura seis horas; despues se refresca sola en segundo plano.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .mojang import traer_json

MANIFIESTO = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
CACHE_HORAS = 6

# A partir de que version cambia el Java que hace falta.
ESCALONES = [
    ((26, 0), 25),   # esquema nuevo de versiones
    ((1, 20, 5), 21),
    ((1, 18, 0), 17),
    ((1, 17, 0), 16),
]


def _tupla(ident: str) -> tuple[int, ...]:
    """'26.3' -> (26,3); '1.21.11' -> (1,21,11); '26.4-pre1' -> (26,4)."""
    limpio = re.match(r"(\d+(?:\.\d+)*)", ident)
    if not limpio:
        return (0,)
    return tuple(int(x) for x in limpio.group(1).split("."))


def java_para(ident: str) -> int:
    """Java mayor que necesita esa version."""
    numero = _tupla(ident)
    for minimo, java in ESCALONES:
        if numero >= minimo:
            return java
    return 8


def _cache(datos: Path) -> Path:
    carpeta = Path(datos) / "cache"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta / "versiones.json"


def manifiesto(datos: Path, forzar: bool = False) -> dict:
    """Manifiesto de Mojang, con copia local y respaldo sin internet."""
    archivo = _cache(datos)
    if archivo.exists() and not forzar:
        edad = time.time() - archivo.stat().st_mtime
        if edad < CACHE_HORAS * 3600:
            try:
                return json.loads(archivo.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                pass

    try:
        datos_red = traer_json(MANIFIESTO)
        archivo.write_text(json.dumps(datos_red), encoding="utf-8")
        return datos_red
    except Exception:  # noqa: BLE001 - sin internet se usa la copia vieja
        if archivo.exists():
            return json.loads(archivo.read_text(encoding="utf-8"))
        raise


def listar(datos: Path, tipo: str = "release", buscar: str = "",
           limite: int = 0) -> list[dict]:
    """Versiones publicadas. tipo: release, snapshot o todas."""
    crudo = manifiesto(datos)
    aguja = buscar.strip().lower()

    salida = []
    for version in crudo.get("versions", []):
        if tipo in ("release", "snapshot") and version.get("type") != tipo:
            continue
        if aguja and aguja not in version["id"].lower():
            continue
        salida.append({
            "id": version["id"],
            "tipo": version.get("type", ""),
            "fecha": (version.get("releaseTime") or "")[:10],
            "java": java_para(version["id"]),
        })
        if limite and len(salida) >= limite:
            break
    return salida


def ultimas(datos: Path, cuantas: int = 8) -> list[dict]:
    return listar(datos, "release", limite=cuantas)


def existe(datos: Path, ident: str) -> bool:
    """True si el manifiesto oficial (o su copia local) conoce esa version."""
    ident = str(ident or "").strip()
    if not ident:
        return False
    try:
        crudo = manifiesto(datos)
    except Exception:  # noqa: BLE001
        return False
    return any(v.get("id") == ident for v in crudo.get("versions", []))


def instaladas(datos: Path) -> list[str]:
    carpeta = Path(datos) / "versions"
    if not carpeta.is_dir():
        return []
    return sorted((p.name for p in carpeta.iterdir()
                   if (p / f"{p.name}.json").exists()), reverse=True)
