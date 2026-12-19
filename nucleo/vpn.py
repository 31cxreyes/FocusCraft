"""Desconecta las conexiones VPN activas para que el tunel de playit salga directo.

No cierra aplicaciones de VPN ni detiene sus servicios: WARP se desconecta con
``warp-cli disconnect`` y Proton VPN se desconecta desde su propia ventana con
UI Automation (el boton de conexion de la tarjeta principal). Proton puede
quedar en la bandeja y su servicio sigue corriendo; si la ventana no estaba
abierta, el guion la abre y la vuelve a cerrar al terminar. El reinicio del
servidor y de playitd que hace el panel despues es lo que renueva los sockets.
"""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
from pathlib import Path

from .entorno import creacion_sin_ventana, powershell

CREACION = creacion_sin_ventana()
PROGRAMAS = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
WARP_CLI = PROGRAMAS / "Cloudflare" / "Cloudflare WARP" / "warp-cli.exe"

# Guion PowerShell (UI Automation) que desconecta Proton VPN sin tocar el
# proceso ni el servicio. Devuelve una linea JSON con el resultado.
GUION_PROTON = r"""
$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

function Send-Result($obj) {
  $obj | ConvertTo-Json -Compress -Depth 4
}

function Find-ProtonWindow([int]$processId, [int]$waitMs) {
  $condition = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ProcessIdProperty, $processId)
  $deadline = [DateTime]::UtcNow.AddMilliseconds($waitMs)
  while ($true) {
    $windows = [System.Windows.Automation.AutomationElement]::RootElement.FindAll(
      [System.Windows.Automation.TreeScope]::Children, $condition)
    foreach ($window in $windows) {
      $name = [string]$window.Current.Name
      $class = [string]$window.Current.ClassName
      if ($name -eq 'Proton VPN' -or $class -eq 'WinUIDesktopWin32WindowClass') {
        return $window
      }
    }
    if ([DateTime]::UtcNow -ge $deadline) { return $null }
    Start-Sleep -Milliseconds 350
  }
}

function Find-ChildById($root, [string]$id) {
  $condition = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::AutomationIdProperty, $id)
  return $root.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $condition)
}

function Invoke-Button($element) {
  $pattern = $element.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
  $pattern.Invoke()
}

function Close-ProtonWindow($window) {
  try {
    $close = Find-ChildById $window 'Close'
    if ($close) { Invoke-Button $close; return }
  } catch {}
  try {
    $pattern = $window.GetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern)
    $pattern.Close()
  } catch {}
}

$processes = @(Get-Process -Name 'ProtonVPN.Client' -ErrorAction SilentlyContinue)
if ($processes.Count -eq 0) {
  Send-Result @{ ok = $true; ausente = $true; ya = $false; abrio = $false; boton = ''; motivo = '' }
  exit 0
}
$process = $processes | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $process) { $process = $processes[0] }

$opened = $false
$window = Find-ProtonWindow $process.Id 1200
if (-not $window) {
  try { $exe = $process.Path } catch { $exe = $null }
  if (-not $exe) {
    Send-Result @{ ok = $false; ausente = $false; ya = $false; abrio = $false; boton = ''; motivo = 'no encontre el ejecutable de Proton VPN' }
    exit 0
  }
  Start-Process -FilePath $exe | Out-Null
  $opened = $true
  $window = Find-ProtonWindow $process.Id 12000
  if (-not $window) {
    $again = @(Get-Process -Name 'ProtonVPN.Client' -ErrorAction SilentlyContinue) |
      Where-Object { $_.Id -ne $process.Id -and $_.MainWindowHandle -ne 0 } | Select-Object -First 1
    if ($again) { $window = Find-ProtonWindow $again.Id 4000 }
  }
}
if (-not $window) {
  Send-Result @{ ok = $false; ausente = $false; ya = $false; abrio = $opened; boton = ''; motivo = 'no pude abrir la ventana de Proton VPN' }
  exit 0
}

$buttonName = ''
$result = $null
try {
  $button = Find-ChildById $window 'ConnectionCardConnectButton'
  if (-not $button) {
    $result = @{ ok = $false; ausente = $false; ya = $false; abrio = $opened; boton = ''; motivo = 'no encontre el boton de conexion de Proton VPN' }
  } else {
    $buttonName = [string]$button.Current.Name
    if ($buttonName -in @('Conectar', 'Connect')) {
      $result = @{ ok = $true; ausente = $false; ya = $true; abrio = $opened; boton = $buttonName; motivo = '' }
    } else {
      Invoke-Button $button
      $deadline = [DateTime]::UtcNow.AddSeconds(15)
      $current = $buttonName
      $done = $false
      while ([DateTime]::UtcNow -lt $deadline) {
        Start-Sleep -Milliseconds 400
        try {
          $fresh = Find-ChildById $window 'ConnectionCardConnectButton'
          if (-not $fresh) { continue }
          $current = [string]$fresh.Current.Name
          if ($current -in @('Conectar', 'Connect')) {
            $result = @{ ok = $true; ausente = $false; ya = $false; abrio = $opened; boton = $current; motivo = '' }
            $done = $true
            break
          }
        } catch { break }
      }
      if (-not $done) {
        $result = @{ ok = $false; ausente = $false; ya = $false; abrio = $opened; boton = $current; motivo = "Proton VPN no confirmo la desconexion (boton: $current)" }
      }
    }
  }
} catch {
  $result = @{ ok = $false; ausente = $false; ya = $false; abrio = $opened; boton = $buttonName; motivo = "error de UI Automation: $($_.Exception.Message)" }
} finally {
  if ($opened) { Close-ProtonWindow $window }
}
Send-Result $result
"""


