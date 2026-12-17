"""Acceso desde el telefono al backend de la PC.

En loopback el launcher de escritorio habla sin clave. Cuando el backend
escucha en la red local (``--host 0.0.0.0``) exige un token guardado en
``datos/token-telefono.txt``. La WebView del telefono entra una vez con
``/?token=...``, recibe una cookie HttpOnly y sigue pidiendo la API con ella.
"""

from __future__ import annotations

import hmac
import secrets
import socket
from http.cookies import SimpleCookie
from pathlib import Path

ARCHIVO_TOKEN = "token-telefono.txt"
COOKIE = "focuscraft_token"
DURACION_COOKIE = 60 * 60 * 24 * 30
LOCALES = {"127.0.0.1", "localhost", "::1"}


def es_local(host: str) -> bool:
    """True si el host solo se alcanza desde este mismo equipo."""
    host = (host or "").strip().lower().strip("[]")
    return host in LOCALES or host.startswith("127.")


def token_guardado(datos: Path) -> str:
    """Lee la clave del telefono o crea una nueva si no existe."""
    ruta = Path(datos) / ARCHIVO_TOKEN
    if ruta.is_file():
        texto = ruta.read_text(encoding="utf-8").strip()
        if texto:
            return texto
    token = secrets.token_urlsafe(18)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(token + "\n", encoding="utf-8")
    return token


def preparar_token(datos: Path, host: str, pedido: str = "", entorno: str = "") -> str | None:
    """Clave que debe exigir el backend, o None si queda solo en loopback."""
    pedido = (pedido or "").strip()
    if pedido:
        return pedido
    if es_local(host):
        return None
    entorno = (entorno or "").strip()
    if entorno:
        return entorno
    return token_guardado(datos)


def _leer_cookie(cabecera: str) -> dict[str, str]:
    caja = SimpleCookie()
    try:
        caja.load(cabecera)
    except Exception:  # noqa: BLE001 - una cookie rota es una cookie ausente
        return {}
    return {clave: galleta.value for clave, galleta in caja.items()}


def autorizado(cookie: str, consulta: dict, cabecera: str, esperado: str | None) -> bool:
    """Acepta la clave por cabecera, cookie o query; sin clave configurada, todo pasa."""
    if not esperado:
        return True
    recibido = (cabecera or "").strip()
    if not recibido and cookie:
        recibido = _leer_cookie(cookie).get(COOKIE, "")
    if not recibido and consulta:
        recibido = (consulta.get("token") or [""])[0].strip()
    return bool(recibido) and hmac.compare_digest(recibido, esperado)


def cookie_para(token: str) -> str:
    """Cabecera Set-Cookie que deja la sesion abierta en la WebView."""
    caja = SimpleCookie()
    caja[COOKIE] = token
    caja[COOKIE]["path"] = "/"
    caja[COOKIE]["httponly"] = True
    caja[COOKIE]["samesite"] = "Lax"
    caja[COOKIE]["max-age"] = DURACION_COOKIE
    return caja[COOKIE].OutputString()


def _prioridad_ip(ip: str) -> tuple[int, int]:
    """Prefiere direcciones de red domestica sobre VPN o adaptadores virtuales."""
    octetos = [int(p) for p in ip.split(".")]
    if octetos[0] == 192 and octetos[1] == 168:
        grupo = 0
    elif octetos[0] == 10:
        grupo = 1
    elif octetos[0] == 172 and 16 <= octetos[1] <= 31:
        grupo = 2
    elif octetos[0] == 169 and octetos[1] == 254:
        grupo = 9
    else:
        grupo = 5
    return (grupo, octetos[0] * 65536 + octetos[1] * 256 + octetos[2])


def _elegir_ip(candidatas: list[str]) -> str:
    """Elige la IP mas probable para que el telefono llegue a esta PC."""
    validas = []
    for ip in candidatas:
        try:
            partes = [int(p) for p in ip.split(".")]
        except ValueError:
            continue
        if len(partes) != 4 or not all(0 <= p <= 255 for p in partes):
            continue
        if ip.startswith(("127.", "169.254.", "0.")):
            continue
        if ip not in validas:
            validas.append(ip)
    if not validas:
        return ""
    return min(validas, key=_prioridad_ip)


def ip_local() -> str:
    """IP de esta PC en la red local, o cadena vacia si no hay salida."""
    candidatas: list[str] = []
    try:
        _, _, direcciones = socket.gethostbyname_ex(socket.gethostname())
        candidatas.extend(direcciones)
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sonda:
            # No manda paquetes: solo pide a la tabla de rutas la IP de salida.
            # Si hay VPN activa puede devolver la IP del tunel; por eso solo se
            # usa como pista cuando el nombre del equipo no dio direcciones.
            sonda.connect(("10.255.255.255", 1))
            ruta = sonda.getsockname()[0]
            if ruta not in candidatas:
                candidatas.append(ruta)
    except OSError:
        pass
    return _elegir_ip(candidatas)


def direccion_telefono(host: str, puerto: int, token: str | None) -> str:
    """Linea para la consola con los datos que se escriben en el telefono."""
    if es_local(host) or not token:
        return ""
    visible = host
    if host in ("0.0.0.0", "::", ""):
        visible = ip_local() or "IP-DE-TU-PC"
    return f"http://{visible}:{puerto}/?token={token}"
