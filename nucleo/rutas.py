"""Rutas del programa instalado y de los datos del jugador.

El codigo y la interfaz viven junto al ejecutable (o en el repo, en
desarrollo). Los mundos, Java, instancias, musica y la cuenta viven en
la carpeta de datos del usuario: ``%APPDATA%\\Vespera`` en Windows.

Si esa carpeta todavia esta vacia y hay datos viejos junto al programa,
se copian. La carpeta original no se borra.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

NOMBRE = "Vespera"
NOMBRE_VIEJO = "FocusCraft"
MARCA_MIGRACION = "migrado-desde.txt"
_IGNORAR_MIGRACION = shutil.ignore_patterns("*.part", "*.tmp", MARCA_MIGRACION)


def raiz_programa() -> Path:
    """Carpeta con ui/, panel/ y nucleo/ (repo o bundle de PyInstaller)."""
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", None)
        if base:
            return Path(base)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def carpeta_instalacion() -> Path:
    """Carpeta del ejecutable instalado, o la raiz del repo en desarrollo."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return raiz_programa()


def _override_datos() -> Path | None:
    for clave in ("VESPERA_DATOS", "FOCUSCRAFT_DATOS"):
        valor = (os.environ.get(clave) or "").strip()
        if valor:
            return Path(valor)
    return None


def carpeta_datos_usuario() -> Path:
    """Destino canonico de los datos, sin migrar todavia."""
    override = _override_datos()
    if override is not None:
        return override
    if os.name == "nt":
        base = (os.environ.get("APPDATA") or "").strip()
        if base:
            return Path(base) / NOMBRE
        return Path.home() / "AppData" / "Roaming" / NOMBRE
    xdg = (os.environ.get("XDG_DATA_HOME") or "").strip()
    if xdg:
        return Path(xdg) / NOMBRE
    return Path.home() / ".local" / "share" / NOMBRE


def _parece_datos(carpeta: Path) -> bool:
    """True si la carpeta ya tiene datos de un jugador, no solo un directorio vacio."""
    if not carpeta.is_dir():
        return False
    marcas = (
        "instancias.json",
        "perfiles.json",
        "cuenta.json",
        "instancias",
        "java",
        "musica",
        "versions",
        "token-telefono.txt",
        "cliente_ms.txt",
        "servidor-create",
    )
    return any((carpeta / marca).exists() for marca in marcas)


def origenes_datos_viejos(raiz: Path | None = None) -> list[Path]:
    """Carpetas junto al programa (o de FocusCraft) que pueden tener datos viejos."""
    raiz = Path(raiz) if raiz is not None else raiz_programa()
    vistos: list[Path] = []

    def _agregar(ruta: Path) -> None:
        try:
            clave = ruta.resolve()
        except OSError:
            clave = ruta
        if clave not in vistos:
            vistos.append(clave)

    _agregar(raiz / "datos")
    _agregar(carpeta_instalacion() / "datos")
    if os.name == "nt":
        roaming = (os.environ.get("APPDATA") or "").strip()
        if roaming:
            _agregar(Path(roaming) / NOMBRE_VIEJO)
            _agregar(Path(roaming) / NOMBRE_VIEJO / "datos")
    return vistos


def _copiar_datos(origen: Path, destino: Path) -> None:
    temporal = destino.with_name(destino.name + ".migrando")
    if temporal.exists():
        shutil.rmtree(temporal)
    try:
        shutil.copytree(origen, temporal, ignore=_IGNORAR_MIGRACION)
        (temporal / MARCA_MIGRACION).write_text(str(origen), encoding="utf-8")
        if destino.exists():
            if _parece_datos(destino):
                shutil.rmtree(temporal)
                return
            if any(destino.iterdir()):
                # Hay restos que no reconocemos: no pisarlos.
                shutil.rmtree(temporal)
                return
            destino.rmdir()
        temporal.replace(destino)
    except Exception:
        if temporal.exists():
            shutil.rmtree(temporal, ignore_errors=True)
        raise


def migrar_datos_viejos(destino: Path, origenes: list[Path] | None = None) -> Path | None:
    """Copia datos viejos a ``destino`` si este todavia no tiene datos de jugador.

    Devuelve la carpeta de origen si hubo copia. No borra el origen.
    """
    destino = Path(destino)
    if _parece_datos(destino):
        return None
    try:
        destino_resuelto = destino.resolve()
    except OSError:
        destino_resuelto = destino
    for origen in origenes if origenes is not None else origenes_datos_viejos():
        origen = Path(origen)
        try:
            origen_resuelto = origen.resolve()
        except OSError:
            origen_resuelto = origen
        if origen_resuelto == destino_resuelto:
            continue
        if not _parece_datos(origen):
            continue
        _copiar_datos(origen, destino)
        return origen
    return None


def preparar_datos(raiz: Path | None = None) -> Path:
    """Carpeta de datos lista para usar, migrando desde el programa si hace falta."""
    destino = carpeta_datos_usuario()
    destino.mkdir(parents=True, exist_ok=True)
    if _override_datos() is None:
        migrar_datos_viejos(destino, origenes_datos_viejos(raiz))
    return destino


def candidatos_cliente_ms(datos: Path | None = None) -> list[Path]:
    """Archivos donde puede estar el Application (client) ID publico."""
    rutas: list[Path] = []

    def _agregar(ruta: Path) -> None:
        if ruta not in rutas:
            rutas.append(ruta)

    if datos is not None:
        _agregar(Path(datos) / "cliente_ms.txt")
    _agregar(carpeta_datos_usuario() / "cliente_ms.txt")
    _agregar(carpeta_instalacion() / "cliente_ms.txt")
    _agregar(raiz_programa() / "cliente_ms.txt")
    return rutas
