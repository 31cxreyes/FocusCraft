"""Actualizador del launcher: consulta el ultimo release publico de GitHub.

No inventa un servidor de versiones: lee ``releases/latest`` del repo real,
compara la version con la del launcher, muestra las notas del release (como
texto plano) y, si el release trae un instalador con SHA-256 publicado por
GitHub, lo descarga verificando ese hash antes de dejarlo en
``datos/actualizaciones``. Nunca ejecuta ni instala nada por su cuenta.

La consulta se puede desactivar con ``VESPERA_SIN_ACTUALIZACIONES=1`` o
apuntar a otro canal JSON con ``VESPERA_ACTUALIZACIONES_URL`` (pruebas).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VERSION = "0.1.0"
REPO = "31cxreyes/Vespera"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGINA_RELEASES = f"https://github.com/{REPO}/releases"
AGENTE = "Vespera/1.0"
TTL = 300.0
TIMEOUT = 4.0
MAX_NOTAS = 6000
MAX_INSTALADOR = 250 * 1024 * 1024
TROZO = 64 * 1024

_cerrojo_cache = threading.Lock()
_cache: dict[str, tuple[float, dict]] = {}
_cerrojo_descarga = threading.Lock()


class FalloActualizador(Exception):
    """Error con mensaje directo para mostrar en la interfaz."""


def _entorno(nombre: str) -> str:
    return (os.environ.get(nombre) or "").strip()


def desactivado() -> bool:
    return _entorno("VESPERA_SIN_ACTUALIZACIONES").lower() in ("1", "si", "sí", "true", "on")


def canal() -> str:
    url = _entorno("VESPERA_ACTUALIZACIONES_URL") or API
    return url if url_segura(url) else API


def url_segura(url: str) -> bool:
    """Acepta HTTPS o HTTP solo en loopback (para pruebas locales)."""
    try:
        partes = urllib.parse.urlparse(str(url))
    except ValueError:
        return False
    if partes.username or partes.password or not partes.hostname:
        return False
    if partes.scheme == "https":
        return True
    return partes.scheme == "http" and partes.hostname in ("127.0.0.1", "localhost", "::1")


def parsear_version(texto: str) -> tuple[int, int, int]:
    """'v1.2.3-beta' -> (1, 2, 3). Lanza ValueError si no hay numeros."""
    m = re.match(r"^\s*[vV]?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:[-+\s].*)?$", str(texto or ""))
    if not m:
        raise ValueError("version no reconocida")
    return tuple(int(x or 0) for x in m.groups())  # type: ignore[return-value]


def hay_nueva(actual: str, remota: str) -> bool:
    return parsear_version(remota) > parsear_version(actual)


def limpiar_notas(texto: str, limite: int = MAX_NOTAS) -> str:
    """Notas del release como texto plano: sin NUL ni controles raros."""
    limpio = str(texto or "").replace("\r\n", "\n").replace("\r", "\n")
    limpio = "".join(c for c in limpio if c in "\n\t" or ord(c) >= 32)
    limpio = re.sub(r"\n{3,}", "\n\n", limpio).strip()
    if len(limpio) > limite:
        limpio = limpio[: max(1, limite - 2)].rstrip() + "\n…"
    return limpio


def sha256_de_asset(asset: dict) -> str:
    digest = str(asset.get("digest") or "").strip().lower()
    m = re.fullmatch(r"sha256:([0-9a-f]{64})", digest)
    return m.group(1) if m else ""


def _es_instalador(nombre: str) -> bool:
    bajo = nombre.lower()
    return bajo.endswith(".exe") and "setup" in bajo and "vespera" in bajo


def elegir_instalador(assets: list) -> dict | None:
    candidatos = []
    for asset in assets or []:
        if not isinstance(asset, dict):
            continue
        nombre = str(asset.get("name") or "")
        url = str(asset.get("browser_download_url") or asset.get("url") or "")
        if not _es_instalador(nombre) or not url_segura(url):
            continue
        try:
            tamano = int(asset.get("size") or 0)
        except (TypeError, ValueError):
            tamano = 0
        if tamano < 0:
            tamano = 0
        candidatos.append({
            "nombre": nombre,
            "url": url,
            "tamano": tamano,
            "sha256": sha256_de_asset(asset),
        })
    if not candidatos:
        return None
    # Preferir x64 si hay varios instaladores.
    candidatos.sort(key=lambda a: ("x64" not in a["nombre"].lower(), a["nombre"]))
    return candidatos[0]


def evaluar_release(actual: str, release: dict) -> dict:
    """Compara un release de GitHub con la version instalada."""
    base = {"actual": actual, "comprobado": True}
    if not isinstance(release, dict):
        return {**base, "disponible": False, "motivo": "respuesta invalida del canal"}
    tag = str(release.get("tag_name") or release.get("name") or "").strip()
    if not tag:
        return {**base, "disponible": False, "motivo": "el release no tiene version"}
    try:
        remota = parsear_version(tag)
        parsear_version(actual)
    except ValueError:
        return {**base, "disponible": False, "ultima": tag, "motivo": "version no reconocida"}
    version = ".".join(str(n) for n in remota)
    if release.get("draft"):
        return {**base, "disponible": False, "ultima": version, "motivo": "el release es un borrador"}
    if release.get("prerelease"):
        return {**base, "disponible": False, "ultima": version, "motivo": "solo se ofrecen versiones estables"}
    if remota <= parsear_version(actual):
        return {**base, "disponible": False, "ultima": version, "motivo": "ya tienes la ultima version"}

    pagina = str(release.get("html_url") or "")
    if not url_segura(pagina):
        pagina = PAGINA_RELEASES
    instalador = elegir_instalador(release.get("assets") or [])
    return {
        **base,
        "disponible": True,
        "actual": actual,
        "ultima": version,
        "tag": tag,
        "nombre": str(release.get("name") or tag)[:120],
        "publicado": str(release.get("published_at") or "")[:40],
        "notas": limpiar_notas(release.get("body") or ""),
        "pagina": pagina,
        "instalador": instalador,
        "verificable": bool(instalador and instalador.get("sha256")),
    }


def _json_remoto(url: str, timeout: float) -> dict:
    peticion = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": AGENTE,
        "X-GitHub-Api-Version": "2022-11-28",
    })
    with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
        if getattr(respuesta, "status", 200) != 200:
            raise FalloActualizador(f"el canal respondio HTTP {respuesta.status}")
        crudo = respuesta.read(1024 * 1024)
    try:
        datos = json.loads(crudo.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as fallo:
        raise FalloActualizador("el canal no devolvio JSON valido") from fallo
    if not isinstance(datos, dict):
        raise FalloActualizador("el canal devolvio una respuesta inesperada")
    return datos


def consultar(actual: str | None = None, url: str | None = None,
              forzar: bool = False, timeout: float = TIMEOUT) -> dict:
    """Consulta el ultimo release; nunca lanza, siempre devuelve un dict."""
    version_actual = str(actual or VERSION)
    if desactivado():
        return {
            "disponible": False, "comprobado": False, "actual": version_actual,
            "motivo": "actualizaciones desactivadas",
        }
    destino = url or canal()
    if not url_segura(destino):
        return {
            "disponible": False, "comprobado": False, "actual": version_actual,
            "motivo": "canal de actualizaciones invalido",
        }
    clave = f"{destino}|{version_actual}"
    ahora = time.monotonic()
    if not forzar:
        with _cerrojo_cache:
            guardado = _cache.get(clave)
            if guardado and ahora - guardado[0] < TTL:
                return dict(guardado[1])
    try:
        release = _json_remoto(destino, timeout)
        resultado = evaluar_release(version_actual, release)
    except urllib.error.HTTPError as fallo:
        codigo = fallo.code
        try:
            fallo.close()
        except Exception:  # noqa: BLE001
            pass
        if codigo == 404:
            motivo = "todavia no hay releases publicados"
        elif codigo in (403, 429):
            motivo = "GitHub limito las consultas, proba de nuevo mas tarde"
        else:
            motivo = f"el canal respondio HTTP {codigo}"
        return {"disponible": False, "comprobado": True, "actual": version_actual, "motivo": motivo}
    except (urllib.error.URLError, TimeoutError, OSError):
        return {
            "disponible": False, "comprobado": True, "actual": version_actual,
            "motivo": "sin conexion con GitHub, proba de nuevo",
        }
    except FalloActualizador as fallo:
        return {"disponible": False, "comprobado": True, "actual": version_actual, "motivo": str(fallo)}
    resultado.setdefault("fuente", "github")
    with _cerrojo_cache:
        _cache[clave] = (time.monotonic(), dict(resultado))
    return resultado


def estado_inicial(actual: str | None = None) -> dict:
    """Lo que /api/inicio informa sin salir a la red."""
    version_actual = str(actual or VERSION)
    if desactivado():
        return {
            "disponible": False, "comprobado": False, "actual": version_actual,
            "motivo": "actualizaciones desactivadas",
        }
    modo = canal()
    with _cerrojo_cache:
        for clave, (momento, dato) in _cache.items():
            if clave.startswith(f"{modo}|") and time.monotonic() - momento < TTL:
                return dict(dato)
    return {
        "disponible": False, "comprobado": False, "actual": version_actual,
        "motivo": "sin consultar",
    }


def limpiar_cache() -> None:
    with _cerrojo_cache:
        _cache.clear()


def _nombre_seguro(nombre: str) -> str:
    texto = str(nombre or "")
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", texto) or not texto.lower().endswith(".exe"):
        raise FalloActualizador("nombre de instalador invalido")
    return texto


def descargar(instalador: dict, destino: Path, sha256_esperado: str,
              limite: int = MAX_INSTALADOR, timeout: float = 30.0) -> dict:
    """Baja el instalador a destino.part, verifica SHA-256 y lo renombra."""
    if not isinstance(instalador, dict):
        raise FalloActualizador("el release no trae instalador")
    url = str(instalador.get("url") or "")
    if not url_segura(url):
        raise FalloActualizador("la URL del instalador no es segura")
    esperado = str(sha256_esperado or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", esperado):
        raise FalloActualizador("el canal no publico el SHA-256 del instalador")
    nombre = _nombre_seguro(instalador.get("nombre") or "")
    if not _cerrojo_descarga.acquire(blocking=False):
        raise FalloActualizador("ya hay una descarga en curso")
    try:
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        parcial = destino.with_name(destino.name + ".part")
        parcial.unlink(missing_ok=True)
        peticion = urllib.request.Request(url, headers={"User-Agent": AGENTE})
        try:
            with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
                if getattr(respuesta, "status", 200) != 200:
                    raise FalloActualizador(f"la descarga respondio HTTP {respuesta.status}")
                declarado = str(respuesta.headers.get("Content-Length") or "")
                if declarado.isdigit() and int(declarado) > limite:
                    raise FalloActualizador("el instalador pasa del limite de descarga")
                resumen = hashlib.sha256()
                total = 0
                with open(parcial, "wb") as salida:
                    while True:
                        trozo = respuesta.read(TROZO)
                        if not trozo:
                            break
                        total += len(trozo)
                        if total > limite:
                            raise FalloActualizador("el instalador pasa del limite de descarga")
                        resumen.update(trozo)
                        salida.write(trozo)
        except (urllib.error.URLError, TimeoutError, OSError) as fallo:
            parcial.unlink(missing_ok=True)
            raise FalloActualizador(f"no se pudo descargar el instalador: {fallo}") from fallo
        except FalloActualizador:
            parcial.unlink(missing_ok=True)
            raise
        obtenido = resumen.hexdigest()
        if obtenido != esperado:
            parcial.unlink(missing_ok=True)
            raise FalloActualizador("el SHA-256 del instalador no coincide; se descarto la descarga")
        if total == 0:
            parcial.unlink(missing_ok=True)
            raise FalloActualizador("el instalador vino vacio")
        try:
            os.replace(parcial, destino)
        except OSError as fallo:
            parcial.unlink(missing_ok=True)
            raise FalloActualizador(f"no se pudo guardar el instalador: {fallo}") from fallo
        return {"archivo": nombre, "bytes": total, "sha256": obtenido}
    finally:
        _cerrojo_descarga.release()


def descargar_ultima(actual: str, datos: Path, forzar: bool = True) -> dict:
    """Consulta el canal y deja el instalador verificado en datos/actualizaciones."""
    resultado = consultar(actual, forzar=forzar)
    if not resultado.get("disponible"):
        raise FalloActualizador(str(resultado.get("motivo") or "no hay actualizacion disponible"))
    instalador = resultado.get("instalador")
    if not isinstance(instalador, dict) or not instalador.get("sha256"):
        raise FalloActualizador("el release no publica instalador con SHA-256 verificable")
    nombre = _nombre_seguro(instalador.get("nombre") or "")
    destino = Path(datos) / "actualizaciones" / nombre
    if destino.is_file():
        resumen = hashlib.sha256()
        with open(destino, "rb") as entrada:
            for trozo in iter(lambda: entrada.read(TROZO), b""):
                resumen.update(trozo)
        if resumen.hexdigest() == instalador["sha256"]:
            return {
                "ok": True, "archivo": nombre, "bytes": destino.stat().st_size,
                "sha256": instalador["sha256"], "version": resultado.get("ultima", ""),
                "reutilizado": True,
            }
        destino.unlink(missing_ok=True)
    datos_descarga = descargar(instalador, destino, instalador["sha256"])
    return {"ok": True, **datos_descarga, "version": resultado.get("ultima", "")}
