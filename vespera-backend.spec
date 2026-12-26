# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller: backend de Vespera sin pedir Python al jugador.

    pyinstaller --noconfirm vespera-backend.spec

Genera dist/vespera-backend.exe (Windows) o dist/vespera-backend (otros).
"""

from pathlib import Path

raiz = Path(SPECPATH)

datas = [
    (str(raiz / "ui"), "ui"),
    (str(raiz / "nucleo"), "nucleo"),
]
cliente = raiz / "cliente_ms.txt"
if cliente.is_file():
    datas.append((str(cliente), "."))

hiddenimports = [
    "servidor",
    "nucleo",
    "nucleo.cargadores",
    "nucleo.catalogo",
    "nucleo.cuenta",
    "nucleo.desarrollo",
    "nucleo.dns",
    "nucleo.estado",
    "nucleo.exportar",
    "nucleo.fondo",
    "nucleo.forge",
    "nucleo.gpu",
    "nucleo.instancias",
    "nucleo.java",
    "nucleo.modpacks",
    "nucleo.modrinth",
    "nucleo.mods",
    "nucleo.mojang",
    "nucleo.mundos",
    "nucleo.musica",
    "nucleo.nbt",
    "nucleo.perfiles",
    "nucleo.registro",
    "nucleo.remoto",
    "nucleo.rutas",
    "nucleo.servidores",
    "nucleo.shaders",
    "nucleo.spotify",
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
