"""Shaders: un pack de realismo que se prende y apaga desde el launcher.

Oculus (el port de Iris para Forge) decide que pack usa leyendo
`config/oculus.properties`. Si `shaderPack` esta vacio, el juego arranca sin
shaders. Por eso el interruptor no toca el juego: escribe esa linea.

El pack sale de Modrinth la primera vez que se prende. Se guarda en
`shaderpacks/` y queda ahi; apagar solo borra el nombre del archivo en la
config, asi prender de nuevo es instantaneo y sin red.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import modrinth

SLUG = "complementary-reimagined"
TITULO = "Complementary Shaders - Reimagined"
JUEGO = "1.20.1"

CARPETA = "shaderpacks"
CONFIG = "oculus.properties"


class FalloShaders(Exception):
    pass


def _config(juego: Path) -> Path:
    return Path(juego) / "config" / CONFIG


def _leer_props(ruta: Path) -> dict[str, str]:
    props: dict[str, str] = {}
    if not ruta.exists():
        return props
    for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
        limpia = linea.strip()
        if not limpia or limpia.startswith("#") or limpia.startswith("!"):
            continue
        if "=" not in limpia:
            continue
        clave, valor = limpia.split("=", 1)
        props[clave.strip()] = valor.strip()
    return props


def _escribir_props(ruta: Path, props: dict[str, str]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    lineas = [
        "#This file stores configuration options for Iris, such as the currently active shaderpack",
        f"#FocusCraft {TITULO}",
    ]
    for clave in sorted(props):
        lineas.append(f"{clave}={props[clave]}")
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    temporal.replace(ruta)


def carpeta(juego: Path) -> Path:
    destino = Path(juego) / CARPETA
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def packs(juego: Path) -> list[str]:
    destino = carpeta(juego)
    return sorted(p.name for p in destino.glob("*.zip") if p.is_file())


def _elegir_pack(juego: Path) -> str | None:
    """El pack instalado que corresponda a este mod, o el unico que haya."""
    nombres = packs(juego)
    if not nombres:
        return None
    pista = re.compile(r"complementary.*reimagined", re.IGNORECASE)
    for nombre in nombres:
        if pista.search(nombre):
            return nombre
    return nombres[0]


def leer(juego: Path) -> dict:
    """Estado del interruptor, sin tocar nada."""
    props = _leer_props(_config(juego))
    pack = props.get("shaderPack", "")
    instalado = _elegir_pack(juego)
    activo = bool(pack) and (Path(juego) / CARPETA / pack).is_file()
    return {
        "activo": activo,
        "pack": pack if activo else "",
        "instalado": instalado or "",
        "disponibles": packs(juego),
        "titulo": TITULO,
    }


def activar(juego: Path, activo: bool) -> dict:
    """Prende o apaga sin bajar nada. Devuelve el estado resultante."""
    ruta = _config(Path(juego))
    props = _leer_props(ruta)
    if activo:
        pack = _elegir_pack(Path(juego))
        if pack is None:
            raise FalloShaders("no hay ningún pack instalado")
        props["shaderPack"] = pack
    else:
        props["shaderPack"] = ""
    props.setdefault("enableShaders", "true")
    _escribir_props(ruta, props)
    return leer(Path(juego))


def instalar(juego: Path, decir=None) -> dict:
    """Baja el pack de Modrinth si falta. Si ya esta, no toca la red."""
    say = decir or (lambda *a, **k: None)
    juego = Path(juego)
    carpeta(juego)
    ya = _elegir_pack(juego)
    if ya:
        say("shaders", "ya instalado")
        return {"pack": ya, "bajado": False}

    versiones = modrinth.versiones_para(SLUG, JUEGO)
    if not versiones:
        raise FalloShaders(f"{TITULO} no tiene version para {JUEGO}")
    firmes = [v for v in versiones if v.get("version_type") == "release"]
    version = (firmes or versiones)[0]

    archivo = modrinth.archivo(version)
    nombre = str(archivo.get("filename") or f"{SLUG}.zip")
    if not nombre.lower().endswith(".zip"):
        raise FalloShaders(f"el archivo de {TITULO} no es un zip")
    esperado = (archivo.get("hashes") or {}).get("sha512")
    destino = carpeta(juego) / nombre
    say("shaders", nombre)
    modrinth.descargar(str(archivo["url"]), destino, esperado, limite=180.0)
    return {"pack": nombre, "bajado": True, "version": version.get("version_number", "")}


def sincronizar(juego: Path, activo: bool, decir=None) -> dict:
    """Deja el disco como dice el interruptor. Se llama antes de lanzar."""
    juego = Path(juego)
    if not activo:
        estado = leer(juego)
        if estado["activo"]:
            return activar(juego, False)
        return estado
    estado = leer(juego)
    if estado["activo"]:
        return estado
    instalar(juego, decir)
    return activar(juego, True)


def resumen(juego: Path) -> str:
    estado = leer(juego)
    if estado["activo"]:
        return f"activos · {estado['pack']}"
    if estado["instalado"]:
        return f"instalado · {estado['instalado']} (apagados)"
    return "apagados"
