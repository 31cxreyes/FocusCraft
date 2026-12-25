# Vespera Escritorio (Tauri)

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

`compilar.bat` genera `target\release\Vespera.exe` (~9 MB).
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

- `VESPERA_RAIZ` / `FOCUSCRAFT_RAIZ`: carpeta del proyecto si el .exe queda lejos.
- `VESPERA_PYTHON` / `FOCUSCRAFT_PYTHON`: ruta a `python.exe`/`pythonw.exe`.
- `VESPERA_BACKEND` / `FOCUSCRAFT_BACKEND`: ejecutable empaquetado que reemplaza al script.

## Modo teléfono (Android)

La app Android es un control remoto: muestra la misma interfaz de `ui/` contra
el backend de la PC. No lleva Java ni Minecraft dentro del teléfono.

### En la PC

```bat
escritorio\servidor-telefono.bat
```

Arranca `servidor.py --host 0.0.0.0 --puerto 8765`, exige clave y muestra en
consola el enlace para el teléfono:

```
http://192.168.0.128:8765/?token=...
```

La clave se guarda en `%APPDATA%\Vespera\token-telefono.txt` (no se versiona). El backend
en loopback (`iniciar-pc.bat` / `panel-pc.bat`) sigue sin pedir clave.
Si el teléfono no llega por Wi-Fi, revisar que el firewall de Windows permita
Python en redes privadas; como alternativa para pruebas está
`adb reverse tcp:8765 tcp:8765` y usar `127.0.0.1:8765` en la app.

### En el teléfono

1. Instalar el APK debug
   (`escritorio\gen\android\app\build\outputs\apk\universal\debug\app-universal-debug.apk`).
2. Abrir Vespera. En Android 17 aparece el diálogo "¿Permitir que Vespera
   encuentre dispositivos cercanos…?" (`ACCESS_LOCAL_NETWORK`): aceptar una vez.
3. Escribir la dirección de la PC (o pegar el enlace completo) y la clave;
   pulsar **Conectar**.
4. La WebView entra con `/?token=...`, recibe la cookie HttpOnly y redirige a
   `/`; desde ahí la interfaz usa la misma API que en la PC.

La pantalla de conexión vive en `movil/index.html` y se empaqueta con
`tauri.android.conf.json` (`frontendDist: ../movil`). El permiso de Internet y
`usesCleartextTraffic` en debug ya vienen en el proyecto generado.

Android 17 (SDK 37) bloquea la red local sin el permiso de tiempo de ejecución
`android.permission.ACCESS_LOCAL_NETWORK`; si falta, la WebView falla con
`net::ERR_LOCAL_NETWORK_PERMISSION_MISSING`. `MainActivity.kt` lo declara en el
manifiesto y lo pide en `onCreate` (texto literal porque `compileSdk 36` aún no
trae la constante). Las fuentes versionadas de ese parche están en
`escritorio/android/` y se reaplican con:

```powershell
powershell -ExecutionPolicy Bypass -File escritorio\android\parche.ps1
```

`nucleo/remoto.py` (`ip_local`) prefiere una IP de red doméstica
(`192.168.*`, luego `10.*`, luego `172.16-31.*`) sobre adaptadores VPN como
Cloudflare WARP (`10.2.0.2`), para que la consola muestre la IP correcta.

### Compilar el APK

Requiere JDK 17, Android SDK (platform 36, build-tools 36.0.0), NDK
27.3.13750724, Rust con los targets Android y Node para el CLI de Tauri.

```bat
set JAVA_HOME=%LOCALAPPDATA%\Android\jdk-17
set ANDROID_HOME=%LOCALAPPDATA%\Android\Sdk
set NDK_HOME=%LOCALAPPDATA%\Android\Sdk\ndk\27.3.13750724
cd escritorio
npx tauri android build --debug --apk --target aarch64
```

`gen/android/` es generado y no se versiona. Tras un `tauri android init`:

- Si el SDK local solo tiene `android-36`, dejar `compileSdk = 36` y
  `targetSdk = 36` en `gen/android/app/build.gradle.kts` (el init de Tauri
  2.13 escribe 37).
- Aplicar el parche de `escritorio\android\parche.ps1` (permiso de red local +
  `MainActivity.kt`).

`escritorio/.cargo/config.toml` agrega `-Wl,-z,max-page-size=16384` al target
`aarch64-linux-android` para que `libfocuscraft_escritorio_lib.so` quede alineado
a páginas de 16 KB; sin eso Android 17 muestra el aviso "Esta app no es
compatible con 16 KB" al abrir el APK debug.

## Empaquetar e instalar

- `bundle.active` está en `true` y el objetivo es NSIS.
- El backend se empaqueta con PyInstaller como `vespera-backend.exe`
  (tambien se acepta el nombre viejo `focuscraft-backend.exe`).
- El instalador para jugadores se arma en Windows con
  `herramientas\construir-instalador.bat`. Pasos e id de Microsoft:
  `docs/PUBLICAR.md`.
