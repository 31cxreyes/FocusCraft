"""Instancias: cada una es un Minecraft aparte.

Una instancia sabe su version, su RAM, su carpeta y a donde entra al pulsar
Jugar: al menu, directo a un mundo o directo a un servidor.

El archivo vive en datos/instancias.json. Si existe el viejo perfiles.json, se
migra una sola vez y no se vuelve a mirar. Un archivo roto no se pisa: se
aparta como instancias.json.corrupto-<marca> y se empieza de cero.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
from pathlib import Path

from . import servidores

RAM_MIN, RAM_MAX = 1024, 32768
ANCHO_MIN, ANCHO_MAX = 320, 7680
ALTO_MIN, ALTO_MAX = 240, 4320
MENU, MUNDO, SERVIDOR = "menu", "mundo", "servidor"
MODOS = ("guiado", "experto")
OSCURIDAD_MAX = 100

_AJUSTES_BASE = {
    "jugador": "Jugador",
    "ultima": "",
    "cuenta": "offline",
    "configurado": False,
    "modo": "guiado",
    "oscurecer_fondo": 0,
    "cristal": True,
}

AJUSTES_CRISTAL = "cristal"


def _limpio(texto: str, limite: int = 40) -> str:
    return re.sub(r"[^\w \-.]", "", texto or "")[:limite].strip()


def _version_limpia(texto: str, limite: int = 40) -> str:
    return re.sub(r"[^\w.\-+]", "", str(texto or ""))[:limite].strip()


def _graficos_limpio(texto: str, limite: int = 80) -> str:
    return re.sub(r"[^\w \-.():+]", "", str(texto or ""))[:limite].strip()


def _carpeta_ident(ident: str) -> str:
    """Nombre de carpeta seguro para una instancia: sin puntos ni rutas."""
    base = re.sub(r"[^a-z0-9_-]", "", str(ident or "").lower())[:24]
    if not base or base in (".", ".."):
        raise ValueError("identificador invalido")
    return base


def _identificador(nombre: str, ocupados) -> str:
    base = re.sub(r"[^a-z0-9_-]", "", _limpio(nombre, 20).lower().replace(" ", "-")) or "instancia"
    ident, numero = base, 2
    while ident in ocupados:
        ident = f"{base}-{numero}"
        numero += 1
    return ident


class Instancias:
    def __init__(self, datos: Path):
        self.datos = Path(datos)
        self.ruta = self.datos / "instancias.json"
        self.cerrojo = threading.RLock()
        self.contenido = {"ajustes": {}, "instancias": {}}
        self._cargar()

    # ------------------------------------------------------------------ disco
    def _cargar(self) -> None:
        if self.ruta.exists():
            try:
                crudo = json.loads(self.ruta.read_text(encoding="utf-8"))
                if not isinstance(crudo, dict):
                    raise ValueError("raiz no es objeto")
            except (json.JSONDecodeError, OSError, ValueError):
                self._apartar_corrupto()
            else:
                tenia_configurado = isinstance(crudo.get("ajustes"), dict) and "configurado" in crudo["ajustes"]
                self.contenido = crudo
                self.contenido.setdefault("ajustes", {})
                self.contenido.setdefault("instancias", {})
                if not isinstance(self.contenido["instancias"], dict):
                    self.contenido["instancias"] = {}
                if not isinstance(self.contenido["ajustes"], dict):
                    self.contenido["ajustes"] = {}
                for clave, valor in _AJUSTES_BASE.items():
                    self.contenido["ajustes"].setdefault(clave, valor)
                # una instalacion que ya tiene instancias no vuelve a pasar por el asistente
                if not tenia_configurado:
                    self.contenido["ajustes"]["configurado"] = bool(self.contenido["instancias"])
                self._reparar_destinos()
                return

        self._migrar_perfiles()
        if not self.contenido["ajustes"]:
            self.contenido["ajustes"] = dict(_AJUSTES_BASE)
        self._guardar()

    def _apartar_corrupto(self) -> None:
        marca = time.strftime("%Y%m%d-%H%M%S")
        destino = self.ruta.with_name(f"{self.ruta.name}.corrupto-{marca}")
        contador = 2
        while destino.exists():
            destino = self.ruta.with_name(f"{self.ruta.name}.corrupto-{marca}-{contador}")
            contador += 1
        try:
            self.ruta.replace(destino)
        except OSError:
            pass
        self.contenido = {"ajustes": dict(_AJUSTES_BASE), "instancias": {}}

    def _migrar_perfiles(self) -> None:
        self.contenido = {"ajustes": dict(_AJUSTES_BASE), "instancias": {}}
        viejo = self.datos / "perfiles.json"
        if not viejo.exists():
            return

        try:
            viejos = json.loads(viejo.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return
        if not isinstance(viejos, dict):
            return

        for ident, perfil in viejos.items():
            if not isinstance(perfil, dict):
                continue
            try:
                clave = _carpeta_ident(str(ident))
            except ValueError:
                continue
            self.contenido["instancias"][clave] = {
                "nombre": perfil.get("nombre", clave.title()),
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

        self.contenido["ajustes"]["ultima"] = next(iter(self.contenido["instancias"]), "")
        self.contenido["ajustes"]["configurado"] = bool(self.contenido["instancias"])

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
        with self.cerrojo:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            temporal = self.ruta.with_name(
                f"{self.ruta.name}.{os.getpid()}.{threading.get_ident()}.{time.time_ns()}.tmp")
            try:
                temporal.write_text(json.dumps(self.contenido, indent=2, ensure_ascii=False),
                                     encoding="utf-8")
                temporal.replace(self.ruta)
            finally:
                temporal.unlink(missing_ok=True)

    # ------------------------------------------------------------------ ajustes
    @property
    def ajustes(self) -> dict:
        with self.cerrojo:
            return dict(self.contenido["ajustes"])

    def cambiar_ajustes(self, cambios: dict) -> dict:
        with self.cerrojo:
            aj = self.contenido["ajustes"]
            if "jugador" in cambios and _limpio(str(cambios["jugador"]), 16):
                aj["jugador"] = _limpio(str(cambios["jugador"]), 16)
            if "cuenta" in cambios and str(cambios["cuenta"]) in ("offline", "microsoft"):
                aj["cuenta"] = str(cambios["cuenta"])
            if "modo" in cambios and str(cambios["modo"]) in MODOS:
                aj["modo"] = str(cambios["modo"])
            if "configurado" in cambios:
                aj["configurado"] = bool(cambios["configurado"])
            if "oscurecer_fondo" in cambios:
                try:
                    nivel = int(float(cambios["oscurecer_fondo"]))
                except (TypeError, ValueError):
                    nivel = 0
                aj["oscurecer_fondo"] = max(0, min(OSCURIDAD_MAX, nivel))
            if "cristal" in cambios:
                aj["cristal"] = bool(cambios["cristal"])
            if "fondo" in cambios:
                self.poner_fondo(cambios["fondo"])
            self._guardar()
            return dict(aj)

    def poner_fondo(self, fondo) -> None:
        """Guarda el fondo elegido, o lo saca si viene vacío."""
        with self.cerrojo:
            aj = self.contenido["ajustes"]
            if not isinstance(fondo, dict) or not fondo.get("archivo"):
                aj.pop("fondo", None)
                return
            aj["fondo"] = {
                "archivo": _limpio(str(fondo.get("archivo")), 80),
                "nombre": str(fondo.get("nombre") or fondo.get("archivo"))[:120],
                "tipo": str(fondo.get("tipo") or "")[:10],
            }

    # ------------------------------------------------------------------ lectura
    def existe(self, ident: str) -> bool:
        with self.cerrojo:
            return str(ident) in self.contenido["instancias"]

    def lista(self) -> list[dict]:
        with self.cerrojo:
            salida = []
            for ident, instancia in self.contenido["instancias"].items():
                if isinstance(instancia, dict):
                    salida.append(self._completar(ident, instancia))
        salida.sort(key=lambda i: i["nombre"].lower())
        return salida

    def obtener(self, ident: str) -> dict:
        with self.cerrojo:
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
        item.setdefault("ancho", 1280)
        item.setdefault("alto", 720)
        item.setdefault("cargador", "")
        item.setdefault("cargador_version", "")
        item.setdefault("jvm_args", "")
        if not item.get("mc"):
            m = re.match(r"^(\d+\.\d+(?:\.\d+)?)", str(item.get("version") or ""))
            item["mc"] = m.group(1) if m else ""
        if not item.get("cargador") and not item.get("cargador_version"):
            v = str(item.get("version") or "")
            for patron, nombre in (
                (r"^neoforge-(.+)$", "neoforge"),
                (r"^.+-forge-(.+)$", "forge"),
                (r"^.+-fabric-(.+)$", "fabric"),
                (r"^.+-quilt-(.+)$", "quilt"),
            ):
                m = re.match(patron, v)
                if m:
                    item["cargador"] = nombre
                    item["cargador_version"] = m.group(1)
                    break
        return item

    # ------------------------------------------------------------------ carpetas
    def juego(self, ident: str) -> Path:
        destino = self.datos / "instancias" / _carpeta_ident(ident) / "juego"
        destino.mkdir(parents=True, exist_ok=True)
        return destino

    def mundos(self, ident: str) -> Path:
        destino = self.juego(ident) / "saves"
        destino.mkdir(parents=True, exist_ok=True)
        return destino

    # ------------------------------------------------------------------ cambios
    def crear(self, nombre: str, version: str, cargador: str = "",
              cargador_version: str = "", nota: str = "", mc: str = "",
              ram: int = 6144, ancho: int = 1280, alto: int = 720) -> dict:
        with self.cerrojo:
            ident = _identificador(nombre, self.contenido["instancias"])
            try:
                ram = max(RAM_MIN, min(RAM_MAX, int(ram)))
            except (TypeError, ValueError):
                ram = 6144
            try:
                ancho_val = max(ANCHO_MIN, min(ANCHO_MAX, int(ancho or 1280)))
            except (TypeError, ValueError):
                ancho_val = 1280
            try:
                alto_val = max(ALTO_MIN, min(ALTO_MAX, int(alto or 720)))
            except (TypeError, ValueError):
                alto_val = 720
            base_mc = _version_limpia(mc, 40) or _version_limpia(version, 40)
            self.contenido["instancias"][ident] = {
                "nombre": _limpio(nombre) or "Instancia",
                "version": _version_limpia(version, 40) or "",
                "mc": base_mc,
                "cargador": _limpio(cargador, 20).lower(),
                "cargador_version": _version_limpia(cargador_version, 40),
                "ram": ram,
                "ancho": ancho_val,
                "alto": alto_val,
                "creada": int(time.time()),
                "destino": {"tipo": MENU, "valor": ""},
                "nota": str(nota or "")[:120],
            }
            self.contenido["ajustes"]["ultima"] = ident
            self._guardar()
            return self.obtener(ident)

    def ajustar(self, ident: str, cambios: dict) -> dict:
        with self.cerrojo:
            instancia = self.contenido["instancias"].get(ident)
            if instancia is None:
                raise KeyError(ident)

            if "nombre" in cambios and _limpio(str(cambios["nombre"])):
                instancia["nombre"] = _limpio(str(cambios["nombre"]))
            if "version" in cambios and _version_limpia(cambios["version"], 40):
                instancia["version"] = _version_limpia(cambios["version"], 40)
            if "mc" in cambios and _version_limpia(cambios["mc"], 40):
                instancia["mc"] = _version_limpia(cambios["mc"], 40)
            if "cargador" in cambios:
                instancia["cargador"] = _limpio(str(cambios["cargador"]), 20).lower()
            if "cargador_version" in cambios:
                instancia["cargador_version"] = _version_limpia(cambios["cargador_version"], 40)
            if "ram" in cambios:
                try:
                    instancia["ram"] = max(RAM_MIN, min(RAM_MAX, int(cambios["ram"])))
                except (TypeError, ValueError):
                    pass
            if "ancho" in cambios:
                try:
                    instancia["ancho"] = max(ANCHO_MIN, min(ANCHO_MAX, int(cambios["ancho"])))
                except (TypeError, ValueError):
                    pass
            if "alto" in cambios:
                try:
                    instancia["alto"] = max(ALTO_MIN, min(ALTO_MAX, int(cambios["alto"])))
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
                instancia["graficos"] = _graficos_limpio(cambios["graficos"], 80)
            if "jvm_args" in cambios:
                instancia["jvm_args"] = str(cambios["jvm_args"] or "")[:500]

            self._guardar()
            return self.obtener(ident)

    def duplicar(self, ident: str, nombre: str = "") -> dict:
        with self.cerrojo:
            origen = self.obtener(ident)
            titulo = _limpio(nombre) or f"{origen['nombre']} copia"
            nueva = self.crear(
                titulo, origen.get("version", ""),
                cargador=origen.get("cargador", ""),
                cargador_version=origen.get("cargador_version", ""),
                nota=origen.get("nota", ""),
                mc=origen.get("mc", ""),
                ram=origen.get("ram", 6144),
                ancho=origen.get("ancho", 1280),
                alto=origen.get("alto", 720),
            )
            cambios = {
                "shaders": bool(origen.get("shaders")),
                "graficos": origen.get("graficos", ""),
                "jvm_args": origen.get("jvm_args", ""),
                "destino": origen.get("destino") or {"tipo": MENU, "valor": ""},
            }
        fuente = self.datos / "instancias" / _carpeta_ident(ident)
        destino = self.datos / "instancias" / _carpeta_ident(nueva["id"])
        if fuente.exists():
            if destino.exists():
                shutil.rmtree(destino)
            shutil.copytree(fuente, destino)
        return self.ajustar(nueva["id"], cambios)

    def borrar(self, ident: str, a_papelera: bool = True) -> None:
        with self.cerrojo:
            if ident not in self.contenido["instancias"]:
                raise KeyError(ident)
            del self.contenido["instancias"][ident]

            try:
                nombre_carpeta = _carpeta_ident(ident)
            except ValueError:
                nombre_carpeta = ""
            carpeta = self.datos / "instancias" / nombre_carpeta if nombre_carpeta else None
            if carpeta is not None and carpeta.exists() and a_papelera:
                basura = self.datos / "papelera"
                basura.mkdir(parents=True, exist_ok=True)
                marca = time.time_ns()
                destino = basura / f"{carpeta.name}-{marca}"
                shutil.move(str(carpeta), str(destino))

            if self.contenido["ajustes"].get("ultima") == ident:
                self.contenido["ajustes"]["ultima"] = next(iter(self.contenido["instancias"]), "")
            self._guardar()
