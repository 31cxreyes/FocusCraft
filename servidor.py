"""Servidor local del launcher: API para la interfaz.

    python servidor.py              127.0.0.1:8765
    python servidor.py --puerto 9000
    python servidor.py --host 0.0.0.0   red local para el telefono (pide token)

En loopback no pide clave. Escucha solo en loopback salvo `--host`; la interfaz
no toca archivos por su cuenta: pide todo por aqui, y aqui se valida que cada
ruta caiga dentro de datos/.
"""

from __future__ import annotations

import argparse
import hmac
import json
import mimetypes
import os
import re
import subprocess
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RAIZ = Path(__file__).resolve().parent
if getattr(sys, "frozen", False):
    _meipass = getattr(sys, "_MEIPASS", None)
    if _meipass:
        RAIZ = Path(_meipass)
sys.path.insert(0, str(RAIZ))

from nucleo import (actualizador, cargadores, catalogo, desarrollo, estado, exportar,
                    fondo, gpu, java, mods, modpacks, mundos, musica, registro,
                    remoto, servidores, shaders, spotify)
from nucleo.cuenta import Cuenta
from nucleo.estado import Procesos, latido, modalidad
from nucleo.instancias import Instancias
from nucleo.mojang import Version
from nucleo.rutas import preparar_datos, raiz_programa

RAIZ = raiz_programa()
UI = RAIZ / "ui"
DATOS = preparar_datos(RAIZ)
CUERPO_MAX = 4 * 1024 * 1024

instancias = Instancias(DATOS)
procesos = Procesos()
cuenta = Cuenta(DATOS)
fases: dict[str, dict] = {}
cerrojo = threading.Lock()
TOKEN: str | None = None
DEV = False
VERSION = actualizador.VERSION


# --------------------------------------------------------------------------
# utilidades
# --------------------------------------------------------------------------
def _fase(ident: str, texto: str, detalle: str = "", **extra) -> None:
    with cerrojo:
        fases[ident] = {"fase": texto, "detalle": detalle, **extra}


def _fase_actual(ident: str) -> dict | None:
    with cerrojo:
        actual = fases.get(ident)
        return dict(actual) if actual else None


def _reservar_fase(ident: str, estados_ocupado: tuple[str, ...],
                   nueva_fase: str, detalle: str = "") -> bool:
    """Reserva atomicamente una tarea de fondo para evitar dobles ejecuciones."""
    with cerrojo:
        actual = fases.get(ident)
        if actual and actual.get("fase") in estados_ocupado:
            return False
        fases[ident] = {"fase": nueva_fase, "detalle": detalle}
        return True


def _dentro_de_datos(ruta: Path) -> bool:
    try:
        objetivo = Path(ruta).resolve()
        base = DATOS.resolve()
    except OSError:
        return False
    return objetivo == base or base in objetivo.parents


def _mc_de(instancia: dict) -> str:
    """Version base de Minecraft de una instancia (sin el cargador)."""
    mc = str(instancia.get("mc") or "").strip()
    if mc:
        return mc
    encontrado = re.match(r"^(\d+\.\d+(?:\.\d+)?)", str(instancia.get("version") or ""))
    return encontrado.group(1) if encontrado else ""


def _java_mayor(instancia: dict) -> int:
    mc = _mc_de(instancia)
    return catalogo.java_para(mc) if mc else 21


def _con_java(instancia: dict) -> dict:
    """La instancia con el Java que pide su version, para no duplicar la tabla."""
    return {**instancia, "java": _java_mayor(instancia)}


def _java_de(ident: str) -> Path | None:
    """Ruta del java.exe que usaria esa instancia."""
    instancia = instancias.obtener(ident)
    elegido = java.elegir(DATOS, _java_mayor(instancia))
    return Path(elegido["ruta"]) if elegido else None


def _direccion(consulta: dict) -> str:
    """Lee 'direccion' o el par 'host'/'puerto' de la query."""
    direccion = (consulta.get("direccion") or [""])[0].strip()
    if direccion:
        return direccion
    host = (consulta.get("host") or [""])[0].strip()
    puerto = (consulta.get("puerto") or [""])[0].strip()
    if not host:
        raise ValueError("falta el servidor")
    return f"{host}:{puerto}" if puerto else host


def _entero(consulta: dict, nombre: str, defecto: int) -> int:
    try:
        return int((consulta.get(nombre) or [defecto])[0])
    except (TypeError, ValueError) as fallo:
        raise ValueError(f"{nombre} invalido") from fallo


def _abrir(ruta: Path) -> None:
    if not _dentro_de_datos(ruta):
        raise PermissionError("fuera de la carpeta de datos")
    destino = Path(ruta)
    if not destino.exists():
        raise FileNotFoundError(str(destino))
    if sys.platform == "win32":
        os.startfile(str(destino))  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", str(destino)])


def _instalar_cargador_en_fondo(ident: str, mc: str, cargador: str,
                                cargador_version: str) -> None:
    clave = f"cargador-{ident}"

    def trabajo() -> None:
        try:
            def decir(etapa: str, detalle: str = "") -> None:
                texto = f"{etapa} {detalle}".strip()
                if texto:
                    _fase(clave, "instalando", texto)

            resultado = cargadores.instalar(DATOS, mc, cargador, cargador_version, decir=decir)
            _fase(clave, "listo", resultado.get("version", mc))
        except Exception as fallo:  # noqa: BLE001
            traceback.print_exc()
            _fase(clave, "error", f"{type(fallo).__name__}: {fallo}")

    _fase(clave, "instalando", "iniciando")
    threading.Thread(target=trabajo, daemon=True).start()


