"""Instancias: cada una es un Minecraft aparte.

Una instancia sabe su version, su RAM, su carpeta y a donde entra al pulsar
Jugar: al menu, directo a un mundo o directo a un servidor.

El archivo vive en datos/instancias.json. Si existe el viejo perfiles.json, se
migra una sola vez y no se vuelve a mirar.
"""

from __future__ import annotations

import json
import re
import shutil
import time
from pathlib import Path

from . import servidores

RAM_MIN, RAM_MAX = 1024, 32768
MENU, MUNDO, SERVIDOR = "menu", "mundo", "servidor"


def _limpio(texto: str, limite: int = 40) -> str:
    return re.sub(r"[^\w \-.]", "", texto or "")[:limite].strip()


def _identificador(nombre: str, ocupados) -> str:
    base = _limpio(nombre, 20).lower().replace(" ", "-") or "instancia"
    ident, numero = base, 2
    while ident in ocupados:
        ident = f"{base}-{numero}"
        numero += 1
    return ident


class Instancias:
    def __init__(self, datos: Path):
        self.datos = Path(datos)
        self.ruta = self.datos / "instancias.json"
        self.contenido = {"ajustes": {}, "instancias": {}}
        self._cargar()

    # ------------------------------------------------------------------ disco
    def _cargar(self) -> None:
        if self.ruta.exists():
            try:
                self.contenido = json.loads(self.ruta.read_text(encoding="utf-8"))
                self.contenido.setdefault("ajustes", {})
                self.contenido.setdefault("instancias", {})
                self.contenido["ajustes"].setdefault("cuenta", "offline")
                self._reparar_destinos()
                return
            except (json.JSONDecodeError, OSError):
                pass

        self._migrar_perfiles()
        self._guardar()

    def _migrar_perfiles(self) -> None:
        viejo = self.datos / "perfiles.json"
        if not viejo.exists():
            self.contenido["instancias"] = {
                "diosesmc": {
                    "nombre": "DiosesMC",
                    "version": "26.3",
                    "ram": 6144,
                    "ancho": 1280,
                    "alto": 720,
                    "creada": int(time.time()),
                    "destino": {"tipo": SERVIDOR, "valor": "mc.diosesmc.net:25565"},
                    "nota": "Servidor de Vegetta y Willyrex",
                }
            }
            self.contenido["ajustes"] = {"jugador": "Jugador", "ultima": "diosesmc"}
            return

        try:
            viejos = json.loads(viejo.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return

        for ident, perfil in viejos.items():
            self.contenido["instancias"][ident] = {
                "nombre": perfil.get("nombre", ident.title()),
                "version": perfil.get("version", "26.3"),
                "ram": perfil.get("ram", 6144),
                "ancho": perfil.get("ancho", 1280),
                "alto": perfil.get("alto", 720),
                "creada": int(time.time()),
                "destino": (
                    {"tipo": SERVIDOR,
                     "valor": f"{perfil['servidor']}:{perfil.get('puerto', 25565)}"}
                    if perfil.get("servidor")
                    else {"tipo": MENU, "valor": ""}
                ),
                "nota": perfil.get("nota", ""),
            }
            if perfil.get("servidor") == "diosesmc.net":
                self.contenido["instancias"][ident]["destino"]["valor"] = "mc.diosesmc.net:25565"

        self.contenido["ajustes"] = {
            "jugador": "Jugador",
            "ultima": next(iter(self.contenido["instancias"]), ""),
        }

    def _reparar_destinos(self) -> None:
        """Arregla destinos de servidor guardados por versiones anteriores.

        El limpiador de nombres quitaba los dos puntos, y un destino como
        'mc.ejemplo.net:25565' quedaba como 'mc.ejemplo.net25565' (host
        inexistente). Aqui se vuelve a dejar 'host:puerto'.
        """
        cambios = False
        for instancia in self.contenido.get("instancias", {}).values():
            if not isinstance(instancia, dict):
                continue
            destino = instancia.get("destino")
            if not isinstance(destino, dict) or destino.get("tipo") != SERVIDOR:
                continue
            valor = str(destino.get("valor", ""))
            try:
                limpio = servidores.normalizar(valor)
            except ValueError:
                continue
            if limpio != valor:
                destino["valor"] = limpio
                cambios = True
        if cambios:
            self._guardar()

    def _guardar(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.ruta.with_suffix(".json.tmp")
        temporal.write_text(json.dumps(self.contenido, indent=2, ensure_ascii=False),
                            encoding="utf-8")
        temporal.replace(self.ruta)

    # ------------------------------------------------------------------ ajustes
    @property
    def ajustes(self) -> dict:
        return self.contenido["ajustes"]

    def cambiar_ajustes(self, cambios: dict) -> dict:
        if "jugador" in cambios and _limpio(str(cambios["jugador"]), 16):
            self.ajustes["jugador"] = _limpio(str(cambios["jugador"]), 16)
        if "cuenta" in cambios and str(cambios["cuenta"]) in ("offline", "microsoft"):
            self.ajustes["cuenta"] = str(cambios["cuenta"])
        if "fondo" in cambios:
            self.poner_fondo(cambios["fondo"])
        self._guardar()
        return self.ajustes

    def poner_fondo(self, fondo) -> None:
        """Guarda el fondo elegido, o lo saca si viene vacío."""
        if not isinstance(fondo, dict) or not fondo.get("archivo"):
            self.ajustes.pop("fondo", None)
            return
        self.ajustes["fondo"] = {
            "archivo": _limpio(str(fondo.get("archivo")), 80),
            "nombre": str(fondo.get("nombre") or fondo.get("archivo"))[:120],
            "tipo": str(fondo.get("tipo") or "")[:10],
        }

    # ------------------------------------------------------------------ lectura
    def lista(self) -> list[dict]:
        salida = []
        for ident, instancia in self.contenido["instancias"].items():
            salida.append(self._completar(ident, instancia))
        salida.sort(key=lambda i: i["nombre"].lower())
        return salida

    def obtener(self, ident: str) -> dict:
        if ident not in self.contenido["instancias"]:
            raise KeyError(ident)
        return self._completar(ident, self.contenido["instancias"][ident])

    def _completar(self, ident: str, instancia: dict) -> dict:
        item = dict(instancia)
        item["id"] = ident
        item["carpeta"] = str(self.juego(ident))
        item["mundos"] = str(self.juego(ident) / "saves")
        item.setdefault("destino", {"tipo": MENU, "valor": ""})
        item.setdefault("shaders", False)
        item.setdefault("graficos", "")
        return item

    # ------------------------------------------------------------------ carpetas
    def juego(self, ident: str) -> Path:
        destino = self.datos / "instancias" / _limpio(ident, 24) / "juego"
        destino.mkdir(parents=True, exist_ok=True)
        return destino

    def mundos(self, ident: str) -> Path:
        destino = self.juego(ident) / "saves"
        destino.mkdir(parents=True, exist_ok=True)
        return destino

    # ------------------------------------------------------------------ cambios
    def crear(self, nombre: str, version: str) -> dict:
        ident = _identificador(nombre, self.contenido["instancias"])
        self.contenido["instancias"][ident] = {
            "nombre": _limpio(nombre) or "Instancia",
            "version": _limpio(version, 40) or "26.3",
            "ram": 6144,
            "ancho": 1280,
            "alto": 720,
            "creada": int(time.time()),
            "destino": {"tipo": MENU, "valor": ""},
            "nota": "",
        }
        self.ajustes["ultima"] = ident
        self._guardar()
        self.juego(ident)
        return self.obtener(ident)

    def ajustar(self, ident: str, cambios: dict) -> dict:
        instancia = self.contenido["instancias"].get(ident)
        if instancia is None:
            raise KeyError(ident)

        if "nombre" in cambios and _limpio(str(cambios["nombre"])):
            instancia["nombre"] = _limpio(str(cambios["nombre"]))
        if "version" in cambios and _limpio(str(cambios["version"]), 40):
            instancia["version"] = _limpio(str(cambios["version"]), 40)
        if "ram" in cambios:
            try:
                instancia["ram"] = max(RAM_MIN, min(RAM_MAX, int(cambios["ram"])))
            except (TypeError, ValueError):
                pass
        if "destino" in cambios and isinstance(cambios["destino"], dict):
            tipo = str(cambios["destino"].get("tipo", MENU))
            if tipo in (MENU, MUNDO, SERVIDOR):
                valor = str(cambios["destino"].get("valor", "")).strip()
                # el valor de un servidor lleva ':' y _limpio lo borraria
                valor = servidores.normalizar(valor) if tipo == SERVIDOR and valor else _limpio(valor, 80)
                instancia["destino"] = {"tipo": tipo, "valor": valor}
        if "nota" in cambios:
            instancia["nota"] = str(cambios["nota"])[:120]
        if "shaders" in cambios:
            instancia["shaders"] = bool(cambios["shaders"])
        if "graficos" in cambios:
            instancia["graficos"] = _limpio(str(cambios["graficos"]), 60)

        self._guardar()
        return self.obtener(ident)

    def borrar(self, ident: str, a_papelera: bool = True) -> None:
        if ident not in self.contenido["instancias"]:
            raise KeyError(ident)
        del self.contenido["instancias"][ident]

        carpeta = self.datos / "instancias" / _limpio(ident, 24)
        if carpeta.exists() and a_papelera:
            basura = self.datos / "papelera"
            basura.mkdir(parents=True, exist_ok=True)
            destino = basura / f"{carpeta.name}-{int(time.time())}"
            shutil.move(str(carpeta), str(destino))

        if self.ajustes.get("ultima") == ident:
            self.ajustes["ultima"] = next(iter(self.contenido["instancias"]), "")
        self._guardar()
