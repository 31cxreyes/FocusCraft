"""Apaga los VPN de esta PC para que el tunel de playit salga directo.

WARP en modo proxy deja escuchando 127.0.0.1:40000; si se desconecta a mitad de
camino, los procesos que heredaron ese proxy se quedan colgados. Proton VPN
levanta su servicio al iniciar Windows. Antes de reiniciar el servidor se
desconectan y bajan los dos, primero sin pedir permisos y, si hace falta, con
un solo pedido de administrador (UAC) para los servicios que corren como
LocalSystem.
"""

from __future__ import annotations

import base64
import os
import subprocess
import time
from pathlib import Path

from .entorno import creacion_sin_ventana, powershell

CREACION = creacion_sin_ventana()
PROGRAMAS = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
WARP_CLI = PROGRAMAS / "Cloudflare" / "Cloudflare WARP" / "warp-cli.exe"

# Servicios que pueden estar prendidos aunque el cliente no este abierto.
SERVICIOS = (
    "CloudflareWARP",
    "ProtonVPN Service",
    "ProtonVPN WireGuard",
    "ProtonVPN Update Service",
    "WireGuardTunnel$ProtonVPN",
    "Tailscale",
    "ZeroTierOneService",
    "Mullvad VPN service",
    "NordVPN Service",
)

# Clientes y ayudantes que corren con el usuario: se cierran sin UAC.
PROCESOS = (
    "ProtonVPN.Client.exe",
    "ProtonVPN.Launcher.exe",
    "ProtonVPN.NrptWatchdog.exe",
    "Cloudflare WARP.exe",
    "Mullvad VPN.exe",
    "NordVPN.exe",
    "TunnelBear.exe",
    "OpenVPN GUI.exe",
    "openvpn-gui.exe",
    "vpnui.exe",
    "Tailscale.exe",
)


def _correr(orden: list, limite: float = 15) -> tuple[int, str]:
    try:
        resultado = subprocess.run(
            [str(parte) for parte in orden],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=limite, creationflags=CREACION,
        )
    except (OSError, subprocess.SubprocessError) as fallo:
        return -1, str(fallo)
    texto = "\n".join(parte for parte in (resultado.stdout, resultado.stderr) if parte)
    return resultado.returncode, texto.strip()


def _warp_cli() -> Path | None:
    return WARP_CLI if WARP_CLI.is_file() else None


def _estado_servicio(nombre: str) -> str:
    """'corriendo', 'parando', 'detenido' o 'ausente' segun sc query."""
    codigo, texto = _correr(["sc.exe", "query", nombre], limite=6)
    if codigo != 0:
        return "ausente"
    mayus = texto.upper()
    if "STOP_PENDING" in mayus:
        return "parando"
    if "RUNNING" in mayus or "START_PENDING" in mayus or "CONTINUE_PENDING" in mayus:
        return "corriendo"
    return "detenido"


def _parar_servicio(nombre: str, espera: float = 6.0) -> bool:
    """Intenta detener el servicio sin pedir permisos. True si quedo detenido."""
    if _estado_servicio(nombre) in ("ausente", "detenido"):
        return True
    _correr(["sc.exe", "stop", nombre], limite=10)
    fin = time.time() + espera
    while time.time() < fin:
        if _estado_servicio(nombre) in ("ausente", "detenido"):
            return True
        time.sleep(0.4)
    return False


def _elevar(servicios: list[str], procesos: list[str]) -> bool:
    """Un solo pedido de administrador (UAC) para bajar servicios pendientes."""
    def lista(valores: list[str]) -> str:
        return ", ".join("'" + valor.replace("'", "''") + "'" for valor in valores)

    nombres = [Path(proceso).stem for proceso in procesos]
    guion = (
        "$ErrorActionPreference = 'SilentlyContinue'\n"
        f"foreach ($s in @({lista(servicios)})) {{ Stop-Service -Name $s -Force }}\n"
        f"foreach ($p in @({lista(nombres)})) "
        "{ Get-Process -Name $p -ErrorAction SilentlyContinue | Stop-Process -Force }\n"
    )
    codificado = base64.b64encode(guion.encode("utf-16-le")).decode("ascii")
    comando = (
        "Start-Process -FilePath 'powershell.exe' -Verb RunAs -Wait -WindowStyle Hidden "
        "-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass',"
        f"'-EncodedCommand','{codificado}'"
    )
    codigo, _ = _correr(
        [powershell(), "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", comando],
        limite=120,
    )
    return codigo == 0


def apagar(servicios: list[str] | None = None,
           procesos: list[str] | None = None) -> dict:
    """Desconecta los VPN y devuelve que se hizo y que quedo pendiente."""
    servicios = list(SERVICIOS if servicios is None else servicios)
    procesos = list(PROCESOS if procesos is None else procesos)
    hechos: list[str] = []
    fallos: list[str] = []

    cli = _warp_cli()
    if cli is not None:
        codigo, _ = _correr([cli, "disconnect"], limite=15)
        if codigo == 0:
            hechos.append("WARP desconectado")

    cerrados = [
        nombre for nombre in procesos
        if _correr(["taskkill", "/IM", nombre, "/T", "/F"], limite=8)[0] == 0
    ]
    if cerrados:
        hechos.append("cerré " + ", ".join(cerrados))

    activos = [
        nombre for nombre in servicios
        if _estado_servicio(nombre) in ("corriendo", "parando")
    ]
    pendientes: list[str] = []
    detenidos: list[str] = []
    for nombre in activos:
        if _parar_servicio(nombre):
            detenidos.append(nombre)
        else:
            pendientes.append(nombre)

    if pendientes:
        _elevar(pendientes, procesos)
        for nombre in pendientes:
            if _estado_servicio(nombre) in ("ausente", "detenido"):
                detenidos.append(nombre)
            else:
                fallos.append(f"no pude detener {nombre}")

    if detenidos:
        hechos.append("detuve " + ", ".join(detenidos))

    return {"ok": not fallos, "hechos": hechos, "fallos": fallos}