# --------------------------------------------------------------------------
# arranque del juego
# --------------------------------------------------------------------------
def _arrancar(ident: str) -> None:
    try:
        instancia = instancias.obtener(ident)
        version_pedida = instancia["version"]
        if not version_pedida:
            _fase(ident, "error", "la instancia no tiene version")
            return
        destino = instancia.get("destino") or {}
        tipo = destino.get("tipo", "menu")
        valor = str(destino.get("valor", ""))
        if tipo == "servidor" and valor:
            valor = servidores.normalizar(valor)
        _fase(ident, "preparando", version_pedida)

        mayor = _java_mayor(instancia)
        if java.elegir(DATOS, mayor) is None:
            _fase(ident, "falta-java", f"Java {mayor}")
            return

        try:
            version = Version.preparar(DATOS, version_pedida)
        except FileNotFoundError as fallo:
            _fase(ident, "error", f"falta instalar la version {version_pedida} ({fallo})")
            return

        falta_jar = not (version.carpeta / f"{version_pedida}.jar").exists()
        _fase(ident, "descargando", "primera vez" if falta_jar else "comprobando archivos")

        def aviso(etapa: str, cuantos: int) -> None:
            if etapa in ("librerias", "assets"):
                _fase(ident, "descargando", f"{etapa} {cuantos}")
            elif etapa == "nativos":
                _fase(ident, "descargando", "nativos")
            elif etapa == "listo":
                _fase(ident, "descargando", "verificando")

        # instalar es idempotente: si el jar ya estaba, igual baja lo que falte
        # y extrae los nativos de LWJGL que piden 1.12.2 y anteriores.
        version.instalar(aviso)

        _fase(ident, "arrancando", "")

        try:
            shaders.sincronizar(
                instancias.juego(ident), bool(instancia.get("shaders")),
                mc=_mc_de(instancia))
        except shaders.FalloShaders as fallo:
            # el juego arranca igual; solo queda sin shaders
            _fase(ident, "shaders", str(fallo))

        elegida = str(instancia.get("graficos") or "")
        if elegida:
            try:
                gpu.aplicar(version.ruta_java(), elegida)
            except gpu.FalloGpu as fallo:
                _fase(ident, "graficos", str(fallo))

        sesion = None
        if instancias.ajustes.get("cuenta") == "microsoft":
            sesion = cuenta.sesion()
            if sesion is None:
                _fase(ident, "falta-cuenta",
                      cuenta.motivo or "vuelve a entrar con Microsoft")
                return

        # La lista de servidores es del launcher: se copia a servers.dat justo
        # antes de abrir el juego y, si es Quick Play, se le pasa la ip exacta
        # que quedo guardada para que Minecraft no invente su entrada oculta.
        juego = instancias.juego(ident)
        try:
            if tipo == "servidor" and valor:
                valor = servidores.preparar_lanzamiento(juego, valor)
            else:
                servidores.sincronizar(juego)
        except OSError:
            pass

        extra_jvm = [t for t in str(instancia.get("jvm_args") or "").split() if t]
        proceso = version.lanzar(
            instancias.ajustes.get("jugador", "Jugador"),
            juego,
            int(instancia["ram"]),
            int(instancia.get("ancho", 1280)),
            int(instancia.get("alto", 720)),
            extra_jvm=extra_jvm or None,
            mundo=valor if tipo == "mundo" else None,
            servidor=valor if tipo == "servidor" else None,
            sesion=sesion,
        )
        procesos.guardar(ident, proceso)
        _fase(ident, "jugando", f"PID {proceso.pid}")
        threading.Thread(target=_al_cerrar_juego,
                         args=(proceso, juego, ident), daemon=True).start()
    except Exception as fallo:  # noqa: BLE001
        _fase(ident, "error", f"{type(fallo).__name__}: {fallo}")
        traceback.print_exc()
    finally:
        procesos.liberar(ident)


