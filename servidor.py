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
import json
import mimetypes
import os
import subprocess
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

from nucleo import catalogo, estado, fondo, gpu, java, mundos, registro, remoto, salud, servidores, shaders
from nucleo import paquete as paquetes
from nucleo.cuenta import Cuenta
from nucleo.estado import Procesos, latido, modalidad
from nucleo.instancias import Instancias
from nucleo.mojang import Version

UI = RAIZ / "ui"
DATOS = RAIZ / "datos"

instancias = Instancias(DATOS)
procesos = Procesos()
cuenta = Cuenta(DATOS)
fases: dict[str, dict] = {}
cerrojo = threading.Lock()
TOKEN: str | None = None


# --------------------------------------------------------------------------
# utilidades
# --------------------------------------------------------------------------
def _fase(ident: str, texto: str, detalle: str = "") -> None:
    with cerrojo:
        fases[ident] = {"fase": texto, "detalle": detalle}


def _dentro_de_datos(ruta: Path) -> bool:
    try:
        objetivo = Path(ruta).resolve()
        base = DATOS.resolve()
    except OSError:
        return False
    return objetivo == base or base in objetivo.parents


def _con_java(instancia: dict) -> dict:
    """La instancia con el Java que pide su version, para no duplicar la tabla."""
    return {**instancia, "java": catalogo.java_para(instancia["version"])}


def _java_de(ident: str) -> Path | None:
    """Ruta del java.exe que usaria esa instancia."""
    instancia = instancias.obtener(ident)
    elegido = java.elegir(DATOS, catalogo.java_para(instancia["version"]))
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


# --------------------------------------------------------------------------
# arranque del juego
# --------------------------------------------------------------------------
def _arrancar(ident: str) -> None:
    try:
        instancia = instancias.obtener(ident)
        version_pedida = instancia["version"]
        destino = instancia.get("destino") or {}
        tipo = destino.get("tipo", "menu")
        valor = str(destino.get("valor", ""))
        if tipo == "servidor" and valor:
            valor = servidores.normalizar(valor)
        _fase(ident, "preparando", version_pedida)

        if java.elegir(DATOS, catalogo.java_para(version_pedida)) is None:
            _fase(ident, "falta-java", f"Java {catalogo.java_para(version_pedida)}")
            return

        version = Version.preparar(DATOS, version_pedida)
        if not (version.carpeta / f"{version_pedida}.jar").exists():
            _fase(ident, "descargando", "primera vez")

            def aviso(etapa: str, cuantos: int) -> None:
                if etapa in ("librerias", "assets"):
                    _fase(ident, "descargando", f"{etapa} {cuantos}")

            version.instalar(aviso)

        _fase(ident, "arrancando", "")

        try:
            shaders.sincronizar(instancias.juego(ident), bool(instancia.get("shaders")))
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

        proceso = version.lanzar(
            instancias.ajustes.get("jugador", "Jugador"),
            juego,
            int(instancia["ram"]),
            int(instancia.get("ancho", 1280)),
            int(instancia.get("alto", 720)),
            mundo=valor if tipo == "mundo" else None,
            servidor=valor if tipo == "servidor" else None,
            sesion=sesion,
        )
        procesos.guardar(ident, proceso)
        _fase(ident, "jugando", f"PID {proceso.pid}")
        threading.Thread(target=_al_cerrar_juego,
                         args=(proceso, juego), daemon=True).start()
    except Exception as fallo:  # noqa: BLE001
        _fase(ident, "error", f"{type(fallo).__name__}: {fallo}")
        traceback.print_exc()


