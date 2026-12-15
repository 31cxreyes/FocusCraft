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
    arch = "x86_64" if sys.maxsize > 2**32 else "x86"
    return {"name": "windows", "arch": arch, "version": "10.0"}


def _cumple(regla: dict, rasgos: set[str] | frozenset[str] = frozenset()) -> bool:
    os_r = regla.get("os")
    if os_r:
        mio = _sistema()
        if os_r.get("name") and os_r["name"] != mio["name"]:
            return False
        if os_r.get("arch") and os_r["arch"] != mio["arch"]:
            return False
        if os_r.get("version"):
            import re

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


def _con_nombre(ruta: Path, nombre: str) -> Path:
    """Mojang guarda las librerias con nombre fijo; si no coincide, usa el de
    verdad (algunas traen sufijo distinto y rompen el classpath)."""
    if ruta.exists() or not ruta.parent.exists():
        return ruta
    for candidato in ruta.parent.glob("*.jar"):
        if candidato.name.startswith(ruta.stem.split("-")[0]):
            return candidato
    return ruta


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
            meta = buscar_version(self.ident)
            traer(meta["url"], self.carpeta / f"{self.ident}.json")

        # 2. cliente
        cliente = self.datos["downloads"]["client"]
        ruta_cliente = self.carpeta / f"{self.ident}.jar"
        traer(cliente["url"], ruta_cliente, cliente.get("sha1"))

        # 3. librerias
        pendientes = []
        nativos = []
        for lib in self.datos.get("libraries", []):
            if not permitido(lib.get("rules")):
                continue
            descargas = lib.get("downloads", {})
            art = descargas.get("artifact")
            if art:
                destino = self.raiz / "libraries" / art["path"]
                pendientes.append((art["url"], destino, art.get("sha1")))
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
        assets = [(self.raiz / "assets" / "objects" / h[:2] / h, h) for h in
                  {o["hash"] for o in objetos.values()}]
        faltan = [(f"https://resources.download.minecraft.net/{h[:2]}/{h}", p, h)
                  for p, h in assets if not p.exists()]
        say("assets", len(faltan))
        with ThreadPoolExecutor(max_workers=VIVOS) as pool:
            list(pool.map(lambda t: traer(*t), faltan))

        # 5. nativos descomprimidos
        carpeta_nat = self.carpeta / "natives"
        carpeta_nat.mkdir(exist_ok=True)
        for nombre, jar in nativos:
            if not jar.exists():
                continue
            with zipfile.ZipFile(jar) as z:
                for item in z.namelist():
                    if item.startswith("META-INF/") or item.endswith("/"):
                        continue
                    z.extract(item, carpeta_nat)

        # 6. configuracion de registro (log4j)
        registro = self.datos.get("logging", {}).get("client")
        if registro:
            archivo = registro.get("file", {})
            if archivo.get("url"):
                traer(archivo["url"],
                      self.raiz / "assets" / "log_configs" / archivo["id"],
                      archivo.get("sha1"))

        say("listo", 0)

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
            art = lib.get("downloads", {}).get("artifact")
            if not art:
                continue
            ruta = self.raiz / "libraries" / art["path"]
            if ruta.exists():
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

        valores = {
            "natives_directory": str(natives),
            "launcher_name": "FocusCraft",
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
            "quickPlayPath": str(self.raiz / "logs" / "quickplay.log"),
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
    for clave, valor in valores.items():
        texto = texto.replace("${" + clave + "}", valor)
    return texto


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


def _fusionar(padre: dict, hijo: dict) -> dict:
    salida = dict(padre)
    for clave, valor in hijo.items():
        if clave == "libraries":
            salida["libraries"] = (padre.get("libraries") or []) + valor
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
