"""Empaqueta el backend de Vespera con PyInstaller.

    python herramientas/empaquetar_backend.py

Deja dist/vespera-backend.exe en Windows, o dist/vespera-backend en otros
sistemas. El jugador no necesita Python: el .exe lleva el interprete dentro.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def main() -> int:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("falta PyInstaller. Instalalo con: python -m pip install pyinstaller")
        return 1

    dist = RAIZ / "dist"
    trabajo = RAIZ / "build" / "pyinstaller"
    orden = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--distpath", str(dist),
        "--workpath", str(trabajo),
        str(RAIZ / "vespera-backend.spec"),
    ]
    print(" ".join(orden), flush=True)
    proceso = subprocess.run(orden, cwd=RAIZ)
    if proceso.returncode != 0:
        return proceso.returncode

    nombre = "vespera-backend.exe" if sys.platform == "win32" else "vespera-backend"
    generado = dist / nombre
    if not generado.is_file():
        print(f"no se genero {generado}")
        return 1

    cliente = RAIZ / "cliente_ms.txt"
    if cliente.is_file():
        shutil.copy2(cliente, dist / "cliente_ms.txt")
        print(f"copie cliente_ms.txt a {dist}")
    else:
        # el instalador lleva un archivo vacio para que el jugador pueda
        # pegar su id despues o usar %APPDATA%\\Vespera\\cliente_ms.txt
        shutil.copy2(RAIZ / "cliente_ms.example.txt", dist / "cliente_ms.txt")
        print("sin cliente_ms.txt: empaqueto cliente_ms.txt de ejemplo (sin id)")

    print(f"backend: {generado} ({generado.stat().st_size / 1048576:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
