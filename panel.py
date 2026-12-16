"""Panel del servidor: una ventana chica para prender, apagar y mirar el mundo.

    python panel.py                 ventana propia de Edge
    python panel.py --sin-ventana   solo el servidor local, para probar
    python panel.py --puerto 8799

El panel no sabe nada del cliente ni del launcher grande: habla con
``nucleo/control.py``, que es quien tiene el proceso del dedicado.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

from nucleo import control  # noqa: E402
import ventana  # noqa: E402

PANEL = RAIZ / "panel"
DATOS = RAIZ / "datos"
TITULO = "FocusCraft · Servidor"
ANCHO, ALTO = 560, 720
FUENTES = {"Marcellus-Regular.ttf", "Manrope.ttf", "JetBrainsMono.ttf"}


class Manejador(BaseHTTPRequestHandler):
    server_version = "FocusCraftPanel/1.0"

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

    def _cuerpo(self) -> dict:
        largo = int(self.headers.get("Content-Length") or 0)
        if not largo:
            return {}
        try:
            return json.loads(self.rfile.read(largo).decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {}

    def do_GET(self) -> None:  # noqa: N802
        ruta = urlparse(self.path).path
        if ruta == "/api/estado":
            try:
                self._json({"ok": True, **control.estado(DATOS)})
            except Exception as fallo:  # noqa: BLE001
                self._json({"ok": False, "motivo": str(fallo)}, 500)
            return
        if ruta in ("/", "/index.html"):
            self._archivo(PANEL / "index.html")
            return
        if ruta in ("/estilo.css", "/app.js"):
            self._archivo(PANEL / ruta.lstrip("/"))
            return
        if ruta.startswith("/fuentes/"):
            nombre = ruta.rsplit("/", 1)[-1]
            if nombre in FUENTES:
                self._archivo(RAIZ / "ui" / "fuentes" / nombre)
                return
        self._json({"error": "no existe"}, 404)

    def do_POST(self) -> None:  # noqa: N802
        ruta = urlparse(self.path).path
        cuerpo = self._cuerpo()
        if ruta == "/api/iniciar":
            try:
                self._json(control.iniciar(DATOS))
            except Exception as fallo:  # noqa: BLE001
                self._json({"ok": False, "motivo": str(fallo)}, 500)
            return
        if ruta == "/api/agente":
            try:
                self._json(control.agente(DATOS))
            except Exception as fallo:  # noqa: BLE001
                self._json({"ok": False, "motivo": str(fallo)}, 500)
            return
        if ruta == "/api/detener":
            try:
                self._json(control.detener(DATOS, forzar=bool(cuerpo.get("forzar"))))
            except Exception as fallo:  # noqa: BLE001
                self._json({"ok": False, "motivo": str(fallo)}, 500)
            return
        if ruta == "/api/reiniciar":
            try:
                self._json(control.reiniciar(DATOS))
            except Exception as fallo:  # noqa: BLE001
                self._json({"ok": False, "motivo": str(fallo)}, 500)
            return
        if ruta == "/api/vpn-reiniciar":
            try:
                self._json(control.vpn_y_reiniciar(DATOS))
            except Exception as fallo:  # noqa: BLE001
                self._json({"ok": False, "motivo": str(fallo)}, 500)
            return
        self._json({"error": "no existe"}, 404)


def _esperar_ventana() -> bool:
    for _ in range(80):
        for hwnd in ventana.ventanas(TITULO):
            if not ventana._es_edge(hwnd):  # noqa: SLF001
                continue
            ventana.centrar(hwnd, ANCHO, ALTO)
            ventana.pintar(hwnd, False)
            return True
        time.sleep(0.25)
    return False


def main() -> int:
    ap = argparse.ArgumentParser(description="Panel del servidor")
    ap.add_argument("--puerto", type=int, default=0)
    ap.add_argument("--sin-ventana", action="store_true")
    args = ap.parse_args()

    puerto = args.puerto or ventana.puerto_libre(8799)
    servidor = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    servidor.daemon_threads = True
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    url = f"http://127.0.0.1:{puerto}/"
    print(url, flush=True)

    try:
        if args.sin_ventana:
            hilo.join()
            return 0

        perfil = DATOS / "navegador-panel"
        ventana.cerrar_restos(perfil)
        navegador = ventana.edge()
        if navegador is None:
            webbrowser.open(url)
            hilo.join()
            return 0

        proceso = subprocess.Popen([
            str(navegador),
            f"--app={url}",
            f"--window-size={ANCHO},{ALTO}",
            f"--user-data-dir={perfil}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-sync",
            "--disable-extensions",
            "--noerrdialogs",
            "--disable-background-networking",
            "--disable-component-update",
            "--disable-features=msEdgeSyncPromo,msImplicitSignin,msEdgeSidebarV2,Translate",
        ])

        if not _esperar_ventana():
            print("no apareció la ventana del panel")
            proceso.terminate()
            return 1

        import time
        while any(ventana._es_edge(h) for h in ventana.ventanas(TITULO)):  # noqa: SLF001
            time.sleep(1)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        servidor.shutdown()
        servidor.server_close()


if __name__ == "__main__":
    raise SystemExit(main())
