"""Forge: instalar el cargador dentro de la carpeta de datos del launcher.

El instalador oficial es un jar que corre con Java. Se le pasa --installClient
con la raiz del launcher: deja el json de la version y las librerias en el mismo
sitio que usa el motor, asi que Version puede resolverlo por herencia.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

from . import java
from .mojang import Version, traer

MAVEN = "https://maven.minecraftforge.net/net/minecraftforge/forge"
AGENTE = "FocusCraft/1.0"
MC = "1.20.1"
FORGE = "47.4.28"
JAVA = 17


def ident(mc: str = MC, forge: str = FORGE) -> str:
    return f"{mc}-forge-{forge}"


def _perfiles(raiz: Path) -> None:
    ruta = raiz / "launcher_profiles.json"
    if ruta.exists():
        return
    ruta.write_text(json.dumps({
        "profiles": {},
        "settings": {"language": "es_es"},
        "version": 3,
    }, indent=2), encoding="utf-8")


def _java_para_instalar(raiz: Path, decir=None) -> Path:
    elegido = java.elegir(raiz, JAVA)
    if elegido:
        return Path(elegido["ruta"])
    say = decir or (lambda *a, **k: None)
    say("java", f"bajando Java {JAVA}")
    java.instalar(raiz, JAVA)
    elegido = java.elegir(raiz, JAVA)
    if not elegido:
        raise RuntimeError(f"no hay Java {JAVA} para correr el instalador de Forge")
    return Path(elegido["ruta"])


def instalador(raiz: Path, mc: str = MC, forge: str = FORGE) -> Path:
    nombre = f"forge-{mc}-{forge}-installer.jar"
    destino = raiz / "cache" / nombre
    url = f"{MAVEN}/{mc}-{forge}/{nombre}"
    traer(url, destino)
    return destino


def ya_instalado(raiz: Path, mc: str = MC, forge: str = FORGE) -> bool:
    carpeta = raiz / "versions" / ident(mc, forge)
    return (carpeta / f"{ident(mc, forge)}.json").exists()


def instalar(raiz: Path, mc: str = MC, forge: str = FORGE,
             decir=None, forzar: bool = False) -> dict:
    """Deja Minecraft vanilla + Forge listos. Idempotente."""
    raiz = Path(raiz).resolve()
    say = decir or (lambda *a, **k: None)

    if ya_instalado(raiz, mc, forge) and not forzar:
        say("forge", "ya estaba")
        return {"version": ident(mc, forge), "ya_estaba": True}

    say("vanilla", f"preparando {mc}")
    base = Version.preparar(raiz, mc)
    base.instalar(progreso=lambda *a, **k: None)

    _perfiles(raiz)
    exe = _java_para_instalar(raiz, decir).resolve()
    jar = instalador(raiz, mc, forge).resolve()

    say("forge", f"instalando {forge}")
    registro = raiz / "cache" / "forge-install.log"
    registro.parent.mkdir(parents=True, exist_ok=True)
    orden = [str(exe), "-Djava.awt.headless=true", "-jar", str(jar),
             "--installClient", str(raiz)]
    with open(registro, "wb") as salida:
        proceso = subprocess.run(orden, cwd=str(raiz), stdout=salida,
                                 stderr=subprocess.STDOUT,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if proceso.returncode != 0 or not ya_instalado(raiz, mc, forge):
        cola = ""
        try:
            cola = registro.read_text(encoding="utf-8", errors="replace")[-1200:]
        except OSError:
            pass
        raise RuntimeError(f"Forge no se instaló (código {proceso.returncode}).\n{cola}")
    say("forge", "listo")
    return {"version": ident(mc, forge), "ya_estaba": False}


def version_instalada(raiz: Path) -> str:
    return ident()
