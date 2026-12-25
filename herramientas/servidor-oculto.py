"""Prende el servidor dedicado sin ventana y se despega.

Se usa desde el acceso del escritorio o a mano:

    python herramientas\\servidor-oculto.py

El proceso de Java queda sin consola y escribe en datos/cache/servidor.log.
Este script termina enseguida; cerrar cualquier ventana ya no apaga el mundo.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from nucleo import dedicado  # noqa: E402
from nucleo.rutas import preparar_datos  # noqa: E402


def main() -> int:
    datos = preparar_datos(RAIZ)
    log = datos / "cache" / "servidor.log"
    proceso = dedicado.arrancar(datos)
    print(f"servidor pid {proceso.pid} · log {log}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
