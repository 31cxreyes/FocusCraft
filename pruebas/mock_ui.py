"""Servidor HTTP de mentira para las capturas visuales.

Sirve la interfaz real (ui/) con respuestas deterministas, sin tocar datos del
launcher ni salir a internet. Solo se usa desde las pruebas de regresion visual.
"""

from __future__ import annotations

import json
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RAIZ = Path(__file__).resolve().parent.parent
UI = RAIZ / "ui"

INSTANCIAS = [
    {
        "id": "vespera", "nombre": "Vespera", "version": "26.3", "mc": "26.3",
        "cargador": "vanilla", "cargador_version": "", "ram": 6144, "java": 25,
        "nota": "Instancia principal", "ancho": 1280, "alto": 720, "shaders": False,
        "destino": {"tipo": "menu", "valor": ""}, "graficos": "",
    },
    {
        "id": "aventura", "nombre": "Aventura con amigos", "version": "1.21.1", "mc": "1.21.1",
        "cargador": "fabric", "cargador_version": "0.16.9", "ram": 8192, "java": 21,
        "nota": "Survival", "ancho": 1280, "alto": 720, "shaders": True,
        "destino": {"tipo": "menu", "valor": ""}, "graficos": "gpu-0",
    },
    {
        "id": "creativo", "nombre": "Creativo", "version": "1.20.1", "mc": "1.20.1",
        "cargador": "forge", "cargador_version": "47.3.0", "ram": 4096, "java": 17,
        "nota": "Construir", "ancho": 1280, "alto": 720, "shaders": False,
        "destino": {"tipo": "menu", "valor": ""}, "graficos": "",
    },
]

MUNDOS = [
    {"nombre": "Mundo principal", "carpeta": "Mundo principal", "version": "26.3",
     "peso_mb": 148, "jugado": "hoy", "modo": "survival", "roto": False},
    {"nombre": "Islas de prueba", "carpeta": "Islas de prueba", "version": "26.3",
     "peso_mb": 32, "jugado": "ayer", "modo": "creativo", "roto": False},
    {"nombre": "Mundo viejo", "carpeta": "Mundo viejo", "version": "1.20.1",
     "peso_mb": 611, "jugado": "hace 2 meses", "modo": "survival", "roto": True},
]

SERVIDORES = [
    {"nombre": "DiosesMC", "ip": "mc.diosesmc.net"},
    {"nombre": "Amigos", "ip": "192.168.0.42:25565"},
]

MODS = [
    {"titulo": "Sodium", "archivo": "sodium-fabric-0.6.13.jar", "version": "0.6.13", "activo": True},
    {"titulo": "Iris Shaders", "archivo": "iris-fabric-1.8.8.jar", "version": "1.8.8", "activo": False},
]

MODS_BUSCAR = [
    {"slug": "lithium", "titulo": "Lithium", "autor": "CaffeineMC", "descargas": 92000000,
     "descripcion": "Optimiza la logica del juego sin cambiar su comportamiento."},
    {"slug": "ferrite-core", "titulo": "FerriteCore", "autor": "malte0811", "descargas": 41000000,
     "descripcion": "Reduce el uso de memoria de la instancia."},
]

LOGLINEAS = [
    "[22:10:01] [main/INFO] [Vespera]: cargando instancia Vespera 26.3",
    "[22:10:02] [main/INFO] [Vespera]: Java 25 detectado en C:/Program Files/Eclipse Adoptium",
    "[22:10:03] [main/WARN] [Minecraft]: libreria legacy encontrada, usando compatibilidad",
    "[22:10:04] [Render thread/INFO] [Minecraft]: OpenGL 4.6 listo, GPU dedicada",
    "[22:10:05] [Render thread/INFO] [Minecraft]: cargando 0 mods",
    "[22:10:06] [main/ERROR] [Vespera]: ejemplo de linea de error para revisar el estilo del registro",
    "[22:10:07] [main/INFO] [Minecraft]: mundo listo, esperando al jugador",
]

CANCIONES = [
    {"id": "demo1", "titulo": "Brasas de medianoche", "canal": "Vespera Sessions", "duracion": 213, "miniatura": ""},
    {"id": "demo2", "titulo": "Cristal y polvo", "canal": "Aurora Boreal", "duracion": 187, "miniatura": ""},
    {"id": "demo3", "titulo": "Un titulo bastante largo para probar como se corta en la lista", "canal": "Colectivo Norte", "duracion": 264, "miniatura": ""},
]

VERSIONES = [
    {"id": "26.3", "fecha": "2026-12-01", "java": 25},
    {"id": "1.21.11", "fecha": "2026-10-12", "java": 21},
    {"id": "1.21.1", "fecha": "2024-08-08", "java": 21},
    {"id": "1.20.1", "fecha": "2023-06-12", "java": 17},
]


