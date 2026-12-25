"""Prueba del nucleo desde consola.

    python lanzar_cli.py --version 26.3 --user F --check
    python lanzar_cli.py --version 26.3 --user F
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from nucleo.mojang import Version, listar_versiones, buscar_version, uuid_offline
from nucleo.rutas import preparar_datos


def main() -> int:
    ap = argparse.ArgumentParser(description="Arranca cualquier version de Minecraft")
    ap.add_argument("--version", default="26.3")
    ap.add_argument("--user", default="F")
    ap.add_argument("--ram", type=int, default=4096)
    ap.add_argument("--dir", default=str(preparar_datos()))
    ap.add_argument("--check", action="store_true", help="solo muestra el comando")
    ap.add_argument("--listar", action="store_true", help="muestra las versiones")
    ap.add_argument("--ancho", type=int, default=1280)
    ap.add_argument("--alto", type=int, default=720)
    args = ap.parse_args()

    if args.listar:
        for v in listar_versiones()[:25]:
            print(f"  {v['id']:<12} {v['releaseTime'][:10]}")
        return 0

    raiz = Path(args.dir)
    raiz.mkdir(parents=True, exist_ok=True)

    print(f"version   : {args.version}")
    print(f"jugador   : {args.user}  ({uuid_offline(args.user)})")
    print(f"carpeta   : {raiz}")
    meta = buscar_version(args.version)
    print(f"tipo      : {meta['type']}   publicada {meta['releaseTime'][:10]}")

    version = Version.preparar(raiz, args.version)
    print(f"java pedido: {version.java_mayor}")

    if not (version.carpeta / f"{args.version}.jar").exists():
        print("\n-- descargando (la primera vez tarda) --")
        ultimo = [""]

        def progreso(etapa, cuantos):
            if etapa != ultimo[0] or cuantos:
                print(f"   {etapa:<10} {cuantos if cuantos else ''}")
                ultimo[0] = etapa

        version.instalar(progreso)
    else:
        print("-- ya estaba descargada --")

    juego = raiz / "juego"
    jvm, args_juego = version.argumentos(args.user, juego, args.ram, args.ancho, args.alto)
    java = version.ruta_java()

    if args.check:
        print(f"\njava      : {java}")
        print(f"clase     : {version.datos['mainClass']}")
        print(f"librerias : {len(version.classpath())}")
        print(f"jvm args  : {len(jvm)}")
        print(f"game args : {len(args_juego)}")
        print("\ncomando:")
        print(" ".join(str(x) for x in [java] + jvm[:3]) + " ...")
        for trozo in jvm:
            if trozo.startswith("-Djava.library"):
                print(f"  {trozo}")
        for trozo in ("--username", "--version", "--gameDir", "--assetsDir", "--assetIndex"):
            if trozo in args_juego:
                i = args_juego.index(trozo)
                print(f"  {trozo} {args_juego[i+1]}")
        return 0

    print("\n-- arrancando --")
    antes = time.time()
    proceso = version.lanzar(args.user, juego, args.ram, args.ancho, args.alto)
    print(f"PID {proceso.pid}. Esperando 45 s para ver si levanta la ventana...")

    for _ in range(45):
        time.sleep(1)
        if proceso.poll() is not None:
            print(f"el juego termino en {int(time.time()-antes)} s. codigo {proceso.returncode}")
            log = juego / "logs" / "latest.log"
            if log.exists():
                lineas = log.read_text(encoding="utf-8", errors="replace").splitlines()
                print("\n-- ultimas lineas del log --")
                for linea in lineas[-15:]:
                    print("  " + linea)
            return 1

    print(f"sigue vivo tras {int(time.time()-antes)} s. Ventana:")
    try:
        import subprocess as sp
        salida = sp.run(["powershell", "-NoProfile", "-Command",
                         "Get-Process javaw,java -ErrorAction SilentlyContinue | "
                         "Where-Object { $_.MainWindowTitle } | "
                         "Select-Object -First 3 -ExpandProperty MainWindowTitle"],
                        capture_output=True, text=True, timeout=20).stdout.strip()
        print("  " + (salida or "(sin titulo todavia)"))
    except Exception as e:  # noqa: BLE001
        print(f"  no pude mirar la ventana: {e}")

    print("\n-- cerrando la prueba --")
    proceso.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
