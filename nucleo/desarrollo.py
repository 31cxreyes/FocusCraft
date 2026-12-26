"""Modo de desarrollo: herramientas internas fuera de la vista del jugador.

No hay contraseña en la app. El dueño lo enciende de tres formas, todas
locales:

- arrancar con ``--dev``
- variable ``VESPERA_DEV=1``
- archivo ``dev.flag`` en la carpeta de datos (``%APPDATA%\\Vespera``)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ARCHIVO = "dev.flag"


def activo(datos: Path | None = None, argv: list[str] | None = None) -> bool:
    argumentos = sys.argv if argv is None else argv
    if any(a == "--dev" for a in argumentos):
        return True
    valor = (os.environ.get("VESPERA_DEV") or "").strip().lower()
    if valor in ("1", "true", "si", "yes", "on"):
        return True
    if datos is not None and (Path(datos) / ARCHIVO).is_file():
        return True
    return False
