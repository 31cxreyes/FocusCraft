"""Desconecta las conexiones VPN activas para que el tunel de playit salga directo.

No cierra aplicaciones de VPN ni detiene sus servicios: WARP se desconecta con
``warp-cli disconnect`` y Proton VPN se desconecta desde su propia ventana con
UI Automation (el boton de conexion de la tarjeta principal). Proton puede
quedar en la bandeja y su servicio sigue corriendo; si la ventana no estaba
abierta, el guion la abre y la vuelve a ocultar en la bandeja al terminar (sin cerrar la app). El reinicio del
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
Add-Type @"
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public class FocusCraftProtonWin {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc p, IntPtr l);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  public static string[] Dump(uint[] pids) {
    var res = new List<string>();
    EnumWindows((h, l) => {
      uint pid; GetWindowThreadProcessId(h, out pid);
      if (Array.IndexOf(pids, pid) < 0) return true;
      var t = new StringBuilder(256); GetWindowText(h, t, 256);
      var c = new StringBuilder(256); GetClassName(h, c, 256);
      RECT r; GetWindowRect(h, out r);
      res.Add(h.ToInt64() + "|" + pid + "|" + (IsWindowVisible(h) ? 1 : 0) + "|" + (r.R - r.L) + "|" + (r.B - r.T) + "|" + t.ToString().Replace("|", "/") + "|" + c.ToString().Replace("|", "/"));
      return true;
    }, IntPtr.Zero);
    return res.ToArray();
  }
}
"@

function Send-Result($obj) {
  $obj | ConvertTo-Json -Compress -Depth 4
}

function Get-ProtonWindows() {
  $ids = @(Get-Process -Name 'ProtonVPN.Client' -ErrorAction SilentlyContinue | ForEach-Object { [uint32]$_.Id })
  $out = @()
  if ($ids.Count -eq 0) { return $out }
  foreach ($line in @([FocusCraftProtonWin]::Dump([uint32[]]$ids))) {
    if (-not $line) { continue }
    $part = $line -split '\|', 7
    if ($part.Count -lt 7) { continue }
    $out += [pscustomobject]@{
      Hwnd = [int64]$part[0]
      Pid = [int]$part[1]
      Visible = ($part[2] -eq '1')
      Width = [int]$part[3]
      Height = [int]$part[4]
      Title = [string]$part[5]
      Class = [string]$part[6]
    }
  }
  return $out
}

function Select-ProtonWindow() {
  $wins = @(Get-ProtonWindows)
  $main = @($wins | Where-Object {
    $_.Class -eq 'WinUIDesktopWin32WindowClass' -and $_.Title -notmatch '\(tray\)' -and
    $_.Width -ge 400 -and $_.Height -ge 300
  } | Sort-Object @{ Expression = { if ($_.Visible) { 0 } else { 1 } } },
                      @{ Expression = { if ($_.Title -eq 'Proton VPN') { 0 } else { 1 } } })
  if ($main.Count -gt 0) { return $main[0] }
  $alt = @($wins | Where-Object { $_.Title -eq 'Proton VPN' -and $_.Width -ge 200 -and $_.Height -ge 200 })
  if ($alt.Count -gt 0) { return $alt[0] }
  return $null
}

function Wait-ProtonWindow([int]$waitMs) {
  $deadline = [DateTime]::UtcNow.AddMilliseconds($waitMs)
  while ($true) {
    $w = Select-ProtonWindow
    if ($w) { return $w }
    if ([DateTime]::UtcNow -ge $deadline) { return $null }
    Start-Sleep -Milliseconds 350
  }
}

function Find-ChildById($root, [string]$id) {
  $condition = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::AutomationIdProperty, $id)
  return $root.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $condition)
}

function Find-ConnectionButton($root) {
  $disc = Find-ChildById $root 'ConnectionCardDisconnectButton'
  if ($disc) { return @{ el = $disc; estado = 'conectado'; id = 'ConnectionCardDisconnectButton' } }
  $conn = Find-ChildById $root 'ConnectionCardConnectButton'
  if ($conn) { return @{ el = $conn; estado = 'desconectado'; id = 'ConnectionCardConnectButton' } }
  try {
    $cond = New-Object System.Windows.Automation.PropertyCondition(
      [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
      [System.Windows.Automation.ControlType]::Button)
    foreach ($b in $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)) {
      $id = [string]$b.Current.AutomationId
      $nm = [string]$b.Current.Name
      if ($id -match '(?i)^ConnectionCard.*Disconnect' -or $nm -match '(?i)^desconect') {
        return @{ el = $b; estado = 'conectado'; id = $id }
      }
      if ($id -match '(?i)^ConnectionCardConnectButton$' -or $nm -match '^(?i)(conectar|connect)$') {
        return @{ el = $b; estado = 'desconectado'; id = $id }
      }
    }
  } catch {}
  return $null
}

function Invoke-Element($element) {
  try {
    $p = $element.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
    $p.Invoke()
    return $true
  } catch {}
  try {
    $p = $element.GetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern)
    $p.Toggle()
    return $true
  } catch {}
  return $false
}

function Test-Desconectado($root) {
  try {
    $disc = Find-ChildById $root 'ConnectionCardDisconnectButton'
    $conn = Find-ChildById $root 'ConnectionCardConnectButton'
    $prot = Find-ChildById $root 'ProtectionTitle'
    $estado = ''
    if ($prot) { $estado = [string]$prot.Current.Name }
    if ($estado -match '(?i)desconect|disconnect|sin protec|not protected|unprotected') { return $true }
    if ($conn -and -not $disc) { return $true }
    if (-not $disc -and $estado -and $estado -notmatch '(?i)proteg|protected|conectad|connected') { return $true }
  } catch {}
  return $false
}

function Wait-Disconnected([IntPtr]$handle, [int]$seconds) {
  $deadline = [DateTime]::UtcNow.AddSeconds($seconds)
  while ($true) {
    Start-Sleep -Milliseconds 450
    try {
      $fresh = [System.Windows.Automation.AutomationElement]::FromHandle($handle)
      if (Test-Desconectado $fresh) { return $true }
    } catch {}
    if ([DateTime]::UtcNow -ge $deadline) { return $false }
  }
}

$procs = @(Get-Process -Name 'ProtonVPN.Client' -ErrorAction SilentlyContinue)
if ($procs.Count -eq 0) {
  Send-Result @{ ok = $true; ausente = $true; ya = $false; abrio = $false; boton = ''; motivo = '' }
  exit 0
}

$win = Wait-ProtonWindow 1200
if (-not $win) { $win = Wait-ProtonWindow 3000 }
if (-not $win) {
  $exe = $null
  try { $exe = ($procs | Where-Object { $_.Path } | Select-Object -First 1).Path } catch {}
  if ($exe) {
    try { Start-Process -FilePath $exe | Out-Null } catch {}
    $win = Wait-ProtonWindow 12000
  }
}
if (-not $win) {
  Send-Result @{ ok = $false; ausente = $false; ya = $false; abrio = $false; boton = ''; motivo = 'no pude abrir la ventana de Proton VPN' }
  exit 0
}

$hwnd = [IntPtr]$win.Hwnd
$opened = -not $win.Visible
try { [void][FocusCraftProtonWin]::ShowWindow($hwnd, 9) } catch {}
try { [void][FocusCraftProtonWin]::SetForegroundWindow($hwnd) } catch {}
Start-Sleep -Milliseconds 900

$root = $null
for ($i = 0; $i -lt 6 -and -not $root; $i++) {
  try { $root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd) } catch { Start-Sleep -Milliseconds 400 }
}
if (-not $root) {
  if ($opened) { try { [void][FocusCraftProtonWin]::ShowWindow($hwnd, 0) } catch {} }
  Send-Result @{ ok = $false; ausente = $false; ya = $false; abrio = $opened; boton = ''; motivo = 'no pude leer la ventana de Proton VPN' }
  exit 0
}

$buttonName = ''
$result = $null
try {
  $button = Find-ConnectionButton $root
  if (-not $button) {
    $result = @{ ok = $false; ausente = $false; ya = $false; abrio = $opened; boton = ''; motivo = 'no encontre el boton de conexion de Proton VPN' }
  } else {
    $buttonName = [string]$button.el.Current.Name
    if ($button.estado -eq 'desconectado') {
      $result = @{ ok = $true; ausente = $false; ya = $true; abrio = $opened; boton = $buttonName; motivo = '' }
    } else {
      $clicked = Invoke-Element $button.el
      if (-not $clicked) {
        $result = @{ ok = $false; ausente = $false; ya = $false; abrio = $opened; boton = $buttonName; motivo = 'no pude pulsar el boton de desconexion de Proton VPN' }
      } else {
        $confirmado = Wait-Disconnected $hwnd 25
        if ($confirmado) {
          $final = ''
          try {
            $nuevo = Find-ConnectionButton ([System.Windows.Automation.AutomationElement]::FromHandle($hwnd))
            if ($nuevo) { $final = [string]$nuevo.el.Current.Name }
          } catch {}
          $result = @{ ok = $true; ausente = $false; ya = $false; abrio = $opened; boton = $final; motivo = '' }
        } else {
          $current = $buttonName
          try {
            $fresh = Find-ConnectionButton ([System.Windows.Automation.AutomationElement]::FromHandle($hwnd))
            if ($fresh) { $current = [string]$fresh.el.Current.Name }
          } catch {}
          $result = @{ ok = $false; ausente = $false; ya = $false; abrio = $opened; boton = $current; motivo = "Proton VPN no confirmo la desconexion (boton: $current)" }
        }
      }
    }
  }
} catch {
  $result = @{ ok = $false; ausente = $false; ya = $false; abrio = $opened; boton = $buttonName; motivo = "error de UI Automation: $($_.Exception.Message)" }
} finally {
  if ($opened) {
    try { [void][FocusCraftProtonWin]::ShowWindow($hwnd, 0) } catch {}
  }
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
        limite=75,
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
