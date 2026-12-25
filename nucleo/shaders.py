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


def activar_pack(juego: Path, nombre: str) -> dict:
    """Prende un pack concreto de los que ya estan en shaderpacks/."""
    juego = Path(juego)
    nombre = Path(str(nombre)).name
    if nombre not in packs(juego):
        raise FalloShaders(f"el pack {nombre} no esta instalado")
    ruta = _config(juego)
    props = _leer_props(ruta)
    props["shaderPack"] = nombre
    props.setdefault("enableShaders", "true")
    _escribir_props(ruta, props)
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
    # nombre sugerido: la carpeta que envuelve a shaders/ si existe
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