def _al_cerrar_juego(proceso: subprocess.Popen, juego: Path) -> None:
    """Al salir el juego, devuelve servers.dat a la lista del launcher.

    Una partida abierta vuelca su lista en memoria aunque el launcher haya
    agregado servidores mientras tanto; aqui se repara en cuanto se cierra.
    """
    try:
        proceso.wait()
    except OSError:
        return
    try:
        servidores.cerrar_sesion(juego)
    except OSError:
        pass


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------
class Manejador(BaseHTTPRequestHandler):
    server_version = "FocusCraft/1.0"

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
        largo = int(self.headers.get("Content-Length") or 0)
        if not largo:
            return {}
        try:
            return json.loads(self.rfile.read(largo).decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {}

    def _autorizado(self, consulta: dict) -> bool:
        return remoto.autorizado(
            self.headers.get("Cookie", ""),
            consulta,
            self.headers.get("X-FocusCraft-Token", ""),
            TOKEN,
        )

    def _entrar(self, token: str, consulta: dict) -> bool:
        """El enlace con ?token= deja la cookie y limpia la URL."""
        dado = (consulta.get("token") or [""])[0].strip()
        if not token or not dado or dado != token:
            return False
        self.send_response(302)
        self.send_header("Set-Cookie", remoto.cookie_para(token))
        self.send_header("Location", "/")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()
        return True

    def _sin_clave(self) -> None:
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
                })
                return

            if ruta == "/api/cuenta":
                self._json(cuenta.resumen())
                return

            if ruta == "/api/versiones":
                tipo = (consulta.get("tipo") or ["release"])[0]
                buscar = (consulta.get("buscar") or [""])[0]
                self._json({"versiones": catalogo.listar(DATOS, tipo, buscar)})
                return

            if ruta == "/api/java":
                self._json({"java": java.detectar(DATOS, refrescar=True)})
                return

            if ruta == "/api/estado":
                ident = (consulta.get("instancia") or [""])[0]
                self._json({"fases": fases, "proceso": procesos.estado(ident) if ident else {}})
                return

            if ruta == "/api/paquete":
                ident = (consulta.get("instancia") or [""])[0]
                instancia = instancias.obtener(ident)
                juego = instancias.juego(ident)
                esperado = paquetes.forge.ident(paquetes.MC, paquetes.FORGE)
                self._json({
                    "ok": True,
                    "paquete": paquetes.resumen(juego),
                    "esperado": {"mc": paquetes.MC, "forge": esperado,
                                 "java": paquetes.JAVA},
                    "compatible": instancia["version"] == esperado,
                    "instalado": paquetes.instalado(juego),
                    "fase": fases.get(f"paquete-{ident}"),
                })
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

            if ruta == "/api/salud":
                datos = salud.panorama(DATOS)
                self._json({"ok": True, **datos, "resumen": salud.resumen(datos)})
                return

            if ruta == "/api/shaders":
                ident = (consulta.get("instancia") or [""])[0]
                juego = instancias.juego(ident)
                self._json({"ok": True, **shaders.leer(juego),
                            "resumen": shaders.resumen(juego)})
                return

            if ruta == "/api/mundos":
                ident = (consulta.get("instancia") or [""])[0]
                self._json({"mundos": mundos.listar(instancias.juego(ident))})
                return

            if ruta == "/api/servidores":
                ident = (consulta.get("instancia") or [""])[0]
                self._json({"servidores": servidores.leer(instancias.juego(ident),
                                                           reparar=True)})
                return

            if ruta == "/api/servidor":
                direccion = _direccion(consulta)
                protocolo = int((consulta.get("protocolo") or ["777"])[0])
                self._json(latido(direccion, protocolo))
                return

            if ruta == "/api/servidor/modo":
                direccion = _direccion(consulta)
                protocolo = int((consulta.get("protocolo") or ["777"])[0])
                nombre = (consulta.get("nombre") or
                          [instancias.ajustes.get("jugador", "Jugador")])[0]
                self._json(modalidad(direccion, protocolo, 4.0, nombre))
                return

            if ruta == "/api/servidor/nombre-libre":
                direccion = _direccion(consulta)
                protocolo = int((consulta.get("protocolo") or ["777"])[0])
                base = (consulta.get("base") or
                        [instancias.ajustes.get("jugador", "Jugador")])[0]
                self._json(estado.nombre_libre(direccion, base, protocolo))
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
            if UI.resolve() in destino.parents or destino == UI.resolve():
                self._archivo(destino)
            else:
                self._json({"error": "fuera de rango"}, 403)
        except Exception as fallo:  # noqa: BLE001
            self._json({"error": f"{type(fallo).__name__}: {fallo}"}, 500)

    # ------------------------------------------------------------------ POST
    def _subir_mundo(self, consulta: dict) -> None:
        """Recibe el .zip tal cual desde el navegador y lo importa."""
        largo = int(self.headers.get("Content-Length") or 0)
        if not largo:
            self._json({"ok": False, "motivo": "archivo vacio"}, 400)
            return
        if largo > 1024 * 1024 * 1024:
            self._json({"ok": False, "motivo": "el archivo pasa de 1 GB"}, 413)
            return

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

            ident = str((consulta.get("instancia") or [""])[0])
            mundo = mundos.importar(instancias.juego(ident), temporal)
            self._json({"ok": True, "mundo": mundo})
        finally:
            temporal.unlink(missing_ok=True)

    def do_POST(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        consulta = parse_qs(url.query)

        if not self._autorizado(consulta):
            self._sin_clave()
            return

        if url.path == "/api/mundos/subir":
            try:
                self._subir_mundo(consulta)
            except (ValueError, FileNotFoundError, PermissionError) as fallo:
                self._json({"ok": False, "motivo": str(fallo)}, 400)
            except Exception as fallo:  # noqa: BLE001
                traceback.print_exc()
                self._json({"ok": False, "motivo": f"{type(fallo).__name__}: {fallo}"}, 500)
            return

        cuerpo = self._cuerpo()

        try:
            respuesta = self._post(url.path, cuerpo)
            self._json(respuesta or {"ok": True})
        except KeyError as fallo:
            self._json({"ok": False, "motivo": f"no existe: {fallo}"}, 404)
        except (ValueError, FileNotFoundError, PermissionError) as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 400)
        except Exception as fallo:  # noqa: BLE001
            traceback.print_exc()
            self._json({"ok": False, "motivo": f"{type(fallo).__name__}: {fallo}"}, 500)

    def _post(self, ruta: str, cuerpo: dict):
        if ruta == "/api/jugar":
            ident = str(cuerpo.get("instancia", ""))
            instancias.obtener(ident)
            if procesos.estado(ident).get("corriendo"):
                return {"ok": False, "motivo": "ya esta corriendo"}
            _fase(ident, "preparando", "")
            threading.Thread(target=_arrancar, args=(ident,), daemon=True).start()
            return {"ok": True, "instancia": ident}

        if ruta == "/api/matar":
            ident = str(cuerpo.get("instancia", ""))
            return {"ok": procesos.matar(ident)}

        if ruta == "/api/instancias/crear":
            nueva = instancias.crear(str(cuerpo.get("nombre", "Instancia")),
                                     str(cuerpo.get("version", "")))
            return {"ok": True, "instancia": _con_java(nueva)}

        if ruta == "/api/instancias/ajustar":
            ident = str(cuerpo.get("id", ""))
            cambios = {k: v for k, v in cuerpo.items() if k != "id"}
            return {"ok": True, "instancia": _con_java(instancias.ajustar(ident, cambios))}

        if ruta == "/api/instancias/borrar":
            instancias.borrar(str(cuerpo.get("id", "")))
            return {"ok": True}

        if ruta == "/api/ajustes":
            return {"ok": True, "ajustes": instancias.cambiar_ajustes(cuerpo)}

        if ruta == "/api/cuenta/iniciar":
            return {"ok": True, **cuenta.iniciar()}

        if ruta == "/api/cuenta/salir":
            cuenta.salir()
            return {"ok": True, **cuenta.resumen()}

        if ruta == "/api/paquete/instalar":
            ident = str(cuerpo.get("instancia", ""))
            instancia = instancias.obtener(ident)
            esperado = paquetes.forge.ident(paquetes.MC, paquetes.FORGE)
            if instancia["version"] != esperado:
                return {"ok": False,
                        "motivo": f"esta instancia no usa {esperado}"}
            clave = f"paquete-{ident}"
            if (fases.get(clave) or {}).get("fase") == "instalando":
                return {"ok": False, "motivo": "el paquete ya se está instalando"}

            def trabajo() -> None:
                try:
                    paquetes.instalar(
                        DATOS, instancias.juego(ident),
                        decir=lambda etapa, detalle="": _fase(
                            clave, "instalando", f"{etapa} {detalle}".strip()))
                    _fase(clave, "listo", "paquete completo")
                except Exception as fallo:  # noqa: BLE001
                    traceback.print_exc()
                    _fase(clave, "error", f"{type(fallo).__name__}: {fallo}")

            _fase(clave, "instalando", "iniciando")
            threading.Thread(target=trabajo, daemon=True).start()
            return {"ok": True, "instancia": ident}

        if ruta == "/api/java/instalar":
            mayor = int(cuerpo.get("mayor", 21))

            def trabajo() -> None:
                try:
                    resultado = java.instalar(DATOS, mayor)
                    _fase(f"java-{mayor}", "listo", resultado["ruta"])
                except Exception as fallo:  # noqa: BLE001
                    traceback.print_exc()
                    _fase(f"java-{mayor}", "error", str(fallo))

            _fase(f"java-{mayor}", "bajando", f"Java {mayor}")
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
            instancias.obtener(ident)
            juego = instancias.juego(ident)
            activo = bool(cuerpo.get("activo"))
            if activo:
                shaders.instalar(juego)
                estado_pack = shaders.activar(juego, True)
            else:
                estado_pack = shaders.activar(juego, False)
            instancias.ajustar(ident, {"shaders": activo})
            return {"ok": True, **estado_pack,
                    "resumen": shaders.resumen(juego)}

        if ruta.startswith("/api/mundos/"):
            accion = ruta.rsplit("/", 1)[-1]
            ident = str(cuerpo.get("instancia", ""))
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
                _abrir(juego / "saves" / str(cuerpo.get("carpeta", "")))
                return {"ok": True}

        if ruta == "/api/servidores/agregar":
            juego = instancias.juego(str(cuerpo.get("instancia", "")))
            return {"ok": True, "servidor": servidores.agregar(
                juego, str(cuerpo.get("nombre", "")), str(cuerpo.get("ip", "")))}

        if ruta == "/api/servidores/borrar":
            juego = instancias.juego(str(cuerpo.get("instancia", "")))
            return {"ok": servidores.borrar(juego, str(cuerpo.get("ip", "")))}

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
    global TOKEN

    ap = argparse.ArgumentParser(description="Servidor local de FocusCraft")
    ap.add_argument("--puerto", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1",
                    help="interfaz donde escuchar; 0.0.0.0 para la red local")
    ap.add_argument("--token", default="",
                    help="clave para la red local; si falta se usa o crea datos/token-telefono.txt")
    args = ap.parse_args()

    UI.mkdir(exist_ok=True)
    DATOS.mkdir(exist_ok=True)
    TOKEN = remoto.preparar_token(DATOS, args.host, args.token,
                                  os.environ.get("FOCUSCRAFT_TOKEN", ""))
    try:
        servidor = ThreadingHTTPServer((args.host, args.puerto), Manejador)
    except OSError as fallo:
        print(f"no pude abrir {args.host}:{args.puerto}: {fallo}", flush=True)
        return 1
    puerto = servidor.server_address[1]
    print(f"FocusCraft en http://127.0.0.1:{puerto}", flush=True)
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
