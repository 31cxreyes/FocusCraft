# Cambios de Vespera

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).
La versión instalada se ve en Ajustes; el actualizador consulta los releases
de GitHub y muestra estas mismas notas con `Ver cambios`.

## [Sin publicar]

### Agregado

- Sistema de diseño oscuro con tokens de superficies, tinta, acento, estados,
  tipografía, espaciado, radios, sombras, movimiento y capas; foco visible y
  estados hover/activo/deshabilitado en todos los controles.
- Regresión visual automática: capturas headless en Edge en tres tamaños sobre
  23 estados, con chequeos de desbordes, errores JS, botones sin nombre o
  demasiado chicos, en un job propio de CI.
- Cobertura de clases CSS contra HTML y JS dentro de las pruebas.
- Actualizador en Ajustes: consulta el último release estable de GitHub,
  muestra las notas de cambios con formato, verifica el SHA-256 publicado del
  instalador y lo descarga a `datos/actualizaciones/` sin ejecutarlo.
- `docs/PUBLICAR.md` documenta firma Authenticode opcional, sitio web y changelog.

### Cambiado

- `ui/app.js` (4060 líneas) dividido en 13 módulos numerados en `ui/js/`, con
  pruebas de orden de carga, sin declaraciones duplicadas y arranque único.

## [0.1.0] - 2026-12-26

Primer instalador público de Vespera para Windows x64.

### Agregado

- Launcher nativo Tauri sobre WebView2 con la interfaz oscura (modos Básica y
  Experta), reproductor de música, Spotify+, mods desde Modrinth, shaders,
  mundos, servidores, cargadores y asistente de primera vez.
- Backend empaquetado con PyInstaller, sin pedir Python en la máquina del jugador.
- Cuenta de Microsoft por código de dispositivo (requiere Application ID
  aprobado y archivo `cliente_ms.txt`; ver `docs/PUBLICAR.md`).
