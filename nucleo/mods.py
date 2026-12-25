"""Mods de una instancia: listar, prender, apagar, quitar e instalar.

La carpeta ``mods/`` es la fuente de verdad. Un jar apagado se renombra a
``.jar.disabled`` para que el cargador lo ignore. Instalar desde Modrinth
resuelve dependencias obligatorias (Fabric API, librerias) y verifica SHA-512.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import modrinth

MANIFIESTO = "vespera-mods.json"
_NOMBRE_OK = re.compile(r"^[\w.\- ()\[\]]+\.jar(?:\.disabled)?$", re.IGNORECASE)


class FalloMods(Exception):
    pass


def carpeta(juego: Path) -> Path:
    destino = Path(juego) / "mods"
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def _manifiesto(juego: Path) -> Path:
    return carpeta(juego) / MANIFIESTO


def _leer_manifiesto(juego: Path) -> dict:
    ruta = _manifiesto(juego)
    if not ruta.is_file():
        return {"mods": []}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"mods": []}
    if not isinstance(datos, dict):
        return {"mods": []}
    datos.setdefault("mods", [])
    return datos


def _guardar_manifiesto(juego: Path, datos: dict) -> None:
    ruta = _manifiesto(juego)
    temporal = ruta.with_suffix(".json.tmp")
    temporal.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    temporal.replace(ruta)


def _seguro(nombre: str) -> str:
    base = Path(str(nombre or "")).name
    if not base or base in (".", "..") or not _NOMBRE_OK.match(base):
        raise FalloMods("nombre de mod invalido")
    return base


def _titulo(nombre: str) -> str:
    base = nombre
    if base.lower().endswith(".disabled"):
        base = base[: -len(".disabled")]
    if base.lower().endswith(".jar"):
        base = base[: -len(".jar")]
    return base.replace("_", " ").replace("-", " ")


def listar(juego: Path) -> list[dict]:
    destino = carpeta(juego)
    meta = {str(m.get("archivo", "")): m for m in _leer_manifiesto(juego).get("mods", [])
            if isinstance(m, dict)}
    salida = []
    vistos = set()
    for ruta in sorted(destino.iterdir(), key=lambda p: p.name.lower()):
        if not ruta.is_file():
            continue
        nombre = ruta.name
        activo = True
        if nombre.lower().endswith(".jar.disabled"):
            activo = False
        elif not nombre.lower().endswith(".jar"):
            continue
        vistos.add(nombre)
        extra = meta.get(nombre) or meta.get(nombre.replace(".disabled", "")) or {}
        salida.append({
            "archivo": nombre,
            "titulo": extra.get("titulo") or _titulo(nombre),
            "version": extra.get("version") or "",
            "slug": extra.get("slug") or "",
            "id": extra.get("id") or "",
            "activo": activo,
            "bytes": ruta.stat().st_size,
            "origen": extra.get("origen") or "local",
        })
    return salida


def _ruta_mod(juego: Path, archivo: str) -> Path:
    nombre = _seguro(archivo)
    destino = carpeta(juego)
    directo = destino / nombre
    if directo.is_file():
        return directo
    if nombre.lower().endswith(".jar"):
        otro = destino / f"{nombre}.disabled"
        if otro.is_file():
            return otro
    if nombre.lower().endswith(".jar.disabled"):
        otro = destino / nombre[: -len(".disabled")]
        if otro.is_file():
            return otro
    raise FalloMods(f"no esta el mod {nombre}")


def activar(juego: Path, archivo: str, activo: bool) -> dict:
    ruta = _ruta_mod(juego, archivo)
    destino = carpeta(juego)
    if activo:
        if ruta.name.lower().endswith(".disabled"):
            nuevo = destino / ruta.name[: -len(".disabled")]
            if nuevo.exists():
                raise FalloMods(f"ya existe {nuevo.name}")
            ruta.replace(nuevo)
            ruta = nuevo
    else:
        if not ruta.name.lower().endswith(".disabled"):
            nuevo = destino / f"{ruta.name}.disabled"
            if nuevo.exists():
                raise FalloMods(f"ya existe {nuevo.name}")
            ruta.replace(nuevo)
            ruta = nuevo
    return {"archivo": ruta.name, "activo": activo}


def quitar(juego: Path, archivo: str) -> None:
    ruta = _ruta_mod(juego, archivo)
    ruta.unlink()
    datos = _leer_manifiesto(juego)
    datos["mods"] = [m for m in datos.get("mods", [])
                     if isinstance(m, dict) and m.get("archivo") not in (archivo, ruta.name)]
    _guardar_manifiesto(juego, datos)


def _registrar(juego: Path, registros: list[dict]) -> None:
    datos = _leer_manifiesto(juego)
    por_archivo = {str(m.get("archivo")): m for m in datos.get("mods", []) if isinstance(m, dict)}
    for item in registros:
        por_archivo[item["archivo"]] = item
    datos["mods"] = sorted(por_archivo.values(), key=lambda m: str(m.get("titulo", "")).lower())
    _guardar_manifiesto(juego, datos)


def instalar(juego: Path, slug: str, mc: str, cargador: str, decir=None) -> dict:
    """Baja un proyecto de Modrinth y sus dependencias obligatorias."""
    say = decir or (lambda *a, **k: None)
    juego = Path(juego)
    cargador = str(cargador or "").strip().lower()
    mc = str(mc or "").strip()
    slug = str(slug or "").strip()
    if not slug:
        raise FalloMods("falta el mod")
    if not mc:
        raise FalloMods("la instancia no tiene version de Minecraft")
    if cargador in ("", "vanilla"):
        raise FalloMods("esta instancia es Vanilla: elegi Fabric, Forge, NeoForge o Quilt")

    say("resolviendo", slug)
    elegidos = modrinth.resolver([(slug, None)], mc, cargador, decir=say)
    carpeta_mods = carpeta(juego)
    instalados = []
    for item in elegidos:
        info, version = item["proyecto"], item["version"]
        archivo = modrinth.archivo(version)
        nombre = Path(str(archivo.get("filename") or "mod.jar")).name
        if not nombre.lower().endswith(".jar"):
            continue
        destino = carpeta_mods / nombre
        esperado = (archivo.get("hashes") or {}).get("sha512")
        say("descargando", info.get("title") or nombre)
        modrinth.descargar(str(archivo["url"]), destino, esperado)
        # si estaba apagado con el mismo nombre, se deja activo
        disabled = carpeta_mods / f"{nombre}.disabled"
        disabled.unlink(missing_ok=True)
        registro = {
            "id": info.get("id", ""),
            "slug": info.get("slug", slug),
            "titulo": info.get("title", nombre),
            "version": version.get("version_number", ""),
            "archivo": nombre,
            "sha512": esperado or "",
            "origen": "modrinth",
            "activo": True,
        }
        instalados.append(registro)
    _registrar(juego, instalados)
    return {"instalados": instalados, "mods": listar(juego)}


def buscar(consulta: str, mc: str, cargador: str, limite: int = 20) -> list[dict]:
    return modrinth.buscar(consulta, juego=mc, cargador=cargador, limite=limite, tipo="mod")
