"""Abre la interfaz en una ventana propia de Edge, con la barra de titulo
pintada del mismo color que la app para que no se note el marco.

    python ventana.py               1280x760
    python ventana.py --sin-marco   intenta quitar la barra entera

Si Edge no esta, cae al navegador por defecto. El servidor local se apaga
cuando se cierra la ventana.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ANCHO, ALTO = 1280, 760
PAPEL = 0x00ECF0F2   # COLORREF es BGR: #F2F0EC
TINTA = 0x000A0A0A
BORDE = 0x00DCD8D4

DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36
SWP_NOZORDER = 0x0004
SWP_SHOWWINDOW = 0x0040


def puerto_libre(inicio: int = 8765) -> int:
    for puerto in range(inicio, inicio + 40):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", puerto)) != 0:
                return puerto
    raise RuntimeError("no encontre un puerto libre")


def edge() -> Path | None:
    for base in (r"C:\Program Files (x86)\Microsoft\Edge\Application",
                 r"C:\Program Files\Microsoft\Edge\Application"):
        exe = Path(base) / "msedge.exe"
        if exe.exists():
            return exe
    return None


def ventanas(titulo: str) -> list[int]:
    encontradas: list[int] = []
    user32 = ctypes.windll.user32
    prototipo = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def revisar(hwnd, _):
        largo = user32.GetWindowTextLengthW(hwnd)
        if largo < 3:
            return True
        buffer = ctypes.create_unicode_buffer(largo + 1)
        user32.GetWindowTextW(hwnd, buffer, largo + 1)
        if titulo.lower() in buffer.value.lower() and user32.IsWindowVisible(hwnd):
            encontradas.append(hwnd)
        return True

    user32.EnumWindows(prototipo(revisar), 0)
    return encontradas


def _es_edge(hwnd: int) -> bool:
    """True si la ventana pertenece a msedge.exe (y no a otro programa)."""
    user32 = ctypes.windll.user32
    user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return False

    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.restype = wt.HANDLE
    kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
    kernel32.CloseHandle.argtypes = [wt.HANDLE]

    handle = kernel32.OpenProcess(0x1000, False, pid.value)  # QUERY_LIMITED
    if not handle:
        return False
    try:
        buffer = ctypes.create_unicode_buffer(260)
        tamano = wt.DWORD(260)
        if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer,
                                                   ctypes.byref(tamano)):
            return False
        return buffer.value.lower().endswith("msedge.exe")
    finally:
        kernel32.CloseHandle(handle)


def cerrar_restos(perfil: Path) -> None:
    """Cierra cualquier Edge que siga usando el perfil del launcher."""
    if sys.platform != "win32":
        return
    guion = (
        "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
        "Where-Object { $_.CommandLine -and $_.CommandLine.Contains($env:FC_PERFIL) } | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
    )
    entorno = dict(os.environ, FC_PERFIL=str(perfil))
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", guion],
                       capture_output=True, env=entorno, timeout=20,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        pass


def pintar(hwnd: int, sin_marco: bool) -> None:
    dwm = ctypes.windll.dwmapi
    for atributo, color in ((DWMWA_CAPTION_COLOR, PAPEL),
                            (DWMWA_TEXT_COLOR, TINTA),
                            (DWMWA_BORDER_COLOR, BORDE)):
        valor = ctypes.c_int(color)
        dwm.DwmSetWindowAttribute(hwnd, atributo, ctypes.byref(valor), 4)

    if sin_marco:
        estilo = ctypes.windll.user32.GetWindowLongW(hwnd, -16)
        ctypes.windll.user32.SetWindowLongW(hwnd, -16, estilo & ~0x00C00000)  # sin WS_CAPTION


class RECT(ctypes.Structure):
    _fields_ = [("left", wt.LONG), ("top", wt.LONG),
                ("right", wt.LONG), ("bottom", wt.LONG)]


def centrar(hwnd: int, ancho: int, alto: int) -> None:
    """Deja el area de contenido en ancho x alto, descontando el marco."""
    user32 = ctypes.windll.user32
    ventana, cliente = RECT(), RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(ventana))
    user32.GetClientRect(hwnd, ctypes.byref(cliente))

    marco_x = (ventana.right - ventana.left) - (cliente.right - cliente.left)
    marco_y = (ventana.bottom - ventana.top) - (cliente.bottom - cliente.top)
    total_x, total_y = ancho + marco_x, alto + marco_y

    pantalla_w = user32.GetSystemMetrics(0)
    pantalla_h = user32.GetSystemMetrics(1)
    x = max(0, (pantalla_w - total_x) // 2)
    y = max(0, (pantalla_h - total_y) // 2 - 10)
    user32.SetWindowPos(hwnd, 0, x, y, total_x, total_y, SWP_NOZORDER | SWP_SHOWWINDOW)


def main() -> int:
    ap = argparse.ArgumentParser(description="Ventana del launcher")
    ap.add_argument("--ancho", type=int, default=ANCHO)
    ap.add_argument("--alto", type=int, default=ALTO)
    ap.add_argument("--sin-marco", action="store_true")
    args = ap.parse_args()

    perfil_navegador = RAIZ / "datos" / "navegador"
    cerrar_restos(perfil_navegador)

    puerto = puerto_libre()
    servidor = subprocess.Popen(
        [sys.executable, str(RAIZ / "servidor.py"), "--puerto", str(puerto)],
        cwd=str(RAIZ),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )

    # esperar a que el servidor conteste
    for _ in range(80):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", puerto)) == 0:
                break
        time.sleep(0.1)
    else:
        servidor.terminate()
        print("el servidor local no arranco")
        return 1

    url = f"http://127.0.0.1:{puerto}/"
    navegador = edge()
    if navegador is None:
        import webbrowser
        webbrowser.open(url)
        print("abierto en el navegador del sistema")
        return 0

    proceso = subprocess.Popen([
        str(navegador),
        f"--app={url}",
        f"--window-size={args.ancho},{args.alto}",
        f"--user-data-dir={perfil_navegador}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-sync",
        "--disable-extensions",
        "--noerrdialogs",
        "--disable-background-networking",
        "--disable-component-update",
        "--disable-features=msEdgeSyncPromo,msImplicitSignin,msEdgeSidebarV2,Translate",
    ])

    # la ventana tarda un momento en existir y en tener titulo
    visto = False
    for _ in range(80):
        for hwnd in ventanas("FocusCraft"):
            if not _es_edge(hwnd):
                continue
            centrar(hwnd, args.ancho, args.alto)
            pintar(hwnd, args.sin_marco)
            visto = True
        if visto:
            break
        time.sleep(0.25)

    try:
        if not visto:
            print("no aparecio la ventana del launcher")
            return 1

        # la ventana manda, no el proceso lanzador: Edge puede delegar
        user32 = ctypes.windll.user32
        while True:
            if not any(_es_edge(h) for h in ventanas("FocusCraft")):
                break
            time.sleep(1)
    finally:
        servidor.terminate()
        try:
            proceso.terminate()
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
