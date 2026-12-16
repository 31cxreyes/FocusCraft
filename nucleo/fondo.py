"""Fondo de pantalla del launcher: una imagen o un video, elegido por vos.

El archivo elegido se copia a datos/fondos y se recuerda en los ajustes, así
que la ventana lo encuentra aunque muevas o borres el original. Un solo fondo
a la vez: al elegir otro se borra el anterior, para no dejar videos de 200 MB
olvidados en la carpeta.

Se sirve por /api/fondo/archivo, nunca desde disco arbitrario: la ruta que
guarda el ajuste es un nombre de archivo dentro de datos/fondos, no una ruta
completa.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

CARPETA = "fondos"
MAXIMO_BYTES = 250 * 1024 * 1024

IMAGENES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
VIDEOS = (".mp4", ".webm")

FILTRO = ("Imagen o video|" + ";".join("*" + e for e in IMAGENES + VIDEOS) +
          "|Imagenes|" + ";".join("*" + e for e in IMAGENES) +
          "|Videos|" + ";".join("*" + e for e in VIDEOS) +
          "|Todos los archivos|*.*")


class FalloFondo(Exception):
    pass


def tipo_de(nombre: str) -> str:
    """'imagen', 'video' o '' si la extensión no sirve."""
    sufijo = Path(str(nombre)).suffix.lower()
    if sufijo in IMAGENES:
        return "imagen"
    if sufijo in VIDEOS:
        return "video"
    return ""


def _limpio(texto: str, limite: int = 60) -> str:
    plano = unicodedata.normalize("NFKD", str(texto))
    plano = plano.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9._-]", "-", plano)[:limite].strip("-.") or "fondo"


def carpeta(datos: Path) -> Path:
    destino = Path(datos) / CARPETA
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def ruta(datos: Path, archivo: str) -> Path:
    """Ruta segura dentro de datos/fondos. Falla si intenta salir."""
    base = carpeta(datos).resolve()
    candidato = (base / str(archivo)).resolve()
    if candidato.parent != base:
        raise FalloFondo("ese archivo no está en la carpeta de fondos")
    return candidato


def estado(datos: Path, ajustes: dict) -> dict:
    guardado = ajustes.get("fondo")
    if not isinstance(guardado, dict) or not guardado.get("archivo"):
        return {"tipo": "", "archivo": "", "nombre": "", "existe": False}
    archivo = str(guardado.get("archivo", ""))
    try:
        existe = ruta(datos, archivo).is_file()
    except FalloFondo:
        existe = False
    return {
        "tipo": tipo_de(archivo),
        "archivo": archivo,
        "nombre": str(guardado.get("nombre") or archivo),
        "existe": existe,
    }


def _borrar_viejos(datos: Path, conservar: str = "") -> None:
    for item in carpeta(datos).iterdir():
        if not item.is_file() or item.name == conservar:
            continue
        try:
            item.unlink()
        except OSError:
            continue


def instalar(datos: Path, origen: Path | str) -> dict:
    """Copia el archivo elegido a datos/fondos y devuelve el ajuste nuevo."""
    fuente = Path(str(origen)).expanduser()
    if not fuente.is_file():
        raise FalloFondo(f"no encuentro {fuente}")
    tipo = tipo_de(fuente.name)
    if not tipo:
        raise FalloFondo("tiene que ser una imagen (png, jpg, webp, gif, bmp) "
                         "o un video (mp4, webm)")
    tamano = fuente.stat().st_size
    if tamano > MAXIMO_BYTES:
        raise FalloFondo(f"pesa {tamano / (1024 ** 3):.1f} GB; el máximo son "
                         f"{MAXIMO_BYTES // (1024 ** 2)} MB")
    if tamano == 0:
        raise FalloFondo("el archivo está vacío")

    destino = carpeta(datos) / _limpio(fuente.stem, 40)
    nombre = destino.name + fuente.suffix.lower()
    final = carpeta(datos) / nombre
    if final.exists():
        try:
            final.unlink()
        except OSError as fallo:
            raise FalloFondo(f"no pude reemplazar el fondo anterior: {fallo}") from fallo
    try:
        shutil.copyfile(fuente, final)
    except OSError as fallo:
        raise FalloFondo(f"no pude copiar el archivo: {fallo}") from fallo

    _borrar_viejos(datos, conservar=nombre)
    return {"archivo": nombre, "nombre": fuente.name, "tipo": tipo}


def quitar(datos: Path) -> None:
    _borrar_viejos(datos)


def elegir_con_dialogo() -> Path | None:
    """Abre el selector de Windows y devuelve el archivo elegido."""
    guion = (
        "Add-Type -AssemblyName System.Windows.Forms | Out-Null; "
        "$padre = New-Object System.Windows.Forms.Form; "
        "$padre.TopMost = $true; $padre.ShowInTaskbar = $false; "
        "$padre.WindowState = 'Minimized'; "
        "$d = New-Object System.Windows.Forms.OpenFileDialog; "
        "$d.Title = 'Elegí el fondo de pantalla'; "
        f"$d.Filter = '{FILTRO}'; "
        "$d.CheckFileExists = $true; $d.Multiselect = $false; "
        "if ($d.ShowDialog($padre) -eq 'OK') { Write-Output $d.FileName }"
    )
    try:
        salida = subprocess.run(
            ["powershell", "-NoProfile", "-STA", "-Command", guion],
            capture_output=True, text=True, timeout=300,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as fallo:
        raise FalloFondo(f"no pude abrir el selector: {fallo}") from fallo

    texto = (salida.stdout or "").strip()
    if not texto:
        return None
    elegido = Path(texto)
    return elegido if elegido.is_file() else None
