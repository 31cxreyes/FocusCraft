"""Punto de entrada del backend empaquetado.

    vespera-backend.exe launcher --puerto 0 --puerto-archivo RUTA
    vespera-backend.exe panel --puerto 0 --puerto-archivo RUTA

En desarrollo tambien sirve:

    python backend.py launcher
    python backend.py panel --sin-ventana
"""

from __future__ import annotations

import runpy
import sys
from pathlib import Path


def _raiz() -> Path:
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", None)
        if base:
            return Path(base)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _ayudante(argv: list[str]) -> int:
    if not argv:
        print("falta el nombre del ayudante", file=sys.stderr)
        return 2
    nombre = argv[0]
    resto = argv[1:]
    if nombre == "parar-suave":
        guion = _raiz() / "herramientas" / "parar-suave.py"
        if not guion.is_file():
            print(f"no esta {guion}", file=sys.stderr)
            return 1
        sys.argv = [str(guion), *resto]
        runpy.run_path(str(guion), run_name="__main__")
        return 0
    print(f"ayudante desconocido: {nombre}", file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    argumentos = list(sys.argv[1:] if argv is None else argv)
    if argumentos and argumentos[0] == "--ayudante":
        return _ayudante(argumentos[1:])

    modo = "launcher"
    if argumentos and argumentos[0] in ("launcher", "servidor", "panel"):
        modo = argumentos.pop(0)

    sys.argv = [sys.argv[0], *argumentos]
    if modo == "panel":
        import panel
        return panel.main()
    import servidor
    return servidor.main()


if __name__ == "__main__":
    raise SystemExit(main())