class MockHandler(BaseHTTPRequestHandler):
    server_version = "VesperaMock/1.0"

    def log_message(self, formato, *args):  # silencio en pruebas
        return

    def _json(self, datos, codigo=200):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _archivo(self, ruta: Path):
        if not ruta.is_file():
            self.send_error(404)
            return
        tipo = mimetypes.guess_type(str(ruta))[0] or "application/octet-stream"
        if ruta.suffix == ".ttf":
            tipo = "font/ttf"
        datos = ruta.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        url = urlparse(self.path)
        ruta = url.path
        q = parse_qs(url.query)

        if ruta in ("/", "/index.html"):
            return self._archivo(UI / "index.html")
        if ruta == "/estilo.css":
            return self._archivo(UI / "estilo.css")
        if ruta.startswith("/js/") and ruta.endswith(".js") and "/" not in ruta[4:]:
            return self._archivo(UI / "js" / ruta[4:])
        if ruta == "/favicon.png":
            return self._archivo(UI / "favicon.png")
        if ruta == "/logo.svg":
            return self._archivo(UI / "logo.svg")
        if ruta.startswith("/fuentes/"):
            return self._archivo(UI / "fuentes" / ruta.split("/", 2)[2])

        if ruta == "/api/inicio":
            return self._json({
                "ajustes": {
                    "jugador": "Vespera", "modo": "experto", "cuenta": "offline",
                    "ultima": "vespera", "oscurecer_fondo": 0, "cristal": True,
                },
                "instancias": INSTANCIAS,
                "java": [
                    {"mayor": 25, "origen": "sistema", "ruta": "C:/Java/25"},
                    {"mayor": 21, "origen": "sistema", "ruta": "C:/Java/21"},
                ],
                "cuenta": {"estado": "fuera", "configurada": True},
                "fondo": None,
                "configurado": True,
                "dev": False,
            })
        if ruta == "/api/estado":
            return self._json({"fases": {}, "proceso": {}})
        if ruta == "/api/mundos":
            return self._json({"mundos": MUNDOS})
        if ruta == "/api/servidores":
            return self._json({"servidores": SERVIDORES})
        if ruta == "/api/servidor":
            return self._json({"online": True, "ms": 42, "jugadores": 3, "maximo": 20})
        if ruta == "/api/servidor/modo":
            return self._json({"modo": "libre"})
        if ruta == "/api/servidor/nombre-libre":
            return self._json({"nombre": "Vespera"})
        if ruta == "/api/mods":
            return self._json({"ok": True, "mods": MODS, "mc": "26.3", "cargador": "fabric", "fase": {}})
        if ruta == "/api/mods/buscar":
            return self._json({"resultados": MODS_BUSCAR})
        if ruta == "/api/log":
            return self._json({"ok": True, "lineas": LOGLINEAS, "resumen": "juego · 7 lineas"})
        if ruta == "/api/musica/listas":
            return self._json({
                "ok": True,
                "favoritos": CANCIONES[:2],
                "listas": [
                    {"nombre": "Para lluvia", "canciones": CANCIONES[:2]},
                    {"nombre": "Focus", "canciones": CANCIONES[1:3]},
                ],
            })
        if ruta == "/api/musica/buscar":
            return self._json({"ok": True, "canciones": CANCIONES})
        if ruta == "/api/gpu":
            return self._json({
                "ok": True, "preferido": "gpu-0",
                "gpus": [{"id": "gpu-0", "nombre": "NVIDIA GeForce RTX 4070", "vram_gb": 12, "tipo": "dedicada"}],
                "resumen": "1 gráfica dedicada detectada",
            })
        if ruta == "/api/versiones":
            return self._json({"versiones": VERSIONES})
        if ruta == "/api/cargadores":
            return self._json({"cargadores": [
                {"id": "vanilla", "nombre": "Vanilla", "version": ""},
                {"id": "fabric", "nombre": "Fabric", "version": "0.16.9"},
                {"id": "forge", "nombre": "Forge", "version": "47.3.0"},
            ]})
        if ruta == "/api/java":
            return self._json({"java": [{"mayor": 25, "origen": "sistema", "ruta": "C:/Java/25"}]})
        if ruta == "/api/cuenta":
            return self._json({"estado": "fuera", "configurada": True})
        if ruta == "/api/fondo/archivo":
            self.send_error(404)
            return
        if ruta == "/api/spotify/resolver":
            return self._json({"ok": False, "motivo": "sin conexion en modo de prueba"})
        if ruta == "/api/actualizacion":
            return self._json({
                "disponible": True, "comprobado": True, "actual": "0.1.0",
                "ultima": "0.2.0", "tag": "v0.2.0", "nombre": "Vespera 0.2.0",
                "publicado": "2026-12-26T12:00:00Z",
                "notas": "## Novedades\n\n- Actualizador integrado con verificacion SHA-256.\n- Mejoras del asistente y del reproductor.\n- Correccion de estilos en el registro.",
                "pagina": "https://github.com/31cxreyes/Vespera/releases/tag/v0.2.0",
                "instalador": {
                    "nombre": "Vespera_0.2.0_x64-setup.exe",
                    "url": "https://example.invalid/Vespera_0.2.0_x64-setup.exe",
                    "tamano": 13000000,
                    "sha256": "a" * 64,
                },
                "verificable": True,
            })
        return self._json({"ok": True})

    def do_POST(self):
        largo = int(self.headers.get("Content-Length") or 0)
        if largo:
            self.rfile.read(largo)
        ruta = urlparse(self.path).path
        if ruta == "/api/ajustes":
            return self._json({"ok": True, "ajustes": {
                "jugador": "Vespera", "modo": "experto", "cuenta": "offline",
                "ultima": "vespera", "oscurecer_fondo": 0, "cristal": True,
            }})
        if ruta == "/api/musica/listas":
            return self._json({"ok": True, "favoritos": CANCIONES[:2], "listas": []})
        if ruta == "/api/actualizacion/descargar":
            return self._json({
                "ok": True, "archivo": "Vespera_0.2.0_x64-setup.exe",
                "bytes": 13000000, "sha256": "a" * 64, "version": "0.2.0",
            })
        return self._json({"ok": True})


def iniciar(host: str = "127.0.0.1", puerto: int = 0) -> tuple[ThreadingHTTPServer, str]:
    servidor = ThreadingHTTPServer((host, puerto), MockHandler)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    url = f"http://{host}:{servidor.server_address[1]}"
    return servidor, url


if __name__ == "__main__":
    import sys
    srv, direccion = iniciar(puerto=int(sys.argv[1]) if len(sys.argv) > 1 else 8811)
    print(direccion, flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()
