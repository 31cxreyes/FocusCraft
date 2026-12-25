"""Servidor dedicado: arma el mundo Forge en su propia carpeta y lo prende.

El dedicado comparte los jars con la instancia del launcher salvo los de
cliente puro. Esos se filtran al copiar: en un servidor solo gastan memoria y
pueden romper el saludo de Forge. Todo lo que el cliente necesita para entrar
sigue estando, asi que la lista de mods del servidor es un subconjunto de la
del cliente.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import forge, java
from .entorno import sin_proxy

MC = "1.20.1"
FORGE = "47.4.28"
JAVA = 17
CARPETA = "servidor-create"
PUERTO = 25565
MEMORIA = "5G"

# Prefijos (minusculas) de jars que solo sirven en el cliente.
# JEI no va aqui: el boton "+" de mover objetos de una receta lo ejecuta el
# servidor, asi que el dedicado tambien lo necesita (misma version que el cliente).
CLIENTE = (
    "appleskin",
    "betteradvancements",
    "controlling",
    "e4mc",
    "embeddium",
    "entityculling",
    "falling leaves",
    "geode",
    "immediatelyfast",
    "inventoryprofilesnext",
    "jade",
    "journeymap",
    "justenoughresources",
    "libipn",
    "mousetweaks",
    "oculus",
    "searchables",
    "simplytooltips",
    "sound-physics",
    "travelers",
)

PROPIEDADES = {
    "online-mode": "false",
    "server-port": str(PUERTO),
    "max-players": "8",
    "view-distance": "8",
    "simulation-distance": "6",
    "entity-broadcast-range-percentage": "80",
    "network-compression-threshold": "256",
    "sync-chunk-writes": "false",
    "max-tick-time": "-1",
    "allow-flight": "true",
    "enable-command-block": "true",
    "spawn-protection": "0",
    "difficulty": "normal",
    "gamemode": "survival",
    "pvp": "true",
    "level-name": "world",
    "motd": "Vespera - Create 1.20.1",
    "white-list": "false",
}


def raiz_servidor(raiz: Path) -> Path:
    return Path(raiz) / CARPETA


def _args(dir_servidor: Path) -> Path:
    """win_args.txt que deja el instalador --installServer.

    La carpeta usa la version maven (1.20.1-47.4.28), sin el 'forge' que lleva
    el nombre de la version del launcher.
    """
    nombre = "win_args.txt" if sys.platform == "win32" else "unix_args.txt"
    return (dir_servidor / "libraries" / "net" / "minecraftforge" / "forge"
            / f"{MC}-{FORGE}" / nombre)


def instalado(dir_servidor: Path) -> bool:
    return _args(Path(dir_servidor)).exists()


def _java17(raiz: Path, decir=None) -> Path:
    elegido = java.elegir(raiz, JAVA)
    if elegido:
        return Path(elegido["ruta"])
    say = decir or (lambda *a, **k: None)
    say("java", f"bajando Java {JAVA}")
    java.instalar(raiz, JAVA)
    elegido = java.elegir(raiz, JAVA)
    if not elegido:
        raise RuntimeError(f"no hay Java {JAVA} para el servidor")
    return Path(elegido["ruta"])


def instalar(raiz: Path, decir=None, forzar: bool = False) -> dict:
    """Corre el instalador de Forge en modo servidor. Idempotente."""
    raiz = Path(raiz).resolve()
    destino = raiz_servidor(raiz)
    if instalado(destino) and not forzar:
        return {"carpeta": str(destino), "ya_estaba": True}

    say = decir or (lambda *a, **k: None)
    destino.mkdir(parents=True, exist_ok=True)
    exe = _java17(raiz, decir)
    jar = forge.instalador(raiz, MC, FORGE)

    say("servidor", f"instalando Forge {FORGE}")
    registro = raiz / "cache" / "servidor-install.log"
    orden = [str(exe), "-Djava.awt.headless=true", "-jar", str(jar),
             "--installServer", str(destino)]
    with open(registro, "wb") as salida:
        proceso = subprocess.run(orden, cwd=str(destino), stdout=salida,
                                 stderr=subprocess.STDOUT,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if proceso.returncode != 0 or not instalado(destino):
        cola = ""
        try:
            cola = registro.read_text(encoding="utf-8", errors="replace")[-1500:]
        except OSError:
            pass
        raise RuntimeError(f"Forge servidor falló (código {proceso.returncode}).\n{cola}")
    say("servidor", "cargador listo")
    return {"carpeta": str(destino), "ya_estaba": False}


# --------------------------------------------------------------------------
# mods
# --------------------------------------------------------------------------
def es_cliente(jar: Path) -> bool:
    nombre = Path(jar).name.lower()
    return any(nombre.startswith(prefijo) for prefijo in CLIENTE)


def sincronizar(raiz: Path, instancia: str = "create") -> dict:
    """Copia al servidor los jars de la instancia que no son de cliente."""
    origen = Path(raiz) / "instancias" / instancia / "juego" / "mods"
    if not origen.is_dir():
        raise RuntimeError(f"no existe la carpeta de mods de {instancia}: {origen}")
    destino = raiz_servidor(raiz) / "mods"
    destino.mkdir(parents=True, exist_ok=True)

    esperados: dict[str, Path] = {}
    saltados: list[str] = []
    for jar in sorted(origen.glob("*.jar")):
        if es_cliente(jar):
            saltados.append(jar.name)
            continue
        esperados[jar.name] = jar

    copiados = 0
    for nombre, jar in esperados.items():
        meta = destino / nombre
        if meta.exists() and meta.stat().st_size == jar.stat().st_size:
            continue
        shutil.copy2(jar, meta)
        copiados += 1

    sobrantes = [p.name for p in destino.glob("*.jar") if p.name not in esperados]
    for nombre in sobrantes:
        (destino / nombre).unlink(missing_ok=True)

    return {"mods": len(esperados), "copiados": copiados,
            "sobrantes": sobrantes, "cliente": saltados}


# --------------------------------------------------------------------------
# configuracion
# --------------------------------------------------------------------------
def _propiedades(dir_servidor: Path) -> None:
    ruta = dir_servidor / "server.properties"
    actuales: dict[str, str] = {}
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in linea and not linea.lstrip().startswith("#"):
                clave, valor = linea.split("=", 1)
                actuales[clave.strip()] = valor.strip()
    actuales.update(PROPIEDADES)
    texto = "#Vespera\n" + "\n".join(f"{k}={v}" for k, v in actuales.items()) + "\n"
    ruta.write_text(texto, encoding="utf-8")


def _memoria(dir_servidor: Path, memoria: str | None = None) -> None:
    valor = memoria or MEMORIA
    ruta = dir_servidor / "user_jvm_args.txt"
    lineas = [
        f"-Xms{int(valor[:-1]) // 2}G",
        f"-Xmx{valor}",
        "-XX:+UseG1GC",
        "-XX:+ParallelRefProcEnabled",
        "-XX:MaxGCPauseMillis=200",
        "-XX:+DisableExplicitGC",
        "-XX:-OmitStackTraceInFastThrow",
        "-Dfile.encoding=UTF-8",
    ]
    ruta.write_text("# memoria del servidor\n" + "\n".join(lineas) + "\n", encoding="utf-8")


def _lanzador(dir_servidor: Path) -> None:
    args = _args(dir_servidor).relative_to(dir_servidor).as_posix()
    guion = dir_servidor / "iniciar.bat"
    guion.write_text(
        "@echo off\r\n"
        "cd /d \"%~dp0\"\r\n"
        f"java @user_jvm_args.txt @{args} nogui\r\n"
        "pause\r\n",
        encoding="utf-8")


def configurar(raiz: Path) -> dict:
    dir_servidor = raiz_servidor(raiz)
    dir_servidor.mkdir(parents=True, exist_ok=True)
    _propiedades(dir_servidor)
    _memoria(dir_servidor)
    _lanzador(dir_servidor)
    eula = dir_servidor / "eula.txt"
    eula.write_text("eula=true\n", encoding="utf-8")
    return {"carpeta": str(dir_servidor), "puerto": PUERTO, "memoria": MEMORIA}


def fijar_memoria(raiz: Path, memoria: str) -> dict:
    """Reescribe user_jvm_args.txt con otra RAM (ej. '4G'). Solo con el servidor apagado."""
    valor = str(memoria or "").strip().upper()
    if not re.fullmatch(r"[1-9]\d{0,2}G", valor):
        raise ValueError("memoria invalida; usa algo como 4G o 6G")
    dir_servidor = raiz_servidor(Path(raiz))
    if not dir_servidor.is_dir():
        raise RuntimeError("el servidor todavia no esta instalado")
    _memoria(dir_servidor, valor)
    return {"memoria": valor, "archivo": str(dir_servidor / "user_jvm_args.txt")}


def preparar(raiz: Path, instancia: str = "create", decir=None) -> dict:
    """Instala, copia mods y deja la config. Lo que hace falta antes de prender."""
    raiz = Path(raiz).resolve()
    instalacion = instalar(raiz, decir)
    mods = sincronizar(raiz, instancia)
    config = configurar(raiz)
    return {"instalacion": instalacion, "mods": mods, "config": config}


# --------------------------------------------------------------------------
# arranque
# --------------------------------------------------------------------------
def comando(raiz: Path) -> list[str]:
    raiz = Path(raiz).resolve()
    dir_servidor = raiz_servidor(raiz)
    exe = _java17(raiz)
    args = _args(dir_servidor)
    if not args.exists():
        raise RuntimeError("el servidor no está instalado todavía")
    return [str(exe), f"@{(dir_servidor / 'user_jvm_args.txt').resolve()}",
            f"@{args.resolve()}", "nogui"]


def arrancar(raiz: Path, registro: Path | None = None,
             entrada: bool = False) -> subprocess.Popen:
    """Prende el servidor sin ventana y devuelve el proceso.

    Con ``entrada=True`` deja la consola conectada a un tubo para poder mandar
    ``stop`` después; sin eso el proceso no tiene de dónde leer y hay que
    matarlo (y el mundo pierde lo último que no se guardó).
    """
    raiz = Path(raiz).resolve()
    dir_servidor = raiz_servidor(raiz)
    orden = comando(raiz)
    log = registro or (raiz / "cache" / "servidor.log")
    log.parent.mkdir(parents=True, exist_ok=True)
    salida = open(log, "ab", buffering=0)
    ambiente = sin_proxy()
    ambiente["JAVA_TOOL_OPTIONS"] = ""
    proceso = subprocess.Popen(
        orden, cwd=str(dir_servidor), stdout=salida,
        stderr=subprocess.STDOUT,
        stdin=subprocess.PIPE if entrada else subprocess.DEVNULL,
        env=ambiente,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    proceso.registro = log  # type: ignore[attr-defined]
    proceso.salida = salida  # type: ignore[attr-defined]
    return proceso


def listo(log: Path, limite: float = 240.0) -> bool:
    """True cuando el log dice que el mundo abrió."""
    if not Path(log).exists():
        return False
    datos = Path(log).read_text(encoding="utf-8", errors="replace")[-200_000:]
    return re.search(r'Done \([\d.]+s\)! For help', datos) is not None or 'For help, type "help"' in datos


def esperar(log: Path, limite: float = 300.0, decir=None) -> bool:
    say = decir or (lambda *a, **k: None)
    inicio = time.time()
    while time.time() - inicio < limite:
        if listo(log):
            return True
        time.sleep(2.0)
    say("servidor", "no abrió a tiempo")
    return False


def resumen(raiz: Path) -> dict:
    raiz = Path(raiz).resolve()
    dir_servidor = raiz_servidor(raiz)
    mods = dir_servidor / "mods"
    return {
        "carpeta": str(dir_servidor),
        "instalado": instalado(dir_servidor),
        "mods": len(list(mods.glob("*.jar"))) if mods.is_dir() else 0,
        "mundo": (dir_servidor / "world" / "level.dat").exists(),
        "puerto": PUERTO,
        "memoria": MEMORIA,
        "log": str(raiz / "cache" / "servidor.log"),
    }


if __name__ == "__main__":
    from .rutas import preparar_datos
    base = preparar_datos()
    print(json.dumps(resumen(base), indent=2, ensure_ascii=False))
