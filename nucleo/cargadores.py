"""Cargadores: vanilla, Forge, NeoForge, Fabric y Quilt para cualquier version.

Las listas salen de los metadatos oficiales de cada proyecto (Maven de Forge y
NeoForge, meta de Fabric y Quilt). Instalar un cargador deja su version en
datos/versions/<ident>/<ident>.json lista para que `Version` la resuelva por
herencia; Forge y NeoForge corren su instalador oficial con --installClient.
"""

from __future__ import annotations

import json
import re
import subprocess
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from . import catalogo, java
from .mojang import Version, traer

AGENTE = "Vespera/1.0"
FORGE_META = "https://maven.minecraftforge.net/net/minecraftforge/forge/maven-metadata.xml"
FORGE_MAVEN = "https://maven.minecraftforge.net/net/minecraftforge/forge"
NEOFORGE_META = "https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml"
NEOFORGE_MAVEN = "https://maven.neoforged.net/releases/net/neoforged/neoforge"
NEOFORGE_LEGACY_META = "https://maven.neoforged.net/releases/net/neoforged/forge/maven-metadata.xml"
NEOFORGE_LEGACY_MAVEN = "https://maven.neoforged.net/releases/net/neoforged/forge"
FABRIC_META = "https://meta.fabricmc.net/v2/versions/loader"
QUILT_META = "https://meta.quiltmc.org/v3/versions/loader"
CACHE_HORAS = 1.0
MAX_LISTA = 30
TIMEOUT_INSTALADOR = 600

NOMBRES = {
    "vanilla": "Vanilla",
    "forge": "Forge",
    "neoforge": "NeoForge",
    "fabric": "Fabric",
    "quilt": "Quilt",
}

_meta_memoria: dict[str, tuple[float, str]] = {}
_errores_meta: dict[str, str] = {}


# --------------------------------------------------------------------------
# red y cache
# --------------------------------------------------------------------------
def _traer_texto(raiz: Path, url: str, refrescar: bool = False) -> str:
    ahora = time.time()
    guardado = _meta_memoria.get(url)
    if guardado and not refrescar and ahora < guardado[0]:
        return guardado[1]

    carpeta = Path(raiz) / "cache" / "cargadores"
    archivo = carpeta / (re.sub(r"[^a-zA-Z0-9]+", "-", url)[-120:] + ".txt")
    if not refrescar and archivo.exists():
        if ahora - archivo.stat().st_mtime < CACHE_HORAS * 3600:
            texto = archivo.read_text(encoding="utf-8", errors="replace")
            _meta_memoria[url] = (ahora + 300, texto)
            return texto

    peticion = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    try:
        with urllib.request.urlopen(peticion, timeout=30) as respuesta:
            texto = respuesta.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        if archivo.exists():
            return archivo.read_text(encoding="utf-8", errors="replace")
        raise
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        archivo.write_text(texto, encoding="utf-8")
    except OSError:
        pass
    _meta_memoria[url] = (ahora + 300, texto)
    return texto


def _traer_json(raiz: Path, url: str) -> object:
    return json.loads(_traer_texto(raiz, url))


def _clave_version(texto: str) -> tuple:
    numeros = [int(x) for x in re.findall(r"\d+", texto)[:6]]
    return (tuple(numeros), texto)


def _maven_versiones(raiz: Path, url: str, prefijo: str = "",
                     sufijo: str = "") -> list[str]:
    try:
        xml = _traer_texto(raiz, url)
        raiz_xml = ET.fromstring(xml)
        _errores_meta.pop(url, None)
    except (ET.ParseError, urllib.error.URLError, TimeoutError, OSError, ValueError) as fallo:
        _errores_meta[url] = str(fallo)
        return []
    salida: list[str] = []
    for nodo in raiz_xml.iter("version"):
        version = (nodo.text or "").strip()
        if not version:
            continue
        if prefijo and not version.startswith(prefijo):
            continue
        if sufijo and not version.endswith(sufijo):
            continue
        recorte = version[len(prefijo):] if prefijo else version
        if sufijo:
            recorte = recorte[: -len(sufijo)] if recorte.endswith(sufijo) else recorte
        salida.append(recorte or version)
    return salida


