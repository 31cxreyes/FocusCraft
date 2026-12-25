"""Paquete Create: la lista cerrada de mods, resuelta y bajada sola.

Cada instancia guarda mods/paquete.json con lo que tiene puesto. Reinstalar es
idempotente: los jars ya verificados no se vuelven a bajar y solo se retiran
los que el paquete habia puesto antes y ya no estan en la lista. Los mods que
el jugador agrego a mano no se tocan.
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import forge, modrinth

NOMBRE = "Create: Fábrica"
MC = "1.20.1"
FORGE = "47.4.28"
JAVA = 17
CARGA = 4

# (slug, version_number exacta). Las librerias salen solas por dependencias.
PINES: list[tuple[str, str]] = [
    ("create", "mc1.20.1-6.0.8"),
    ("createaddition", "forge-1.20.1-1.3.3"),
    ("create-steam-n-rails", "1.7.4+forge-mc1.20.1"),
    ("create-deco", "2.0.3-1.20.1-forge"),
    ("copycats", "3.0.10+mc.1.20.1-forge"),
    ("create-enchantment-industry", "2.5.4b"),
    ("create-jetpack", "4.4.6"),
    ("create-ore-excavation", "1.20.1-1.6.6"),
    ("create-diesel-generators", "1.20.1-1.3.12"),
    ("create-connected", "1.2.4-mc1.20.1"),
    ("create-mechanical-extruder", "1.20.1-1.6.11-6.0.6"),
    ("immersive-aircraft", "1.5.0+1.20.1"),
    ("cgs", "1.4.4"),
    ("ntgl", "3.1.2"),
    ("create-misc-and-things", "4.1.0"),
    ("create-armory", "0.6.1n"),
    ("create-teleporters", "3.0.1b"),
    ("create-stuff-additions", "2.1.5.a"),
    ("better-combat", "1.9.0+1.20.1-forge"),
    ("simply-swords", "1.70.2-1.20.1"),
    ("apotheosis", "7.4.8"),
    ("irons-spells-n-spellbooks", "1.20.1-3.16.4"),
    ("irons-lib", "1.20.1-2.4.0"),
    ("combat-roll", "1.3.3+1.20.1-forge"),
    ("l_enders-cataclysm", "3.31"),
    ("mowzies-mobs", "1.8.2"),
    ("terralith", "2.5.4"),
    ("biomes-o-plenty", "19.0.0.96"),
    ("when-dungeons-arise", "2.1.58-1.20.x"),
    ("yungs-better-dungeons", "1.20-Forge-4.0.4"),
    ("yungs-better-mineshafts", "1.20-Forge-4.0.4"),
    ("yungs-better-strongholds", "1.20-Forge-4.0.3"),
    ("yungs-better-nether-fortresses", "1.20-Forge-2.0.6"),
    ("yungs-better-ocean-monuments", "1.20-Forge-3.0.4"),
    ("repurposed-structures-forge", "7.1.25+1.20.1-forge"),
    ("towns-and-towers", "1.12"),
    ("structory", "1.3.5"),
    ("structory-towers", "1.0.7"),
    ("alexs-mobs", "1.22.9"),
    ("alexs-caves", "2.0.2"),
    ("farmers-delight", "1.20.1-1.3.4"),
    ("nethers-delight", "1.20.1-4.0"),
    ("cold-sweat", "2.4.5"),
    ("corail-tombstone", "forge-1.20.1-9.1.5"),
    ("sophisticated-backpacks", "1.20.1-3.26.27.2293"),
    ("waystones", "14.1.21+forge-1.20.1"),
    ("comforts", "6.4.0+1.20.1"),
    ("appleskin", "2.5.1+mc1.20.1"),
    ("jei", "15.75.0.244"),
    ("jade", "11.13.3+forge"),
    ("journeymap", "1.20.1-6.0.9+forge"),
    ("mouse-tweaks", "1.20.1-2.25.1-forge"),
    ("controlling", "12.0.2"),
    ("searchables", "1.0.3"),
    ("better-advancements", "0.6.0.73"),
    ("travelers-titles", "1.20-Forge-4.0.2"),
    ("sound-physics-remastered", "forge-1.20.1-1.5.1"),
    ("falling-leaves", "1.0"),
    ("clumps", "12.0.0.4"),
    ("packet-fixer", "3.3.2"),
    ("construction-wand", "1.20.1-2.11"),
    ("inventory-sorter-configurable", "23.1.9"),
    ("embeddium", "0.3.31+mc1.20.1"),
    ("oculus", "1.20.1-1.8.0"),
    ("ferrite-core", "6.0.1"),
    ("modernfix", "5.28.9+mc1.20.1"),
    ("entityculling", "1.12.3"),
    ("immediatelyfast", "1.5.6+1.20.4-forge"),
    ("canary", "mc1.20.1-0.3.3"),
    ("saturn", "mc1.20.1-0.1.3"),
    ("memoryleakfix", "v1.1.5"),
    ("e4mc", "6.2.3-forge"),
]


def _manifest(juego: Path) -> Path:
    return juego / "mods" / "paquete.json"


def leer(juego: Path) -> dict:
    ruta = _manifest(juego)
    if not ruta.exists():
        return {"nombre": NOMBRE, "mc": MC, "mods": []}
    try:
        guardado = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"nombre": NOMBRE, "mc": MC, "mods": []}
    if not isinstance(guardado, dict):
        return {"nombre": NOMBRE, "mc": MC, "mods": []}
    guardado.setdefault("mods", [])
    return guardado


def instalado(juego: Path) -> bool:
    datos = leer(juego)
    return bool(datos.get("mods")) and datos.get("forja") == forge.ident(MC, FORGE)


def instalar(raiz: Path, juego: Path, decir=None) -> dict:
    """Forge + todos los mods. Devuelve el manifiesto final."""
    raiz, juego = Path(raiz), Path(juego)
    say = decir or (lambda *a, **k: None)
    juego.mkdir(parents=True, exist_ok=True)

    forge.instalar(raiz, MC, FORGE, decir=say)

    say("resolviendo", "mods")
    elegidos = modrinth.resolver(list(PINES), MC, "forge",
                                 decir=lambda *a, **k: None)
    carpeta = juego / "mods"
    carpeta.mkdir(parents=True, exist_ok=True)

    tareas = []
    registros = []
    for item in elegidos:
        info, version = item["proyecto"], item["version"]
        try:
            f = modrinth.archivo(version)
        except modrinth.FalloModrinth:
            continue
        destino = carpeta / f["filename"]
        tareas.append((f["url"], destino, (f.get("hashes") or {}).get("sha512")))
        registros.append({
            "id": info.get("id", ""),
            "slug": info.get("slug", ""),
            "titulo": info.get("title", ""),
            "version": version.get("version_number", ""),
            "archivo": f["filename"],
            "sha512": (f.get("hashes") or {}).get("sha512", ""),
            "activo": True,
        })

    say("descargando", f"{len(tareas)} mods")
    fallos = []

    def bajar(tarea):
        try:
            modrinth.descargar(*tarea)
        except Exception as fallo:  # noqa: BLE001 - se junta y se informa al final
            fallos.append(f"{tarea[1].name}: {fallo}")

    with ThreadPoolExecutor(max_workers=CARGA) as pool:
        list(pool.map(bajar, tareas))
    if fallos:
        raise modrinth.FalloModrinth("faltaron mods:\n" + "\n".join(fallos[:8]))

    nombres = {r["archivo"] for r in registros}
    anteriores = {
        str(m.get("archivo", ""))
        for m in leer(juego).get("mods", [])
        if isinstance(m, dict)
    }
    for jar in carpeta.glob("*.jar"):
        if jar.name in anteriores and jar.name not in nombres:
            jar.unlink(missing_ok=True)

    datos = {
        "nombre": NOMBRE,
        "mc": MC,
        "forja": forge.ident(MC, FORGE),
        "java": JAVA,
        "actualizado": int(time.time()),
        "mods": sorted(registros, key=lambda r: r["titulo"].lower()),
    }
    temporal = _manifest(juego).with_suffix(".json.tmp")
    temporal.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    temporal.replace(_manifest(juego))
    say("listo", f"{len(registros)} mods")
    return datos


def resumen(juego: Path) -> dict:
    datos = leer(juego)
    mods = datos.get("mods", [])
    return {
        "nombre": datos.get("nombre", NOMBRE),
        "mc": datos.get("mc", MC),
        "forja": datos.get("forja", forge.ident(MC, FORGE)),
        "total": len(mods),
        "activos": sum(1 for m in mods if m.get("activo", True)),
        "mods": mods,
    }
