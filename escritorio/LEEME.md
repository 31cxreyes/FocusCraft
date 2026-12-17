# FocusCraft Escritorio (Tauri)

Ventana nativa para PC Windows. Reemplaza al antiguo launcher basado en
`msedge --app`: Tauri abre una ventana sobre WebView2 y maneja el backend
Python (`servidor.py` o `panel.py`) en loopback.

## Importante

- Todo el launcher nuevo vive en `escritorio/`.
- El launcher viejo (`iniciar.bat`, `panel.bat`, `ventana.py`) fue borrado.
- No cambia `nucleo/`, `ui/`, `panel/` ni los datos del juego.

## Cómo se abre

```bat
escritorio\compilar.bat
escritorio\iniciar-pc.bat
escritorio\panel-pc.bat
```

`compilar.bat` genera `target\release\focuscraft-escritorio.exe` (~9 MB).
`iniciar-pc.bat` abre la ventana principal (1280x760).
`panel-pc.bat` abre el panel del servidor (560x720).

Probado el 16-12-2026: ambas ventanas abren, responden la API local y al
cerrarse matan su backend Python sin dejar listeners ni WebView2 colgados.

## Qué hace

1. Busca la carpeta del proyecto (`servidor.py`, `panel.py`, `nucleo/`).
2. Elige un puerto libre en `127.0.0.1`.
3. Arranca el backend Python (`servidor.py` o `panel.py --sin-ventana`).
4. Abre una ventana Tauri apuntando a ese loopback.
5. Al cerrar la ventana, mata el backend y espera a que termine.

## Variables de desarrollo

- `FOCUSCRAFT_RAIZ`: carpeta del proyecto si el .exe queda lejos.
- `FOCUSCRAFT_PYTHON`: ruta a `python.exe`/`pythonw.exe`.
- `FOCUSCRAFT_BACKEND`: ejecutable empaquetado que reemplaza al script.

## Pendiente para empaquetar

- `bundle.active` está en `false` para compilar rápido.
- Para instalador MSI/NSIS: activar bundle, agregar iconos y definir recursos.
- Para distribuir a otra PC: empaquetar `servidor.py`/`panel.py`/`nucleo/` con
  PyInstaller como `focuscraft-backend.exe` al lado del .exe de Tauri.
