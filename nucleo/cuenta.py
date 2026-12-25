"""Cuenta de Microsoft: entrar una vez y jugar como el jugador de verdad.

El flujo es el de las consolas: se pide un codigo, el jugador lo pega en
microsoft.com/link, y aqui se cambia por un token de Minecraft. Con ese token
el servidor puede verificar la sesion (online-mode) y el nombre sale del perfil,
no de un campo de texto.

Cadena: device code -> Xbox Live -> XSTS -> Minecraft -> perfil y derechos.
"""

from __future__ import annotations

import base64
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import warnings
from pathlib import Path

CLIENTE = ""              # Application (client) ID publico; vacio hasta que Azure lo entregue
AMBITO = "XboxLive.signin offline_access"
BASE = "https://login.microsoftonline.com/consumers/oauth2/v2.0"
ARCHIVO = "cuenta.json"
MARGEN = 120


class FalloCuenta(Exception):
    """Error con mensaje para el jugador y, si existe, el codigo HTTP."""

    def __init__(self, mensaje: str, codigo: int = 0, cuerpo: dict | None = None):
        super().__init__(mensaje)
        self.codigo = codigo
        self.cuerpo = cuerpo or {}


def _leer_id_archivo(archivo: Path) -> str:
    """Primera linea util de un cliente_ms.txt; ignora comentarios."""
    try:
        texto = archivo.read_text(encoding="utf-8")
    except OSError:
        return ""
    for linea in texto.splitlines():
        limpio = linea.strip()
        if not limpio or limpio.startswith("#"):
            continue
        return limpio
    return ""


def _cliente(datos: Path) -> str:
    """Id de aplicacion de Azure (publico, sin secreto).

    Orden: VESPERA_MS_CLIENT_ID, FOCUSCRAFT_MS_CLIENT_ID, cliente_ms.txt
    en datos / instalacion / programa, constante del modulo.
    """
    for clave in ("VESPERA_MS_CLIENT_ID", "FOCUSCRAFT_MS_CLIENT_ID"):
        valor = (os.environ.get(clave) or "").strip()
        if valor:
            return valor
    from nucleo.rutas import candidatos_cliente_ms
    vistos: set[Path] = set()
    for archivo in candidatos_cliente_ms(datos):
        try:
            clave = archivo.resolve()
        except OSError:
            clave = archivo
        if clave in vistos:
            continue
        vistos.add(clave)
        texto = _leer_id_archivo(archivo)
        if texto:
            return texto
    return CLIENTE


# --------------------------------------------------------------------------
# tokens en disco: DPAPI en Windows, texto si el sistema no lo permite
# --------------------------------------------------------------------------
def _dpapi(datos: bytes, proteger: bool) -> bytes | None:
    if os.name != "nt" or not datos:
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class _Blob(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.c_void_p)]

        def _armar(crudo: bytes):
            bufer = ctypes.create_string_buffer(crudo, len(crudo))
            return _Blob(len(crudo), ctypes.cast(bufer, ctypes.c_void_p)), bufer

        entrada, _a = _armar(datos)
        salida = _Blob()
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        if proteger:
            ok = crypt32.CryptProtectData(ctypes.byref(entrada), "Vespera", None, None,
                                          None, 0x01, ctypes.byref(salida))
        else:
            ok = crypt32.CryptUnprotectData(ctypes.byref(entrada), None, None, None,
                                            None, 0x01, ctypes.byref(salida))
        if not ok:
            return None
        try:
            return ctypes.string_at(salida.pbData, salida.cbData)
        finally:
            kernel32.LocalFree(salida.pbData)
    except Exception:  # noqa: BLE001
        return None


def _cifrar(texto: str) -> str:
    if not texto:
        return ""
    sellado = _dpapi(texto.encode("utf-8"), True)
    if sellado is None:
        return texto
    return "dpapi:" + base64.b64encode(sellado).decode("ascii")


def _descifrar(guardado: str) -> str:
    if not guardado:
        return ""
    if not guardado.startswith("dpapi:"):
        return guardado
    try:
        crudo = base64.b64decode(guardado[6:].encode("ascii"))
    except (ValueError, TypeError):
        return ""
    claro = _dpapi(crudo, False)
    return claro.decode("utf-8", "replace") if claro is not None else ""