def _al_cerrar_juego(proceso: subprocess.Popen, juego: Path, ident: str) -> None:
    """Al salir el juego, devuelve servers.dat a la lista del launcher.

    Una partida abierta vuelca su lista en memoria aunque el launcher haya
    agregado servidores mientras tanto; aqui se repara en cuanto se cierra.
    Tambien limpia la fase para que la interfaz no siga diciendo "jugando".
    """
    codigo = None
    try:
        codigo = proceso.wait()
    except OSError:
        pass
    finally:
        procesos.liberar(ident)
        actual = _fase_actual(ident)
        if actual and actual.get("fase") in ("jugando", "arrancando"):
            if codigo not in (0, None):
                _fase(ident, "error",
                      f"el juego se cerro con codigo {codigo}",
                      codigo=int(codigo), log=True)
            else:
                _fase(ident, "inactivo", "juego cerrado")
    try:
        servidores.cerrar_sesion(juego)
    except OSError:
        pass


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------
class Manejador(BaseHTTPRequestHandler):
    server_version = "Vespera/1.0"

    def log_message(self, formato: str, *args) -> None:
        pass

    def _json(self, datos, codigo: int = 200) -> None:
        crudo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(crudo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(crudo)

    def _archivo(self, ruta: Path) -> None:
        if not ruta.is_file():
            self._json({"error": "no existe"}, 404)
            return
        tipo = mimetypes.guess_type(ruta.name)[0] or "application/octet-stream"
        if ruta.suffix in (".ttf", ".otf"):
            tipo = "font/ttf"
        crudo = ruta.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(crudo)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(crudo)

    def _media(self, ruta: Path) -> None:
        """Como _archivo, pero acepta Range: un video se ve sin bajarlo entero."""
        if not ruta.is_file():
            self._json({"error": "no existe"}, 404)
            return
        tipo = mimetypes.guess_type(ruta.name)[0] or "application/octet-stream"
        total = ruta.stat().st_size
        desde, hasta = 0, total - 1
        pedido = str(self.headers.get("Range") or "").strip()
        parcial = False
        if pedido.startswith("bytes=") and total > 0:
            tramo = pedido[6:].split(",")[0]
            inicio, _, fin = tramo.partition("-")
            try:
                if inicio:
                    desde = max(0, int(inicio))
                    hasta = min(total - 1, int(fin)) if fin else total - 1
                elif fin:
                    desde = max(0, total - int(fin))
                    hasta = total - 1
                if desde > hasta:
                    desde, hasta = 0, total - 1
                else:
                    parcial = True
            except ValueError:
                desde, hasta = 0, total - 1

        largo = hasta - desde + 1
        self.send_response(206 if parcial else 200)
        self.send_header("Content-Type", tipo)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(largo))
        if parcial:
            self.send_header("Content-Range", f"bytes {desde}-{hasta}/{total}")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        with open(ruta, "rb") as entrada:
            entrada.seek(desde)
            restante = largo
            while restante > 0:
                trozo = entrada.read(min(1 << 20, restante))
                if not trozo:
                    break
                self.wfile.write(trozo)
                restante -= len(trozo)

    def _cuerpo(self) -> dict:
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError) as fallo:
            raise ValueError("Content-Length invalido") from fallo
        if largo < 0:
            raise ValueError("Content-Length invalido")
        if largo > CUERPO_MAX:
            raise ValueError("el cuerpo pasa de 4 MB")
        if not largo:
            return {}
        crudo = self.rfile.read(largo)
        try:
            datos = json.loads(crudo.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as fallo:
            raise ValueError("cuerpo JSON invalido") from fallo
        if not isinstance(datos, dict):
            raise ValueError("el cuerpo debe ser un objeto JSON")
        return datos

    def _autorizado(self, consulta: dict, permitir_query: bool = True) -> bool:
        return remoto.autorizado(
            self.headers.get("Cookie", ""),
            consulta if permitir_query else {},
            self.headers.get("X-Vespera-Token", ""),
            TOKEN,
        )

    def _origen_valido(self) -> bool:
        """Evita CSRF desde otras webs cuando el servidor corre sin token en loopback."""
        origen = (self.headers.get("Origin") or "").strip()
        if not origen:
            return True
        if TOKEN is not None:
            host_req = (self.headers.get("Host") or "").split(":", 1)[0].strip().lower()
            host_orig = (urlparse(origen).hostname or "").strip().lower()
            return bool(host_orig) and host_orig == host_req
        parsed = urlparse(origen)
        host = (parsed.hostname or "").strip().lower()
        return parsed.scheme in ("http", "https") and remoto.es_local(host)

    def _entrar(self, token: str, consulta: dict) -> bool:
        """El enlace con ?token= deja la cookie y limpia la URL."""
        dado = (consulta.get("token") or [""])[0].strip()
        if not token or not dado or not hmac.compare_digest(dado, token):
            return False
        self.send_response(302)
        self.send_header("Set-Cookie", remoto.cookie_para(token))
        self.send_header("Location", "/")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()
        return True

    def _descartar_cuerpo_corto(self) -> None:
        """Drena cuerpos pequenos antes de responder 401/403 para evitar TCP RST en Windows."""
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            return
        if 0 < largo <= 65536:
            try:
                self.rfile.read(largo)
            except OSError:
                pass

    def _sin_clave(self) -> None:
        self._descartar_cuerpo_corto()
        self._json({"error": "clave requerida"}, 401)

    # ------------------------------------------------------------------ GET
    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        ruta, consulta = url.path, parse_qs(url.query)

        if TOKEN and ruta in ("/", "/index.html") and self._entrar(TOKEN, consulta):
            return
        if not self._autorizado(consulta):
            self._sin_clave()
            return

        try:
            if ruta == "/api/inicio":
                self._json({
                    "ajustes": instancias.ajustes,
                    "instancias": [_con_java(i) for i in instancias.lista()],
                    "java": java.detectar(DATOS),
                    "instaladas": catalogo.instaladas(DATOS),
                    "ultimas": catalogo.ultimas(DATOS, 6),
                    "cuenta": cuenta.resumen(),
                    "fondo": fondo.estado(DATOS, instancias.ajustes),
                    "configurado": bool(instancias.ajustes.get("configurado")),
                    "modo": instancias.ajustes.get("modo", "guiado"),
                    "dev": DEV,
                    "version_launcher": VERSION,
                    "actualizacion": actualizador.estado_inicial(VERSION),
                })
                return

            if ruta == "/api/actualizacion":
                forzar = (consulta.get("forzar") or ["0"])[0].lower() in ("1", "si", "sí", "true")
                self._json(actualizador.consultar(VERSION, forzar=forzar))
                return

            if ruta == "/api/cuenta":
                self._json(cuenta.resumen())
                return

            if ruta == "/api/versiones":
                tipo = (consulta.get("tipo") or ["release"])[0]
                buscar = (consulta.get("buscar") or [""])[0]
                self._json({"versiones": catalogo.listar(DATOS, tipo, buscar)})
                return

            if ruta == "/api/cargadores":
                mc = (consulta.get("mc") or [""])[0].strip()
                if not mc:
                    raise ValueError("falta la version de minecraft")
                if not catalogo.existe(DATOS, mc):
                    raise ValueError(f"version de Minecraft desconocida: {mc}")
                self._json({"mc": mc, "cargadores": cargadores.listar(DATOS, mc)})
                return

            if ruta == "/api/java":
                self._json({"java": java.detectar(DATOS, refrescar=True)})
                return

            if ruta == "/api/estado":
                ident = (consulta.get("instancia") or [""])[0]
                with cerrojo:
                    copia = {k: dict(v) for k, v in fases.items()}
                self._json({"fases": copia, "proceso": procesos.estado(ident) if ident else {}})
                return

            if ruta == "/api/mods":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                juego = instancias.juego(ident)
                self._json({
                    "ok": True,
                    "mods": mods.listar(juego),
                    "mc": _mc_de(instancia),
                    "cargador": instancia.get("cargador") or "vanilla",
                    "fase": _fase_actual(f"mods-{ident}"),
                })
                return

            if ruta == "/api/mods/buscar":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                q = (consulta.get("q") or [""])[0]
                cargador = str(instancia.get("cargador") or "vanilla")
                resultados = mods.buscar(q, _mc_de(instancia), cargador)
                self._json({"ok": True, "resultados": resultados})
                return

            if ruta == "/api/shaders/requisito":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                juego = instancias.juego(ident)
                info = shaders.requisito(instancia.get("cargador") or "vanilla", _mc_de(instancia))
                self._json({"ok": True, **info, "motor": shaders.cargador_shaders(juego),
                            **shaders.leer(juego)})
                return

            if ruta == "/api/gpu":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                try:
                    lista = gpu.detectar()
                except gpu.FalloGpu as fallo:
                    self._json({"ok": False, "motivo": str(fallo), "gpus": []})
                    return
                exe = _java_de(ident)
                actual = gpu.leer(exe)["nivel"] if exe else 0
                preferido = str(instancia.get("graficos") or "")
                self._json({
                    "ok": True,
                    "gpus": lista,
                    "preferido": preferido,
                    "actual": actual,
                    "resumen": gpu.resumen(lista, preferido, actual),
                    "java": str(exe) if exe else "",
                })
                return

            if ruta == "/api/log":
                ident = (consulta.get("instancia") or [""])[0]
                instancias.obtener(ident)
                fuente = (consulta.get("fuente") or ["juego"])[0]
                try:
                    lineas = int((consulta.get("lineas") or [registro.LINEAS])[0])
                except ValueError:
                    lineas = registro.LINEAS
                datos = registro.leer(DATOS, ident, fuente, lineas)
                self._json({"ok": True, **datos, "resumen": registro.resumen(datos)})
                return

            if ruta == "/api/shaders":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                juego = instancias.juego(ident)
                req = shaders.requisito(instancia.get("cargador") or "vanilla",
                                        _mc_de(instancia))
                self._json({"ok": True, **shaders.leer(juego),
                            "resumen": shaders.resumen(juego),
                            "requisito": req})
                return

            if ruta == "/api/mundos":
                ident = (consulta.get("instancia") or [""])[0]
                instancias.obtener(ident)
                self._json({"mundos": mundos.listar(instancias.juego(ident))})
                return

            if ruta == "/api/servidores":
                ident = (consulta.get("instancia") or [""])[0]
                instancias.obtener(ident)
                self._json({"servidores": servidores.leer(instancias.juego(ident),
                                                           reparar=True)})
                return

            if ruta == "/api/servidor":
                direccion = _direccion(consulta)
                protocolo = _entero(consulta, "protocolo", 777)
                self._json(latido(direccion, protocolo))
                return

            if ruta == "/api/servidor/modo":
                direccion = _direccion(consulta)
                protocolo = _entero(consulta, "protocolo", 777)
                nombre = (consulta.get("nombre") or
                          [instancias.ajustes.get("jugador", "Jugador")])[0]
                self._json(modalidad(direccion, protocolo, 4.0, nombre))
                return

            if ruta == "/api/servidor/nombre-libre":
                direccion = _direccion(consulta)
                protocolo = _entero(consulta, "protocolo", 777)
                base = (consulta.get("base") or
                        [instancias.ajustes.get("jugador", "Jugador")])[0]
                self._json(estado.nombre_libre(direccion, base, protocolo))
                return

            if ruta == "/api/musica/buscar":
                consulta_txt = (consulta.get("q") or [""])[0]
                limite = _entero(consulta, "limite", 12)
                refrescar = (consulta.get("refrescar") or ["0"])[0] in ("1", "true", "si")
                canciones = musica.buscar(DATOS, consulta_txt, limite, refrescar)
                self._json({"ok": True, "canciones": canciones})
                return

            if ruta == "/api/musica/resolver":
                ident_video = (consulta.get("id") or [""])[0]
                url_video = (consulta.get("url") or [""])[0]
                refrescar = (consulta.get("refrescar") or ["0"])[0] in ("1", "true", "si")
                self._json({"ok": True, **musica.resolver(DATOS, ident_video, url_video, refrescar)})
                return

            if ruta == "/api/musica/listas":
                self._json({"ok": True, **musica.listas(DATOS)})
                return

            if ruta == "/api/musica/sugerencias":
                ident_video = (consulta.get("id") or [""])[0]
                limite = _entero(consulta, "limite", 10)
                evitar_raw = (consulta.get("evitar") or [""])[0]
                evitar = [x.strip() for x in evitar_raw.split(",") if x.strip()]
                refrescar = (consulta.get("refrescar") or ["0"])[0] in ("1", "true", "si")
                sugeridas = musica.sugerencias(DATOS, ident_video, evitar, limite, refrescar)
                self._json({"ok": True, "canciones": sugeridas})
                return

            if ruta == "/api/spotify/resolver":
                consulta_sp = (consulta.get("q") or [""])[0]
                refrescar = (consulta.get("refrescar") or ["0"])[0] in ("1", "true", "si")
                self._json({"ok": True, **spotify.resolver(DATOS, consulta_sp, refrescar)})
                return

            if ruta == "/api/fondo":
                self._json({"ok": True, **fondo.estado(DATOS, instancias.ajustes)})
                return

            if ruta == "/api/fondo/archivo":
                guardado = fondo.estado(DATOS, instancias.ajustes)
                if not guardado["existe"]:
                    self._json({"error": "no hay fondo"}, 404)
                    return
                try:
                    self._media(fondo.ruta(DATOS, guardado["archivo"]))
                except fondo.FalloFondo:
                    self._json({"error": "fuera de rango"}, 403)
                return

            if ruta in ("/", "/index.html"):
                self._archivo(UI / "index.html")
                return

            destino = (UI / ruta.lstrip("/")).resolve()
            if (UI.resolve() in destino.parents or destino == UI.resolve()) and not any(
                parte.startswith(".") for parte in destino.relative_to(UI.resolve()).parts
            ):
                self._archivo(destino)
            else:
                self._json({"error": "fuera de rango"}, 403)
        except KeyError as fallo:
            self._json({"ok": False, "motivo": f"no existe: {fallo}"}, 404)
        except (ValueError, FileNotFoundError, PermissionError, mods.FalloMods) as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 400)
        except Exception as fallo:  # noqa: BLE001
            traceback.print_exc()
            self._json({"error": f"{type(fallo).__name__}: {fallo}"}, 500)

    # ------------------------------------------------------------------ POST
    def _subir_modpack(self, consulta: dict) -> None:
        """Recibe un .mrpack o .zip y crea una instancia nueva."""
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError) as fallo:
            raise ValueError("Content-Length invalido") from fallo
        if largo <= 0:
            self._json({"ok": False, "motivo": "archivo vacio"}, 400)
            return
        if largo > modpacks.LIMITE_ZIP:
            self._json({"ok": False, "motivo": "el pack pasa de 1 GB"}, 413)
            return

        nombre = str((consulta.get("nombre") or [""])[0])
        mc = str((consulta.get("mc") or [""])[0])
        cargador = str((consulta.get("cargador") or ["fabric"])[0])
        carpeta = DATOS / "cache"
        carpeta.mkdir(parents=True, exist_ok=True)
        temporal = carpeta / f"pack-{time.time_ns()}.zip"
        try:
            with open(temporal, "wb") as salida:
                restante = largo
                while restante > 0:
                    trozo = self.rfile.read(min(1 << 20, restante))
                    if not trozo:
                        break
                    salida.write(trozo)
                    restante -= len(trozo)
            if restante:
                raise ValueError("la subida quedo incompleta")
            clave = "modpack"
            _fase(clave, "instalando", "leyendo pack")
            resultado = modpacks.importar(
                DATOS, temporal, instancias, nombre=nombre, mc_zip=mc,
                cargador_zip=cargador,
                decir=lambda etapa, detalle="": _fase(
                    clave, "instalando", f"{etapa} {detalle}".strip()))
            nueva = resultado["instancia"]
            if str(nueva.get("cargador") or "vanilla") not in ("", "vanilla"):
                _instalar_cargador_en_fondo(
                    nueva["id"], nueva.get("mc") or mc,
                    nueva["cargador"], nueva.get("cargador_version") or "")
            _fase(clave, "listo", nueva["id"])
            self._json({"ok": True, "instancia": _con_java(nueva), "pack": resultado["pack"]})
        finally:
            temporal.unlink(missing_ok=True)

    def _subir_mundo(self, consulta: dict) -> None:
        """Recibe el .zip tal cual desde el navegador y lo importa."""
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError) as fallo:
            raise ValueError("Content-Length invalido") from fallo
        if largo <= 0:
            self._json({"ok": False, "motivo": "archivo vacio"}, 400)
            return
        if largo > 1024 * 1024 * 1024:
            self._json({"ok": False, "motivo": "el archivo pasa de 1 GB"}, 413)
            return

        ident = str((consulta.get("instancia") or [""])[0])
        instancias.obtener(ident)

        carpeta = DATOS / "cache"
        carpeta.mkdir(parents=True, exist_ok=True)
        temporal = carpeta / f"mundo-{time.time_ns()}.zip"
        try:
            with open(temporal, "wb") as salida:
                restante = largo
                while restante > 0:
                    trozo = self.rfile.read(min(1 << 20, restante))
                    if not trozo:
                        break
                    salida.write(trozo)
                    restante -= len(trozo)
            if restante:
                raise ValueError("la subida quedo incompleta")

            mundo = mundos.importar(instancias.juego(ident), temporal)
            self._json({"ok": True, "mundo": mundo})
        finally:
            temporal.unlink(missing_ok=True)

    def _subir_shader(self, consulta: dict) -> None:
        """Recibe un .zip de shader tal cual desde el navegador y lo importa."""
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError) as fallo:
            raise ValueError("Content-Length invalido") from fallo
        if largo <= 0:
            self._json({"ok": False, "motivo": "archivo vacio"}, 400)
            return
        if largo > shaders.LIMITE_ZIP:
            self._json({"ok": False, "motivo": "el shader pasa de 256 MB"}, 413)
            return

        ident = str((consulta.get("instancia") or [""])[0])
        instancias.obtener(ident)
        nombre = str((consulta.get("nombre") or [""])[0])
        activar = (consulta.get("activar") or ["1"])[0] not in ("0", "false", "no")

        carpeta = DATOS / "cache"
        carpeta.mkdir(parents=True, exist_ok=True)
        temporal = carpeta / f"shader-{time.time_ns()}.zip"
        try:
            with open(temporal, "wb") as salida:
                restante = largo
                while restante > 0:
                    trozo = self.rfile.read(min(1 << 20, restante))
                    if not trozo:
                        break
                    salida.write(trozo)
                    restante -= len(trozo)
            if restante:
                raise ValueError("la subida quedo incompleta")

            juego = instancias.juego(ident)
            resultado = shaders.importar(juego, temporal, nombre=nombre, activar_ahora=activar)
            instancias.ajustar(ident, {"shaders": bool(resultado.get("activado"))})
            self._json({"ok": True, **resultado, **shaders.leer(juego)})
        finally:
            temporal.unlink(missing_ok=True)

    def do_POST(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        consulta = parse_qs(url.query)

        if not self._origen_valido():
            self._descartar_cuerpo_corto()
            self._json({"ok": False, "motivo": "origen no permitido"}, 403)
            return
        if not self._autorizado(consulta, permitir_query=False):
            self._sin_clave()
            return

        if url.path == "/api/shaders/importar":
            try:
                self._subir_shader(consulta)
            except KeyError as fallo:
                self._json({"ok": False, "motivo": f"no existe: {fallo}"}, 404)
            except shaders.FalloShaders as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except (ValueError, FileNotFoundError, PermissionError) as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except Exception as fallo:  # noqa: BLE001
                traceback.print_exc()
                self._json({"ok": False, "motivo": f"{type(fallo).__name__}: {fallo}"}, 500)
            return

        if url.path == "/api/modpacks/importar":
            try:
                self._subir_modpack(consulta)
            except modpacks.FalloModpack as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except (ValueError, FileNotFoundError, PermissionError) as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except Exception as fallo:  # noqa: BLE001
                traceback.print_exc()
                self._json({"ok": False, "motivo": f"{type(fallo).__name__}: {fallo}"}, 500)
            return

        if url.path == "/api/mundos/subir":
            try:
                self._subir_mundo(consulta)
            except KeyError as fallo:
                self._json({"ok": False, "motivo": f"no existe: {fallo}"}, 404)
            except (ValueError, FileNotFoundError, PermissionError) as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except Exception as fallo:  # noqa: BLE001
                traceback.print_exc()
                self._json({"ok": False, "motivo": f"{type(fallo).__name__}: {fallo}"}, 500)
            return

        try:
            cuerpo = self._cuerpo()
        except ValueError as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 400)
            return

        try:
            respuesta = self._post(url.path, cuerpo)
            self._json(respuesta or {"ok": True})
        except KeyError as fallo:
            self._json({"ok": False, "motivo": f"no existe: {fallo}"}, 404)
        except (ValueError, FileNotFoundError, PermissionError, mods.FalloMods,
                exportar.FalloExportar, actualizador.FalloActualizador) as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 400)
        except Exception as fallo:  # noqa: BLE001
            traceback.print_exc()
            self._json({"ok": False, "motivo": f"{type(fallo).__name__}: {fallo}"}, 500)

    def _post(self, ruta: str, cuerpo: dict):
        if ruta == "/api/actualizacion/descargar":
            return actualizador.descargar_ultima(VERSION, DATOS)

        if ruta == "/api/jugar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            if not procesos.reservar(ident):
                return {"ok": False, "motivo": "ya esta corriendo"}
            _fase(ident, "preparando", "")
            threading.Thread(target=_arrancar, args=(ident,), daemon=True).start()
            return {"ok": True, "instancia": ident}

        if ruta == "/api/matar":
            ident = str(cuerpo.get("instancia", ""))
            return {"ok": procesos.matar(ident)}

        if ruta == "/api/instancias/crear":
            nombre = str(cuerpo.get("nombre", "Instancia"))
            cargador = str(cuerpo.get("cargador", "vanilla") or "vanilla").strip().lower()
            cargador_version = str(cuerpo.get("cargador_version", "") or "").strip()
            mc = str(cuerpo.get("mc", "") or cuerpo.get("version", "")).strip()
            if not mc:
                raise ValueError("falta la version de Minecraft")
            if not catalogo.existe(DATOS, mc):
                raise ValueError(f"version de Minecraft desconocida: {mc}")
            if cargador in ("", "vanilla"):
                cargador, cargador_version = "vanilla", ""
                version_final = mc
            else:
                if cargador not in ("forge", "neoforge", "fabric", "quilt"):
                    raise ValueError(f"cargador desconocido: {cargador}")
                if not cargador_version:
                    raise ValueError("falta la version del cargador")
                version_final = cargadores.ident(mc, cargador, cargador_version)
            nueva = instancias.crear(
                nombre, version_final, cargador=cargador,
                cargador_version=cargador_version, mc=mc,
                nota=str(cuerpo.get("nota", "") or ""),
                ram=cuerpo.get("ram", 6144),
                ancho=cuerpo.get("ancho", 1280),
                alto=cuerpo.get("alto", 720),
            )
            clave = f"cargador-{nueva['id']}"
            if cargador != "vanilla":
                _instalar_cargador_en_fondo(nueva["id"], mc, cargador, cargador_version)
            else:
                _fase(clave, "listo", mc)
            return {"ok": True, "instancia": _con_java(nueva), "instalacion": clave}

        if ruta == "/api/instancias/cargador":
            ident = str(cuerpo.get("id", ""))
            instancia = instancias.obtener(ident)
            cargador = str(instancia.get("cargador") or "vanilla").lower()
            clave = f"cargador-{ident}"
            if cargador in ("", "vanilla"):
                _fase(clave, "listo", instancia.get("mc") or instancia.get("version", ""))
                return {"ok": True, "instalacion": clave, "listo": True}
            if not instancia.get("cargador_version"):
                raise ValueError("la instancia no tiene version de cargador")
            if _reservar_fase(clave, ("instalando",), "instalando", "iniciando"):
                _instalar_cargador_en_fondo(ident, _mc_de(instancia), cargador,
                                            instancia["cargador_version"])
            return {"ok": True, "instalacion": clave}

        if ruta == "/api/instancias/ajustar":
            ident = str(cuerpo.get("id", ""))
            cambios = {k: v for k, v in cuerpo.items() if k != "id"}
            return {"ok": True, "instancia": _con_java(instancias.ajustar(ident, cambios))}

        if ruta == "/api/instancias/borrar":
            instancias.borrar(str(cuerpo.get("id", "")))
            return {"ok": True}

        if ruta == "/api/instancias/duplicar":
            ident = str(cuerpo.get("id", ""))
            nueva = instancias.duplicar(ident, str(cuerpo.get("nombre", "") or ""))
            return {"ok": True, "instancia": _con_java(nueva)}

        if ruta == "/api/instancias/exportar":
            ident = str(cuerpo.get("id", ""))
            instancia = instancias.obtener(ident)
            destino = DATOS / "exportados" / f"{ident}.zip"
            resultado = exportar.instancia(instancias.juego(ident), destino, instancia)
            return {"ok": True, **resultado}

        if ruta == "/api/ajustes":
            return {"ok": True, "ajustes": instancias.cambiar_ajustes(cuerpo)}

        if ruta == "/api/cuenta/iniciar":
            return {"ok": True, **cuenta.iniciar()}

        if ruta == "/api/cuenta/salir":
            cuenta.salir()
            return {"ok": True, **cuenta.resumen()}

        if ruta == "/api/mods/instalar":
            ident = str(cuerpo.get("instancia", ""))
            instancia = instancias.obtener(ident)
            slug = str(cuerpo.get("slug") or cuerpo.get("id") or "").strip()
            if not slug:
                raise ValueError("falta el mod")
            clave = f"mods-{ident}"
            if not _reservar_fase(clave, ("instalando",), "instalando", slug):
                return {"ok": False, "motivo": "ya hay una instalacion de mods en curso"}

            def trabajo() -> None:
                try:
                    resultado = mods.instalar(
                        instancias.juego(ident), slug, _mc_de(instancia),
                        str(instancia.get("cargador") or "vanilla"),
                        decir=lambda etapa, detalle="": _fase(
                            clave, "instalando", f"{etapa} {detalle}".strip()))
                    nombres = ", ".join(m["titulo"] for m in resultado.get("instalados") or [])
                    _fase(clave, "listo", nombres or slug)
                except Exception as fallo:  # noqa: BLE001
                    traceback.print_exc()
                    _fase(clave, "error", f"{type(fallo).__name__}: {fallo}")

            threading.Thread(target=trabajo, daemon=True).start()
            return {"ok": True, "instancia": ident}

        if ruta == "/api/mods/activar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            return {"ok": True, **mods.activar(
                instancias.juego(ident), str(cuerpo.get("archivo", "")),
                bool(cuerpo.get("activo")))}

        if ruta == "/api/mods/quitar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            mods.quitar(instancias.juego(ident), str(cuerpo.get("archivo", "")))
            return {"ok": True}

        if ruta == "/api/java/instalar":
            try:
                mayor = int(cuerpo.get("mayor", 21))
            except (TypeError, ValueError) as fallo:
                raise ValueError("version de Java invalida") from fallo
            if mayor < 8 or mayor > 30:
                raise ValueError("solo se puede instalar Java entre 8 y 30")
            clave = f"java-{mayor}"
            if not _reservar_fase(clave, ("bajando",), "bajando", f"Java {mayor} · 0%"):
                return {"ok": False, "motivo": f"Java {mayor} ya se está descargando"}

            def trabajo() -> None:
                try:
                    def avance(leido: int, total: int) -> None:
                        porcentaje = int(leido * 100 / total) if total else 0
                        _fase(clave, "bajando", f"Java {mayor} · {porcentaje}%")

                    resultado = java.instalar(DATOS, mayor, progreso=avance)
                    _fase(clave, "listo", resultado["ruta"])
                except Exception as fallo:  # noqa: BLE001
                    traceback.print_exc()
                    _fase(clave, "error", f"{type(fallo).__name__}: {fallo}")

            threading.Thread(target=trabajo, daemon=True).start()
            return {"ok": True, "mayor": mayor}

        if ruta == "/api/gpu":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            elegida = str(cuerpo.get("gpu", "") or "")
            exe = _java_de(ident)
            if exe is None:
                return {"ok": False, "motivo": "no hay Java instalado para esa instancia"}
            lista = gpu.detectar(refrescar=True)
            if elegida:
                gpu.aplicar(exe, elegida, lista)
            else:
                gpu.limpiar(exe)
            instancias.ajustar(ident, {"graficos": elegida})
            actual = gpu.leer(exe)["nivel"]
            return {"ok": True, "preferido": elegida, "actual": actual,
                    "resumen": gpu.resumen(lista, elegida, actual)}

        if ruta == "/api/shaders":
            ident = str(cuerpo.get("instancia", ""))
            instancia = instancias.obtener(ident)
            juego = instancias.juego(ident)
            activo = bool(cuerpo.get("activo"))
            req = shaders.requisito(instancia.get("cargador") or "vanilla", _mc_de(instancia))
            if activo and not req.get("ok"):
                return {"ok": False, "motivo": req.get("texto") or "shaders no disponibles"}
            if activo:
                try:
                    shaders.asegurar_motor(
                        juego, str(instancia.get("cargador") or ""), _mc_de(instancia))
                except Exception as fallo:  # noqa: BLE001
                    return {"ok": False, "motivo": f"no se pudo instalar el motor de shaders: {fallo}"}
                shaders.instalar(juego, mc=_mc_de(instancia))
                estado_pack = shaders.activar(juego, True)
            else:
                estado_pack = shaders.activar(juego, False)
            instancias.ajustar(ident, {"shaders": activo})
            return {"ok": True, **estado_pack,
                    "resumen": shaders.resumen(juego),
                    "requisito": req}

        if ruta.startswith("/api/mundos/"):
            accion = ruta.rsplit("/", 1)[-1]
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            juego = instancias.juego(ident)

            if accion == "respaldar":
                resultado = mundos.respaldar(juego, str(cuerpo.get("carpeta", "")),
                                             DATOS / "respaldos")
                return {"ok": True, **resultado}

            if accion == "duplicar":
                return {"ok": True, "mundo": mundos.duplicar(juego, str(cuerpo.get("carpeta", "")))}

            if accion == "borrar":
                mundos.borrar(juego, str(cuerpo.get("carpeta", "")), DATOS / "papelera")
                return {"ok": True}

            if accion == "abrir":
                _abrir(mundos.ruta_mundo(juego, str(cuerpo.get("carpeta", ""))))
                return {"ok": True}

        if ruta == "/api/servidores/agregar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            juego = instancias.juego(ident)
            return {"ok": True, "servidor": servidores.agregar(
                juego, str(cuerpo.get("nombre", "")), str(cuerpo.get("ip", "")))}

        if ruta == "/api/servidores/borrar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            juego = instancias.juego(ident)
            return {"ok": servidores.borrar(juego, str(cuerpo.get("ip", "")))}

        if ruta == "/api/musica/listas":
            guardado = musica.guardar_listas(DATOS, {
                "favoritos": cuerpo.get("favoritos"),
                "listas": cuerpo.get("listas"),
            })
            return {"ok": True, **guardado}

        if ruta == "/api/musica/importar":
            url_lista = str(cuerpo.get("url") or "").strip()
            destino = str(cuerpo.get("destino") or "lista").strip().lower()
            nombre_custom = str(cuerpo.get("nombre") or "").strip()[:60]
            try:
                limite = int(cuerpo.get("limite") or 100)
            except (TypeError, ValueError):
                limite = 100
            importada = musica.importar_playlist(DATOS, url_lista, limite)
            actual = musica.listas(DATOS)
            favoritos = list(actual["favoritos"])
            listas_guardadas = list(actual["listas"])
            agregadas = 0
            if destino == "favoritos":
                ids = {c["id"] for c in favoritos}
                nuevas = []
                for c in importada["canciones"]:
                    if c["id"] not in ids:
                        ids.add(c["id"])
                        nuevas.append(c)
                favoritos = nuevas + favoritos
                agregadas = len(nuevas)
                nombre_final = "Favoritos"
            else:
                nombre_final = nombre_custom or importada["titulo"]
                existente = next(
                    (l for l in listas_guardadas if l["nombre"].lower() == nombre_final.lower()),
                    None,
                )
                if existente is None:
                    listas_guardadas.append({"nombre": nombre_final, "canciones": importada["canciones"]})
                    agregadas = len(importada["canciones"])
                else:
                    ids = {c["id"] for c in existente["canciones"]}
                    for c in importada["canciones"]:
                        if c["id"] not in ids:
                            ids.add(c["id"])
                            existente["canciones"].append(c)
                            agregadas += 1
                    nombre_final = existente["nombre"]
            guardado = musica.guardar_listas(DATOS, {
                "favoritos": favoritos,
                "listas": listas_guardadas,
            })
            return {
                "ok": True,
                "titulo": nombre_final,
                "origen": importada["titulo"],
                "destino": destino,
                "agregadas": agregadas,
                "total": importada["total"],
                **guardado,
            }

        if ruta == "/api/spotify/audio":
            pistas = cuerpo.get("pistas")
            if not isinstance(pistas, list) or not pistas:
                raise ValueError("faltan las pistas de Spotify")
            try:
                limite = int(cuerpo.get("limite") or 12)
            except (TypeError, ValueError):
                limite = 12
            return {"ok": True, **spotify.resolver_audio(DATOS, pistas, limite)}

        if ruta == "/api/fondo/elegir":
            elegido = fondo.elegir_con_dialogo()
            if elegido is None:
                return {"ok": True, "cancelado": True,
                        **fondo.estado(DATOS, instancias.ajustes)}
            nuevo = fondo.instalar(DATOS, elegido)
            instancias.cambiar_ajustes({"fondo": nuevo})
            return {"ok": True, **fondo.estado(DATOS, instancias.ajustes)}

        if ruta == "/api/fondo/quitar":
            instancias.cambiar_ajustes({"fondo": None})
            fondo.quitar(DATOS)
            return {"ok": True, **fondo.estado(DATOS, instancias.ajustes)}

        if ruta == "/api/abrir":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            que = str(cuerpo.get("que", "juego"))
            base = instancias.juego(ident)
            if que == "mundos":
                base = instancias.mundos(ident)
            elif que == "mods":
                base = base / "mods"
                base.mkdir(parents=True, exist_ok=True)
            _abrir(base)
            return {"ok": True}

        return {"ok": False, "motivo": "ruta desconocida"}


