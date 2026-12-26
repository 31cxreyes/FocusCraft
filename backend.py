"""Punto de entrada del backend empaquetado.

    vespera-backend.exe launcher --puerto 0 --puerto-archivo RUTA
    vespera-backend.exe --dev

En desarrollo tambien sirve:

    python backend.py launcher
"""

from __future__ import annotations

import sys
from pathlib import Path


def _raiz() -> Path:
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", None)
        if base:
            return Path(base)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def main(argv: list[str] | None = None) -> int:
    argumentos = list(sys.argv[1:] if argv is None else argv)
    if argumentos and argumentos[0] in ("launcher", "servidor"):
        argumentos.pop(0)

    sys.argv = [sys.argv[0], *argumentos]
    import servidor
    return servidor.main()


if __name__ == "__main__":
    raise SystemExit(main())