def _http(metodo: str, url: str, cuerpo: dict | None = None,
          cabeceras: dict | None = None, forma: bool = False,
          limite: float = 20.0) -> dict:
    datos = None
    if cuerpo is not None:
        if forma:
            datos = urllib.parse.urlencode(cuerpo).encode("utf-8")
        else:
            datos = json.dumps(cuerpo).encode("utf-8")

    cabeceras = {"Accept": "application/json", **(cabeceras or {})}
    if forma:
        cabeceras.setdefault("Content-Type", "application/x-www-form-urlencoded")
    elif datos is not None:
        cabeceras.setdefault("Content-Type", "application/json")

    peticion = urllib.request.Request(url, data=datos, headers=cabeceras, method=metodo)
    try:
        with urllib.request.urlopen(peticion, timeout=limite) as respuesta:
            return json.loads(respuesta.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as fallo:
        crudo = fallo.read().decode("utf-8", "replace")
        try:
            detalle = json.loads(crudo)
        except json.JSONDecodeError:
            detalle = {}
        mensaje = (detalle.get("error_description") or detalle.get("error")
                   or detalle.get("Message") or f"HTTP {fallo.code}")
        raise FalloCuenta(str(mensaje)[:300], fallo.code, detalle) from fallo
    except (urllib.error.URLError, TimeoutError, OSError) as fallo:
        raise FalloCuenta(f"sin conexion: {fallo}") from fallo


class Cuenta:
    """Guarda el token y el perfil en datos/cuenta.json."""

    def __init__(self, datos: Path):
        self.datos = Path(datos)
        self.ruta = Path(datos) / ARCHIVO
        self.cliente = _cliente(self.datos)
        self.cerrojo = threading.RLock()
        self._renovando = threading.Lock()
        self.perfil: dict = {}
        self.xuid = ""
        self.mc_token = ""
        self.mc_expira = 0.0
        self.ms_refresh = ""
        self.estado = "fuera"
        self.motivo = ""
        self.codigo = ""
        self.url = ""
        self.hilo: threading.Thread | None = None
        self._leer()

    # ------------------------------------------------------------- disco
    def _leer(self) -> None:
        if not self.ruta.exists():
            return
        try:
            guardado = json.loads(self.ruta.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return
        if not isinstance(guardado, dict):
            return
        self.perfil = guardado.get("perfil") if isinstance(guardado.get("perfil"), dict) else {}
        self.xuid = str(guardado.get("xuid", ""))
        if guardado.get("mc_token_cifrado"):
            self.mc_token = _descifrar(str(guardado["mc_token_cifrado"]))
        elif guardado.get("mc_token"):
            self.mc_token = str(guardado["mc_token"])
        if guardado.get("ms_refresh_cifrado"):
            self.ms_refresh = _descifrar(str(guardado["ms_refresh_cifrado"]))
        elif guardado.get("ms_refresh"):
            self.ms_refresh = str(guardado["ms_refresh"])
        self.mc_expira = float(guardado.get("mc_expira", 0) or 0)
        if self.perfil.get("nombre") and self.ms_refresh:
            self.estado = "listo"

    def _guardar(self) -> None:
        with self.cerrojo:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            token = _cifrar(self.mc_token)
            refresco = _cifrar(self.ms_refresh)
            datos = {
                "perfil": self.perfil,
                "xuid": self.xuid,
                "mc_expira": self.mc_expira,
            }
            # si el sistema cifra, el token no queda en claro ni en disco
            en_claro = False
            if token.startswith("dpapi:"):
                datos["mc_token_cifrado"] = token
            elif self.mc_token:
                datos["mc_token"] = self.mc_token
                en_claro = True
            if refresco.startswith("dpapi:"):
                datos["ms_refresh_cifrado"] = refresco
            elif self.ms_refresh:
                datos["ms_refresh"] = self.ms_refresh
                en_claro = True
            if en_claro:
                warnings.warn(
                    "DPAPI no disponible; cuenta.json se guardará sin cifrar (permisos restringidos)",
                    RuntimeWarning,
                    stacklevel=2,
                )
            temporal = self.ruta.with_name(
                f"{self.ruta.name}.{os.getpid()}.{threading.get_ident()}.{time.time_ns()}.tmp")
            try:
                temporal.write_text(json.dumps(datos, indent=2), encoding="utf-8")
                if os.name != "nt":
                    try:
                        os.chmod(temporal, 0o600)
                    except OSError:
                        pass
                temporal.replace(self.ruta)
            finally:
                temporal.unlink(missing_ok=True)

    # ------------------------------------------------------------- estado
    def resumen(self) -> dict:
        perfil = dict(self.perfil)
        return {
            "estado": self.estado,
            "motivo": self.motivo,
            "codigo": self.codigo,
            "url": self.url,
            "perfil": perfil,
            "vence": int(self.mc_expira) if self.mc_expira else 0,
            "configurada": bool(self.cliente),
        }

    def sesion(self) -> dict | None:
        """Datos para lanzar el juego como esta cuenta, o None si no hay."""
        if not self.token():
            return None
        return {
            "nombre": self.perfil.get("nombre", "Jugador"),
            "uuid": str(uuid.UUID(hex=self.perfil.get("id", ""))),
            "token": self.mc_token,
            "tipo": "msa",
            "xuid": self.xuid,
            "clientid": self.cliente,
        }

    def salir(self) -> None:
        with self.cerrojo:
            self.perfil, self.xuid = {}, ""
            self.mc_token, self.mc_expira, self.ms_refresh = "", 0.0, ""
            self.estado, self.motivo = "fuera", ""
            self.codigo, self.url = "", ""
            self.ruta.unlink(missing_ok=True)

    # ------------------------------------------------------------- entrada
    def iniciar(self) -> dict:
        with self.cerrojo:
            if self.estado == "listo" and self.perfil.get("nombre"):
                return self.resumen()
            if self.estado == "esperando":
                return self.resumen()

            if not self.cliente:
                self.estado, self.motivo = "error", (
                    "falta el id de aplicación de Microsoft; "
                    "configuralo en cliente_ms.txt (ver docs/PUBLICAR.md)"
                )
                return self.resumen()
            try:
                dispositivo = _http("POST", f"{BASE}/devicecode",
                                    {"client_id": self.cliente, "scope": AMBITO}, forma=True)
            except FalloCuenta as fallo:
                self.estado, self.motivo = "error", str(fallo)
                return self.resumen()
            if not dispositivo.get("device_code") or not dispositivo.get("user_code"):
                self.estado, self.motivo = "error", "Microsoft no devolvió código"
                return self.resumen()
            self.codigo = str(dispositivo.get("user_code", ""))
            self.url = str(dispositivo.get("verification_uri", "https://microsoft.com/link"))
            self.estado, self.motivo = "esperando", ""
            self.hilo = threading.Thread(
                target=self._esperar,
                args=(dispositivo["device_code"], int(dispositivo.get("interval", 5)),
                      time.time() + int(dispositivo.get("expires_in", 900))),
                daemon=True)
            self.hilo.start()
            return self.resumen()

    def _esperar(self, device_code: str, intervalo: int, fin: float) -> None:
        while time.time() < fin:
            time.sleep(max(1, intervalo))
            with self.cerrojo:
                if self.estado != "esperando":
                    return
            try:
                tokens = _http("POST", f"{BASE}/token", {
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                    "client_id": self.cliente,
                    "device_code": device_code,
                }, forma=True)
            except FalloCuenta as fallo:
                codigo = str(fallo.cuerpo.get("error", ""))
                if codigo == "authorization_pending":
                    continue
                if codigo == "slow_down":
                    intervalo += 5
                    continue
                if codigo == "expired_token":
                    self._terminar("error", "el codigo venció, pide otro")
                    return
                if codigo == "authorization_declined":
                    self._terminar("error", "cancelaste el ingreso")
                    return
                self._terminar("error", str(fallo))
                return
            except (KeyError, ValueError):
                self._terminar("error", "respuesta rara de Microsoft")
                return

            try:
                self._entrar(str(tokens.get("access_token", "")),
                             str(tokens.get("refresh_token", "")))
            except FalloCuenta as fallo:
                self._terminar("error", str(fallo))
            return
        self._terminar("error", "el codigo venció, pide otro")

    def _terminar(self, estado: str, motivo: str = "") -> None:
        with self.cerrojo:
            self.estado, self.motivo = estado, motivo
            self.codigo, self.url = "", ""

    def _entrar(self, ms_token: str, ms_refresh: str) -> None:
        xbl = _http("POST", "https://user.auth.xboxlive.com/user/authenticate", {
            "Properties": {
                "AuthMethod": "RPS",
                "SiteName": "user.auth.xboxlive.com",
                "RpsTicket": f"d={ms_token}",
            },
            "RelyingParty": "http://auth.xboxlive.com",
            "TokenType": "JWT",
        })

        try:
            xsts = _http("POST", "https://xsts.auth.xboxlive.com/xsts/authorize", {
                "Properties": {
                    "SandboxId": "RETAIL",
                    "UserTokens": [xbl["Token"]],
                },
                "RelyingParty": "rp://api.minecraftservices.com/",
                "TokenType": "JWT",
            })
        except FalloCuenta as fallo:
            xerr = fallo.cuerpo.get("XErr")
            if xerr == 2148916233:
                raise FalloCuenta("esa cuenta no tiene perfil de Xbox; créalo en xbox.com") from fallo
            if xerr == 2148916238:
                raise FalloCuenta("cuenta infantil: necesita aprobación familiar") from fallo
            if xerr == 2148916235:
                raise FalloCuenta("Xbox no está disponible en tu región") from fallo
            raise

        uhs = (xbl.get("DisplayClaims", {}).get("xui") or [{}])[0].get("uhs", "")
        xuid = (xbl.get("DisplayClaims", {}).get("xui") or [{}])[0].get("xid", "")
        minecraft = _http("POST",
                          "https://api.minecraftservices.com/authentication/login_with_xbox",
                          {"identityToken": f"XBL3.0 x={uhs};{xsts['Token']}"})

        mc_token = str(minecraft.get("access_token", ""))
        if not mc_token:
            raise FalloCuenta("Minecraft no devolvió token")

        derechos = _http("GET", "https://api.minecraftservices.com/entitlements/mcstore",
                         cabeceras={"Authorization": f"Bearer {mc_token}"})
        if not derechos.get("items"):
            raise FalloCuenta("esa cuenta no tiene Java: falta la compra o el Game Pass")

        perfil = _http("GET", "https://api.minecraftservices.com/minecraft/profile",
                       cabeceras={"Authorization": f"Bearer {mc_token}"})

        with self.cerrojo:
            self.perfil = {
                "id": str(perfil.get("id", "")),
                "nombre": str(perfil.get("name", "")),
            }
            self.xuid = str(xuid)
            self.mc_token = mc_token
            self.mc_expira = time.time() + float(minecraft.get("expires_in", 86400))
            self.ms_refresh = ms_refresh
            self.estado, self.motivo = "listo", ""
            self.codigo, self.url = "", ""
            self._guardar()

    # ------------------------------------------------------------- uso
    def token(self) -> str:
        with self.cerrojo:
            if self.mc_token and self.mc_expira - MARGEN > time.time():
                return self.mc_token
            if not self.ms_refresh:
                return ""
        return self._renovar()

    def _renovar(self) -> str:
        # un solo hilo renueva; los demas esperan y recogen el token nuevo
        with self._renovando:
            with self.cerrojo:
                if self.mc_token and self.mc_expira - MARGEN > time.time():
                    return self.mc_token
                refresco = self.ms_refresh
                cliente = self.cliente
            if not refresco:
                return ""
            try:
                tokens = _http("POST", f"{BASE}/token", {
                    "grant_type": "refresh_token",
                    "client_id": cliente,
                    "refresh_token": refresco,
                    "scope": AMBITO,
                }, forma=True)
                self._entrar(str(tokens.get("access_token", "")),
                             str(tokens.get("refresh_token", refresco)))
            except FalloCuenta as fallo:
                with self.cerrojo:
                    self.estado, self.motivo = "error", str(fallo)
                    self.mc_token, self.mc_expira = "", 0.0
                    try:
                        self._guardar()
                    except OSError:
                        pass
                return ""
            with self.cerrojo:
                return self.mc_token
