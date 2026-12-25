"""Backend local del panel del servidor.

    python panel.py                 servidor HTTP en un puerto libre
    python panel.py --puerto 8799   puerto fijo
    python panel.py --sin-ventana   compatibilidad (siempre corre sin ventana)

La ventana la abre el launcher Tauri (`escritorio/panel-pc.bat`), que arranca
este proceso y lo mata al cerrarla. El panel no sabe nada del cliente ni del
launcher grande: habla con ``nucleo/control.py``, que es quien tiene el proceso
del dedicado.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parent
if getattr(sys, "frozen", False):
    _meipass = getattr(sys, "_MEIPASS", None)
    if _meipass:
        RAIZ = Path(_meipass)
sys.path.insert(0, str(RAIZ))

from nucleo import control  # noqa: E402
from nucleo.rutas import preparar_datos, raiz_programa  # noqa: E402

RAIZ = raiz_programa()
PANEL = RAIZ / "panel"
DATOS = preparar_datos(RAIZ)
FUENTES = {"Marcellus-Regular.ttf", "Manrope.ttf", "JetBrainsMono.ttf"}
CUERPO_MAX = 1 * 1024 * 1024
LOCALES = {"127.0.0.1", "localhost", "::1"}


class Manejador(BaseHTTPRequestHandler):
    server_version = "NodoPanel/1.0"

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
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except ValueError as fallo:
            raise ValueError("Content-Length inválido") from fallo
        if largo < 0:
            raise ValueError("Content-Length inválido")
        if largo > CUERPO_MAX:
            raise ValueError("el cuerpo pasa de 1 MB")
        if not largo:
            return {}
        crudo = self.rfile.read(largo)
        try:
            datos = json.loads(crudo.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as fallo:
            raise ValueError("cuerpo JSON inválido") from fallo
        if not isinstance(datos, dict):
            raise ValueError("el cuerpo debe ser un objeto JSON")
        return datos

    def _origen_valido(self) -> bool:
        """Evita CSRF desde paginas externas cuando el panel escucha en loopback."""
        origen = (self.headers.get("Origin") or "").strip()
        if not origen:
            return True
        parsed = urlparse(origen)
        host = (parsed.hostname or "").lower()
        return parsed.scheme in ("http", "https") and host in LOCALES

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
        if not self._origen_valido():
            try:
                largo = int(self.headers.get("Content-Length") or 0)
                if 0 < largo <= 65536:
                    self.rfile.read(largo)
            except (TypeError, ValueError, OSError):
                pass
            self._json({"ok": False, "motivo": "origen no permitido"}, 403)
            return
        ruta = urlparse(self.path).path
        try:
            cuerpo = self._cuerpo()
        except ValueError as fallo:
            self._json({"ok": False, "motivo": str(fallo)}, 400)
            return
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
        if ruta == "/api/jugar":
            try:
                self._json(control.jugar(DATOS))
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
                self._json(control.vpn_y_reiniciar(DATOS, cuerpo.get("cual", "ambos")))
            except Exception as fallo:  # noqa: BLE001
                self._json({"ok": False, "motivo": str(fallo)}, 500)
            return
        self._json({"error": "no existe"}, 404)


def main() -> int:
    ap = argparse.ArgumentParser(description="Backend local del panel del servidor")
    ap.add_argument("--puerto", type=int, default=0)
    ap.add_argument("--sin-ventana", action="store_true",
                    help="compatibilidad: el panel siempre corre sin ventana propia")
    ap.add_argument("--puerto-archivo", default="",
                    help="archivo donde escribir el puerto real (para la ventana de escritorio)")
    args = ap.parse_args()

    servidor = ThreadingHTTPServer(("127.0.0.1", args.puerto), Manejador)
    servidor.daemon_threads = True
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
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
    print(f"http://127.0.0.1:{puerto}/", flush=True)

    try:
        hilo.join()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.shutdown()
        servidor.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