# --------------------------------------------------------------------------
# listado
# --------------------------------------------------------------------------
def _tupla(ident: str) -> tuple[int, ...]:
    return catalogo._tupla(ident)


def _prefijo_neoforge(mc: str) -> str:
    numero = _tupla(mc)
    if len(numero) >= 3 and numero[0] == 1:
        return f"{numero[1]}.{numero[2]}."
    if len(numero) >= 2:
        if numero[0] == 1:
            return f"{numero[1]}.0."
        return f"{numero[0]}.{numero[1]}."
    return ""


def _neoforge_moderno(mc: str) -> bool:
    return _tupla(mc) >= (1, 20, 2)


def versiones_forge(raiz: Path, mc: str) -> list[str]:
    crudas = _maven_versiones(raiz, FORGE_META, prefijo=f"{mc}-")
    limpias = sorted(set(crudas), key=_clave_version, reverse=True)
    return limpias[:MAX_LISTA]


def versiones_neoforge(raiz: Path, mc: str) -> list[str]:
    if _neoforge_moderno(mc):
        prefijo = _prefijo_neoforge(mc)
        if not prefijo:
            return []
        crudas = _maven_versiones(raiz, NEOFORGE_META, prefijo=prefijo)
        # solo releases numericas: 21.1.219, sin betas con sufijo
        limpias = sorted({v for v in crudas if re.fullmatch(r"\d+(?:\.\d+)+", v)},
                         key=_clave_version, reverse=True)
        return limpias[:MAX_LISTA]
    crudas = _maven_versiones(raiz, NEOFORGE_LEGACY_META, prefijo=f"{mc}-")
    limpias = sorted(set(crudas), key=_clave_version, reverse=True)
    return limpias[:MAX_LISTA]


def _versiones_meta_loader(raiz: Path, base: str, mc: str) -> tuple[list[str], str]:
    try:
        datos = _traer_json(raiz, f"{base}/{mc}")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
        return [], ""
    if not isinstance(datos, list):
        return [], ""
    versiones: list[str] = []
    estable = ""
    for item in datos:
        if not isinstance(item, dict):
            continue
        cargador = item.get("loader") or {}
        version = str(cargador.get("version") or "").strip()
        if not version:
            continue
        if not estable and cargador.get("stable", True):
            estable = version
        versiones.append(version)
    if not estable and versiones:
        estable = versiones[0]
    return versiones[:MAX_LISTA], estable


def versiones_fabric(raiz: Path, mc: str) -> tuple[list[str], str]:
    return _versiones_meta_loader(raiz, FABRIC_META, mc)


def versiones_quilt(raiz: Path, mc: str) -> tuple[list[str], str]:
    return _versiones_meta_loader(raiz, QUILT_META, mc)


def listar(raiz: Path, mc: str) -> list[dict]:
    """Cargadores disponibles para una version de Minecraft."""
    mc = str(mc or "").strip()
    if not mc:
        raise ValueError("falta la version de minecraft")
    forge = versiones_forge(raiz, mc)
    neo = versiones_neoforge(raiz, mc)
    fabric, fabric_estable = versiones_fabric(raiz, mc)
    quilt, quilt_estable = versiones_quilt(raiz, mc)
    return [
        {"id": "vanilla", "nombre": NOMBRES["vanilla"], "versiones": [mc], "recomendada": mc},
        {"id": "neoforge", "nombre": NOMBRES["neoforge"], "versiones": neo,
         "recomendada": neo[0] if neo else ""},
        {"id": "forge", "nombre": NOMBRES["forge"], "versiones": forge,
         "recomendada": forge[0] if forge else ""},
        {"id": "fabric", "nombre": NOMBRES["fabric"], "versiones": fabric,
         "recomendada": fabric_estable or (fabric[0] if fabric else "")},
        {"id": "quilt", "nombre": NOMBRES["quilt"], "versiones": quilt,
         "recomendada": quilt_estable or (quilt[0] if quilt else "")},
    ]


