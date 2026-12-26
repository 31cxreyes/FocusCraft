"""Nucleo del launcher: habla con Mojang, descarga y arma la linea de arranque.

No depende de nada externo: solo libreria estandar. Sirve para cualquier
version publicada (1.13 hasta la actual) y para perfiles Fabric/Quilt,
porque respeta "inheritsFrom".
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
RECURSOS = "https://resources.download.minecraft.net"
AGENTE = "LauncherMC/1.0"
VIVOS = 8  # descargas en paralelo


# --------------------------------------------------------------------------
# utilidades de red
# --------------------------------------------------------------------------
def _cabeceras() -> dict:
    return {"User-Agent": AGENTE}


def traer_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=_cabeceras())
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read().decode("utf-8"))


def traer(url: str, destino: Path, sha1: str | None = None) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        if sha1 is None or sha1_de(destino) == sha1:
            return
    tmp = destino.with_suffix(destino.suffix + ".part")
    req = urllib.request.Request(url, headers=_cabeceras())
    for intento in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            break
        except (urllib.error.URLError, TimeoutError, OSError):
            if intento == 2:
                raise
            time.sleep(1.5 * (intento + 1))
    if sha1 and sha1_de(tmp) != sha1:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"hash distinto en {destino.name}")
    tmp.replace(destino)


def sha1_de(ruta: Path) -> str:
    h = hashlib.sha1()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


# --------------------------------------------------------------------------
# reglas de las librerias
# --------------------------------------------------------------------------
def _sistema() -> dict:
    sistema = platform.system().lower()
    if sistema.startswith("win"):
        nombre = "windows"
        version = platform.version() or "10.0"
        if not version.startswith("10."):
            version = "10.0"
    elif sistema == "darwin":
        nombre = "osx"
        version = platform.mac_ver()[0] or ""
    else:
        nombre = "linux"
        version = platform.release() or ""
    maquina = (platform.machine() or "").lower()
    if maquina in ("arm64", "aarch64"):
        arch = "arm64"
    elif sys.maxsize > 2**32:
        arch = "x86_64"
    else:
        arch = "x86"
    return {"name": nombre, "arch": arch, "version": version}


def _cumple(regla: dict, rasgos: set[str] | frozenset[str] = frozenset()) -> bool:
    os_r = regla.get("os")
    if os_r:
        mio = _sistema()
        if os_r.get("name") and os_r["name"] != mio["name"]:
            return False
        if os_r.get("arch") and os_r["arch"] != mio["arch"]:
            return False
        if os_r.get("version"):
            if not re.match(os_r["version"], mio["version"]):
                return False
    funciones = regla.get("features")
    if funciones:
        # solo las que el launcher activa de verdad, como el arranque directo
        for nombre, valor in funciones.items():
            if bool(valor) != (nombre in rasgos):
                return False
    return True


def permitido(reglas: list | None, rasgos: set[str] | frozenset[str] = frozenset()) -> bool:
    if not reglas:
        return True
    vale = False
    for regla in reglas:
        if _cumple(regla, rasgos):
            vale = regla.get("action") == "allow"
    return vale


def _maven(lib: dict) -> tuple[str, str] | None:
    """(ruta relativa, url) de una libreria escrita como coordenada Maven.

    Fabric y Quilt traen 'name': 'group:artifact:version' con su propio 'url'
    y sin 'downloads.artifact'. Forge tambien usa coordenadas en algunas.
    """
    nombre = str(lib.get("name") or "").strip()
    partes = nombre.split(":")
    if len(partes) < 3:
        return None
    grupo, artefacto, version = partes[0], partes[1], partes[2]
    clasificador = partes[3] if len(partes) > 3 else ""
    if not (grupo and artefacto and version):
        return None
    archivo = f"{artefacto}-{version}" + (f"-{clasificador}" if clasificador else "") + ".jar"
    relativa = "/".join(grupo.split(".") + [artefacto, version, archivo])
    base = str(lib.get("url") or "https://libraries.minecraft.net/").rstrip("/")
    return relativa, f"{base}/{relativa}"


def _clave_libreria(lib: dict) -> str | None:
    """Clave Maven group:artifact[:classifier] para deduplicar librerias heredadas."""
    nombre = str(lib.get("name") or "").strip()
    partes = nombre.split(":")
    if len(partes) < 3 or not (partes[0] and partes[1]):
        return None
    clasificador = partes[3] if len(partes) > 3 else ""
    return f"{partes[0]}:{partes[1]}:{clasificador}"


# --------------------------------------------------------------------------
# versiones
# --------------------------------------------------------------------------
def listar_versiones() -> list[dict]:
    m = traer_json(MANIFEST)
    return [v for v in m["versions"] if v["type"] == "release"]


def buscar_version(ident: str) -> dict:
    m = traer_json(MANIFEST)
    for v in m["versions"]:
        if v["id"] == ident:
            return v
    raise KeyError(f"no existe la version {ident}")


class Version:
    """Una version instalada, ya resuelta (con herencia incluida)."""

    def __init__(self, raiz: Path, ident: str):
        self.raiz = Path(raiz).resolve()
        self.ident = ident
        self.heredado = self._padre(ident)
        self.datos = self._resolver(ident)
        self.java_mayor = self.datos.get("javaVersion", {}).get("majorVersion", 21)

    def _padre(self, ident: str) -> str | None:
        """Primer eslabon de herencia (Forge/Fabric apuntan a la vanilla)."""
        try:
            datos = self._leer(ident)
        except FileNotFoundError:
            return None
        return datos.get("inheritsFrom")

    @classmethod
    def preparar(cls, raiz: Path, ident: str) -> "Version":
        """Deja el json en disco (si falta) y devuelve la version lista."""
        carpeta = raiz / "versions" / ident
        carpeta.mkdir(parents=True, exist_ok=True)
        if not (carpeta / f"{ident}.json").exists():
            meta = buscar_version(ident)
            traer(meta["url"], carpeta / f"{ident}.json")
        return cls(raiz, ident)

    # ---------------------------------------------------------------- discos
    @property
    def carpeta(self) -> Path:
        return self.raiz / "versions" / self.ident

    def _leer(self, ident: str) -> dict:
        for ruta in (self.carpeta / f"{ident}.json", self.raiz / "versions" / ident / f"{ident}.json"):
            if ruta.exists():
                return json.loads(ruta.read_text(encoding="utf-8"))
        raise FileNotFoundError(f"falta el json de {ident}")

    def _resolver(self, ident: str, visto: set | None = None) -> dict:
        visto = visto or set()
        if ident in visto:
            raise RuntimeError("herencia circular")
        visto.add(ident)
        datos = self._leer(ident)
        padre = datos.get("inheritsFrom")
        if not padre:
            return datos
        base = self._resolver(padre, visto)
        return _fusionar(base, datos)

    # ---------------------------------------------------------------- bajada
    def instalar(self, progreso=None) -> None:
        """Descarga todo lo que falta. Idempotente: si ya esta, no toca."""
        say = progreso or (lambda *a, **k: None)
        self.carpeta.mkdir(parents=True, exist_ok=True)

        # 1. json de la version (por si venia de red)
        if not (self.carpeta / f"{self.ident}.json").exists():
            if self.heredado:
                raise FileNotFoundError(f"falta el json de {self.ident}")
            meta = buscar_version(self.ident)
            traer(meta["url"], self.carpeta / f"{self.ident}.json")

        # 2. cliente (si el perfil heredado tiene su propia descarga o viene de vanilla)
        cliente = (self.datos.get("downloads") or {}).get("client")
        if cliente and cliente.get("url"):
            ruta_cliente = self.carpeta / f"{self.ident}.jar"
            traer(cliente["url"], ruta_cliente, cliente.get("sha1"))

        # 3. librerias
        pendientes = []
        nativos = []
        for lib in self.datos.get("libraries", []):
            if not permitido(lib.get("rules")):
                continue
            descargas = lib.get("downloads", {}) or {}
            art = descargas.get("artifact")
            if art and art.get("url"):
                destino = self.raiz / "libraries" / art["path"]
                pendientes.append((art["url"], destino, art.get("sha1")))
            elif not descargas.get("classifiers"):
                # Fabric/Quilt/Forge: coordenada Maven sin bloque downloads.
                # Si solo hay classifiers, el jar principal no existe (jinput-platform
                # en 1.12.2): libraries.minecraft.net responde 404.
                maven = _maven(lib)
                if maven:
                    relativa, url = maven
                    pendientes.append((url, self.raiz / "libraries" / relativa, None))
            nat = lib.get("natives", {}).get("windows")
            if nat:
                clave = nat.replace("${arch}", "64")
                cls = descargas.get("classifiers", {}).get(clave)
                if cls:
                    destino = self.raiz / "libraries" / cls["path"]
                    pendientes.append((cls["url"], destino, cls.get("sha1")))
                    nativos.append((lib["name"], destino))

        say("librerias", len(pendientes))
        with ThreadPoolExecutor(max_workers=VIVOS) as pool:
            list(pool.map(lambda t: traer(*t), pendientes))

        # 4. assets
        idx = self.datos["assetIndex"]
        ruta_idx = self.raiz / "assets" / "indexes" / f"{idx['id']}.json"
        traer(idx["url"], ruta_idx, idx.get("sha1"))
        indice = json.loads(ruta_idx.read_text(encoding="utf-8"))
        objetos = indice["objects"]
        unicos: dict[str, int | None] = {}
        for o in objetos.values():
            h = o.get("hash")
            if h and h not in unicos:
                tam = o.get("size")
                unicos[h] = int(tam) if isinstance(tam, int) else None
        faltan = []
        for h, tam in unicos.items():
            p = self.raiz / "assets" / "objects" / h[:2] / h
            try:
                ok = p.exists() and (tam is None and p.stat().st_size > 0 or p.stat().st_size == tam)
            except OSError:
                ok = False
            if not ok:
                faltan.append((f"{RECURSOS}/{h[:2]}/{h}", p, h))
        say("assets", len(faltan))
        with ThreadPoolExecutor(max_workers=VIVOS) as pool:
            list(pool.map(lambda t: traer(*t), faltan))

        # 5. nativos descomprimidos (protegido contra Zip Slip)
        say("nativos", len(nativos))
        self.extraer_nativos(nativos)

        # 6. configuracion de registro (log4j)
        registro = self.datos.get("logging", {}).get("client")
        if registro:
            archivo = registro.get("file", {})
            if archivo.get("url"):
                traer(archivo["url"],
                      self.raiz / "assets" / "log_configs" / archivo["id"],
                      archivo.get("sha1"))

        say("listo", 0)

    def extraer_nativos(self, nativos: list[tuple[str, Path]] | None = None) -> Path:
        """Descomprime los jars nativos de Windows en versions/<id>/natives.

        Se puede llamar aunque el jar del cliente ya exista: 1.12.2 y anteriores
        buscan lwjgl64.dll en java.library.path.
        """
        if nativos is None:
            nativos = []
            for lib in self.datos.get("libraries", []):
                if not permitido(lib.get("rules")):
                    continue
                nat = lib.get("natives", {}).get("windows")
                if not nat:
                    continue
                clave = nat.replace("${arch}", "64")
                cls = (lib.get("downloads") or {}).get("classifiers", {}).get(clave)
                if cls:
                    nativos.append((lib.get("name", ""), self.raiz / "libraries" / cls["path"]))

        carpeta_nat = (self.carpeta / "natives").resolve()
        carpeta_nat.mkdir(parents=True, exist_ok=True)
        for _nombre, jar in nativos:
            jar = Path(jar)
            if not jar.exists():
                continue
            with zipfile.ZipFile(jar) as z:
                for info in z.infolist():
                    nombre_item = info.filename.replace("\\", "/")
                    if (info.is_dir() or nombre_item.startswith("META-INF/")
                            or nombre_item.startswith("/") or ":" in nombre_item):
                        continue
                    destino = (carpeta_nat / nombre_item).resolve()
                    if carpeta_nat not in destino.parents:
                        continue
                    destino.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(info) as fuente, open(destino, "wb") as salida:
                        shutil.copyfileobj(fuente, salida)
        return carpeta_nat

    # ---------------------------------------------------------------- arranque
    def ruta_java(self) -> Path:
        from . import java as _java

        elegido = _java.elegir(self.raiz, self.java_mayor)
        if elegido:
            return Path(elegido["ruta"])
        raise FileNotFoundError(
            f"no hay Java {self.java_mayor} instalado; se puede bajar desde el launcher"
        )

    def classpath(self) -> list[Path]:
        piezas = []
        for lib in self.datos.get("libraries", []):
            if not permitido(lib.get("rules")):
                continue
            descargas = lib.get("downloads") or {}
            art = descargas.get("artifact")
            ruta = None
            if art and art.get("path"):
                ruta = self.raiz / "libraries" / art["path"]
            elif not descargas.get("classifiers"):
                maven = _maven(lib)
                if maven:
                    ruta = self.raiz / "libraries" / maven[0]
            if ruta is not None and ruta.exists():
                piezas.append(ruta)
        propio = self.carpeta / f"{self.ident}.jar"
        if propio.exists():
            piezas.append(propio)
        elif self.heredado:  # Forge/Fabric heredan el jar de la vanilla
            piezas.append(self.raiz / "versions" / self.heredado / f"{self.heredado}.jar")
        else:
            piezas.append(propio)
        return piezas

    def argumentos(self, usuario: str, juego: Path, ram_mb: int = 4096,
                   ancho: int = 1280, alto: int = 720,
                   extra_jvm: list[str] | None = None,
                   mundo: str | None = None,
                   servidor: str | None = None,
                   sesion: dict | None = None) -> tuple[list[str], list[str]]:
        natives = self.carpeta / "natives"
        juego = Path(juego).resolve()

        # funcionalidades opcionales que este launcher si activa
        rasgos: set[str] = set()
        if mundo:
            rasgos.add("is_quick_play_singleplayer")
        if servidor:
            rasgos.add("is_quick_play_multiplayer")
        if rasgos:
            rasgos.add("has_quick_plays_support")
        # sin esto las versiones modernas ignoran resolution_width/height
        rasgos.add("has_custom_resolution")

        valores = {
            "natives_directory": str(natives),
            "launcher_name": "Vespera",
            "launcher_version": "1.0",
            "classpath": os.pathsep.join(str(p) for p in self.classpath()),
            "auth_player_name": usuario,
            "version_name": self.ident,
            "game_directory": str(juego),
            "assets_root": str(self.raiz / "assets"),
            "assets_index_name": self.datos["assetIndex"]["id"],
            "library_directory": str(self.raiz / "libraries"),
            "classpath_separator": os.pathsep,
            "auth_uuid": uuid_offline(usuario),
            "auth_access_token": "0",
            "clientid": "0",
            "auth_xuid": "0",
            "user_type": "legacy",
            "version_type": self.datos.get("type", "release"),
            "resolution_width": str(ancho),
            "resolution_height": str(alto),
            "user_properties": "{}",
            "game_assets": str(self.raiz / "assets" / "virtual" / "legacy"),
            "quickPlayPath": str(juego / "logs" / "quickplay.log"),
            "quickPlaySingleplayer": mundo or "",
            "quickPlayMultiplayer": servidor or "",
            "quickPlayRealms": "",
        }

        # con cuenta de Microsoft manda el perfil, no el campo de texto
        if sesion:
            valores["auth_player_name"] = sesion.get("nombre") or usuario
            valores["auth_uuid"] = sesion.get("uuid") or uuid_offline(usuario)
            valores["auth_access_token"] = sesion.get("token") or "0"
            valores["user_type"] = sesion.get("tipo") or "msa"
            valores["clientid"] = sesion.get("clientid") or "0"
            valores["auth_xuid"] = sesion.get("xuid") or "0"

        jvm: list[str] = [f"-Xmx{ram_mb}M", "-Xms512M"]
        jvm += ["-XX:+UseG1GC", "-XX:+ParallelRefProcEnabled", "-XX:MaxGCPauseMillis=50"]
        jvm += ["-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8"]
        for arg in self.datos.get("arguments", {}).get("jvm", []):
            if isinstance(arg, str):
                jvm.append(_rellenar(arg, valores))
            elif permitido(arg.get("rules"), rasgos):
                for trozo in _valores(arg):
                    jvm.append(_rellenar(trozo, valores))
        registro = self.datos.get("logging", {}).get("client", {}).get("argument")
        if registro:
            archivo = self.raiz / "assets" / "log_configs" / Path(
                self.datos["logging"]["client"]["file"]["id"]).name
            if archivo.exists():
                jvm.append(_rellenar(registro.replace("${path}", str(archivo)), valores))
        if extra_jvm:
            jvm += extra_jvm

        # los JSON viejos (1.12 y antes) no traen estos dos: se ponen aqui
        if not any(t.startswith("-Djava.library.path=") for t in jvm):
            jvm.append(f"-Djava.library.path={natives}")
        if "-cp" not in jvm and "-classpath" not in jvm:
            jvm += ["-cp", valores["classpath"]]

        juego_args: list[str] = []
        if self.datos.get("arguments", {}).get("game"):
            for arg in self.datos["arguments"]["game"]:
                if isinstance(arg, str):
                    juego_args.append(_rellenar(arg, valores))
                elif permitido(arg.get("rules"), rasgos):
                    for trozo in _valores(arg):
                        juego_args.append(_rellenar(trozo, valores))
        else:  # 1.12 y anteriores
            juego_args = [_rellenar(t, valores) for t in self.datos.get("minecraftArguments", "").split()]

        return jvm, juego_args

    def lanzar(self, usuario: str, juego: Path, ram_mb: int = 4096,
               ancho: int = 1280, alto: int = 720, extra_jvm=None,
               mundo: str | None = None,
               servidor: str | None = None,
               sesion: dict | None = None) -> subprocess.Popen:
        juego = Path(juego).resolve()
        juego.mkdir(parents=True, exist_ok=True)
        exe = self.ruta_java()
        jvm, juego_args = self.argumentos(usuario, juego, ram_mb, ancho, alto,
                                              extra_jvm, mundo, servidor, sesion)
        orden = [str(exe)] + jvm + [self.datos["mainClass"]] + juego_args
        entorno = dict(os.environ, APPDATA=str(Path(os.environ.get("APPDATA", juego))))

        # todo lo que imprima el juego queda en la instancia, para poder mirar
        registro = juego / "logs" / "arranque.log"
        registro.parent.mkdir(parents=True, exist_ok=True)
        with open(registro, "wb") as salida:
            return subprocess.Popen(orden, cwd=str(juego), env=entorno,
                                    stdout=salida, stderr=subprocess.STDOUT,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _rellenar(texto: str, valores: dict) -> str:
    """Reemplaza ${clave} en una sola pasada para evitar doble sustitucion."""
    return re.sub(
        r"\$\{([^}]+)\}",
        lambda m: str(valores[m.group(1)]) if m.group(1) in valores else m.group(0),
        texto,
    )


def _valores(arg: dict) -> list[str]:
    """El campo value puede venir como lista o como texto suelto."""
    valor = arg.get("value", [])
    if isinstance(valor, str):
        return [valor]
    return list(valor)


def uuid_offline(nombre: str) -> str:
    crudo = bytearray(hashlib.md5(("OfflinePlayer:" + nombre).encode()).digest())
    crudo[6] = (crudo[6] & 0x0F) | 0x30
    crudo[8] = (crudo[8] & 0x3F) | 0x80
    return str(uuid.UUID(bytes=bytes(crudo)))


def _fusionar_librerias(padre: list, hijo: list) -> list:
    """Combina librerias dando prioridad al hijo cuando coincide group:artifact[:classifier]."""
    claves_hijo = {c for lib in hijo if (c := _clave_libreria(lib)) is not None}
    salida = []
    for lib in padre:
        clave = _clave_libreria(lib)
        if clave is not None and clave in claves_hijo:
            continue
        salida.append(lib)
    salida.extend(hijo)
    return salida


def _fusionar(padre: dict, hijo: dict) -> dict:
    salida = dict(padre)
    for clave, valor in hijo.items():
        if clave == "libraries":
            salida["libraries"] = _fusionar_librerias(padre.get("libraries") or [], valor)
        elif clave in ("arguments",) and isinstance(valor, dict):
            base = dict(padre.get("arguments") or {})
            for k, v in valor.items():
                base[k] = (base.get(k) or []) + v
            salida["arguments"] = base
        elif clave in ("downloads", "assetIndex", "logging", "javaVersion") and isinstance(valor, dict):
            base = dict(padre.get(clave) or {})
            base.update(valor)
            salida[clave] = base
        else:
            salida[clave] = valor
    return salida
