"""Graficas del equipo y cual usa Java al arrancar.

Windows guarda la preferencia por ejecutable en el registro, no por juego:

    HKCU\\Software\\Microsoft\\DirectX\\UserGpuPreferences
        <ruta completa del exe> = "GpuPreference=2;"

1 es ahorro de energia (integrada), 2 es alto rendimiento (dedicada). El
launcher escribe esa clave para el java.exe y el javaw.exe del runtime que va a
usar la instancia, asi el juego arranca en la placa elegida sin tocar el panel
de NVIDIA.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

CLAVE = r"Software\Microsoft\DirectX\UserGpuPreferences"
ALTO, AHORRO = 2, 1
_CACHE: dict[str, object] = {"cuando": 0.0, "lista": []}
_DURACION = 120.0


class FalloGpu(Exception):
    pass


def _id(nombre: str) -> str:
    limpio = "".join(c if c.isalnum() else "-" for c in nombre.lower())
    return "-".join(p for p in limpio.split("-") if p)[:60]


def clasificar(nombre: str) -> str:
    """'dedicada', 'integrada' o 'otra'."""
    texto = nombre.lower()
    if any(m in texto for m in ("nvidia", "geforce", "rtx", "gtx", "quadro", "radeon rx",
                                "radeon pro", "arc a", "arc b")):
        return "dedicada"
    if any(m in texto for m in ("intel", "uhd graphics", "iris", "radeon graphics",
                                "vega", "apu")):
        return "integrada"
    return "otra"


def _vram_registro() -> dict[str, int]:
    """VRAM real por nombre de placa, leída del registro.

    Win32_VideoController.AdapterRAM es un entero de 32 bits: cualquier placa
    de 4 GB o más se queda corta ahí (una de 6 GB informa 4095 MB). El registro
    guarda el tamaño en un QWORD (HardwareInformation.qwMemorySize), que sí
    llega. Se lee por DriverDesc para emparejar con el nombre de WMI.
    """
    if os.name != "nt":
        return {}
    import winreg

    clase = (r"SYSTEM\CurrentControlSet\Control\Class"
             r"\{4d36e968-e325-11ce-bfc1-08002be10318}")
    salida: dict[str, int] = {}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, clase) as raiz:
            for indice in range(64):
                try:
                    sub = winreg.OpenKey(raiz, f"{indice:04d}")
                except FileNotFoundError:
                    continue
                except OSError:
                    continue
                with sub:
                    try:
                        nombre, _ = winreg.QueryValueEx(sub, "DriverDesc")
                    except OSError:
                        continue
                    if not isinstance(nombre, str) or not nombre.strip():
                        continue
                    for clave in ("HardwareInformation.qwMemorySize",
                                  "HardwareInformation.MemorySize"):
                        try:
                            crudo, _ = winreg.QueryValueEx(sub, clave)
                        except OSError:
                            continue
                        if isinstance(crudo, (bytes, bytearray)):
                            if len(crudo) not in (4, 8):
                                continue
                            valor = int.from_bytes(crudo, "little")
                        else:
                            valor = int(crudo or 0)
                        if valor > 0:
                            salida[nombre.strip().lower()] = valor
                            break
    except OSError:
        return {}
    return salida


def _desde_windows() -> list[dict]:
    orden = [
        "powershell", "-NoProfile", "-NonInteractive", "-Command",
        "Get-CimInstance Win32_VideoController | "
        "Select-Object Name,DriverVersion,AdapterRAM | ConvertTo-Json -Compress",
    ]
    try:
        salida = subprocess.run(
            orden, capture_output=True, text=True, timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as fallo:
        raise FalloGpu(f"no se pudo preguntar por las gráficas: {fallo}") from fallo

    crudo = (salida.stdout or "").strip()
    if not crudo:
        return []
    try:
        datos = json.loads(crudo)
    except json.JSONDecodeError:
        return []
    if isinstance(datos, dict):
        datos = [datos]

    salida_lista = []
    registro = _vram_registro()
    for item in datos:
        nombre = str(item.get("Name") or "").strip()
        if not nombre:
            continue
        bytes_wmi = int(item.get("AdapterRAM") or 0)
        bytes_registro = registro.get(nombre.lower(), 0)
        # el registro manda: WMI recorta en 4 GB por ser un entero de 32 bits
        vram = bytes_registro or bytes_wmi
        salida_lista.append({
            "id": _id(nombre),
            "nombre": nombre,
            "vendedor": nombre.split()[0] if nombre else "",
            "tipo": clasificar(nombre),
            "vram_gb": round(vram / (1024 ** 3), 1) if vram else 0,
            "driver": str(item.get("DriverVersion") or ""),
        })
    return salida_lista


def detectar(refrescar: bool = False) -> list[dict]:
    """Lista de gráficas. En otros sistemas devuelve vacío."""
    if os.name != "nt":
        return []
    ahora = time.time()
    if (not refrescar and _CACHE["lista"]
            and ahora - float(_CACHE["cuando"]) < _DURACION):
        return list(_CACHE["lista"])  # type: ignore[arg-type]
    lista = _desde_windows()
    _CACHE["lista"] = lista
    _CACHE["cuando"] = ahora
    return list(lista)


def nivel(gpu_id: str, lista: list[dict] | None = None) -> int:
    """2 para dedicada, 1 para integrada. Falla si no la encuentra."""
    if not gpu_id:
        raise FalloGpu("no hay gráfica elegida")
    for item in (lista if lista is not None else detectar()):
        if item["id"] == gpu_id:
            return ALTO if item["tipo"] == "dedicada" else AHORRO
    raise FalloGpu("esa gráfica ya no está en el equipo")


def _clave():
    import winreg

    return winreg


def leer(java_exe: Path) -> dict:
    """Que prefiere Windows para ese java.exe."""
    if os.name != "nt":
        return {"nivel": 0, "texto": "sin registro en este sistema"}
    import winreg

    ruta = str(Path(java_exe).resolve())
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLAVE) as clave:
            valor, _ = winreg.QueryValueEx(clave, ruta)
    except FileNotFoundError:
        return {"nivel": 0, "texto": "", "exe": ruta}
    except OSError:
        return {"nivel": 0, "texto": "", "exe": ruta}
    texto = str(valor or "")
    elegido = 0
    for parte in texto.split(";"):
        if "=" in parte:
            nombre, dato = parte.split("=", 1)
            if nombre.strip().lower() == "gpupreference":
                try:
                    elegido = int(dato)
                except ValueError:
                    elegido = 0
    return {"nivel": elegido, "texto": texto, "exe": ruta}


def aplicar(java_exe: Path, gpu_id: str, lista: list[dict] | None = None) -> dict:
    """Escribe la preferencia para java.exe y javaw.exe de ese runtime."""
    if os.name != "nt":
        raise FalloGpu("la preferencia de gráficas es de Windows")
    elegido = nivel(gpu_id, lista)
    exe = Path(java_exe).resolve()
    if not exe.exists():
        raise FalloGpu(f"no existe {exe}")
    carpeta = exe.parent
    tocados = []
    winreg = _clave()
    for nombre in ("java.exe", "javaw.exe"):
        candidato = carpeta / nombre
        if not candidato.exists():
            continue
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, CLAVE, 0,
                                winreg.KEY_SET_VALUE) as clave:
            winreg.SetValueEx(clave, str(candidato), 0, winreg.REG_SZ,
                              f"GpuPreference={elegido};")
        tocados.append(str(candidato))
    if not tocados:
        raise FalloGpu("no encontré java.exe junto al runtime")
    return {"nivel": elegido, "exes": tocados}


def nombre_de(gpu_id: str, lista: list[dict] | None = None) -> str:
    for item in (lista if lista is not None else detectar()):
        if item["id"] == gpu_id:
            return item["nombre"]
    return ""


def limpiar(java_exe: Path) -> dict:
    """Borra la preferencia y deja que decida Windows."""
    if os.name != "nt":
        raise FalloGpu("la preferencia de gráficas es de Windows")
    import winreg

    carpeta = Path(java_exe).resolve().parent
    borrados = []
    for nombre in ("java.exe", "javaw.exe"):
        candidato = carpeta / nombre
        if not candidato.exists():
            continue
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLAVE, 0,
                                winreg.KEY_SET_VALUE) as clave:
                winreg.DeleteValue(clave, str(candidato))
                borrados.append(str(candidato))
        except FileNotFoundError:
            continue
        except OSError:
            continue
    return {"nivel": 0, "exes": borrados}


def resumen(lista: list[dict], elegida: str = "", actual: int = 0) -> str:
    if not lista:
        return "no se detectaron gráficas"
    nombre = nombre_de(elegida, lista) if elegida else ""
    if not nombre:
        if actual == ALTO:
            return "automático · Windows usa alto rendimiento"
        if actual == AHORRO:
            return "automático · Windows usa ahorro de energía"
        return "automático · decide Windows"
    tipo = next((i["tipo"] for i in lista if i["id"] == elegida), "")
    return f"{nombre} · {tipo}"
