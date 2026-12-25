# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller: backend de Vespera sin pedir Python al jugador.

    pyinstaller --noconfirm vespera-backend.spec

Genera dist/vespera-backend.exe (Windows) o dist/vespera-backend (otros).
"""

from pathlib import Path

raiz = Path(SPECPATH)

datas = [
    (str(raiz / "ui"), "ui"),
    (str(raiz / "panel"), "panel"),
    (str(raiz / "nucleo"), "nucleo"),
    (str(raiz / "herramientas" / "parar-suave.py"), "herramientas"),
    (str(raiz / "herramientas" / "parada"), "herramientas/parada"),
]
cliente = raiz / "cliente_ms.txt"
if cliente.is_file():
    datas.append((str(cliente), "."))

hiddenimports = [
    "servidor",
    "panel",
    "nucleo",
    "nucleo.cargadores",
    "nucleo.catalogo",
    "nucleo.compartir",
    "nucleo.control",
    "nucleo.cuenta",
    "nucleo.dedicado",
    "nucleo.dns",
    "nucleo.entorno",
    "nucleo.estado",
    "nucleo.fondo",
    "nucleo.forge",
    "nucleo.gpu",
    "nucleo.instancias",
    "nucleo.java",
    "nucleo.modrinth",
    "nucleo.mojang",
    "nucleo.mundos",
    "nucleo.musica",
    "nucleo.nbt",
    "nucleo.paquete",
    "nucleo.perfiles",
    "nucleo.registro",
    "nucleo.remoto",
    "nucleo.rutas",
    "nucleo.salud",
    "nucleo.servidores",
    "nucleo.shaders",
    "nucleo.spotify",
    "nucleo.vpn",
]

a = Analysis(
    [str(raiz / "backend.py")],
    pathex=[str(raiz)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="vespera-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