def main() -> int:
    global TOKEN, DEV

    ap = argparse.ArgumentParser(description="Servidor local de Vespera")
    ap.add_argument("--puerto", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1",
                    help="interfaz donde escuchar; 0.0.0.0 para la red local")
    ap.add_argument("--token", default="",
                    help="clave para la red local; si falta se usa o crea datos/token-telefono.txt")
    ap.add_argument("--puerto-archivo", default="",
                    help="archivo donde escribir el puerto real (para la ventana de escritorio)")
    ap.add_argument("--dev", action="store_true",
                    help="muestra herramientas de desarrollo (no visibles para jugadores)")
    args = ap.parse_args()

    UI.mkdir(exist_ok=True)
    DATOS.mkdir(exist_ok=True)
    DEV = desarrollo.activo(DATOS)
    TOKEN = remoto.preparar_token(DATOS, args.host, args.token,
                                  os.environ.get("VESPERA_TOKEN", ""))
    try:
        servidor = ThreadingHTTPServer((args.host, args.puerto), Manejador)
    except OSError as fallo:
        print(f"no pude abrir {args.host}:{args.puerto}: {fallo}", flush=True)
        return 1
    puerto = servidor.server_address[1]
    if args.puerto_archivo:
        try:
            archivo_puerto = Path(args.puerto_archivo)
            archivo_puerto.parent.mkdir(parents=True, exist_ok=True)
            temporal = archivo_puerto.with_name(archivo_puerto.name + ".tmp")
            temporal.write_text(str(puerto), encoding="utf-8")
            temporal.replace(archivo_puerto)
        except OSError:
            pass
    print(f"Vespera en http://127.0.0.1:{puerto}", flush=True)
    enlace = remoto.direccion_telefono(args.host, puerto, TOKEN)
    if enlace:
        print(f"Telefono: {enlace}", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\ncerrando")
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
