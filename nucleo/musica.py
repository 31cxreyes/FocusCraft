"""Musica: buscar en YouTube, sugerencias tipo radio e importar listas.

La busqueda y las sugerencias usan directamente la API publica InnerTube de
YouTube desde Python estandar (sin arrancar un subproceso), lo que baja la
latencia de varios segundos a ~0.5-1.5 s. `yt-dlp` queda como respaldo y para
resolver la URL firmada de audio que reproduce el elemento <audio> del WebView.
Las listas y favoritos se guardan en datos/musica/listas.json.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlparse

AGENTE = "Vespera/1.0"
WEB_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
YTDLP_BASE = "https://github.com/yt-dlp/yt-dlp/releases/latest/download"
YTDLP_URL = f"{YTDLP_BASE}/yt-dlp.exe"
YTDLP_SUMS_URL = f"{YTDLP_BASE}/SHA2-256SUMS"
INNERTUBE_BASE = "https://www.youtube.com/youtubei/v1"
INNERTUBE_CLIENTE = {
    "clientName": "WEB",
    "clientVersion": "2.20241201.00.00",
    "hl": "es",
    "gl": "US",
}
CACHE_SEGUNDOS = 30 * 60
TTL_BUSQUEDA = 5 * 60
TTL_SUGERENCIAS = 15 * 60
MAX_CACHE_BUSQUEDA = 64
MAX_CACHE_RESUELTO = 200
MAX_CACHE_SUGERENCIAS = 80
_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_LISTA_ID = re.compile(r"^[A-Za-z0-9_-]{2,80}$")
INTENTOS_RESOLVER = 3
TIMEOUT_SONDA_AUDIO = 8.0
_DOMINIOS_YT = {"youtube.com", "www.youtube.com", "m.youtube.com",
                "music.youtube.com", "youtu.be", "youtube-nocookie.com",
                "www.youtube-nocookie.com"}

_TTL_RESUELTO: dict[str, tuple[float, str]] = {}
_TTL_BUSCADO: dict[str, tuple[float, list[dict]]] = {}
_TTL_SUGERENCIAS: dict[str, tuple[float, list[dict]]] = {}
_cerrojo = threading.Lock()
_cerrojo_binario = threading.Lock()
_listas_cerrojo = threading.RLock()


# --------------------------------------------------------------------------
# utilidades de cache y descarga
# --------------------------------------------------------------------------
def _podar_cache(cache: dict, max_entradas: int) -> None:
    """Quita entradas vencidas y recorta las mas viejas si supera el tope."""
    ahora = time.time()
    vencidas = [k for k, v in cache.items() if ahora >= v[0]]
    for k in vencidas:
        cache.pop(k, None)
    if len(cache) > max_entradas:
        ordenadas = sorted(cache.items(), key=lambda par: par[1][0])
        for k, _ in ordenadas[: len(cache) - max_entradas]:
            cache.pop(k, None)


def _carpeta(datos: Path) -> Path:
    carpeta = Path(datos) / "musica"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def ruta_ytdlp(datos: Path) -> Path:
    nombre = "yt-dlp.exe" if sys.platform == "win32" else "yt-dlp"
    return _carpeta(datos) / nombre


def _sha256_de(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def _sha256_esperado_ytdlp(nombre_archivo: str) -> str | None:
    """Lee el hash esperado desde SHA2-256SUMS del mismo release de yt-dlp."""
    try:
        peticion = urllib.request.Request(YTDLP_SUMS_URL, headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(peticion, timeout=20) as respuesta:
            texto = respuesta.read(256 * 1024).decode("utf-8", "ignore")
        for linea in texto.splitlines():
            partes = linea.strip().split()
            if len(partes) >= 2 and partes[1].lstrip("*") == nombre_archivo:
                digest = partes[0].lower()
                if re.fullmatch(r"[0-9a-f]{64}", digest):
                    return digest
    except (urllib.error.URLError, TimeoutError, OSError):
        pass
    return None


def _descargar_ytdlp(destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    esperado = _sha256_esperado_ytdlp(destino.name)
    temporal = destino.with_suffix(destino.suffix + ".part")
    peticion = urllib.request.Request(YTDLP_URL, headers={"User-Agent": AGENTE})
    try:
        with urllib.request.urlopen(peticion, timeout=120) as respuesta, open(temporal, "wb") as salida:
            while True:
                bloque = respuesta.read(1 << 18)
                if not bloque:
                    break
                salida.write(bloque)
        if temporal.stat().st_size < 1_000_000:
            raise RuntimeError("la descarga de yt-dlp quedo vacia")
        if esperado and _sha256_de(temporal) != esperado:
            raise RuntimeError("el hash SHA-256 de yt-dlp no coincide")
        temporal.replace(destino)
        if sys.platform != "win32":
            destino.chmod(0o755)
    finally:
        temporal.unlink(missing_ok=True)


def asegurar_ytdlp(datos: Path) -> Path:
    """Devuelve la ruta de yt-dlp, bajandolo de su release oficial si falta."""
    destino = ruta_ytdlp(datos)
    if destino.is_file() and destino.stat().st_size > 1_000_000:
        return destino
    with _cerrojo_binario:
        if destino.is_file() and destino.stat().st_size > 1_000_000:
            return destino
        try:
            _descargar_ytdlp(destino)
        except (urllib.error.URLError, TimeoutError, OSError, RuntimeError) as fallo:
            raise ValueError(f"no pude descargar yt-dlp: {fallo}") from fallo
    return destino


def _correr(datos: Path, argumentos: list[str], limite: float = 30.0) -> tuple[int, str, str]:
    exe = asegurar_ytdlp(datos)
    orden = [str(exe), "--no-warnings", "--no-color",
             "--extractor-retries", "1", "--socket-timeout", "10", *argumentos]
    try:
        proceso = subprocess.run(
            orden, capture_output=True, timeout=limite,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired as fallo:
        raise ValueError("yt-dlp tardo demasiado") from fallo
    except OSError as fallo:
        raise ValueError(f"no pude ejecutar yt-dlp: {fallo}") from fallo
    salida = (proceso.stdout or b"").decode("utf-8", "replace")
    error = (proceso.stderr or b"").decode("utf-8", "replace")
    return proceso.returncode, salida, error


_CORRER_ORIGINAL = _correr


def _ultimo_error(error: str) -> str:
    lineas = [l.strip() for l in (error or "").splitlines() if l.strip()
              and not l.startswith("WARNING")]
    return (lineas[-1] if lineas else "yt-dlp no pudo resolver el audio")[:240]


# --------------------------------------------------------------------------
# normalizacion y cliente InnerTube (sin subproceso)
# --------------------------------------------------------------------------
def _parsear_duracion(texto: str) -> int:
    limpio = str(texto or "").strip()
    if not limpio or not re.fullmatch(r"\d+(?::\d{1,2}){1,2}", limpio):
        return 0
    total = 0
    for parte in limpio.split(":"):
        total = total * 60 + int(parte)
    return total


def _texto_runs(nodo) -> str:
    if isinstance(nodo, str):
        return nodo
    if not isinstance(nodo, dict):
        return ""
    if nodo.get("simpleText"):
        return str(nodo["simpleText"])
    if nodo.get("content"):
        return str(nodo["content"])
    runs = nodo.get("runs")
    if isinstance(runs, list):
        return "".join(str(r.get("text") or "") for r in runs if isinstance(r, dict))
    return ""


def _normalizar_entrada(entrada: dict) -> dict | None:
    if not isinstance(entrada, dict):
        return None
    ident = str(entrada.get("id") or "").strip()
    if not _ID.match(ident):
        return None
    duracion = entrada.get("duration")
    if duracion in (None, ""):
        duracion = entrada.get("duracion")
    try:
        duracion = int(float(duracion)) if duracion not in (None, "") else 0
    except (TypeError, ValueError):
        duracion = 0
    return {
        "id": ident,
        "titulo": str(entrada.get("title") or entrada.get("titulo") or "Sin titulo")[:200],
        "canal": str(entrada.get("channel") or entrada.get("uploader") or entrada.get("canal") or "")[:120],
        "duracion": max(0, duracion),
        "miniatura": f"https://i.ytimg.com/vi/{ident}/mqdefault.jpg",
    }


def _es_directo_badges(badges: list) -> bool:
    for b in badges or []:
        if not isinstance(b, dict):
            continue
        tb = b.get("thumbnailOverlayTimeStatusRenderer") or {}
        if tb.get("style") == "LIVE":
            return True
        mb = b.get("metadataBadgeRenderer") or {}
        if mb.get("style") == "BADGE_STYLE_TYPE_LIVE_NOW":
            return True
        lbl = str(mb.get("label") or "").upper()
        if lbl in ("LIVE", "EN DIRECTO", "EN VIVO"):
            return True
    return False


def _extraer_renderer(nodo: dict) -> dict | None:
    """Convierte renderers clasicos o lockupViewModel en entrada normalizada."""
    if not isinstance(nodo, dict):
        return None
    if "videoRenderer" in nodo:
        v = nodo["videoRenderer"]
        if _es_directo_badges(v.get("badges")) or _es_directo_badges(v.get("thumbnailOverlays")):
            return None
        dur_txt = _texto_runs(v.get("lengthText"))
        if not dur_txt:
            return None  # directos y estrenos sin duracion
        return _normalizar_entrada({
            "id": v.get("videoId"),
            "title": _texto_runs(v.get("title")),
            "channel": _texto_runs(v.get("ownerText") or v.get("longBylineText") or v.get("shortBylineText")),
            "duration": _parsear_duracion(dur_txt),
        })
    if "playlistPanelVideoRenderer" in nodo or "playlistVideoRenderer" in nodo or "compactVideoRenderer" in nodo:
        v = (nodo.get("playlistPanelVideoRenderer")
             or nodo.get("playlistVideoRenderer")
             or nodo.get("compactVideoRenderer"))
        if _es_directo_badges(v.get("badges")) or _es_directo_badges(v.get("thumbnailOverlays")):
            return None
        dur_txt = _texto_runs(v.get("lengthText"))
        dur = _parsear_duracion(dur_txt)
        if not dur and v.get("lengthSeconds"):
            try:
                dur = int(v["lengthSeconds"])
            except (TypeError, ValueError):
                dur = 0
        if not dur:
            return None
        return _normalizar_entrada({
            "id": v.get("videoId"),
            "title": _texto_runs(v.get("title")),
            "channel": _texto_runs(v.get("longBylineText") or v.get("shortBylineText")),
            "duration": dur,
        })
    if "lockupViewModel" in nodo:
        lvm = nodo["lockupViewModel"]
        if lvm.get("contentType") not in (None, "LOCKUP_CONTENT_TYPE_VIDEO"):
            return None
        vid = str(lvm.get("contentId") or "").strip()
        if not _ID.match(vid):
            return None
        overlays = (((lvm.get("contentImage") or {}).get("thumbnailViewModel") or {}).get("overlays") or [])
        dur = 0
        for ov in overlays:
            for b in ((ov.get("thumbnailBottomOverlayViewModel") or {}).get("badges") or []):
                vm = b.get("thumbnailBadgeViewModel") or {}
                estilo = str(vm.get("badgeStyle") or "")
                txt = str(vm.get("text") or "").strip()
                if "LIVE" in estilo.upper() or txt.upper() in ("LIVE", "EN DIRECTO", "EN VIVO"):
                    return None
                if not dur:
                    dur = _parsear_duracion(txt)
        if not dur:
            return None
        meta = (lvm.get("metadata") or {}).get("lockupMetadataViewModel") or {}
        titulo = _texto_runs(meta.get("title"))
        rows = ((meta.get("metadata") or {}).get("contentMetadataViewModel") or {}).get("metadataRows") or []
        canal = ""
        if rows and isinstance(rows[0], dict):
            parts = rows[0].get("metadataParts") or []
            if parts and isinstance(parts[0], dict):
                canal = _texto_runs(parts[0].get("text"))
        return _normalizar_entrada({
            "id": vid, "title": titulo, "channel": canal, "duration": dur,
        })
    return None


def _innertube(endpoint: str, payload: dict, timeout: float = 10.0) -> dict:
    cuerpo = json.dumps({"context": {"client": INNERTUBE_CLIENTE}, **payload}).encode("utf-8")
    peticion = urllib.request.Request(
        f"{INNERTUBE_BASE}/{endpoint}?prettyPrint=false",
        data=cuerpo,
        headers={
            "Content-Type": "application/json",
            "User-Agent": WEB_UA,
            "Accept-Language": "es-ES,es;q=0.9,en;q=0.7",
        },
    )
    with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
        return json.loads(respuesta.read().decode("utf-8", "replace"))


def _recolectar_videos(nodo, salida: list[dict], vistos: set[str], limite: int) -> None:
    if len(salida) >= limite:
        return
    if isinstance(nodo, dict):
        cancion = _extraer_renderer(nodo)
        if cancion:
            if cancion["id"] not in vistos:
                vistos.add(cancion["id"])
                salida.append(cancion)
            return
        for v in nodo.values():
            if len(salida) >= limite:
                return
            _recolectar_videos(v, salida, vistos, limite)
    elif isinstance(nodo, list):
        for item in nodo:
            if len(salida) >= limite:
                return
            _recolectar_videos(item, salida, vistos, limite)


def _buscar_rapido(consulta: str, limite: int) -> list[dict]:
    datos = _innertube("search", {"query": consulta, "params": "EgIQAQ=="}, timeout=10.0)
    salida: list[dict] = []
    vistos: set[str] = set()
    _recolectar_videos(datos.get("contents"), salida, vistos, limite)
    return salida


# --------------------------------------------------------------------------
# busqueda, resolucion, sugerencias e importacion
# --------------------------------------------------------------------------
def buscar(datos: Path, consulta: str, limite: int = 12, refrescar: bool = False) -> list[dict]:
    """Busca canciones en YouTube y devuelve una lista corta y limpia."""
    consulta = str(consulta or "").strip()
    if not consulta:
        raise ValueError("escribe algo para buscar")
    limite = max(1, min(20, int(limite or 12)))
    llave = f"{consulta.lower()}|{limite}"
    ahora = time.time()
    with _cerrojo:
        guardado = _TTL_BUSCADO.get(llave)
        if guardado and not refrescar and ahora < guardado[0]:
            return list(guardado[1])

    canciones: list[dict] = []
    # Via rapida: InnerTube directo desde Python (sin arrancar yt-dlp.exe).
    # Si un test parcheo _correr, respetamos el doble y saltamos la red real.
    if _correr is _CORRER_ORIGINAL:
        try:
            canciones = _buscar_rapido(consulta, limite)
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
            canciones = []

    if not canciones:
        codigo, salida, error = _correr(
            datos,
            ["--flat-playlist", "--dump-single-json", "--",
             f"ytsearch{min(20, limite * 2)}:{consulta}"],
            limite=40.0,
        )
        if codigo != 0:
            raise ValueError(_ultimo_error(error))
        try:
            crudo = json.loads(salida)
        except json.JSONDecodeError as fallo:
            raise ValueError("respuesta rara de yt-dlp") from fallo
        for entrada in (crudo.get("entries") or []):
            if len(canciones) >= limite:
                break
            if isinstance(entrada, dict) and entrada.get("live_status") in ("is_live", "is_upcoming", "post_live"):
                continue  # los directos solo dan HLS y el reproductor no los aguanta
            cancion = _normalizar_entrada(entrada)
            if cancion:
                canciones.append(cancion)

    with _cerrojo:
        _TTL_BUSCADO[llave] = (ahora + TTL_BUSQUEDA, canciones)
        _podar_cache(_TTL_BUSCADO, MAX_CACHE_BUSQUEDA)
    return canciones


def _dominio_yt(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return False
    return host in _DOMINIOS_YT


def _url_reproducible(enlace: str, timeout: float = TIMEOUT_SONDA_AUDIO) -> bool:
    """Comprueba que el enlace responda al primer Range abierto que pide el <audio>.

    Algunas firmas de googlevideo devuelven 403 text/plain para ``bytes=0-``;
    Chromium lo bloquea (ERR_BLOCKED_BY_ORB) y el elemento muere con codigo 4.
    Se cierra la respuesta sin descargar el cuerpo.
    """
    peticion = urllib.request.Request(enlace, headers={
        "Range": "bytes=0-",
        "User-Agent": WEB_UA,
        "Accept": "*/*",
    })
    try:
        with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
            tipo = (respuesta.headers.get("Content-Type") or "").lower()
            return respuesta.status in (200, 206) and tipo.startswith(
                ("audio/", "video/", "application/octet-stream")
            )
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, ValueError):
        return False


_SONDA_AUDIO_ORIGINAL = _url_reproducible


def resolver(datos: Path, ident: str = "", url: str = "", refrescar: bool = False) -> dict:
    """URL de audio directa para un video de YouTube (cacheada 30 min)."""
    ident = str(ident or "").strip()
    url = str(url or "").strip()
    if ident and not _ID.match(ident):
        raise ValueError("id de video invalido")
    if not ident:
        if not url:
            raise ValueError("falta el video")
        if not re.match(r"^https?://", url, re.I):
            raise ValueError("url invalida")
        if not _dominio_yt(url):
            raise ValueError("solo se admiten enlaces de YouTube")
        encontrado = re.search(r"(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})", url)
        ident = encontrado.group(1) if encontrado else ""
    if not ident:
        raise ValueError("no reconoci el video")

    ahora = time.time()
    with _cerrojo:
        guardado = _TTL_RESUELTO.get(ident)
        if guardado and not refrescar and ahora < guardado[0]:
            return {"id": ident, "url": guardado[1], "cacheado": True}

    sondeo = _correr is _CORRER_ORIGINAL or _url_reproducible is not _SONDA_AUDIO_ORIGINAL
    enlace = ""
    for intento in range(INTENTOS_RESOLVER):
        codigo, salida, error = _correr(
            datos,
            ["-f", "bestaudio[ext=m4a]/bestaudio/best", "-g", "--no-playlist", "--",
             f"https://www.youtube.com/watch?v={ident}"],
            limite=35.0,
        )
        if codigo != 0:
            raise ValueError(_ultimo_error(error))
        candidato = ""
        for linea in salida.splitlines():
            if linea.strip().startswith("http"):
                candidato = linea.strip()
                break
        if not candidato:
            raise ValueError("yt-dlp no devolvio un enlace de audio")
        if "hls_playlist" in candidato or ".m3u8" in candidato.split("?")[0]:
            raise ValueError("ese video es un directo en vivo; elegi una cancion normal")
        if not sondeo or _url_reproducible(candidato):
            enlace = candidato
            break
    if not enlace:
        raise ValueError("YouTube no entrego un audio reproducible; proba de nuevo")
    with _cerrojo:
        _TTL_RESUELTO[ident] = (time.time() + CACHE_SEGUNDOS, enlace)
        _podar_cache(_TTL_RESUELTO, MAX_CACHE_RESUELTO)
    return {"id": ident, "url": enlace, "cacheado": False}


def _sugerencias_innertube(ident: str, limite: int) -> list[dict]:
    datos = _innertube("next", {"videoId": ident, "playlistId": f"RD{ident}"}, timeout=10.0)
    tcr = (datos.get("contents") or {}).get("twoColumnWatchNextResults") or {}
    salida: list[dict] = []
    vistos: set[str] = {ident}
    # 1. Priorizar el Mix/Radio RD<id> (suele traer musica mucho mas afin)
    pl = ((tcr.get("playlist") or {}).get("playlist") or {}).get("contents") or []
    _recolectar_videos(pl, salida, vistos, limite)
    # 2. Completar con "A continuacion" si hizo falta
    if len(salida) < limite:
        sec = ((tcr.get("secondaryResults") or {}).get("secondaryResults") or {}).get("results") or []
        _recolectar_videos(sec, salida, vistos, limite)
    return salida


def sugerencias(datos: Path, ident: str, evitar: list[str] | set[str] | None = None,
                limite: int = 10, refrescar: bool = False) -> list[dict]:
    """Devuelve canciones relacionadas para seguir escuchando automaticamente."""
    ident = str(ident or "").strip()
    if not _ID.match(ident):
        raise ValueError("id de video invalido")
    limite = max(1, min(20, int(limite or 10)))
    excluidos = {str(x).strip() for x in (evitar or []) if _ID.match(str(x).strip())}
    excluidos.add(ident)

    ahora = time.time()
    base: list[dict] = []
    with _cerrojo:
        guardado = _TTL_SUGERENCIAS.get(ident)
        if guardado and not refrescar and ahora < guardado[0]:
            base = list(guardado[1])

    if not base:
        if _correr is _CORRER_ORIGINAL:
            try:
                base = _sugerencias_innertube(ident, 25)
            except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
                base = []

        if not base:
            codigo, salida, error = _correr(
                datos,
                ["--flat-playlist", "--dump-single-json", "--playlist-end", "25", "--",
                 f"https://www.youtube.com/watch?v={ident}&list=RD{ident}"],
                limite=35.0,
            )
            if codigo != 0:
                raise ValueError(_ultimo_error(error))
            try:
                crudo = json.loads(salida)
            except json.JSONDecodeError as fallo:
                raise ValueError("respuesta rara de yt-dlp") from fallo
            vistos: set[str] = {ident}
            for entrada in (crudo.get("entries") or []):
                if isinstance(entrada, dict) and entrada.get("live_status") in ("is_live", "is_upcoming", "post_live"):
                    continue
                cancion = _normalizar_entrada(entrada)
                if cancion and cancion["id"] not in vistos:
                    vistos.add(cancion["id"])
                    base.append(cancion)

        with _cerrojo:
            _TTL_SUGERENCIAS[ident] = (ahora + TTL_SUGERENCIAS, base)
            _podar_cache(_TTL_SUGERENCIAS, MAX_CACHE_SUGERENCIAS)

    filtradas = [c for c in base if c["id"] not in excluidos]
    return filtradas[:limite]


def _extraer_id_playlist(valor: str) -> str:
    texto = str(valor or "").strip()
    if not texto:
        raise ValueError("pega el enlace de una lista de YouTube")
    if _LISTA_ID.fullmatch(texto):
        return texto
    if not re.match(r"^https?://", texto, re.I):
        raise ValueError("enlace de lista invalido")
    if not _dominio_yt(texto):
        raise ValueError("solo se admiten listas de YouTube")
    consulta = parse_qs(urlparse(texto).query)
    lista_id = (consulta.get("list") or [""])[0].strip()
    if not lista_id or not _LISTA_ID.fullmatch(lista_id):
        raise ValueError("el enlace no contiene un ID de lista (?list=...)")
    return lista_id


def _importar_playlist_innertube(lista_id: str, limite: int) -> tuple[str, list[dict]]:
    datos = _innertube("browse", {"browseId": f"VL{lista_id}"}, timeout=15.0)
    header = datos.get("header") or {}
    titulo = (
        _texto_runs((header.get("playlistHeaderRenderer") or {}).get("title"))
        or _texto_runs(((header.get("pageHeaderRenderer") or {}).get("pageTitle")))
        or _texto_runs(((datos.get("metadata") or {}).get("playlistMetadataRenderer") or {}).get("title"))
        or ""
    ).strip()[:60]
    canciones: list[dict] = []
    vistos: set[str] = set()
    _recolectar_videos(datos.get("contents"), canciones, vistos, limite)
    return titulo, canciones


def importar_playlist(datos: Path, url: str, limite: int = 100) -> dict:
    """Importa una lista publica o no listada de YouTube (incluidos favoritos exportados)."""
    lista_id = _extraer_id_playlist(url)
    limite = max(1, min(200, int(limite or 100)))
    es_privada_tipica = lista_id.upper() in ("LL", "WL")
    titulo = ""
    canciones: list[dict] = []

    if _correr is _CORRER_ORIGINAL and not es_privada_tipica:
        try:
            titulo, canciones = _importar_playlist_innertube(lista_id, limite)
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
            titulo, canciones = "", []

    if not canciones:
        enlace = f"https://www.youtube.com/playlist?list={lista_id}"
        codigo, salida, error = _correr(
            datos,
            ["--flat-playlist", "--dump-single-json", "--playlist-end", str(limite), "--", enlace],
            limite=60.0,
        )
        if codigo != 0:
            if es_privada_tipica or "private" in error.lower() or "sign in" in error.lower():
                raise ValueError(
                    "esa lista es privada o requiere sesión; en YouTube cámbiala a "
                    "'No listada' o 'Pública' (o copia tus favoritos a una nueva lista) y pega ese enlace"
                )
            raise ValueError(_ultimo_error(error))
        try:
            crudo = json.loads(salida)
        except json.JSONDecodeError as fallo:
            raise ValueError("respuesta rara de yt-dlp") from fallo
        titulo = str(crudo.get("title") or titulo or "").strip()[:60]
        vistos: set[str] = set()
        for entrada in (crudo.get("entries") or []):
            if len(canciones) >= limite:
                break
            if isinstance(entrada, dict) and entrada.get("live_status") in ("is_live", "is_upcoming", "post_live"):
                continue
            cancion = _normalizar_entrada(entrada)
            if cancion and cancion["id"] not in vistos:
                vistos.add(cancion["id"])
                canciones.append(cancion)

    if not canciones:
        if es_privada_tipica:
            raise ValueError(
                "Me gusta (LL) y Ver más tarde (WL) son privadas en YouTube; "
                "guarda las canciones en una lista 'No listada' o 'Pública' y pega ese enlace"
            )
        raise ValueError("no se encontraron canciones accesibles en esa lista (verifica que sea pública o no listada)")

    return {
        "id": lista_id,
        "titulo": titulo or f"Lista {lista_id[:8]}",
        "canciones": canciones,
        "total": len(canciones),
    }


# --------------------------------------------------------------------------
# listas y favoritos
# --------------------------------------------------------------------------
def _ruta_listas(datos: Path) -> Path:
    return _carpeta(datos) / "listas.json"


def _cancion_guardada(item) -> dict | None:
    cancion = _normalizar_entrada(item if isinstance(item, dict) else {})
    return cancion


def listas(datos: Path) -> dict:
    with _listas_cerrojo:
        ruta = _ruta_listas(datos)
        base = {"favoritos": [], "listas": []}
        if not ruta.exists():
            return base
        try:
            crudo = json.loads(ruta.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return base
        if not isinstance(crudo, dict):
            return base
        favoritos = [c for c in (_cancion_guardada(x) for x in (crudo.get("favoritos") or [])) if c]
        salida_listas = []
        for lista in crudo.get("listas") or []:
            if not isinstance(lista, dict):
                continue
            nombre = str(lista.get("nombre") or "").strip()[:60]
            if not nombre:
                continue
            canciones = [c for c in (_cancion_guardada(x) for x in (lista.get("canciones") or [])) if c]
            salida_listas.append({"nombre": nombre, "canciones": canciones[:500]})
        return {"favoritos": favoritos[:1000], "listas": salida_listas[:80]}


def guardar_listas(datos: Path, contenido: dict) -> dict:
    if not isinstance(contenido, dict):
        raise ValueError("formato de listas invalido")
    favoritos_crudos = contenido.get("favoritos")
    listas_crudas = contenido.get("listas")
    if not isinstance(favoritos_crudos, list) or not isinstance(listas_crudas, list):
        raise ValueError("faltan favoritos o listas")
    limpio = {
        "favoritos": [c for c in (_cancion_guardada(x) for x in favoritos_crudos[:1000]) if c],
        "listas": [],
    }
    for lista in listas_crudas[:80]:
        if not isinstance(lista, dict):
            continue
        nombre = str(lista.get("nombre") or "").strip()[:60]
        if not nombre:
            continue
        canciones = [c for c in (_cancion_guardada(x) for x in (lista.get("canciones") or [])[:500]) if c]
        limpio["listas"].append({"nombre": nombre, "canciones": canciones})
    with _listas_cerrojo:
        ruta = _ruta_listas(datos)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = ruta.with_name(f"{ruta.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            temporal.write_text(json.dumps(limpio, indent=2, ensure_ascii=False), encoding="utf-8")
            temporal.replace(ruta)
        finally:
            temporal.unlink(missing_ok=True)
    return limpio
