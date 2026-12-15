"""Manda Ctrl+C a un proceso sin ventana para que se apague guardando.

    python herramientas\\parar-suave.py 1712

Windows no tiene SIGINT: la única forma de pedirle a un java de consola que
corra su shutdown hook es adjuntarse a su consola y soltarle un CTRL_C_EVENT.
El proceso que llama se despega de su propia consola primero, así que este
script tiene que escribir el resultado en un archivo, no por stdout.
"""

from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

KERNEL = ctypes.WinDLL("kernel32", use_last_error=True)
KERNEL.FreeConsole.argtypes = []
KERNEL.FreeConsole.restype = wintypes.BOOL
KERNEL.AttachConsole.argtypes = [wintypes.DWORD]
KERNEL.AttachConsole.restype = wintypes.BOOL
KERNEL.GenerateConsoleCtrlEvent.argtypes = [wintypes.DWORD, wintypes.DWORD]
KERNEL.GenerateConsoleCtrlEvent.restype = wintypes.BOOL
KERNEL.SetConsoleCtrlHandler.argtypes = [ctypes.c_void_p, wintypes.BOOL]
KERNEL.SetConsoleCtrlHandler.restype = wintypes.BOOL

CTRL_C_EVENT = 0


def main() -> int:
    if len(sys.argv) < 3:
        return 2
    pid = int(sys.argv[1])
    salida = Path(sys.argv[2])
    pasos: list[str] = []

    KERNEL.FreeConsole()
    if not KERNEL.AttachConsole(pid):
        salida.write_text(f"no pude adjuntarme al pid {pid} "
                          f"(error {ctypes.get_last_error()})\n", encoding="utf-8")
        return 1
    pasos.append(f"adjunto al pid {pid}")

    KERNEL.SetConsoleCtrlHandler(None, True)
    pasos.append("ctrl-c ignorado en este proceso")

    if not KERNEL.GenerateConsoleCtrlEvent(CTRL_C_EVENT, 0):
        pasos.append(f"evento fallo (error {ctypes.get_last_error()})")
        KERNEL.FreeConsole()
        salida.write_text("\n".join(pasos) + "\n", encoding="utf-8")
        return 1
    pasos.append("CTRL_C_EVENT enviado")

    time.sleep(0.4)
    KERNEL.FreeConsole()
    salida.write_text("\n".join(pasos) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