# --------------------------------------------------------------------------
# identificadores
# --------------------------------------------------------------------------
def ident(mc: str, cargador: str, version: str = "") -> str:
    cargador = str(cargador or "vanilla").lower()
    if cargador in ("", "vanilla"):
        return mc
    if cargador == "neoforge":
        if _neoforge_moderno(mc):
            return f"neoforge-{version}"
        return f"{mc}-forge-{version}"
    if cargador == "forge":
        return f"{mc}-forge-{version}"
    if cargador in ("fabric", "quilt"):
        return f"{mc}-{cargador}-{version}"
    raise ValueError(f"cargador desconocido: {cargador}")


def _seguro(texto: str) -> str:
    limpio = re.sub(r"[^A-Za-z0-9._-]", "", texto or "")
    if not limpio or ".." in limpio:
        raise ValueError("version de cargador invalida")
    return limpio


# --------------------------------------------------------------------------
# instalacion
# --------------------------------------------------------------------------
def _perfiles(raiz: Path) -> None:
    ruta = raiz / "launcher_profiles.json"
    if ruta.exists():
        return
    ruta.write_text(json.dumps({
        "profiles": {},
        "settings": {"language": "es_es"},
        "version": 3,
    }, indent=2), encoding="utf-8")


def _java_para(raiz: Path, mc: str, decir=None) -> Path:
    say = decir or (lambda *a, **k: None)
    mayor = catalogo.java_para(mc)
    elegido = java.elegir(raiz, mayor)
    if elegido is None:
        say("java", f"bajando Java {mayor}")
        java.instalar(raiz, mayor, progreso=lambda leido, total: say(
            "java", f"{int(leido * 100 / total) if total else 0}%"))
        elegido = java.elegir(raiz, mayor)
    if elegido is None:
        raise RuntimeError(f"no hay Java {mayor} para correr el instalador")
    return Path(elegido["ruta"])


def _datos_instalador(mc: str, cargador: str, version: str) -> tuple[str, str, str]:
    """(url del installer, ident resultante, nombre del jar)."""
    if cargador == "forge":
        nombre = f"forge-{mc}-{version}-installer.jar"
        return f"{FORGE_MAVEN}/{mc}-{version}/{nombre}", ident(mc, "forge", version), nombre
    if cargador == "neoforge":
        if _neoforge_moderno(mc):
            nombre = f"neoforge-{version}-installer.jar"
            return f"{NEOFORGE_MAVEN}/{version}/{nombre}", ident(mc, "neoforge", version), nombre
        completa = f"{mc}-{version}"
        nombre = f"forge-{completa}-installer.jar"
        return f"{NEOFORGE_LEGACY_MAVEN}/{completa}/{nombre}", ident(mc, "neoforge", version), nombre
    raise ValueError(f"cargador sin instalador: {cargador}")


