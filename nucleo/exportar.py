"""Exportar una instancia a zip (modo experto)."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path


class FalloExportar(Exception):
    pass


def instancia(juego: Path, destino: Path, meta: dict | None = None) -> dict:
    juego = Path(juego)
    destino = Path(destino)
    if not juego.is_dir():
        raise FalloExportar("no esta la carpeta de la instancia")
    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w", compression=zipfile.ZIP_DEFLATED) as z:
        if meta:
            z.writestr("vespera-instancia.json", json.dumps(meta, indent=2, ensure_ascii=False))
        for ruta in juego.rglob("*"):
            if not ruta.is_file():
                continue
            relativo = ruta.relative_to(juego).as_posix()
            if relativo.startswith("logs/") or relativo.endswith(".log"):
                continue
            z.write(ruta, f"juego/{relativo}")
    return {"archivo": str(destino), "bytes": destino.stat().st_size}
