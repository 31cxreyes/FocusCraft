"""Servidor local del launcher: sirve la interfaz y habla con el motor.

    python servidor.py            abre en 127.0.0.1:8765
    python servidor.py --puerto 9000

Escucha solo en loopback: nada de la red local puede tocarlo.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

from nucleo.estado import Procesos, latido
from nucleo.mojang import Version
from nucleo.perfiles import Perfiles

UI = RAIZ / "ui"
DATOS = RAIZ / "datos"

perfiles = Perfiles(DATOS)
procesos = Procesos()
fases: dict[str, dict] = {}
cerrojo = threading.Lock()


# --------------------------------------------------------------------------
# acciones
# --------------------------------------------------------------------------
def _fase(ident: str, texto: str, detalle: str = "") -> None:
    with cerrojo:
        fases[ident] = {"fase": texto, "detalle": detalle}


def _arrancar(ident: str) -> None:
    """Prepara, descarga si falta y lanza. Corre en su propio hilo."""
    try:
        perfil = perfiles.obtener(ident)
        _fase(ident, "preparando", f"{perfil['version']}")

        version = Version.preparar(DATOS, perfil["version"])
        if not (version.carpeta / f"{perfil['version']}.jar").exists():
            _fase(ident, "descargando", "primera vez")

            def aviso(etapa: str, cuantos: int) -> None:
                if etapa in ("librerias", "assets"):
                    _fase(ident, "descargando", f"{etapa} {cuantos}")

            version.instalar(aviso)

        _fase(ident, "arrancando", "")
        juego = perfiles.carpeta(ident)
        proceso = version.lanzar(
            _jugador(),
            juego,
            int(perfil["ram"]),
            int(perfil.get("ancho", 1280)),
            int(perfil.get("alto", 720)),
        )
        procesos.guardar(ident, proceso)
        _fase(ident, "jugando", f"PID {proceso.pid}")
    except Exception as fallo:  # noqa: BLE001
        _fase(ident, "error", f"{type(fallo).__name__}: {fallo}")
        traceback.print_exc()


def _jugador() -> str:
    """Nombre local del jugador. Un solo sitio donde cambiarlo."""
    return "F"


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------
class Manejador(BaseHTTPRequestHandler):
    server_version = "FocusCraft/1.0"

    def log_message(self, formato: str, *args) -> None:  # silencio en consola
        pass

    # ------------------------------------------------------------------ salida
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

    # ------------------------------------------------------------------ rutas
    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        ruta = url.path
        consulta = parse_qs(url.query)

        if ruta == "/api/perfiles":
            self._json({"perfiles": perfiles.lista(), "jugador": _jugador()})
            return

        if ruta == "/api/estado":
            ident = (consulta.get("perfil") or [""])[0]
            estado = {"fases": fases}
            if ident:
                estado["perfil"] = ident
                estado["proceso"] = procesos.estado(ident)
            self._json(estado)
            return

        if ruta == "/api/servidor":
            host = (consulta.get("host") or ["diosesmc.net"])[0]
            puerto = int((consulta.get("puerto") or ["25565"])[0])
            protocolo = int((consulta.get("protocolo") or ["777"])[0])
            self._json(latido(host, puerto, protocolo))
            return

        if ruta in ("/", "/index.html"):
            self._archivo(UI / "index.html")
            return

        # estaticos, sin salir de ui/
        destino = (UI / ruta.lstrip("/")).resolve()
        if UI.resolve() in destino.parents or destino == UI.resolve():
            self._archivo(destino)
        else:
            self._json({"error": "fuera de rango"}, 403)

    def do_POST(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        cuerpo = self._cuerpo()

        try:
            if url.path == "/api/jugar":
                ident = str(cuerpo.get("perfil", ""))
                perfiles.obtener(ident)  # valida
                if procesos.estado(ident).get("corriendo"):
                    self._json({"ok": False, "motivo": "ya esta corriendo"}, 409)
                    return
                _fase(ident, "preparando", "")
                hilo = threading.Thread(target=_arrancar, args=(ident,), daemon=True)
                hilo.start()
                self._json({"ok": True, "perfil": ident})
                return

            if url.path == "/api/matar":
                ident = str(cuerpo.get("perfil", ""))
                self._json({"ok": procesos.matar(ident)})
                return

            if url.path == "/api/perfiles":
                nuevo = perfiles.crear(str(cuerpo.get("nombre", "Perfil")),
                                       str(cuerpo.get("version", "26.3")))
                self._json({"ok": True, "perfil": nuevo})
                return

            if url.path == "/api/ajustar":
                ident = str(cuerpo.get("id", ""))
                cambios = {k: v for k, v in cuerpo.items() if k != "id"}
                self._json({"ok": True, "perfil": perfiles.ajustar(ident, cambios)})
                return

            if url.path == "/api/borrar":
                perfiles.borrar(str(cuerpo.get("id", "")))
                self._json({"ok": True})
                return
        except KeyError as fallo:
            self._json({"ok": False, "motivo": f"perfil desconocido: {fallo}"}, 404)
            return
        except Exception as fallo:  # noqa: BLE001
            self._json({"ok": False, "motivo": f"{type(fallo).__name__}: {fallo}"}, 500)
            return

        self._json({"error": "ruta desconocida"}, 404)


def main() -> int:
    ap = argparse.ArgumentParser(description="Servidor local de FocusCraft")
    ap.add_argument("--puerto", type=int, default=8765)
    args = ap.parse_args()

    UI.mkdir(exist_ok=True)
    servidor = ThreadingHTTPServer(("127.0.0.1", args.puerto), Manejador)
    print(f"FocusCraft en http://127.0.0.1:{args.puerto}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\ncerrando")
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
