"""Arma el servidor portable para llevar a otra PC.

    python herramientas\\portable\\armar.py --jdk "C:\\ruta\\al\\jdk-17"

Junta en una sola carpeta el mundo con los mods, el Java que lo corre, el
agente de playit, el runtime chico que apaga ordenado y los dos .bat. Si no
le pasas `--sin-zip`, tambien lo comprime al lado.

El runtime de parada necesita `jdk.attach`, que el JRE del juego no trae,
asi que se recorta con jlink desde un JDK completo. El `datos/java/jdk-17`
del repo no sirve para eso: le sacamos los jmods. Cualquier JDK 17 anduvo.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent
PLANTILLAS = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

from nucleo.rutas import preparar_datos  # noqa: E402


def _copiar(origen: Path, destino: Path, que: str) -> None:
    if not origen.is_dir():
        raise SystemExit(f"falta {que}: {origen}")
    shutil.copytree(origen, destino, dirs_exist_ok=True)


def _jlink(jdk: Path, salida: Path) -> None:
    exe = jdk / "bin" / "jlink.exe"
    if not exe.is_file():
        exe = jdk / "bin" / "jlink"
    if not exe.is_file():
        raise SystemExit(f"no encuentro jlink dentro de {jdk}")
    if salida.is_dir():
        shutil.rmtree(salida)
    orden = [str(exe), "--add-modules", "java.base,jdk.attach",
             "--output", str(salida), "--strip-debug",
             "--no-header-files", "--no-man-pages", "--compress=2"]
    proceso = subprocess.run(orden)
    if proceso.returncode != 0:
        raise SystemExit(f"jlink fallo con codigo {proceso.returncode}"
                         " (hace falta el JDK con jmods, no el runtime)")


def _zip(carpeta: Path, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(destino.suffix + ".tmp")
    if temporal.exists():
        temporal.unlink()
    with zipfile.ZipFile(temporal, "w", zipfile.ZIP_DEFLATED,
                         compresslevel=1) as z:
        for ruta in sorted(carpeta.rglob("*")):
            if ruta.is_file():
                z.write(ruta, ruta.relative_to(carpeta.parent))
    temporal.replace(destino)


def main() -> int:
    ap = argparse.ArgumentParser(description="Arma el servidor portable")
    datos_defecto = preparar_datos(RAIZ)
    ap.add_argument("--datos", default=str(datos_defecto))
    ap.add_argument("--destino",
                    default=str(datos_defecto / "compartir" /
                                "Servidor-Portable"))
    ap.add_argument("--zip", default=None,
                    help="default: al lado de --destino, mismo nombre")
    ap.add_argument("--jdk", default=None,
                    help="JDK 17 con jmods para recortar el runtime de parada")
    ap.add_argument("--sin-zip", action="store_true")
    args = ap.parse_args()

    datos = Path(args.datos)
    destino = Path(args.destino)
    destino.mkdir(parents=True, exist_ok=True)

    print("[1/6] servidor y mundo")
    _copiar(datos / "servidor-create", destino / "Servidor", "servidor-create")

    print("[2/6] java del servidor")
    _copiar(datos / "java" / "temurin-17", destino / "java", "temurin-17")

    print("[3/6] tunel playit")
    playit = destino / "playit"
    playit.mkdir(parents=True, exist_ok=True)
    shutil.copy2(datos / "playit" / "playitd.exe", playit / "playitd.exe")
    secreto = Path.home() / "AppData" / "Local" / "playit_gg" / "playit.toml"
    if not secreto.is_file():
        raise SystemExit(f"playit no esta configurado: falta {secreto}")
    shutil.copy2(secreto, playit / "playit.toml")

    print("[4/6] agente de parada")
    parada = destino / "parada"
    parada.mkdir(parents=True, exist_ok=True)
    origen = RAIZ / "herramientas" / "parada"
    for nombre in ("agente.jar", "Cargador.class"):
        shutil.copy2(origen / nombre, parada / nombre)
    runtime = destino / "java-parada"
    if args.jdk:
        _jlink(Path(args.jdk), runtime)
    elif not (runtime / "bin").is_dir():
        raise SystemExit("pasa --jdk, o deja un java-parada ya recortado")

    print("[5/6] bat y leeme")
    for nombre in ("INICIAR.bat", "APAGAR.bat", "LEEME.txt"):
        shutil.copy2(PLANTILLAS / nombre, destino / nombre)
    (destino / "Servidor" / "world" / "session.lock").unlink(missing_ok=True)

    mb = sum(r.stat().st_size for r in destino.rglob("*")
             if r.is_file()) / (1024 * 1024)
    print(f"      carpeta: {destino} ({mb:,.0f} MB)")

    if not args.sin_zip:
        print("[6/6] comprimiendo")
        salida = Path(args.zip) if args.zip else \
            destino.with_name(destino.name + ".zip")
        _zip(destino, salida)
        print(f"      zip: {salida} "
              f"({salida.stat().st_size / (1024 * 1024):,.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
