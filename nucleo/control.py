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
import subprocess
import threading
import time
from pathlib import Path

from . import dedicado, estado as latidos, registro, salud

DIRECCION = "localhost:25565"
INSTANCIA = "create"
CACHE_EXTERNO = 8.0
ESPERA_APAGADO = 90.0
LINEAS = 14

_cerrojo = threading.Lock()
_proceso: subprocess.Popen | None = None
_iniciado: float | None = None
_apagando_desde: float | None = None
_externo_cache: dict = {"cuando": 0.0, "valor": None}
_agente_cache: dict = {"cuando": 0.0, "valor": False}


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


def _buscar_externo(forzar: bool = False) -> dict | None:
    """PID y hora de arranque del java del dedicado, si no lo prendimos nosotros."""
    ahora = time.time()
    if not forzar and ahora - _externo_cache["cuando"] < CACHE_EXTERNO:
        return _externo_cache["valor"]
    valor = None
    if os.name == "nt":
        guion = (
            "$p = Get-CimInstance Win32_Process -Filter \"Name='java.exe'\" | "
            "Where-Object { $_.CommandLine -and "
            "$_.CommandLine -like '*servidor-create*' } | Select-Object -First 1; "
            "if ($p) { $inicio = 0; "
            "try { $inicio = [int]((Get-Process -Id $p.ProcessId).StartTime."
            "ToUniversalTime() - [datetime]'1970-01-01').TotalSeconds } catch {}; "
            "[pscustomobject]@{ pid = [int]$p.ProcessId; inicio = $inicio } | "
            "ConvertTo-Json -Compress }"
        )
        try:
            salida = subprocess.run(
                ["powershell", "-NoProfile", "-Command", guion],
                capture_output=True, text=True, timeout=8,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            texto = (salida.stdout or "").strip()
            if texto:
                datos = json.loads(texto)
                if isinstance(datos, dict) and datos.get("pid"):
                    valor = {
                        "pid": int(datos["pid"]),
                        "inicio": int(datos.get("inicio") or 0),
                    }
        except (OSError, subprocess.SubprocessError, ValueError, json.JSONDecodeError):
            valor = None
    _externo_cache["cuando"] = ahora
    _externo_cache["valor"] = valor
    return valor


def _matar(pid: int) -> bool:
    try:
        salida = subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True, text=True, timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return salida.returncode == 0


def _agente_vivo(forzar: bool = False) -> bool:
    """Mira si playitd corre, con cache corta para no lanzar tasklist cada 2 s."""
    ahora = time.time()
    if forzar or ahora - _agente_cache["cuando"] >= 4.0:
        _agente_cache["cuando"] = ahora
        _agente_cache["valor"] = salud.agente_corriendo()
    return bool(_agente_cache["valor"])


def agente(datos: Path) -> dict:
    """Levanta el agente de playit si está apagado, para que el túnel vuelva."""
    datos = Path(datos)
    if _agente_vivo(forzar=True):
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
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError as fallo:
        return {"ok": False, "motivo": str(fallo)}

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
             instalado: bool = True, ahora: float | None = None) -> dict:
    """Arma la foto del servidor sin tocar red ni procesos (probable aparte)."""
    ahora = time.time() if ahora is None else ahora
    arriba = bool(latido.get("online"))
    if apagando and (arriba or propio_pid or externo):
        fase = "deteniendo"
    elif arriba:
        fase = "arriba"
    elif propio_pid or externo:
        fase = "arrancando"
    else:
        fase = "apagado"

    base = iniciado or (externo or {}).get("inicio") or 0
    segundos = int(max(0, ahora - base)) if arriba and base else 0
    externo_ajeno = bool(externo) and propio_pid is None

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
        "puede": {
            "prender": fase == "apagado" and bool(instalado),
            "apagar": fase in ("arriba", "arrancando") and propio_pid is not None,
            "forzar": fase in ("arriba", "arrancando") and externo_ajeno,
        },
    }


def estado(datos: Path) -> dict:
    datos = Path(datos)
    global _apagando_desde

    with _cerrojo:
        _recolectar()
        propio_pid = _proceso.pid if _vivo(_proceso) else None
        iniciado = _iniciado
        apagando = (_apagando_desde is not None
                    and time.time() - _apagando_desde < ESPERA_APAGADO)

    externo = None if propio_pid else _buscar_externo()
    latido = latidos.latido(DIRECCION, limite=2.0)
    lineas = registro.leer(datos, INSTANCIA, "servidor", LINEAS).get("lineas", [])
    agente_vivo = _agente_vivo()
    instalado = dedicado.instalado(dedicado.raiz_servidor(datos))

    foto = componer(
        latido=latido, propio_pid=propio_pid, externo=externo,
        apagando=apagando, iniciado=iniciado, lineas=lineas,
        agente=agente_vivo, instalado=instalado,
    )

    # si ya no hay nadie, se termino de apagar
    if foto["fase"] == "apagado" and _apagando_desde is not None:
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
def iniciar(datos: Path) -> dict:
    datos = Path(datos)
    global _proceso, _iniciado, _apagando_desde

    with _cerrojo:
        _recolectar()
        tunel = agente(datos)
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
        _externo_cache["cuando"] = 0.0
        return {"ok": True, "accion": "arrancando", "pid": proceso.pid,
                "tunel": tunel}


def detener(datos: Path, forzar: bool = False) -> dict:
    datos = Path(datos)
    global _apagando_desde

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
            return {"ok": True, "accion": "deteniendo", "propio": True}

        externo = _buscar_externo(forzar=True)
        if externo is None:
            if not latidos.latido(DIRECCION, limite=1.2).get("online"):
                return {"ok": True, "accion": "ya-apagado"}
            return {"ok": False, "motivo": "el servidor responde pero no encuentro el proceso"}

        if not forzar:
            return {
                "ok": False,
                "externo": True,
                "pid": externo["pid"],
                "motivo": "prendido fuera del panel: solo puedo detenerlo de golpe",
            }

        if not _matar(externo["pid"]):
            return {"ok": False, "motivo": "no pude terminar el proceso"}
        _externo_cache["cuando"] = 0.0
        _apagando_desde = time.time()
        return {"ok": True, "accion": "deteniendo", "forzado": True}
