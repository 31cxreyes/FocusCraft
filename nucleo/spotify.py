"""Spotify para la seccion Musica.

Metadatos por enlaces publicos (pegando un enlace o URI de Spotify se leen los
datos del embed oficial, sin cuenta ni cuota) y busqueda opcional contra la Web
API (con cuota anonima o credenciales propias). El audio se resuelve mapeando
cada pista a la mejor coincidencia de YouTube y se devuelve como cancion normal
de Vespera; el reproductor lo pide al servidor local igual que cualquier otra.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nucleo import musica

WEB_UA = musica.WEB_UA
EMBED_BASE = "https://open.spotify.com/embed"
API_BASE = "https://api.spotify.com/v1"
TOKEN_URL = "https://accounts.spotify.com/api/token"
TIPOS_PUBLICOS = ("track", "album", "playlist", "artist")
ETIQUETAS_TIPO = {
    "track": "canción", "album": "álbum", "playlist": "playlist",
    "artist": "artista", "episode": "episodio", "show": "podcast",
}
_EMBED_TTL = 900
_BUSQUEDA_TTL = 180
_AUDIO_CACHE_DIAS = 45
_cache: dict[tuple, tuple[float, dict]] = {}
_cache_busqueda: dict[str, tuple[float, dict]] = {}
_cerrojo = threading.Lock()
_cerrojo_audio = threading.Lock()

_RE_URI = re.compile(r"^spotify:(track|album|playlist|artist|episode|show):([A-Za-z0-9]{16,32})$")
_RE_URL = re.compile(
    r"open\.spotify\.com/(?:intl-[a-z]{2}(?:-[A-Z]{2})?/)?"
    r"(track|album|playlist|artist|episode|show)/([A-Za-z0-9]{16,32})")
_RE_CORTA = re.compile(r"https?://(?:spotify\.link|spoti\.fi)/[A-Za-z0-9]+")
_RE_NEXT = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S)
_RE_TOKEN = re.compile(r'"accessToken"\s*:\s*"([^"]+)"')


def parsear(valor: str) -> tuple[str, str] | None:
    """Devuelve (tipo, id) de un enlace/URI de Spotify, o None."""
    texto = str(valor or "").strip()
    if not texto:
        return None
    m = _RE_URI.match(texto)
    if m:
        return m.group(1), m.group(2)
    m = _RE_URL.search(texto)
    if m:
        return m.group(1), m.group(2)
    if _RE_CORTA.search(texto):
        final = _expandir_corto(texto)
        if final:
            m = _RE_URL.search(final) or _RE_URI.match(final)
            if m:
                return m.group(1), m.group(2)
    return None


def _expandir_corto(url: str) -> str:
    """Sigue una redireccion spotify.link hasta la URL final de open.spotify.com."""
    actual = url
    for _ in range(4):
        req = urllib.request.Request(actual, headers={"User-Agent": WEB_UA})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                actual = r.geturl()
        except urllib.error.HTTPError as e:
            actual = e.geturl() or actual
            if e.code >= 400:
                break
        except (urllib.error.URLError, OSError):
            return ""
        if _RE_URL.search(actual):
            return actual
    return actual


def _pedir_embed(tipo: str, ident: str) -> str:
    url = f"{EMBED_BASE}/{tipo}/{ident}"
    req = urllib.request.Request(url, headers={
        "User-Agent": WEB_UA,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.7",
    })
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError("Spotify no encontró ese contenido; revisá el enlace") from None
        if e.code == 429:
            raise ValueError("Spotify pidió esperar un rato (429); probá de nuevo en unos minutos") from None
        raise ValueError(f"Spotify respondió {e.code}") from None
    except (urllib.error.URLError, OSError):
        raise ValueError("sin conexión con Spotify") from None


def _embed_json(tipo: str, ident: str) -> dict:
    html = _pedir_embed(tipo, ident)
    m = _RE_NEXT.search(html)
    if not m:
        raise ValueError("Spotify no devolvió datos para ese enlace")
    try:
        datos = json.loads(m.group(1))
        return datos["props"]["pageProps"]["state"]["data"]["entity"]
    except (ValueError, KeyError, TypeError):
        raise ValueError("no pude leer los datos de Spotify") from None


def _mejor_imagen(imagenes) -> str:
    """Elige la imagen mas grande de una lista tipo visualIdentity o coverArt."""
    mejor, ancho_mejor = "", -1
    for img in imagenes or []:
        if not isinstance(img, dict):
            continue
        url = str(img.get("url") or "").strip()
        if not url:
            continue
        try:
            ancho = int(img.get("maxWidth") or img.get("width") or 0)
        except (TypeError, ValueError):
            ancho = 0
        if ancho > ancho_mejor:
            mejor, ancho_mejor = url, ancho
    return mejor


def _portada(entidad: dict) -> str:
    if not isinstance(entidad, dict):
        return ""
    visual = entidad.get("visualIdentity")
    if isinstance(visual, dict):
        url = _mejor_imagen(visual.get("image"))
        if url:
            return url
    tapa = entidad.get("coverArt")
    if isinstance(tapa, dict):
        url = _mejor_imagen(tapa.get("sources"))
        if url:
            return url
    return _mejor_imagen(entidad.get("images"))


def _id_de_uri(uri: str) -> str:
    partes = str(uri or "").split(":")
    return partes[-1] if len(partes) == 3 else ""


def _cancion_desde_embed(raw: dict, portada_respaldo: str = "") -> dict | None:
    if not isinstance(raw, dict):
        return None
    uri = str(raw.get("uri") or "")
    if not uri.startswith("spotify:track:"):
        return None
    ident = _id_de_uri(uri)
    if len(ident) < 16:
        return None
    titulo = str(raw.get("title") or raw.get("name") or "Sin título").strip()[:200]
    artista = str(raw.get("subtitle") or raw.get("artists") or "").strip()[:200]
    if isinstance(raw.get("artists"), list):
        nombres = [str(a.get("name") or "").strip() for a in raw["artists"]
                   if isinstance(a, dict) and a.get("name")]
        if nombres:
            artista = ", ".join(nombres)[:200]
    try:
        duracion = int(raw.get("duration") or raw.get("duration_ms") or 0)
    except (TypeError, ValueError):
        duracion = 0
    previo = raw.get("audioPreview")
    preview = str(previo.get("url") or "") if isinstance(previo, dict) else ""
    cover = _portada(raw) or portada_respaldo
    return {
        "id": ident,
        "titulo": titulo,
        "artista": artista,
        "duracion_ms": max(0, duracion),
        "portada": cover,
        "uri": uri,
        "explicit": bool(raw.get("isExplicit")),
        "preview": preview,
    }


def _normalizar_entidad(tipo: str, ident: str, entidad: dict) -> dict:
    if tipo == "track":
        cancion = _cancion_desde_embed(entidad)
        if not cancion:
            raise ValueError("Spotify no devolvió datos de esa canción")
        return {
            "tipo": "track", "id": ident,
            "nombre": cancion["titulo"], "descripcion": cancion["artista"],
            "portada": cancion["portada"], "uri": cancion["uri"],
            "canciones": [cancion],
        }
    portada = _portada(entidad)
    canciones: list[dict] = []
    vistos: set[str] = set()
    for raw in entidad.get("trackList") or []:
        cancion = _cancion_desde_embed(raw, portada)
        if cancion and cancion["id"] not in vistos:
            vistos.add(cancion["id"])
            canciones.append(cancion)
    nombre = str(entidad.get("name") or entidad.get("title") or "Spotify").strip()[:200]
    descripcion = str(entidad.get("subtitle") or "").strip()[:200]
    if not descripcion:
        descripcion = " · ".join(str(entidad.get(k) or "") for k in ("authors", "subtitle")).strip(" ·")
    return {
        "tipo": tipo, "id": ident, "nombre": nombre,
        "descripcion": descripcion, "portada": portada,
        "uri": str(entidad.get("uri") or f"spotify:{tipo}:{ident}"),
        "total": len(canciones), "canciones": canciones,
    }


def resolver_embed(tipo: str, ident: str, refrescar: bool = False) -> dict:
    """Lee un track/album/playlist/artist desde su embed publico de Spotify."""
    if tipo not in TIPOS_PUBLICOS:
        raise ValueError("solo se pueden abrir canciones, álbumes, playlists o artistas")
    clave = (tipo, ident)
    ahora = time.time()
    with _cerrojo:
        guardado = _cache.get(clave)
        if guardado and not refrescar and ahora - guardado[0] < _EMBED_TTL:
            return guardado[1]
    entidad = _embed_json(tipo, ident)
    normalizado = _normalizar_entidad(tipo, ident, entidad)
    with _cerrojo:
        _cache[clave] = (ahora, normalizado)
    return normalizado


def _token_anonimo() -> str:
    html = _pedir_embed("track", "4cOdK2wGLETKBW3PvgPWqT")
    m = _RE_TOKEN.search(html)
    if not m:
        raise ValueError("Spotify no entregó un token anónimo; probá pegando el enlace directo")
    return m.group(1)


def _credenciales_api(datos: Path) -> tuple[str, str]:
    ident = os.environ.get("SPOTIFY_CLIENT_ID", "").strip()
    secreto = os.environ.get("SPOTIFY_CLIENT_SECRET", "").strip()
    if ident and secreto:
        return ident, secreto
    archivo = Path(datos) / "musica" / "spotify-api.json"
    try:
        guardado = json.loads(archivo.read_text(encoding="utf-8"))
        return str(guardado.get("client_id") or "").strip(), str(guardado.get("client_secret") or "").strip()
    except (OSError, ValueError):
        return "", ""


def _token_client_credentials(ident: str, secreto: str) -> str:
    basico = base64.b64encode(f"{ident}:{secreto}".encode()).decode()
    cuerpo = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode()
    req = urllib.request.Request(TOKEN_URL, data=cuerpo, headers={
        "Authorization": f"Basic {basico}",
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": WEB_UA,
    })
    with urllib.request.urlopen(req, timeout=12) as r:
        return str(json.loads(r.read().decode()).get("access_token") or "")


def _api_get(url: str, token: str) -> dict:
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/json",
        "User-Agent": WEB_UA,
    })
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _arte_api(imagenes) -> str:
    return _mejor_imagen(imagenes)


def _resultado_api(item: dict, tipo: str) -> dict | None:
    if not isinstance(item, dict) or not item.get("id"):
        return None
    ident = str(item["id"])
    nombre = str(item.get("name") or "Spotify")[:200]
    if tipo == "track":
        artistas = ", ".join(str(a.get("name") or "") for a in item.get("artists") or []
                              if isinstance(a, dict) and a.get("name"))
        album = item.get("album") or {}
        portada = _arte_api(album.get("images"))
        cancion = {
            "id": ident, "titulo": nombre, "artista": artistas[:200],
            "duracion_ms": int(item.get("duration_ms") or 0),
            "portada": portada, "uri": str(item.get("uri") or f"spotify:track:{ident}"),
            "explicit": bool(item.get("explicit")), "preview": str((item.get("preview_url") or "")),
        }
        return {"tipo": "track", "id": ident, "nombre": nombre,
                "descripcion": artistas, "portada": portada,
                "uri": cancion["uri"], "directo": True, "canciones": [cancion]}
    if tipo == "artist":
        portada = _arte_api(item.get("images"))
        generos = ", ".join(item.get("genres") or [])[:160]
        return {"tipo": "artist", "id": ident, "nombre": nombre,
                "descripcion": generos or "artista", "portada": portada,
                "uri": str(item.get("uri") or f"spotify:artist:{ident}")}
    portada = _arte_api(item.get("images"))
    dueno = item.get("owner") if isinstance(item.get("owner"), dict) else {}
    descripcion = str(dueno.get("display_name") or item.get("description") or "").strip()
    if tipo == "album":
        artistas = ", ".join(str(a.get("name") or "") for a in item.get("artists") or []
                              if isinstance(a, dict) and a.get("name"))
        total = item.get("total_tracks") or 0
    else:
        artistas = descripcion
        total = (item.get("tracks") or {}).get("total") or 0
    return {"tipo": tipo, "id": ident, "nombre": nombre, "descripcion": artistas[:200],
            "portada": portada, "uri": str(item.get("uri") or f"spotify:{tipo}:{ident}"),
            "total": int(total or 0)}


def _id_itunes(track_id, titulo: str, artista: str) -> str:
    base = f"itunes:{track_id or ''}|{titulo}|{artista}".encode("utf-8", "replace")
    return hashlib.sha1(base).hexdigest()[:22]


def _portada_itunes(url: str) -> str:
    url = str(url or "").strip()
    if not url:
        return ""
    return re.sub(r"/\d+x\d+bb\.", "/600x600bb.", url)


def _buscar_itunes(consulta: str, limite: int = 10) -> list[dict]:
    """Búsqueda alternativa sin cuota cuando Spotify no da token para buscar."""
    params = urllib.parse.urlencode({
        "term": consulta, "media": "music", "entity": "song",
        "limit": str(max(1, min(int(limite or 10), 25))),
    })
    req = urllib.request.Request(f"https://itunes.apple.com/search?{params}", headers={
        "User-Agent": WEB_UA, "Accept": "application/json",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.7",
    })
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            datos = json.loads(r.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, OSError, ValueError):
        return []
    listas: list[dict] = []
    vistos: set[str] = set()
    for item in (datos.get("results") or [])[:limite]:
        if not isinstance(item, dict):
            continue
        titulo = str(item.get("trackName") or "").strip()[:200]
        artista = str(item.get("artistName") or "").strip()[:200]
        if not titulo:
            continue
        clave = f"{titulo.lower()}|{artista.lower()}"
        if clave in vistos:
            continue
        vistos.add(clave)
        ident = _id_itunes(item.get("trackId"), titulo, artista)
        try:
            duracion = int(item.get("trackTimeMillis") or 0)
        except (TypeError, ValueError):
            duracion = 0
        portada = _portada_itunes(item.get("artworkUrl100"))
        cancion = {
            "id": ident, "titulo": titulo, "artista": artista,
            "duracion_ms": max(0, duracion), "portada": portada,
            "uri": "", "explicit": bool(item.get("trackExplicitness") == "explicit"),
            "preview": str(item.get("previewUrl") or ""),
        }
        listas.append({
            "tipo": "track", "id": ident, "nombre": titulo,
            "descripcion": artista, "portada": portada, "uri": "",
            "directo": True, "canciones": [cancion],
        })
    return listas


def _buscar(datos: Path, texto: str) -> dict:
    consulta = texto.strip()[:160]
    if not consulta:
        raise ValueError("pegá un enlace de Spotify o escribí qué querés escuchar")
    ahora = time.time()
    with _cerrojo:
        guardado = _cache_busqueda.get(consulta.lower())
        if guardado and ahora - guardado[0] < _BUSQUEDA_TTL:
            return guardado[1]
    cid, secreto = _credenciales_api(datos)
    resultado = None
    listas: list[dict] = []
    descripcion = "resultados de Spotify"
    try:
        token = _token_client_credentials(cid, secreto) if cid and secreto else _token_anonimo()
        url = f"{API_BASE}/search?type=track,playlist,album,artist&limit=6&q={urllib.parse.quote(consulta)}"
        datos_api = _api_get(url, token)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429):
            listas = _buscar_itunes(consulta)
            if not listas:
                raise ValueError(
                    "Spotify agotó su cuota anónima y la búsqueda alternativa no respondió; "
                    "pegá un enlace directo o configurá SPOTIFY_CLIENT_ID y SPOTIFY_CLIENT_SECRET") from None
            resultado = {
                "tipo": "busqueda", "id": "", "nombre": consulta,
                "descripcion": "resultados web", "portada": "",
                "resultados": listas, "canciones": [],
            }
            with _cerrojo:
                _cache_busqueda[consulta.lower()] = (ahora, resultado)
            return resultado
        raise ValueError(f"Spotify respondió {e.code}") from None
    except (urllib.error.URLError, OSError):
        listas = _buscar_itunes(consulta)
        if not listas:
            raise ValueError("sin conexión con Spotify") from None
        resultado = {
            "tipo": "busqueda", "id": "", "nombre": consulta,
            "descripcion": "resultados web", "portada": "",
            "resultados": listas, "canciones": [],
        }
        with _cerrojo:
            _cache_busqueda[consulta.lower()] = (ahora, resultado)
        return resultado
    for tipo in ("track", "artist", "album", "playlist"):
        for item in ((datos_api.get(tipo + "s") or {}).get("items") or []):
            armado = _resultado_api(item, tipo)
            if armado:
                listas.append(armado)
    resultado = {
        "tipo": "busqueda", "id": "", "nombre": consulta,
        "descripcion": descripcion, "portada": "",
        "resultados": listas, "canciones": [],
    }
    with _cerrojo:
        _cache_busqueda[consulta.lower()] = (ahora, resultado)
    return resultado


def resolver(datos: Path, consulta: str, refrescar: bool = False) -> dict:
    """Resuelve un enlace/URI de Spotify o busca por texto."""
    texto = str(consulta or "").strip()
    if not texto:
        raise ValueError("pegá un enlace de Spotify o escribí qué querés escuchar")
    par = parsear(texto)
    if par:
        return resolver_embed(par[0], par[1], refrescar)
    return _buscar(datos, texto)


# ------------------------------------------------------------------ audio
def _ruta_audio_cache(datos: Path) -> Path:
    return Path(datos) / "musica" / "spotify-audio.json"


def _leer_cache_audio(datos: Path) -> dict:
    try:
        guardado = json.loads(_ruta_audio_cache(datos).read_text(encoding="utf-8"))
        return guardado if isinstance(guardado, dict) else {}
    except (OSError, ValueError):
        return {}


def _escribir_cache_audio(datos: Path, cache: dict) -> None:
    ruta = _ruta_audio_cache(datos)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    os.replace(temporal, ruta)


def _elegir_video(candidatos: list[dict], duracion_ms: int) -> dict | None:
    if not candidatos:
        return None
    if duracion_ms <= 0:
        return candidatos[0]
    segundos = duracion_ms / 1000.0
    return min(candidatos, key=lambda c: abs((c.get("duracion") or 0) - segundos))


def _mapear_pista(datos: Path, pista: dict, cache: dict) -> dict:
    ident = str(pista.get("id") or "").strip()
    if not ident or not re.match(r"^[A-Za-z0-9]{16,32}$", ident):
        raise ValueError("pista de Spotify inválida")
    guardada = cache.get(ident)
    limite = time.time() - _AUDIO_CACHE_DIAS * 86400
    if isinstance(guardada, dict) and float(guardada.get("ts") or 0) > limite:
        cancion = dict(guardada)
        cancion.pop("ts", None)
        return cancion
    titulo = str(pista.get("titulo") or "").strip()
    artista = str(pista.get("artista") or "").strip()
    if not titulo:
        raise ValueError("la pista no tiene título")
    consulta = f"{titulo} {artista} audio".strip()[:180]
    candidatos = musica.buscar(datos, consulta, 4, False)
    elegido = _elegir_video(candidatos, int(pista.get("duracion_ms") or 0))
    if not elegido:
        raise ValueError("sin coincidencias en YouTube")
    duracion_ms = int(pista.get("duracion_ms") or 0)
    cancion = {
        "id": elegido["id"],
        "titulo": titulo,
        "canal": artista or elegido.get("canal", ""),
        "duracion": round(duracion_ms / 1000) if duracion_ms > 0 else int(elegido.get("duracion") or 0),
        "miniatura": str(pista.get("portada") or "") or elegido.get("miniatura", ""),
        "spotify": ident,
        "ts": time.time(),
    }
    with _cerrojo_audio:
        cache[ident] = cancion
    return {k: v for k, v in cancion.items() if k != "ts"}


def resolver_audio(datos: Path, pistas: list[dict], limite: int = 30) -> dict:
    """Convierte pistas de Spotify en canciones reproducibles del reproductor."""
    limpias: list[dict] = []
    vistos: set[str] = set()
    for pista in pistas or []:
        if not isinstance(pista, dict):
            continue
        ident = str(pista.get("id") or "").strip()
        if not ident or ident in vistos or not re.match(r"^[A-Za-z0-9]{16,32}$", ident):
            continue
        vistos.add(ident)
        limpias.append({
            "id": ident, "titulo": str(pista.get("titulo") or "").strip()[:200],
            "artista": str(pista.get("artista") or "").strip()[:200],
            "duracion_ms": int(pista.get("duracion_ms") or 0),
            "portada": str(pista.get("portada") or "").strip(),
        })
        if len(limpias) >= max(1, min(int(limite or 30), 60)):
            break
    if not limpias:
        raise ValueError("no hay pistas de Spotify para convertir")
    cache = _leer_cache_audio(datos)
    canciones: list[dict] = []
    fallos: list[str] = []

    def una(pista: dict):
        try:
            return _mapear_pista(datos, pista, cache)
        except Exception as e:  # noqa: BLE001
            return e

    with ThreadPoolExecutor(max_workers=4) as piscina:
        resultados = list(piscina.map(una, limpias))
    for pista, res in zip(limpias, resultados):
        if isinstance(res, Exception):
            fallos.append(f"{pista['titulo']}: {res}")
        else:
            canciones.append(res)
    with _cerrojo_audio:
        _escribir_cache_audio(datos, cache)
    return {"canciones": canciones, "fallos": fallos}
