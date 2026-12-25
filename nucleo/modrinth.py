"""Modrinth: versiones exactas, dependencias y descarga de mods.

La API es publica y no pide clave. Se piden versiones filtradas por juego y
cargador, se resuelven las dependencias obligatorias y se baja solo el archivo
principal de cada mod. Los hashes se verifican antes de dejar el jar en mods/.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.modrinth.com/v2"
AGENTE = "Vespera/1.0 (contacto: local)"


class FalloModrinth(Exception):
    pass


def _json(url: str, limite: float = 30.0) -> dict | list:
    peticion = urllib.request.Request(url, headers={
        "User-Agent": AGENTE,
        "Accept": "application/json",
    })
    ultimo: Exception | None = None
    for intento in range(3):
        try:
            with urllib.request.urlopen(peticion, timeout=limite) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as fallo:
            if fallo.code == 404:
                raise FalloModrinth(f"no existe en Modrinth: {url}") from fallo
            ultimo = fallo
        except (urllib.error.URLError, TimeoutError, OSError) as fallo:
            ultimo = fallo
        time.sleep(1.2 * (intento + 1))
    raise FalloModrinth(f"sin respuesta de Modrinth: {ultimo}")


def buscar(consulta: str, juego: str = "", cargador: str = "",
           limite: int = 20, tipo: str = "mod") -> list[dict]:
    """Busqueda publica de Modrinth, filtrada por version y cargador."""
    facetas: list[list[str]] = []
    tipo = (tipo or "mod").strip().lower()
    if tipo in ("mod", "shader", "resourcepack", "modpack"):
        facetas.append([f"project_type:{tipo}"])
    if juego:
        facetas.append([f"versions:{juego}"])
    if cargador and tipo == "mod":
        facetas.append([f"categories:{cargador}"])
    params = {
        "query": str(consulta or "").strip(),
        "limit": str(max(1, min(40, int(limite or 20)))),
        "index": "relevance",
    }
    if facetas:
        params["facets"] = json.dumps(facetas)
    datos = _json(f"{API}/search?{urllib.parse.urlencode(params)}")
    if not isinstance(datos, dict):
        return []
    hits = datos.get("hits") or []
    salida = []
    for hit in hits:
        if not isinstance(hit, dict):
            continue
        salida.append({
            "id": hit.get("project_id") or hit.get("slug") or "",
            "slug": hit.get("slug") or "",
            "titulo": hit.get("title") or hit.get("slug") or "",
            "descripcion": (hit.get("description") or "")[:240],
            "autor": hit.get("author") or "",
            "descargas": int(hit.get("downloads") or 0),
            "icono": hit.get("icon_url") or "",
            "categorias": hit.get("categories") or [],
            "versiones": hit.get("versions") or [],
            "tipo": hit.get("project_type") or tipo,
        })
    return salida


def proyecto(ident: str) -> dict:
    return _json(f"{API}/project/{urllib.parse.quote(ident)}")


def versiones(ident: str, juego: str, cargador: str) -> list[dict]:
    consulta = urllib.parse.urlencode({
        "game_versions": json.dumps([juego]),
        "loaders": json.dumps([cargador]),
    })
    datos = _json(f"{API}/project/{urllib.parse.quote(ident)}/version?{consulta}")
    return datos if isinstance(datos, list) else []


def version_por_id(ident: str) -> dict:
    return _json(f"{API}/version/{urllib.parse.quote(ident)}")


def versiones_para(ident: str, juego: str) -> list[dict]:
    """Todas las versiones del proyecto que declaran ese juego.

    Sirve para packs de shaders, que no se atan a un cargador, y para
    cualquier proyecto cuyo archivo no sea un mod de Forge.
    """
    datos = _json(f"{API}/project/{urllib.parse.quote(ident)}/version")
    if not isinstance(datos, list):
        return []
    return [v for v in datos if juego in v.get("game_versions", [])]


def elegir(lista: list[dict], pin: str | None = None) -> dict | None:
    """Version pedida por numero/id, o la ultima publicada."""
    if pin:
        for version in lista:
            if version.get("version_number") == pin or version.get("id") == pin:
                return version
        return None
    if not lista:
        return None
    firmes = [v for v in lista if v.get("version_type") == "release"]
    return (firmes or lista)[0]


def _dependencias(version: dict, juego: str, cargador: str,
                  vistos: set[str]) -> list[tuple[str, str | None]]:
    salida = []
    for dep in version.get("dependencies", []):
        if dep.get("dependency_type") != "required":
            continue
        destino = dep.get("project_id")
        if not destino or destino in vistos:
            continue
        salida.append((destino, dep.get("version_id")))
    return salida


def resolver(pines: list[tuple[str, str | None]], juego: str, cargador: str,
             decir=None) -> list[dict]:
    """Pines: [(slug o id, version_number o None)]. Devuelve versiones finales."""
    say = decir or (lambda *a, **k: None)
    cola: list[tuple[str, str | None]] = list(pines)
    vistos: set[str] = set()
    salida: list[dict] = []

    while cola:
        ident, pin = cola.pop(0)
        try:
            info = proyecto(ident)
        except FalloModrinth as fallo:
            raise FalloModrinth(f"proyecto {ident}: {fallo}") from fallo

        pid = info.get("id", ident)
        if pid in vistos:
            continue
        vistos.add(pid)

        if pin and pin.startswith("ver:"):
            version = version_por_id(pin[4:])
        else:
            lista = versiones(pid, juego, cargador)
            version = elegir(lista, pin)
            if version is None:
                raise FalloModrinth(
                    f"{info.get('title', ident)} no tiene versión {pin or 'compatible'} "
                    f"para {juego}/{cargador}")
        salida.append({"proyecto": info, "version": version})
        say("mod", info.get("title", ident))

        for dep_pid, dep_version in _dependencias(version, juego, cargador, vistos):
            if dep_version:
                try:
                    dep = version_por_id(dep_version)
                    if juego in dep.get("game_versions", []) and cargador in dep.get("loaders", []):
                        if dep_pid not in vistos:
                            vistos.add(dep_pid)
                            try:
                                dinfo = proyecto(dep_pid)
                            except FalloModrinth:
                                dinfo = {"id": dep_pid, "title": dep.get("name", dep_pid)}
                            salida.append({"proyecto": dinfo, "version": dep})
                            say("mod", dinfo.get("title", dep_pid))
                            cola.extend(_dependencias(dep, juego, cargador, vistos))
                            continue
                except FalloModrinth:
                    pass
            if dep_pid not in vistos:
                cola.append((dep_pid, None))

    return salida


def archivo(version: dict) -> dict:
    for f in version.get("files", []):
        if f.get("primary"):
            return f
    if version.get("files"):
        return version["files"][0]
    raise FalloModrinth(f"{version.get('name', 'mod')} no trae archivo")


def sha512(ruta: Path) -> str:
    h = hashlib.sha512()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def descargar(url: str, destino: Path, esperado: str | None = None,
              limite: float = 120.0) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        if not esperado or sha512(destino) == esperado:
            return
    temporal = destino.with_suffix(destino.suffix + ".part")
    peticion = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    ultimo: Exception | None = None
    for intento in range(3):
        try:
            with urllib.request.urlopen(peticion, timeout=limite) as r, open(temporal, "wb") as f:
                while True:
                    bloque = r.read(1 << 18)
                    if not bloque:
                        break
                    f.write(bloque)
            if esperado and sha512(temporal) != esperado:
                raise FalloModrinth(f"hash distinto en {destino.name}")
            temporal.replace(destino)
            return
        except FalloModrinth:
            temporal.unlink(missing_ok=True)
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as fallo:
            ultimo = fallo
            temporal.unlink(missing_ok=True)
            time.sleep(1.5 * (intento + 1))
    raise FalloModrinth(f"no se pudo bajar {destino.name}: {ultimo}")
