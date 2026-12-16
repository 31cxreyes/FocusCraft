"""Entorno limpio y rutas de Windows para los procesos que lanza el panel.

Un VPN en modo proxy (WARP en 127.0.0.1:40000) deja variables HTTP_PROXY en
algunos procesos. Si despues el VPN se desconecta, los hijos que heredan esas
variables se quedan esperando a un proxy muerto. Los hijos del panel salen
siempre sin esas claves y con PowerShell por ruta absoluta.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

CLAVES_PROXY = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "FTP_PROXY",
    "SOCKS_PROXY",
    "NO_PROXY",
    "PROXY",
)


def sin_proxy(base: dict[str, str] | None = None) -> dict[str, str]:
    """Copia el entorno sin ninguna variable de proxy (mayusculas o minusculas)."""
    origen = dict(os.environ if base is None else base)
    return {
        clave: valor
        for clave, valor in origen.items()
        if clave.upper() not in CLAVES_PROXY and not clave.upper().endswith("_PROXY")
    }


def creacion_sin_ventana() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def powershell() -> str:
    """Ruta absoluta a Windows PowerShell; no depende del PATH heredado."""
    raiz = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    ruta = raiz / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return str(ruta) if ruta.is_file() else "powershell"