def _correr(orden: list, limite: float = 15) -> tuple[int, str]:
    try:
        resultado = subprocess.run(
            [str(parte) for parte in orden],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=limite, creationflags=CREACION, env=_entorno_limpio(),
        )
    except (OSError, subprocess.SubprocessError) as fallo:
        return -1, str(fallo)
    texto = "\n".join(parte for parte in (resultado.stdout, resultado.stderr) if parte)
    return resultado.returncode, texto.strip()


def _entorno_limpio() -> dict[str, str]:
    """Quita proxies heredados para que warp-cli no hable por el proxy muerto."""
    origen = dict(os.environ)
    return {
        clave: valor
        for clave, valor in origen.items()
        if "PROXY" not in clave.upper()
    }


def _warp_cli() -> Path | None:
    return WARP_CLI if WARP_CLI.is_file() else None


def _desconectar_warp() -> tuple[list[str], list[str]]:
    """Desconecta WARP con warp-cli si esta instalado y conectado."""
    cli = _warp_cli()
    if cli is None:
        return [], []
    codigo, texto = _correr([cli, "status"], limite=10)
    if codigo != 0:
        return [], []
    if re.search(r"(?i)disconnected|desconectad", texto):
        return [], []
    codigo, texto = _correr([cli, "disconnect"], limite=15)
    if codigo == 0:
        return ["WARP desconectado"], []
    lineas = [linea.strip() for linea in (texto or "").splitlines() if linea.strip()]
    detalle = lineas[-1][:120] if lineas else f"codigo {codigo}"
    return [], [f"no pude desconectar WARP ({detalle})"]


def _interpretar_proton(datos: dict) -> tuple[list[str], list[str]]:
    """Traduce el JSON del guion de Proton a hechos y fallos del panel."""
    if datos.get("ausente"):
        return [], []
    if datos.get("ok"):
        if datos.get("ya"):
            return [], []
        return ["Proton VPN desconectado"], []
    motivo = str(datos.get("motivo") or "no pude desconectar Proton VPN")
    return [], [motivo]


def _desconectar_proton() -> tuple[list[str], list[str]]:
    """Desconecta Proton VPN desde su ventana (UIA) sin cerrar la aplicacion."""
    if os.name != "nt":
        return [], []
    codificado = base64.b64encode(GUION_PROTON.encode("utf-16-le")).decode("ascii")
    codigo, texto = _correr(
        [powershell(), "-NoProfile", "-NonInteractive", "-STA",
         "-ExecutionPolicy", "Bypass", "-EncodedCommand", codificado],
        limite=60,
    )
    datos = None
    for linea in reversed((texto or "").splitlines()):
        linea = linea.strip()
        if linea.startswith("{") and linea.endswith("}"):
            try:
                datos = json.loads(linea)
            except ValueError:
                continue
            break
    if not isinstance(datos, dict):
        lineas = [linea.strip() for linea in (texto or "").splitlines() if linea.strip()]
        detalle = lineas[-1][:120] if lineas else f"codigo {codigo}"
        return [], [f"no pude consultar Proton VPN ({detalle})"]
    return _interpretar_proton(datos)


def normalizar_cual(cual: str | None) -> str | None:
    """Devuelve 'proton', 'cloudflare' o 'ambos'; None si la opcion no existe."""
    texto = " ".join(str(cual if cual not in (None, "") else "ambos").strip().lower().split())
    if texto in ("proton", "protonvpn", "proton vpn"):
        return "proton"
    if texto in ("cloudflare", "cloudflare warp", "warp"):
        return "cloudflare"
    if texto in ("ambos", "ambas", "ambos vpn", "las dos", "both", "todo", "todos"):
        return "ambos"
    return None


def apagar(cual: str = "ambos") -> dict:
    """Desconecta las VPN elegidas ('proton', 'cloudflare' o 'ambos')."""
    objetivo = normalizar_cual(cual)
    if objetivo is None:
        fallo = f"opción de VPN no válida: {cual}"
        return {"ok": False, "cual": str(cual), "hechos": [], "fallos": [fallo]}
    partes: list[tuple[list[str], list[str]]] = []
    if objetivo in ("cloudflare", "ambos"):
        partes.append(_desconectar_warp())
    if objetivo in ("proton", "ambos"):
        partes.append(_desconectar_proton())
    hechos: list[str] = []
    fallos: list[str] = []
    for parte_hechos, parte_fallos in partes:
        hechos.extend(parte_hechos)
        fallos.extend(parte_fallos)
    return {"ok": not fallos, "cual": objetivo, "hechos": hechos, "fallos": fallos}
