"""Prende, apaga y revisa el servidor dedicado del paquete Create."""

import argparse
import json
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from nucleo import dedicado  # noqa: E402
from nucleo.rutas import preparar_datos  # noqa: E402

DATOS = preparar_datos(RAIZ)


def _decir(*partes):
    print("  ", *partes, flush=True)


def preparar(_):
    r = dedicado.preparar(DATOS, "create", decir=_decir)
    print(json.dumps(r, indent=2, ensure_ascii=False))


def arrancar(args):
    proceso = dedicado.arrancar(DATOS)
    print("pid", proceso.pid, "log", proceso.registro)
    if args.esperar:
        if dedicado.esperar(proceso.registro, args.limite, decir=_decir):
            print("listo", dedicado.resumen(DATOS))
        else:
            print("sin abrir; mira", proceso.registro)


def estado(_):
    print(json.dumps(dedicado.resumen(DATOS), indent=2, ensure_ascii=False))
    log = DATOS / "cache" / "dedicado.log"
    if log.exists():
        recientes = log.read_text(encoding="utf-8", errors="replace").splitlines()[-12:]
        for linea in recientes:
            print(linea)


def detener(_):
    # cierra cualquier java corriendo el args del servidor
    import subprocess
    salida = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-CimInstance Win32_Process -Filter \"Name='java.exe'\" | "
         "Where-Object { $_.CommandLine -like '*servidor-create*' } | "
         "Select-Object -ExpandProperty ProcessId"],
        capture_output=True, text=True, timeout=30)
    pids = [p.strip() for p in salida.stdout.splitlines() if p.strip().isdigit()]
    for pid in pids:
        subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True, timeout=30)
    print("detenidos", pids or "ninguno")


def main():
    parser = argparse.ArgumentParser(prog="servidor")
    sub = parser.add_subparsers(dest="orden", required=True)

    sub.add_parser("preparar").set_defaults(func=preparar)

    p_arranque = sub.add_parser("arrancar")
    p_arranque.add_argument("--esperar", action="store_true")
    p_arranque.add_argument("--limite", type=float, default=300.0)
    p_arranque.set_defaults(func=arrancar)

    sub.add_parser("estado").set_defaults(func=estado)
    sub.add_parser("detener").set_defaults(func=detener)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