def _sha1_remoto(url: str) -> str | None:
    """Obtiene el SHA-1 publicado junto al jar en Maven, si existe."""
    try:
        peticion = urllib.request.Request(f"{url}.sha1", headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(peticion, timeout=15) as respuesta:
            texto = respuesta.read(128).decode("ascii", "ignore").strip().split()[0].lower()
        return texto if re.fullmatch(r"[0-9a-f]{40}", texto) else None
    except (urllib.error.URLError, TimeoutError, OSError, IndexError, ValueError):
        return None


def _instalar_con_instalador(raiz: Path, mc: str, cargador: str, version: str,
                             decir=None, forzar: bool = False) -> dict:
    raiz = Path(raiz).resolve()
    say = decir or (lambda *a, **k: None)
    resultado = ident(mc, cargador, version)
    carpeta = raiz / "versions" / resultado
    if (carpeta / f"{resultado}.json").exists() and not forzar:
        say(cargador, "ya estaba")
        return {"version": resultado, "ya_estaba": True}

    say("vanilla", f"preparando {mc}")
    base = Version.preparar(raiz, _seguro(mc))

    def aviso_vanilla(etapa: str, cuantos: int) -> None:
        if etapa in ("librerias", "assets"):
            say("vanilla", f"{etapa} {cuantos}")
        elif etapa == "listo":
            say("vanilla", "listo")

    base.instalar(progreso=aviso_vanilla)

    _perfiles(raiz)
    url, resultado, nombre = _datos_instalador(mc, cargador, _seguro(version))
    jar = raiz / "cache" / nombre
    say(cargador, "descargando instalador")
    traer(url, jar, _sha1_remoto(url))
    exe = _java_para(raiz, mc, decir).resolve()

    say(cargador, f"instalando {version}")
    registro = raiz / "cache" / f"{cargador}-install.log"
    registro.parent.mkdir(parents=True, exist_ok=True)
    orden = [str(exe), "-Djava.awt.headless=true", "-jar", str(jar),
             "--installClient", str(raiz)]
    try:
        with open(registro, "wb") as salida:
            proceso = subprocess.run(orden, cwd=str(raiz), stdout=salida,
                                     stderr=subprocess.STDOUT,
                                     timeout=TIMEOUT_INSTALADOR,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as fallo:
        raise RuntimeError(
            f"{cargador.title()} tardó más de {TIMEOUT_INSTALADOR}s y se detuvo"
        ) from fallo
    if proceso.returncode != 0 or not (carpeta / f"{resultado}.json").exists():
        cola = ""
        try:
            cola = registro.read_text(encoding="utf-8", errors="replace")[-1200:]
        except OSError:
            pass
        raise RuntimeError(f"{cargador.title()} no se instaló (código {proceso.returncode}).\n{cola}")
    say(cargador, "listo")
    return {"version": resultado, "ya_estaba": False}


def _instalar_perfil(raiz: Path, mc: str, cargador: str, version: str,
                     decir=None, forzar: bool = False) -> dict:
    raiz = Path(raiz).resolve()
    say = decir or (lambda *a, **k: None)
    mc = _seguro(mc)
    version = _seguro(version)
    resultado = ident(mc, cargador, version)
    carpeta = raiz / "versions" / resultado
    destino = carpeta / f"{resultado}.json"
    if destino.exists() and not forzar:
        say(cargador, "ya estaba")
        return {"version": resultado, "ya_estaba": True}

    say("vanilla", f"preparando {mc}")
    Version.preparar(raiz, mc)

    base = FABRIC_META if cargador == "fabric" else QUILT_META
    say(cargador, f"descargando perfil {version}")
    try:
        perfil = _traer_json(raiz, f"{base}/{mc}/{version}/profile/json")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as fallo:
        raise RuntimeError(f"no pude leer el perfil de {NOMBRES.get(cargador, cargador)}: {fallo}") from fallo
    if not isinstance(perfil, dict):
        raise RuntimeError("perfil de cargador inesperado")

    perfil["id"] = resultado
    perfil.setdefault("inheritsFrom", mc)
    perfil.setdefault("type", "release")
    perfil["time"] = perfil.get("time") or time.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    perfil["releaseTime"] = perfil.get("releaseTime") or perfil["time"]
    carpeta.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(".json.tmp")
    temporal.write_text(json.dumps(perfil, indent=2), encoding="utf-8")
    temporal.replace(destino)
    say(cargador, "listo")
    return {"version": resultado, "ya_estaba": False}


def instalar(raiz: Path, mc: str, cargador: str, version: str = "",
             decir=None, forzar: bool = False) -> dict:
    """Deja listo el cargador pedido para `mc`. Idempotente."""
    raiz = Path(raiz).resolve()
    say = decir or (lambda *a, **k: None)
    cargador = str(cargador or "vanilla").lower()
    mc = _seguro(str(mc or "").strip())
    if cargador in ("", "vanilla"):
        say("vanilla", f"preparando {mc}")
        Version.preparar(raiz, mc)
        return {"version": mc, "ya_estaba": False}
    if cargador not in ("forge", "neoforge", "fabric", "quilt"):
        raise ValueError(f"cargador desconocido: {cargador}")
    if not version:
        raise ValueError("falta la version del cargador")
    version = _seguro(version)
    if cargador in ("forge", "neoforge"):
        return _instalar_con_instalador(raiz, mc, cargador, version, decir, forzar)
    return _instalar_perfil(raiz, mc, cargador, version, decir, forzar)
