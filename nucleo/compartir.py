"""Compartir la instancia: paquete .mrpack y zip manual para un amigo.

El .mrpack lo importan Modrinth App, Prism, ATLauncher y demas launchers
modernos: ellos bajan los mods solos. Lo que no esta en Modrinth (o no esta
pineado) viaja dentro del mismo .mrpack como `overrides/mods`. El zip manual
trae los jars y el instalador de Forge para quien use el launcher oficial.
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

from . import forge, modrinth, paquete

LEEME = """Create: Fabrica - 1.20.1 Forge
================================

Para el launcher OFICIAL de Minecraft:

1. Instala Java 17 (Adoptium Temurin 17, x64).
   https://adoptium.net/temurin/releases/?version=17

2. Ejecuta `forge-1.20.1-47.4.28-installer.jar` con doble clic
   (o `java -jar forge-1.20.1-47.4.28-installer.jar`).
   Elige "Install client" y deja la carpeta que propone.
   Si no detecta el juego: abre el launcher oficial una vez y cierra.

3. Abre la carpeta .minecraft:
   - Tecla Windows + R, escribe %appdata%\\.minecraft, Enter.
   - Crea la carpeta `mods` si no existe.

4. Copia TODOS los .jar de la carpeta `mods` de este zip dentro de
   %appdata%\\.minecraft\\mods

5. Abre el launcher oficial, selecciona el perfil
   "forge-1.20.1-47.4.28" y dale Jugar.

6. En Opciones de video sube la RAM: Perfil > Editar > Argumentos JVM
   y deja entre 4096M y 6144M segun tu equipo.

7. Multijugador > Agregar servidor y pega esta direccion:
      cried-opening.tun.ply.gg
   Puerto: 25565 (el de por defecto).
   Esa direccion es fija: no cambia aunque el host reinicie la PC.
   Si el host no tiene el mundo prendido, el servidor figura offline.

Aviso: usa el mismo nombre de jugador distinto al del host.
Si el launcher es Prism, ATLauncher o Modrinth App, mejor importa
`Create-Fabrica-1.20.1.mrpack` y te baja los mods solo.
"""


def _sha1(ruta: Path) -> str:
    h = hashlib.sha1()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def _sha512(ruta: Path) -> str:
    return modrinth.sha512(ruta)


def mrpack(raiz: Path, juego: Path, destino: Path, decir=None) -> dict:
    """Escribe un .mrpack con los mods pineados y sus dependencias de Forge.

    Los jars que Modrinth no conoce (por ejemplo los que solo estan en
    CurseForge) no se pueden listar como descarga, asi que van adentro del
    paquete en ``overrides/mods``. Asi el amigo importa un solo archivo y no
    tiene que cazar el jar que falta.
    """
    say = decir or (lambda *a, **k: None)
    raiz, juego, destino = Path(raiz), Path(juego), Path(destino)
    elegidos = modrinth.resolver(list(paquete.PINES), paquete.MC, "forge")
    say("resolviendo", f"{len(elegidos)} mods")

    archivos = []
    faltan = []
    for item in elegidos:
        version = item["version"]
        try:
            f = modrinth.archivo(version)
        except modrinth.FalloModrinth:
            continue
        ruta = juego / "mods" / f["filename"]
        if not ruta.exists():
            faltan.append(f["filename"])
            continue
        archivos.append({
            "path": f"mods/{f['filename']}",
            "hashes": {"sha1": _sha1(ruta), "sha512": _sha512(ruta)},
            "env": {"client": "required", "server": "required"},
            "downloads": [f["url"]],
            "fileSize": ruta.stat().st_size,
        })
    if faltan:
        raise FileNotFoundError("faltan jars en la instancia: " + ", ".join(faltan[:6]))

    listados = {Path(a["path"]).name for a in archivos}
    extras = [j for j in sorted((juego / "mods").glob("*.jar"))
              if j.name not in listados]
    if extras:
        say("extras", f"{len(extras)} jars van dentro del paquete")

    indice = {
        "formatVersion": 1,
        "game": "minecraft",
        "versionId": "1.0.0",
        "name": paquete.NOMBRE,
        "summary": "Create y addons, combate, exploracion y supervivencia para 1.20.1.",
        "files": archivos,
        "dependencies": {"minecraft": paquete.MC, "forge": paquete.FORGE},
    }
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(destino.suffix + ".tmp")
    with zipfile.ZipFile(temporal, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("modrinth.index.json",
                   json.dumps(indice, indent=2, ensure_ascii=False))
        for jar in extras:
            z.write(jar, f"overrides/mods/{jar.name}")
    temporal.replace(destino)
    say("listo", destino.name)
    return {"archivo": str(destino), "mods": len(archivos) + len(extras),
            "descargas": len(archivos), "extras": len(extras),
            "mb": round(destino.stat().st_size / (1024 * 1024), 2)}


def manual(raiz: Path, juego: Path, destino: Path, decir=None) -> dict:
    """Zip con jars, instalador de Forge y LEEME para el launcher oficial."""
    say = decir or (lambda *a, **k: None)
    raiz, juego, destino = Path(raiz), Path(juego), Path(destino)
    jars = sorted((juego / "mods").glob("*.jar"))
    if not jars:
        raise FileNotFoundError("la instancia no tiene mods instalados")
    say("empaquetando", f"{len(jars)} jars")

    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(destino.suffix + ".tmp")
    with zipfile.ZipFile(temporal, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        z.writestr("LEEME.txt", LEEME)
        for jar in jars:
            z.write(jar, f"mods/{jar.name}")
        instalador = raiz / "cache" / f"forge-{paquete.MC}-{paquete.FORGE}-installer.jar"
        hay_instalador = instalador.exists()
        if hay_instalador:
            z.write(instalador, instalador.name)
    temporal.replace(destino)
    say("listo", destino.name)
    return {"archivo": str(destino), "mods": len(jars),
            "mb": round(destino.stat().st_size / (1024 * 1024), 2),
            "instalador": hay_instalador}
