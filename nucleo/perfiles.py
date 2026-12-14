"""Perfiles: una version, una RAM y una carpeta de juego por perfil.

Se guarda en datos/perfiles.json. Si no existe, se crea uno por defecto con
DiosesMC 26.3, que es el caso real de este equipo.
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

POR_DEFECTO = {
    "diosesmc": {
        "nombre": "DiosesMC",
        "version": "26.3",
        "ram": 6144,
        "ancho": 1280,
        "alto": 720,
        "servidor": "mc.diosesmc.net",
        "puerto": 25565,
        "nota": "Servidor de Vegetta y Willyrex",
    },
    "mundo": {
        "nombre": "Mi mundo",
        "version": "26.4",
        "ram": 6144,
        "ancho": 1600,
        "alto": 900,
        "servidor": "",
        "puerto": 25565,
        "nota": "Local, sin servidor",
    },
}

RAM_MIN, RAM_MAX = 1024, 32768


def _limpio(texto: str, limite: int = 40) -> str:
    return re.sub(r"[^\w \-.]", "", texto or "")[:limite].strip()


class Perfiles:
    def __init__(self, datos: Path):
        self.ruta = Path(datos) / "perfiles.json"
        self.datos = datos
        self._cargar()

    # ------------------------------------------------------------------ disco
    def _cargar(self) -> None:
        if self.ruta.exists():
            try:
                self.guardados = json.loads(self.ruta.read_text(encoding="utf-8"))
                self._migrar()
                return
            except (json.JSONDecodeError, OSError):
                pass
        self.guardados = json.loads(json.dumps(POR_DEFECTO))
        self._guardar()

    def _migrar(self) -> None:
        """diosesmc.net no responde al latido; el subdominio si."""
        cambiado = False
        for perfil in self.guardados.values():
            if perfil.get("servidor") == "diosesmc.net":
                perfil["servidor"] = "mc.diosesmc.net"
                cambiado = True
        if cambiado:
            self._guardar()

    def _guardar(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.ruta.write_text(
            json.dumps(self.guardados, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    # ------------------------------------------------------------------ lectura
    def lista(self) -> list[dict]:
        salida = []
        for ident, perfil in self.guardados.items():
            item = dict(perfil)
            item["id"] = ident
            item["carpeta"] = str(self.datos / "perfiles" / ident)
            salida.append(item)
        return salida

    def obtener(self, ident: str) -> dict:
        if ident not in self.guardados:
            raise KeyError(ident)
        perfil = dict(self.guardados[ident])
        perfil["id"] = ident
        perfil["carpeta"] = str(self.datos / "perfiles" / ident)
        return perfil

    def carpeta(self, ident: str) -> Path:
        destino = self.datos / "perfiles" / _limpio(ident, 24) / "juego"
        destino.mkdir(parents=True, exist_ok=True)
        return destino

    # ------------------------------------------------------------------ cambio
    def crear(self, nombre: str, version: str) -> dict:
        ident = _limpio(nombre, 20).lower().replace(" ", "-") or uuid.uuid4().hex[:8]
        while ident in self.guardados:
            ident += "-2"
        self.guardados[ident] = {
            "nombre": _limpio(nombre) or "Perfil",
            "version": _limpio(version, 16) or "26.3",
            "ram": 6144,
            "ancho": 1280,
            "alto": 720,
            "servidor": "",
            "puerto": 25565,
            "nota": "",
        }
        self._guardar()
        return self.obtener(ident)

    def ajustar(self, ident: str, cambios: dict) -> dict:
        perfil = self.guardados.get(ident)
        if perfil is None:
            raise KeyError(ident)
        if "ram" in cambios:
            try:
                perfil["ram"] = max(RAM_MIN, min(RAM_MAX, int(cambios["ram"])))
            except (TypeError, ValueError):
                pass
        if "servidor" in cambios:
            perfil["servidor"] = _limpio(str(cambios["servidor"]), 60)
        if "version" in cambios and _limpio(str(cambios["version"]), 16):
            perfil["version"] = _limpio(str(cambios["version"]), 16)
        self._guardar()
        return self.obtener(ident)

    def borrar(self, ident: str) -> None:
        if ident in self.guardados:
            del self.guardados[ident]
            self._guardar()
