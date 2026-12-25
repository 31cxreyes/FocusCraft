"""Importar un modpack como instancia nueva.

Soporta:

- ``.mrpack`` de Modrinth (``modrinth.index.json`` + overrides)
- ``.zip`` con carpeta ``mods/`` o ``overrides/mods``
- zip de CurseForge cuyo manifiesto solo lista IDs: se rechaza con un
  mensaje claro, porque bajar esos archivos pide una clave aprobada
"""

from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

from . import cargadores, catalogo, instancias as instmod, modrinth

LIMITE_ZIP = 1024 * 1024 * 1024
LIMITE_DESCOMPRIMIDO = 4 * 1024 * 1024 * 1024


class FalloModpack(Exception):
    pass


def _seguro_miembro(nombre: str) -> str:
    limpio = nombre.replace("\\", "/")
    if limpio.startswith("/") or ".." in limpio.split("/") or Path(limpio).drive:
        raise FalloModpack("el pack tiene rutas peligrosas")
    return limpio


def _leer_json_zip(z: zipfile.ZipFile, nombre: str) -> dict | None:
    try:
        crudo = z.read(nombre)
    except KeyError:
        return None
    try:
        datos = json.loads(crudo.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as fallo:
        raise FalloModpack(f"{nombre} no es JSON valido") from fallo
    return datos if isinstance(datos, dict) else None


def _dependencias_mrpack(indice: dict) -> tuple[str, str, str]:
    deps = indice.get("dependencies") or {}
    if not isinstance(deps, dict):
        raise FalloModpack("el mrpack no declara dependencias")
    mc = str(deps.get("minecraft") or "").strip()
    if not mc:
        raise FalloModpack("el mrpack no dice la version de Minecraft")
    pares = (
        ("forge", "forge"),
        ("neoforge", "neoforge"),
        ("fabric-loader", "fabric"),
        ("quilt-loader", "quilt"),
    )
    for clave, cargador in pares:
        valor = str(deps.get(clave) or "").strip()
        if valor:
            return mc, cargador, valor
    return mc, "vanilla", ""


def _cargar_cf(manifiesto: dict) -> tuple[str, str, str, str]:
    mc_info = manifiesto.get("minecraft") or {}
    mc = str(mc_info.get("version") or "").strip()
    nombre = str(manifiesto.get("name") or "Modpack").strip() or "Modpack"
    cargador, version = "vanilla", ""
    for item in mc_info.get("modLoaders") or []:
        if not isinstance(item, dict):
            continue
        ident = str(item.get("id") or "")
        if ident.startswith("forge-"):
            cargador, version = "forge", ident.split("-", 1)[1]
        elif ident.startswith("neoforge-"):
            cargador, version = "neoforge", ident.split("-", 1)[1]
        elif ident.startswith("fabric-"):
            cargador, version = "fabric", ident.split("-", 1)[1]
        elif ident.startswith("quilt-"):
            cargador, version = "quilt", ident.split("-", 1)[1]
        if item.get("primary"):
            break
    if not mc:
        raise FalloModpack("el zip de CurseForge no dice la version de Minecraft")
    return nombre, mc, cargador, version


def inspeccionar(archivo: Path) -> dict:
    archivo = Path(archivo)
    if not archivo.is_file():
        raise FalloModpack("no se recibio el archivo")
    if archivo.stat().st_size > LIMITE_ZIP:
        raise FalloModpack("el pack pasa de 1 GB")
    try:
        with zipfile.ZipFile(archivo) as z:
            malo = z.testzip()
            if malo is not None:
                raise FalloModpack(f"el zip esta danado ({malo})")
            nombres = [_seguro_miembro(n) for n in z.namelist()]
            indice = _leer_json_zip(z, "modrinth.index.json")
            if indice:
                mc, cargador, version = _dependencias_mrpack(indice)
                return {
                    "tipo": "mrpack",
                    "nombre": str(indice.get("name") or archivo.stem),
                    "mc": mc,
                    "cargador": cargador,
                    "cargador_version": version,
                    "archivos": len(indice.get("files") or []),
                }
            manifiesto = _leer_json_zip(z, "manifest.json")
            if manifiesto and "minecraft" in manifiesto:
                nombre, mc, cargador, version = _cargar_cf(manifiesto)
                tiene_jars = any(n.lower().endswith(".jar") for n in nombres)
                return {
                    "tipo": "curseforge",
                    "nombre": nombre,
                    "mc": mc,
                    "cargador": cargador,
                    "cargador_version": version,
                    "archivos": len(manifiesto.get("files") or []),
                    "jars_dentro": tiene_jars,
                }
            jars = [n for n in nombres if n.lower().endswith(".jar")]
            if not jars:
                raise FalloModpack("el zip no es un mrpack ni trae mods")
            return {
                "tipo": "zip",
                "nombre": archivo.stem,
                "mc": "",
                "cargador": "",
                "cargador_version": "",
                "archivos": len(jars),
            }
    except zipfile.BadZipFile as fallo:
        raise FalloModpack("el archivo no es un zip valido") from fallo


def _extraer_overrides(z: zipfile.ZipFile, juego: Path, prefijos: tuple[str, ...]) -> int:
    copiados = 0
    total = 0
    juego = Path(juego)
    for info in z.infolist():
        nombre = _seguro_miembro(info.filename)
        if info.is_dir():
            continue
        relativo = None
        for prefijo in prefijos:
            if nombre.startswith(prefijo):
                relativo = nombre[len(prefijo):]
                break
        if relativo is None:
            continue
        if not relativo or relativo.endswith("/"):
            continue
        total += max(0, info.file_size)
        if total > LIMITE_DESCOMPRIMIDO:
            raise FalloModpack("el pack descomprimido es demasiado grande")
        destino = (juego / relativo).resolve()
        if juego.resolve() not in destino.parents and destino != juego.resolve():
            raise FalloModpack("el pack intenta escribir fuera de la instancia")
        destino.parent.mkdir(parents=True, exist_ok=True)
        with z.open(info) as origen, open(destino, "wb") as salida:
            shutil.copyfileobj(origen, salida)
        copiados += 1
    return copiados


def _bajar_archivos_mrpack(z_unused, indice: dict, juego: Path, decir) -> int:
    archivos = indice.get("files") or []
    bajados = 0
    juego = Path(juego)
    for item in archivos:
        if not isinstance(item, dict):
            continue
        env = item.get("env") or {}
        if isinstance(env, dict) and env.get("client") == "unsupported":
            continue
        ruta = _seguro_miembro(str(item.get("path") or ""))
        if not ruta:
            continue
        urls = item.get("downloads") or []
        if not urls:
            continue
        destino = (juego / ruta).resolve()
        if juego.resolve() not in destino.parents and destino != juego.resolve():
            raise FalloModpack("el pack intenta escribir fuera de la instancia")
        hashes = item.get("hashes") or {}
        esperado = hashes.get("sha512")
        decir("descargando", Path(ruta).name)
        ultimo = None
        for url in urls:
            try:
                modrinth.descargar(str(url), destino, esperado)
                ultimo = None
                break
            except Exception as fallo:  # noqa: BLE001
                ultimo = fallo
        if ultimo:
            raise FalloModpack(f"no se pudo bajar {Path(ruta).name}: {ultimo}")
        bajados += 1
    return bajados


def _resolver_cargador(datos: Path, mc: str, cargador: str, version: str) -> tuple[str, str, str]:
    if cargador in ("", "vanilla"):
        return mc, "vanilla", ""
    if version:
        return cargadores.ident(mc, cargador, version), cargador, version
    lista = cargadores.listar(datos, mc)
    for item in lista:
        if item.get("id") == cargador:
            recomendada = str(item.get("recomendada") or "")
            if not recomendada:
                raise FalloModpack(f"no hay version de {cargador} para {mc}")
            return cargadores.ident(mc, cargador, recomendada), cargador, recomendada
    raise FalloModpack(f"cargador desconocido: {cargador}")


def importar(datos: Path, archivo: Path, instancias: instmod.Instancias,
             nombre: str = "", mc_zip: str = "", cargador_zip: str = "fabric",
             decir=None) -> dict:
    """Crea una instancia e instala el contenido del pack."""
    say = decir or (lambda *a, **k: None)
    datos = Path(datos)
    archivo = Path(archivo)
    info = inspeccionar(archivo)
    tipo = info["tipo"]

    if tipo == "curseforge" and not info.get("jars_dentro"):
        raise FalloModpack(
            "este zip de CurseForge solo lista IDs; para bajar esos mods hace "
            "falta una clave de API aprobada. Exportalo como .mrpack o un zip "
            "que ya traiga los jars."
        )

    if tipo == "zip":
        mc = str(mc_zip or "").strip()
        if not mc:
            raise FalloModpack("un zip sin manifiesto necesita la version de Minecraft")
        cargador = str(cargador_zip or "fabric").strip().lower() or "fabric"
        version_cargador = ""
    else:
        mc = info["mc"]
        cargador = info["cargador"]
        version_cargador = info["cargador_version"]

    if not catalogo.existe(datos, mc):
        # sin red el catalogo puede no conocerla; igual se acepta el id limpio
        if not mc:
            raise FalloModpack("falta la version de Minecraft")

    version_final, cargador, version_cargador = _resolver_cargador(
        datos, mc, cargador, version_cargador)
    titulo = str(nombre or info.get("nombre") or "Modpack").strip() or "Modpack"
    say("instancia", titulo)
    nueva = instancias.crear(
        titulo, version_final, cargador=cargador,
        cargador_version=version_cargador, mc=mc,
    )
    juego = instancias.juego(nueva["id"])

    with zipfile.ZipFile(archivo) as z:
        if tipo == "mrpack":
            indice = _leer_json_zip(z, "modrinth.index.json") or {}
            say("descargando", "archivos del pack")
            _bajar_archivos_mrpack(z, indice, juego, say)
            _extraer_overrides(z, juego, ("overrides/", "client-overrides/"))
        elif tipo == "curseforge":
            _extraer_overrides(z, juego, ("overrides/",))
            # jars sueltos en la raiz o en mods/
            _extraer_overrides(z, juego, ("mods/",))
            for info_zip in z.infolist():
                nombre_zip = _seguro_miembro(info_zip.filename)
                if info_zip.is_dir() or not nombre_zip.lower().endswith(".jar"):
                    continue
                if "/" in nombre_zip:
                    continue
                destino = juego / "mods" / Path(nombre_zip).name
                destino.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info_zip) as origen, open(destino, "wb") as salida:
                    shutil.copyfileobj(origen, salida)
        else:
            # zip generico: mods/ o jars en la raiz
            extraidos = _extraer_overrides(z, juego, ("overrides/",))
            destino_mods = juego / "mods"
            destino_mods.mkdir(parents=True, exist_ok=True)
            for info_zip in z.infolist():
                nombre_zip = _seguro_miembro(info_zip.filename)
                if info_zip.is_dir() or not nombre_zip.lower().endswith(".jar"):
                    continue
                if nombre_zip.startswith("overrides/"):
                    continue
                destino = destino_mods / Path(nombre_zip).name
                with z.open(info_zip) as origen, open(destino, "wb") as salida:
                    shutil.copyfileobj(origen, salida)
                extraidos += 1
            if extraidos == 0:
                raise FalloModpack("el zip no trajo mods")

    say("listo", nueva["id"])
    return {"instancia": nueva, "pack": info}
