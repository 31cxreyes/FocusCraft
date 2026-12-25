"""Mando del servidor dedicado: prenderlo, apagarlo y saber como esta.

Una sola pieza guarda el ``Popen`` para poder mandarle ``stop`` por la entrada
estandar: asi el mundo se guarda y se cierra solo, sin matar el proceso. Si el
servidor lo prendio otro (el bat, el acceso viejo, otra consola), este modulo
lo detecta por linea de comandos y lo informa como externo.

La fase se calcula con el latido real del puerto, no con lo que creamos: un
proceso vivo que todavia no abre el mundo esta ``arrancando``; uno que responde
esta ``arriba``.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import (catalogo, cuenta, dedicado, entorno, estado as latidos, gpu,
               instancias, java, mojang, registro, salud, servidores, shaders, vpn)

DIRECCION = "localhost:25565"
INSTANCIA = "create"
CACHE_EXTERNO = 8.0
ESPERA_APAGADO = 90.0
LINEAS = 14
PAUSA_VIGENCIA = 300.0
CREACION_AGENTE = (
    getattr(subprocess, "DETACHED_PROCESS", 0)
    | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
)

_cerrojo = threading.Lock()
_cache_cerrojo = threading.Lock()
_proceso: subprocess.Popen | None = None
_iniciado: float | None = None
_apagando_desde: float | None = None
_reiniciando_desde: float | None = None
_reinicio_error = ""
_externo_cache: dict = {"cuando": 0.0, "valor": None}
_agente_cache: dict = {"cuando": 0.0, "valor": False}
_juegos = latidos.Procesos()


# --------------------------------------------------------------------------
# procesos
# --------------------------------------------------------------------------
def _vivo(proceso: subprocess.Popen | None) -> bool:
    return proceso is not None and proceso.poll() is None


def _soltar(proceso: subprocess.Popen | None) -> None:
    """Cierra el archivo de log del proceso que ya termino."""
    salida = getattr(proceso, "salida", None)
    if salida is not None:
        try:
            salida.close()
        except OSError:
            pass
    if proceso is not None and getattr(proceso, "stdin", None) is not None:
        try:
            proceso.stdin.close()
        except (OSError, ValueError):
            pass


def _recolectar() -> None:
    """Limpia el proceso muerto. Se llama siempre con el cerrojo tomado."""
    global _proceso, _iniciado, _apagando_desde
    if _proceso is not None and not _vivo(_proceso):
        _soltar(_proceso)
        _proceso = None
        _iniciado = None
        _apagando_desde = None


# Un java del dedicado puede traer 'servidor-create' en la linea de comandos
# (lanzado con rutas absolutas) o solo los @ relativos con cwd servidor-create.
GUION_JAVA_SERVIDOR = (
    "Get-CimInstance Win32_Process -Filter \"Name='java.exe'\" | "
    "Where-Object { $c = $_.CommandLine; $c -and ("
    "$c -like '*servidor-create*' -or ("
    "$c -like '*user_jvm_args.txt*' -and "
    "$c -like '*win_args.txt*' -and "
    "$c -like '*nogui*' -and "
    "$c -like '*\\datos\\java\\*')) } | "
    "ForEach-Object { $i = 0; "
    "try { $i = [int]((Get-Process -Id $_.ProcessId).StartTime.ToUniversalTime() "
    "- [datetime]'1970-01-01').TotalSeconds } catch {}; "
    "\"$($_.ProcessId) $i\" }"
)


def _buscar_externo(forzar: bool = False) -> dict | None:
    """PIDs y hora de arranque de los java del dedicado, si no los prendimos nosotros."""
    ahora = time.time()
    with _cache_cerrojo:
        if not forzar and ahora - _externo_cache["cuando"] < CACHE_EXTERNO:
            return _externo_cache["valor"]
    valor = None
    if os.name == "nt":
        try:
            salida = subprocess.run(
                [entorno.powershell(), "-NoProfile", "-NonInteractive", "-Command",
                 GUION_JAVA_SERVIDOR],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=12, creationflags=entorno.creacion_sin_ventana(),
            )
            procesos = []
            for linea in (salida.stdout or "").splitlines():
                coincide = re.match(r"^\s*(\d+)\s+(\d+)\s*$", linea)
                if coincide:
                    procesos.append({"pid": int(coincide.group(1)),
                                     "inicio": int(coincide.group(2))})
            if procesos:
                procesos.sort(key=lambda p: (p["inicio"] <= 0, p["inicio"], p["pid"]))
                valor = {
                    "pid": procesos[0]["pid"],
                    "inicio": procesos[0]["inicio"],
                    "pids": [p["pid"] for p in procesos],
                }
        except (OSError, subprocess.SubprocessError):
            valor = None
    with _cache_cerrojo:
        _externo_cache["cuando"] = ahora
        _externo_cache["valor"] = valor
    return valor


def _matar(pid: int) -> bool:
    try:
        salida = subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=15, creationflags=entorno.creacion_sin_ventana(),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return salida.returncode == 0


def _pid_vivo(pid: int | None) -> bool:
    """True si el proceso sigue vivo (consulta directa al kernel de Windows)."""
    if not pid:
        return False
    if os.name != "nt":
        try:
            os.kill(int(pid), 0)
        except OSError:
            return False
        return True
    import ctypes

    kernel = ctypes.windll.kernel32
    manija = kernel.OpenProcess(0x1000, False, int(pid))  # QUERY_LIMITED_INFORMATION
    if not manija:
        return False
    try:
        codigo = ctypes.c_ulong()
        if not kernel.GetExitCodeProcess(manija, ctypes.byref(codigo)):
            return False
        return codigo.value == 259  # STILL_ACTIVE
    finally:
        kernel.CloseHandle(manija)


def _python_consola() -> str:
    """python.exe (no pythonw) para que los ayudantes externos puedan escribir."""
    exe = Path(sys.executable)
    candidato = exe.with_name("python.exe")
    return str(candidato) if candidato.is_file() else str(exe)


def _esperar_fin(pid: int, limite: float) -> bool:
    """Espera a que el proceso termine de verdad, no solo a que se lo pida."""
    fin = time.time() + limite
    while time.time() < fin:
        if not _pid_vivo(pid):
            return True
        time.sleep(0.35)
    return not _pid_vivo(pid)


def _parar_externo(datos: Path, pid: int) -> dict:
    """Apaga guardando un dedicado que no nació del panel.

    Primero le manda Ctrl+C por su consola (shutdown hook de Minecraft) y
    comprueba que de verdad arranque el apagado: el proceso muriendo o el
    puerto dejando de responder. Si el Ctrl+C fue ignorado, como pasa con los
    procesos sin consola propia, le entrega el agente de attach que llama a
    System.exit(0) y dispara el mismo guardado. Solo devuelve ok cuando el
    proceso terminó de apagarse.
    """
    datos = Path(datos)
    if getattr(sys, "frozen", False):
        from .rutas import raiz_programa
        raiz = raiz_programa()
    else:
        raiz = Path(__file__).resolve().parent.parent
    guion = raiz / "herramientas" / "parar-suave.py"
    salida = datos / "cache" / "parada.txt"
    antes_online = bool(latidos.latido(DIRECCION, limite=1.2).get("online"))
    if guion.is_file():
        salida.parent.mkdir(parents=True, exist_ok=True)
        try:
            salida.unlink(missing_ok=True)
        except OSError:
            pass
        try:
            if getattr(sys, "frozen", False):
                orden_parada = [sys.executable, "--ayudante", "parar-suave", str(pid), str(salida)]
            else:
                orden_parada = [_python_consola(), str(guion), str(pid), str(salida)]
            resultado = subprocess.run(
                orden_parada,
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=15, creationflags=entorno.creacion_sin_ventana(),
            )
            if resultado.returncode == 0:
                if _esperar_fin(pid, 2.5):
                    return {"ok": True, "via": "ctrl-c"}
                if antes_online and not latidos.latido(DIRECCION, limite=1.2).get("online"):
                    if _esperar_fin(pid, 45.0):
                        return {"ok": True, "via": "ctrl-c"}
                    return {"ok": False,
                            "motivo": "el servidor externo empezó a apagarse pero no terminó"}
        except (OSError, subprocess.SubprocessError):
            pass

    jdk = datos / "java" / "jdk-17" / "bin" / "java.exe"
    parada = raiz / "herramientas" / "parada"
    agente_jar = parada / "agente.jar"
    if jdk.is_file() and agente_jar.is_file():
        try:
            resultado = subprocess.run(
                [str(jdk), "--add-modules", "jdk.attach", "-cp", str(parada),
                 "Cargador", str(pid), str(agente_jar)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=25, creationflags=entorno.creacion_sin_ventana(),
            )
            if resultado.returncode == 0:
                if _esperar_fin(pid, 45.0):
                    return {"ok": True, "via": "attach"}
                return {"ok": False,
                        "motivo": "el servidor externo sigue vivo después de pedirle que se apague"}
        except (OSError, subprocess.SubprocessError):
            pass
    return {"ok": False,
            "motivo": "no pude apagar el servidor externo guardando; probá forzar"}


def _matar_agente() -> bool:
    """Cierra todos los playitd.exe para levantar uno nuevo sin proxies heredados."""
    try:
        subprocess.run(
            ["taskkill", "/IM", "playitd.exe", "/T", "/F"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=15, creationflags=entorno.creacion_sin_ventana(),
        )
    except (OSError, subprocess.SubprocessError):
        pass
    for _ in range(40):
        if not salud.agente_corriendo():
            with _cache_cerrojo:
                _agente_cache["cuando"] = 0.0
                _agente_cache["valor"] = False
            return True
        time.sleep(0.25)
    return False


def _agente_vivo(forzar: bool = False) -> bool:
    """Mira si playitd corre, con cache corta para no lanzar tasklist cada 2 s."""
    ahora = time.time()
    with _cache_cerrojo:
        if not forzar and ahora - _agente_cache["cuando"] < 4.0:
            return bool(_agente_cache["valor"])
    vivo = salud.agente_corriendo()
    with _cache_cerrojo:
        _agente_cache["cuando"] = ahora
        _agente_cache["valor"] = vivo
    return bool(vivo)


def agente(datos: Path, reiniciar: bool = False) -> dict:
    """Levanta el agente de playit, con el entorno sin proxies heredados."""
    datos = Path(datos)
    if reiniciar:
        if not _matar_agente():
            return {"ok": False, "motivo": "no pude cerrar el agente de playit viejo"}
    elif _agente_vivo(forzar=True):
        return {"ok": True, "accion": "ya"}

    exe = datos / "playit" / "playitd.exe"
    secreto = Path(os.environ.get("LOCALAPPDATA", "")) / "playit_gg" / "playit.toml"
    if not exe.is_file():
        return {"ok": False, "motivo": "no encuentro playitd.exe en datos/playit"}
    if not secreto.is_file():
        return {"ok": False, "motivo": "playit no está configurado en este usuario"}

    registro_agente = datos / "playit" / "daemon.log"
    try:
        subprocess.Popen(
            [str(exe), "--secret-path", str(secreto),
             "--log-path", str(registro_agente)],
            cwd=str(exe.parent), stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=entorno.sin_proxy(),
            creationflags=CREACION_AGENTE, close_fds=True,
        )
    except OSError as fallo:
        return {"ok": False, "motivo": str(fallo)}

    with _cache_cerrojo:
        _agente_cache["cuando"] = 0.0
        _agente_cache["valor"] = False
    return {"ok": True, "accion": "arrancando"}


# --------------------------------------------------------------------------
# estado
# --------------------------------------------------------------------------
def duracion(segundos: int) -> str:
    segundos = max(0, int(segundos))
    if segundos < 60:
        return f"{segundos} s"
    minutos = segundos // 60
    if minutos < 60:
        return f"{minutos} min"
    horas, resto = divmod(minutos, 60)
    return f"{horas} h {resto} min" if resto else f"{horas} h"


def componer(*, latido: dict, propio_pid: int | None = None,
             externo: dict | None = None, apagando: bool = False,
             iniciado: float | None = None, lineas=None, agente: bool = False,
             instalado: bool = True, ahora: float | None = None,
             reiniciando: bool = False, error_reinicio: str = "") -> dict:
    """Arma la foto del servidor sin tocar red ni procesos (probable aparte)."""
    ahora = time.time() if ahora is None else ahora
    arriba = bool(latido.get("online"))
    if apagando and (arriba or propio_pid or externo):
        fase = "deteniendo"
    elif arriba:
        fase = "arriba"
    elif propio_pid or externo or reiniciando:
        fase = "arrancando"
    else:
        fase = "apagado"

    base = iniciado or (externo or {}).get("inicio") or 0
    segundos = int(max(0, ahora - base)) if arriba and base else 0
    externo_ajeno = bool(externo) and propio_pid is None
    activo = fase in ("arriba", "arrancando")
    libre = fase in ("apagado", "arriba", "arrancando") and not reiniciando and not apagando

    return {
        "fase": fase,
        "arriba": arriba,
        "jugadores": int(latido.get("jugadores") or 0) if arriba else 0,
        "maximo": int(latido.get("maximo") or 0) if arriba else 0,
        "ms": int(latido.get("ms") or 0) if arriba else 0,
        "version": latido.get("version", "") if arriba else "",
        "descripcion": latido.get("descripcion", "") if arriba else "",
        "uptime": segundos,
        "uptime_texto": duracion(segundos) if segundos else "",
        "pid": propio_pid or (externo or {}).get("pid"),
        "propio": propio_pid is not None,
        "externo": externo_ajeno,
        "agente": bool(agente),
        "instalado": bool(instalado),
        "lineas": list(lineas or []),
        "revisado": int(ahora),
        "reiniciando": bool(reiniciando),
        "error_reinicio": error_reinicio or "",
        "puede": {
            "prender": fase == "apagado" and bool(instalado) and not reiniciando,
            "apagar": activo and not reiniciando,
            "forzar": externo_ajeno and activo,
            "reiniciar": bool(instalado) and libre,
            "vpn": bool(instalado) and libre,
        },
    }


def estado(datos: Path) -> dict:
    datos = Path(datos)
    global _apagando_desde

    with _cerrojo:
        _recolectar()
        propio_pid = _proceso.pid if _vivo(_proceso) else None
        iniciado = _iniciado
        ahora = time.time()
        apagando = (_apagando_desde is not None
                    and ahora - _apagando_desde < ESPERA_APAGADO)
        reiniciando = _reiniciando_desde is not None
        error_reinicio = _reinicio_error

    externo = None if propio_pid else _buscar_externo()
    latido = latidos.latido(DIRECCION, limite=2.0)
    lineas = registro.leer(datos, INSTANCIA, "servidor", LINEAS).get("lineas", [])
    agente_vivo = _agente_vivo()
    instalado = dedicado.instalado(dedicado.raiz_servidor(datos))

    foto = componer(
        latido=latido, propio_pid=propio_pid, externo=externo,
        apagando=apagando, iniciado=iniciado, lineas=lineas,
        agente=agente_vivo, instalado=instalado,
        reiniciando=reiniciando, error_reinicio=error_reinicio,
    )

    # si ya no hay nadie, se termino de apagar
    if foto["fase"] == "apagado" and _apagando_desde is not None and not reiniciando:
        with _cerrojo:
            _apagando_desde = None
    return foto


def resumen(foto: dict) -> str:
    fase = foto.get("fase", "apagado")
    if fase == "apagado":
        return "servidor apagado"
    if fase == "arrancando":
        return "arrancando · todavía no abre"
    if fase == "deteniendo":
        return "deteniendo · guardando el mundo"
    texto = f"arriba · {foto.get('jugadores', 0)}/{foto.get('maximo', 0)}"
    if foto.get("ms"):
        texto += f" · {foto['ms']} ms"
    if foto.get("externo"):
        texto += " · fuera del panel"
    return texto


# --------------------------------------------------------------------------
# acciones
# --------------------------------------------------------------------------
def iniciar(datos: Path, _interno: bool = False, _tunel: bool = True) -> dict:
    datos = Path(datos)
    global _proceso, _iniciado, _apagando_desde, _reinicio_error

    with _cerrojo:
        if _reiniciando_desde is not None and not _interno:
            return {"ok": False, "motivo": "hay un reinicio en marcha"}
        _recolectar()
        tunel = agente(datos) if _tunel else {"ok": True, "accion": "ya"}
        if _vivo(_proceso):
            return {"ok": True, "accion": "esperando", "pid": _proceso.pid,
                    "tunel": tunel}
        externo = _buscar_externo(forzar=True)
        if externo:
            return {
                "ok": False,
                "externo": True,
                "pid": externo["pid"],
                "motivo": "ya hay un servidor prendido fuera del panel",
                "tunel": tunel,
            }
        if latidos.latido(DIRECCION, limite=1.5).get("online"):
            return {"ok": False, "motivo": "el puerto ya está ocupado por otro servidor",
                    "tunel": tunel}

        try:
            proceso = dedicado.arrancar(datos, entrada=True)
        except (OSError, RuntimeError, subprocess.SubprocessError) as fallo:
            return {"ok": False, "motivo": str(fallo) or type(fallo).__name__,
                    "tunel": tunel}

        _proceso = proceso
        _iniciado = time.time()
        _apagando_desde = None
        _reinicio_error = ""
        _externo_cache_limpiar()
        _marcar_deseado(datos, True)
        _asegurar_vigilante(datos)
        return {"ok": True, "accion": "arrancando", "pid": proceso.pid,
                "tunel": tunel}


def detener(datos: Path, forzar: bool = False) -> dict:
    datos = Path(datos)
    global _apagando_desde, _reinicio_error
    externo = None
    _marcar_deseado(datos, False)

    with _cerrojo:
        _recolectar()
        if _vivo(_proceso):
            if _apagando_desde is not None:
                return {"ok": True, "accion": "deteniendo", "propio": True}
            tubo = getattr(_proceso, "stdin", None)
            if tubo is None:
                return {"ok": False, "motivo": "el servidor no tiene consola conectada"}
            try:
                tubo.write(b"stop\n")
                tubo.flush()
            except (OSError, ValueError) as fallo:
                return {"ok": False, "motivo": f"no pude mandar stop: {fallo}"}
            _apagando_desde = time.time()
            _reinicio_error = ""
            try:
                threading.Thread(target=_apagar_agente_al_terminar,
                                 args=(datos, _proceso), daemon=True,
                                 name="apagado-tunel").start()
            except RuntimeError:
                pass
            return {"ok": True, "accion": "deteniendo", "propio": True}

        externo = _buscar_externo(forzar=True)
        if externo is None:
            if not latidos.latido(DIRECCION, limite=1.2).get("online"):
                try:
                    threading.Thread(target=_soltar_agente_si_apagado,
                                     args=(datos,), daemon=True,
                                     name="apagado-tunel").start()
                except RuntimeError:
                    pass
                return {"ok": True, "accion": "ya-apagado"}
            return {"ok": False, "motivo": "el servidor responde pero no encuentro el proceso"}

        pids = [int(uno) for uno in (externo.get("pids") or [externo["pid"]]) if uno]
        pid = pids[0]
        if forzar:
            fallaron = [uno for uno in pids if not _matar(uno)]
            if fallaron:
                return {"ok": False, "externo": True, "pid": fallaron[0],
                        "motivo": "no pude terminar el proceso"}
            _externo_cache_limpiar()
            _apagando_desde = time.time()
            _reinicio_error = ""
            try:
                threading.Thread(target=_soltar_agente_si_apagado,
                                 args=(datos,), daemon=True,
                                 name="apagado-tunel").start()
            except RuntimeError:
                pass
            return {"ok": True, "accion": "deteniendo", "forzado": True}

        if _apagando_desde is not None:
            return {"ok": True, "accion": "deteniendo", "propio": False, "externo": True}
        _apagando_desde = time.time()
        _reinicio_error = ""

    # fuera del cerrojo: pedir el apagado y esperar puede tardar varios segundos
    fallos: list[tuple[int, dict]] = []
    for uno in pids:
        parada = _parar_externo(datos, uno)
        if not parada.get("ok"):
            fallos.append((uno, parada))
    if fallos:
        with _cerrojo:
            _apagando_desde = None
        pid, parada = fallos[0]
        return {"ok": False, "externo": True, "pid": pid,
                "motivo": parada.get("motivo") or "no pude apagar el servidor guardando"}
    with _cerrojo:
        _externo_cache_limpiar()
    _soltar_agente_si_apagado(datos)
    return {"ok": True, "accion": "deteniendo", "propio": False, "externo": True}


def _externo_cache_limpiar() -> None:
    with _cache_cerrojo:
        _externo_cache["cuando"] = 0.0
        _externo_cache["valor"] = None


def _lista_pids(valor) -> list[int]:
    if valor is None:
        return []
    if isinstance(valor, (list, tuple, set)):
        return [int(pid) for pid in valor if pid]
    return [int(valor)]


def _esperar_apagado(pid_externo: int | list[int] | None, limite: float) -> bool:
    """Espera a que los procesos viejos mueran y el puerto deje de responder."""
    externos = _lista_pids(pid_externo)
    fin = time.time() + limite
    while True:
        with _cerrojo:
            _recolectar()
            propio = _vivo(_proceso)
        vivos = any(_pid_vivo(pid) for pid in externos)
        if not propio and not vivos and not latidos.latido(DIRECCION, limite=1.0).get("online"):
            return True
        if time.time() >= fin:
            return False
        time.sleep(0.8)


def _marca_pausa(datos: Path) -> Path:
    return Path(datos) / "watchdog" / "pausa-panel.txt"


def _marcar_pausa(datos: Path) -> tuple[Path, str]:
    """Avisa al vigilante que no toque servidor ni tunel mientras dura el reinicio."""
    ruta = _marca_pausa(datos)
    token = f"{os.getpid()}-{time.time_ns()}"
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(token, encoding="utf-8")
    except OSError:
        return ruta, ""
    return ruta, token


def _quitar_pausa(ruta: Path | None, token: str) -> None:
    if ruta is None or not token:
        return
    ruta = Path(ruta)
    try:
        if ruta.read_text(encoding="utf-8").strip() == token:
            ruta.unlink(missing_ok=True)
    except OSError:
        pass


def _pids_servidor_restantes() -> list[int]:
    externo = _buscar_externo(forzar=True)
    if not externo:
        return []
    return _lista_pids(externo.get("pids") or externo.get("pid"))


def _archivo_deseado(datos: Path) -> Path:
    return Path(datos) / "watchdog" / "deseado.txt"


def _watchdog_presente(datos: Path) -> bool:
    ruta = Path(datos)
    return ruta.is_absolute() and _archivo_deseado(ruta).parent.is_dir()


def _deseado_encendido(datos: Path) -> bool:
    try:
        texto = _archivo_deseado(datos).read_text(encoding="utf-8").strip().lower()
    except OSError:
        return False
    return texto in ("on", "1", "true", "si", "encendido")


def _marcar_deseado(datos: Path, encendido: bool) -> None:
    if not _watchdog_presente(datos):
        return
    ruta = _archivo_deseado(datos)
    try:
        ruta.write_text("on\n" if encendido else "off\n", encoding="utf-8")
    except OSError:
        pass


def _asegurar_vigilante(datos: Path) -> None:
    """Levanta el bucle del vigilante solo cuando el panel encendio el servidor."""
    if not _watchdog_presente(datos):
        return
    guion = Path(datos) / "watchdog" / "vigilante.py"
    if not guion.is_file():
        return
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    interprete = str(pyw) if pyw.is_file() else _python_consola()
    try:
        subprocess.Popen(
            [interprete, str(guion), "--ensure"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREACION_AGENTE, close_fds=True,
        )
    except OSError:
        pass


def _soltar_agente_si_apagado(datos: Path) -> None:
    """Cierra playitd cuando el servidor quedo apagado desde el panel."""
    if not _watchdog_presente(datos):
        return
    with _cerrojo:
        if _reiniciando_desde is not None or _deseado_encendido(datos):
            return
    _matar_agente()


def _apagar_agente_al_terminar(datos: Path, proceso) -> None:
    if not _watchdog_presente(datos):
        return
    fin = time.time() + ESPERA_APAGADO
    while _vivo(proceso) and time.time() < fin:
        time.sleep(0.4)
    if _vivo(proceso):
        return
    _soltar_agente_si_apagado(datos)


def _reiniciar_en_hilo(datos: Path, marca: Path | None = None,
                       token: str = "") -> None:
    """Apaga guardando, cierra lo que quede, renueva el tunel y vuelve a prender."""
    global _reinicio_error, _reiniciando_desde
    try:
        with _cerrojo:
            _recolectar()
            propio = _vivo(_proceso)
        externo = None if propio else _buscar_externo(forzar=True)
        if propio or externo or latidos.latido(DIRECCION, limite=1.5).get("online"):
            parada = detener(datos)
            if parada.get("ok") or parada.get("accion") == "ya-apagado":
                pid_externo = None if propio else (externo or {}).get("pid")
                _esperar_apagado(pid_externo, ESPERA_APAGADO)
            # Si quedo algun java del dedicado vivo tras la espera, se cierra a la fuerza.
            restantes = _pids_servidor_restantes()
            with _cerrojo:
                _recolectar()
                if _vivo(_proceso) and _proceso.pid not in restantes:
                    restantes.append(_proceso.pid)
            for pid in restantes:
                _matar(pid)
            if restantes and not _esperar_apagado(restantes, 15.0):
                _reinicio_error = ("el servidor no terminó de apagarse a tiempo; "
                                   "no lo reinicié")
                return
            if latidos.latido(DIRECCION, limite=1.5).get("online"):
                _reinicio_error = (parada.get("motivo")
                                   or "el servidor sigue respondiendo después de apagarlo; "
                                      "no lo reinicié")
                return

        agente(datos, reiniciar=True)
        arranque = iniciar(datos, _interno=True, _tunel=False)
        if not arranque.get("ok"):
            _reinicio_error = arranque.get("motivo") or "no pude volver a prender el servidor"
    except Exception as fallo:  # noqa: BLE001
        _reinicio_error = f"{type(fallo).__name__}: {fallo}"
    finally:
        _quitar_pausa(marca, token)
        with _cerrojo:
            _reiniciando_desde = None


def reiniciar(datos: Path) -> dict:
    """Reinicia el servidor en segundo plano: apaga guardando y vuelve a prender."""
    datos = Path(datos)
    global _reiniciando_desde, _reinicio_error
    if not dedicado.instalado(dedicado.raiz_servidor(datos)):
        return {"ok": False, "motivo": "falta instalar el dedicado: usá el launcher una vez"}
    with _cerrojo:
        if _reiniciando_desde is not None:
            return {"ok": True, "accion": "ya"}
        _reinicio_error = ""
        _reiniciando_desde = time.time()
        marca, token = _marcar_pausa(datos)
    hilo = threading.Thread(target=_reiniciar_en_hilo, args=(datos, marca, token),
                            daemon=True, name="reinicio-servidor")
    try:
        hilo.start()
    except RuntimeError as fallo:
        _quitar_pausa(marca, token)
        with _cerrojo:
            _reiniciando_desde = None
        return {"ok": False, "motivo": str(fallo)}
    return {"ok": True, "accion": "reiniciando"}


def vpn_y_reiniciar(datos: Path, cual: str = "ambos") -> dict:
    """Desactiva la VPN elegida y despues reinicia servidor y tunel."""
    datos = Path(datos)
    objetivo = vpn.normalizar_cual(cual)
    if objetivo is None:
        reporte = vpn.apagar(cual)
        return {
            "ok": False,
            "accion": "",
            "vpn": reporte,
            "motivo": "; ".join(reporte.get("fallos") or []) or "opción de VPN no válida",
        }
    reporte = vpn.apagar(objetivo)
    arranque = reiniciar(datos)
    respuesta = {
        "ok": bool(arranque.get("ok")),
        "accion": arranque.get("accion", ""),
        "vpn": reporte,
    }
    if arranque.get("motivo"):
        partes = [arranque["motivo"]]
        if reporte.get("hechos"):
            partes.append("VPN: " + "; ".join(reporte["hechos"]))
        if reporte.get("fallos"):
            partes.append("quedó pendiente: " + ", ".join(reporte["fallos"]))
        respuesta["motivo"] = " · ".join(partes)
    return respuesta


def _al_cerrar_juego(proceso: subprocess.Popen, juego: Path) -> None:
    try:
        proceso.wait()
    except OSError:
        return
    try:
        servidores.cerrar_sesion(juego)
    except OSError:
        pass


def jugar(datos: Path, ident: str = INSTANCIA, servidor: str = "localhost") -> dict:
    """Abre la instancia directa al servidor local, sin pasar por el menú."""
    if _juegos.estado(ident).get("corriendo"):
        return {"ok": False, "motivo": "ya está corriendo"}
    datos = Path(datos)
    inst = instancias.Instancias(datos)
    try:
        ficha = inst.obtener(ident)
    except KeyError:
        return {"ok": False, "motivo": f"no existe la instancia {ident}"}
    version_pedida = str(ficha["version"])
    mayor = catalogo.java_para(version_pedida)
    if java.elegir(datos, mayor) is None:
        return {"ok": False, "motivo": f"falta Java {mayor}"}

    try:
        version = mojang.Version.preparar(datos, version_pedida)
        if not (version.carpeta / f"{version_pedida}.jar").exists():
            version.instalar()
        juego = inst.juego(ident)
        try:
            shaders.sincronizar(juego, bool(ficha.get("shaders")))
        except shaders.FalloShaders:
            pass
        elegida = str(ficha.get("graficos") or "")
        if elegida:
            try:
                gpu.aplicar(version.ruta_java(), elegida)
            except gpu.FalloGpu:
                pass
        sesion = None
        if inst.ajustes.get("cuenta") == "microsoft":
            cuenta_mc = cuenta.Cuenta(datos)
            sesion = cuenta_mc.sesion()
            if sesion is None:
                return {"ok": False,
                        "motivo": cuenta_mc.motivo or "vuelve a entrar con Microsoft"}
        try:
            servidor = servidores.preparar_lanzamiento(juego, servidor)
        except OSError:
            pass
        proceso = version.lanzar(
            inst.ajustes.get("jugador", "Jugador"),
            juego,
            int(ficha["ram"]),
            int(ficha.get("ancho", 1280)),
            int(ficha.get("alto", 720)),
            servidor=servidor,
            sesion=sesion,
        )
    except (OSError, RuntimeError, ValueError, KeyError) as fallo:
        return {"ok": False, "motivo": str(fallo) or type(fallo).__name__}

    _juegos.guardar(ident, proceso)
    threading.Thread(target=_al_cerrar_juego, args=(proceso, juego),
                     daemon=True, name="cierre-juego").start()
    return {"ok": True, "accion": "jugando", "instancia": ident,
            "pid": proceso.pid, "servidor": servidor}
