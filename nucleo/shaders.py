"""Shaders: packs en shaderpacks/ y config de Iris u Oculus.

Iris (Fabric, Quilt y NeoForge reciente) lee ``config/iris.properties``.
Oculus, el port de Iris para Forge 1.20.1, lee ``config/oculus.properties``.
El interruptor escribe las dos configs para no atarse a un solo cargador.

Hace falta un cargador de shaders instalado en la instancia:

- Fabric o Quilt: Iris + Sodium
- Forge 1.20.1: Oculus + Embeddium (u OptiFine)
- NeoForge 1.20.2+: Iris, o el pack que pida esa version

Vanilla no carga shaders. Complementary Reimagined se baja de Modrinth
para la version de Minecraft de la instancia, no solo para 1.20.1.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import modrinth

SLUG = "complementary-reimagined"
TITULO = "Complementary Shaders - Reimagined"
JUEGO = "1.20.1"  # respaldo si la instancia no informa version

CARPETA = "shaderpacks"
CONFIG = "oculus.properties"
CONFIG_IRIS = "iris.properties"


class FalloShaders(Exception):
    pass


def _configs(juego: Path) -> list[Path]:
    base = Path(juego) / "config"
    return [base / CONFIG, base / CONFIG_IRIS]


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
        f"#Vespera {TITULO}",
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


def _jars(juego: Path) -> list[str]:
    carpeta_mods = Path(juego) / "mods"
    if not carpeta_mods.is_dir():
        return []
    return [p.name.lower() for p in carpeta_mods.iterdir() if p.is_file()]


def cargador_shaders(juego: Path) -> str:
    """iris, oculus, optifine o vacio si no hay motor de shaders."""
    nombres = _jars(juego)
    if any("iris" in n and n.endswith(".jar") for n in nombres):
        return "iris"
    if any("oculus" in n and n.endswith(".jar") for n in nombres):
        return "oculus"
    if any("optifine" in n and (n.endswith(".jar") or n.endswith(".jar.disabled")) for n in nombres):
        return "optifine"
    return ""


def requisito(cargador: str, mc: str = "") -> dict:
    cargador = str(cargador or "vanilla").strip().lower()
    mc = str(mc or "").strip()
    if cargador in ("", "vanilla"):
        return {
            "ok": False,
            "motor": "",
            "texto": "Vanilla no carga shaders. Usa Fabric o Quilt con Iris y Sodium, "
                     "Forge 1.20.1 con Oculus, o NeoForge con Iris.",
        }
    if cargador in ("fabric", "quilt"):
        return {
            "ok": True,
            "motor": "iris",
            "texto": f"{cargador.title()} {mc}: hace falta Iris y Sodium. "
                     "Vespera puede instalarlos al activar shaders.",
        }
    if cargador == "forge" and (not mc or mc.startswith("1.20.1") or mc == "1.20.1"):
        return {
            "ok": True,
            "motor": "oculus",
            "texto": "Forge 1.20.1: hace falta Oculus (y Embeddium). "
                     "En otras versiones de Forge los shaders no estan soportados aqui.",
        }
    if cargador == "forge":
        return {
            "ok": False,
            "motor": "",
            "texto": f"Forge {mc}: este launcher activa shaders en Forge 1.20.1 con Oculus. "
                     "Para otras versiones usa Fabric/Quilt + Iris o NeoForge + Iris.",
        }
    if cargador == "neoforge":
        return {
            "ok": True,
            "motor": "iris",
            "texto": f"NeoForge {mc}: hace falta Iris. Vespera puede instalarlo al activar shaders.",
        }
    return {
        "ok": False,
        "motor": "",
        "texto": f"No hay combinacion de shaders conocida para {cargador} {mc}.",
    }


def mods_necesarios(cargador: str, mc: str = "") -> list[str]:
    info = requisito(cargador, mc)
    if not info["ok"]:
        return []
    if info["motor"] == "oculus":
        return ["oculus", "embeddium"]
    if str(cargador).lower() == "neoforge":
        return ["iris"]
    return ["iris", "sodium"]


def leer(juego: Path) -> dict:
    """Estado del interruptor, sin tocar nada."""
    pack = ""
    for ruta in _configs(juego):
        props = _leer_props(ruta)
        if props.get("shaderPack"):
            pack = props.get("shaderPack", "")
            break
        if not pack:
            pack = props.get("shaderPack", "")
    instalado = _elegir_pack(juego)
    activo = bool(pack) and (Path(juego) / CARPETA / pack).is_file()
    return {
        "activo": activo,
        "pack": pack if activo else "",
        "instalado": instalado or "",
        "disponibles": packs(juego),
        "titulo": TITULO,
        "motor": cargador_shaders(juego),
    }


def _aplicar_props(juego: Path, pack: str, activo: bool) -> None:
    for ruta in _configs(juego):
        props = _leer_props(ruta)
        props["shaderPack"] = pack if activo else ""
        props["enableShaders"] = "true" if activo else props.get("enableShaders", "true")
        if not activo:
            props["enableShaders"] = "false"
        _escribir_props(ruta, props)


def activar(juego: Path, activo: bool) -> dict:
    """Prende o apaga sin bajar nada. Devuelve el estado resultante."""
    juego = Path(juego)
    if activo:
        pack = _elegir_pack(juego)
        if pack is None:
            raise FalloShaders("no hay ningún pack instalado")
        _aplicar_props(juego, pack, True)
    else:
        _aplicar_props(juego, "", False)
    return leer(juego)


def activar_pack(juego: Path, nombre: str) -> dict:
    """Prende un pack concreto de los que ya estan en shaderpacks/."""
    juego = Path(juego)
    nombre = Path(str(nombre)).name
    if nombre not in packs(juego):
        raise FalloShaders(f"el pack {nombre} no esta instalado")
    _aplicar_props(juego, nombre, True)
    return leer(juego)


# ------------------------------------------------------------------ importar
LIMITE_ZIP = 256 * 1024 * 1024
LIMITE_DESCOMPRIMIDO = 1024 * 1024 * 1024
_RAIZ_PROHIBIDA = set("<>:\"/\\|?*")


def _nombre_pack(original: str) -> str:
    """Nombre de archivo seguro terminado en .zip a partir del nombre recibido."""
    base = Path(str(original or "shader")).name
    if base.lower().endswith(".zip"):
        base = base[:-4]
    limpio = "".join("_" if (c in _RAIZ_PROHIBIDA or ord(c) < 32) else c for c in base).strip(" .")
    limpio = re.sub(r"\s+", " ", limpio)[:80]
    return f"{limpio or 'shader'}.zip"


def _validar_pack(z, ruta: Path) -> str:
    """Recorre el zip sin extraer nada y confirma que es un pack de shaders."""
    nombres = [n.replace("\\", "/") for n in z.namelist()]
    if not nombres:
        raise FalloShaders("el zip esta vacio")
    tiene_shaders = False
    tiene_fsh = False
    total = 0
    for info in z.infolist():
        nombre = info.filename.replace("\\", "/")
        if nombre.startswith("/") or ".." in nombre.split("/") or Path(nombre).drive:
            raise FalloShaders("el zip tiene rutas peligrosas")
        total += max(0, info.file_size)
        if total > LIMITE_DESCOMPRIMIDO:
            raise FalloShaders("el shader descomprimido pasa de 1 GB")
        if info.is_dir():
            continue
        partes = [p for p in nombre.split("/") if p]
        if "shaders" in partes[:-1]:
            tiene_shaders = True
        if nombre.lower().endswith(".fsh"):
            tiene_fsh = True
    if not tiene_shaders and not tiene_fsh:
        raise FalloShaders("el zip no parece un shader (falta la carpeta shaders/)")
    for nombre in nombres:
        partes = [p for p in nombre.split("/") if p]
        if "shaders" in partes[:-1]:
            i = partes.index("shaders")
            if i > 0:
                return partes[0]
    return ruta.stem


def importar(juego: Path, archivo_zip: Path, nombre: str = "", activar_ahora: bool = True) -> dict:
    """Importa un .zip de shader a shaderpacks/ y opcionalmente lo prende."""
    import shutil
    import zipfile

    juego = Path(juego)
    archivo_zip = Path(archivo_zip)
    if not archivo_zip.is_file():
        raise FalloShaders("no se recibio el archivo")
    tamano = archivo_zip.stat().st_size
    if tamano <= 0:
        raise FalloShaders("el archivo esta vacio")
    if tamano > LIMITE_ZIP:
        raise FalloShaders("el shader pasa de 256 MB")
    try:
        with zipfile.ZipFile(archivo_zip) as z:
            malo = z.testzip()
            if malo is not None:
                raise FalloShaders(f"el zip esta dañado ({malo})")
            nombre_zip = _nombre_pack(nombre or archivo_zip.name)
            _validar_pack(z, archivo_zip)
    except zipfile.BadZipFile as fallo:
        raise FalloShaders("el archivo no es un zip valido") from fallo

    destino_dir = carpeta(juego)
    destino = destino_dir / nombre_zip
    contador = 2
    while destino.exists():
        destino = destino_dir / f"{Path(nombre_zip).stem}-{contador}.zip"
        contador += 1
    try:
        shutil.copyfile(archivo_zip, destino)
    except OSError as fallo:
        raise FalloShaders(f"no se pudo guardar el shader: {fallo}") from fallo

    final = destino.name
    activado = False
    if activar_ahora:
        try:
            activar_pack(juego, final)
            activado = True
        except FalloShaders:
            activado = False
    return {
        "pack": final,
        "activado": activado,
        "disponibles": packs(juego),
        "resumen": resumen(juego),
    }


def instalar(juego: Path, decir=None, mc: str = "") -> dict:
    """Baja el pack de Modrinth si falta. Si ya esta, no toca la red."""
    say = decir or (lambda *a, **k: None)
    juego = Path(juego)
    carpeta(juego)
    ya = _elegir_pack(juego)
    if ya:
        say("shaders", "ya instalado")
        return {"pack": ya, "bajado": False}

    juego_mc = str(mc or JUEGO).strip() or JUEGO
    versiones = modrinth.versiones_para(SLUG, juego_mc)
    if not versiones and juego_mc != JUEGO:
        versiones = modrinth.versiones_para(SLUG, JUEGO)
        juego_mc = JUEGO
    if not versiones:
        raise FalloShaders(f"{TITULO} no tiene version para {mc or JUEGO}")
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


def asegurar_motor(juego: Path, cargador: str, mc: str, decir=None) -> list[str]:
    """Instala Iris/Sodium u Oculus/Embeddium si faltan."""
    from . import mods as modsmod

    say = decir or (lambda *a, **k: None)
    faltan = []
    presentes = " ".join(_jars(juego))
    for slug in mods_necesarios(cargador, mc):
        if slug.replace("-", "") in presentes.replace("-", "") or slug in presentes:
            continue
        faltan.append(slug)
    instalados = []
    for slug in faltan:
        say("shaders", f"instalando {slug}")
        modsmod.instalar(juego, slug, mc, cargador, decir=say)
        instalados.append(slug)
    return instalados


def sincronizar(juego: Path, activo: bool, decir=None, mc: str = "") -> dict:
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
    instalar(juego, decir, mc=mc)
    return activar(juego, True)


def resumen(juego: Path) -> str:
    estado = leer(juego)
    if estado["activo"]:
        return f"activos · {estado['pack']}"
    if estado["instalado"]:
        return f"instalado · {estado['instalado']} (apagados)"
    return "apagados"
