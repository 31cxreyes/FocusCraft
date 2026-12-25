# Arquitectura

## Capas

```
+-----------------------------------------------------------+
|  ui/  HTML + CSS + JS   (ventana Tauri / WebView2)        |
|  barra, rail de instancias, hero, panel, modal             |
+---------------------------+-------------------------------+
                            | HTTP en 127.0.0.1
+---------------------------v-------------------------------+
|  servidor.py   API local y archivos estáticos de ui/      |
|  /api/inicio /versiones /java /estado /mundos /servidores |
|  /api/jugar /matar /instancias /ajustes /abrir            |
+---------------------------+-------------------------------+
                            |
+---------------------------v-------------------------------+
|  nucleo/                                                  |
|    mojang.py     versiones, descargas, argumentos, launch |
|    catalogo.py   manifiesto de Mojang y Java por versión   |
|    java.py       JVMs del equipo y descarga de Temurin     |
|    instancias.py instancias, ajustes y migración           |
|    mundos.py     listar, respaldar, duplicar, importar     |
|    servidores.py servers.dat                              |
|    nbt.py        lector/escritor NBT                      |
|    estado.py     procesos vivos y Server List Ping         |
|    dedicado.py   servidor Forge propio + filtro de mods    |
+-----------------------------------------------------------+
```

## Por qué WebView2 y no Tkinter

- El estilo se escribe en CSS: fondo, tipografía, animaciones, estados.
- Se puede cambiar el diseño sin tocar Python.
- WebView2 viene con Windows 11; no hay dependencia que instalar.
- `escritorio/` es la cáscara nativa en Tauri v2: abre la ventana, arranca
  `servidor.py` o `panel.py` en un puerto libre de loopback y mata ese backend
  cuando la ventana se cierra. La UI se sigue sirviendo desde `ui/`.

## Flujo de arranque

```
1. ui pide /api/inicio       -> ajustes, instancias, Java, últimas versiones
2. usuario elige instancia    -> /api/mundos y /api/servidores de esa carpeta
3. usuario pulsa Jugar        -> POST /api/jugar {instancia}
4. servidor llama al núcleo   -> instalar() si falta la versión
5. comprueba Java             -> si falta, fase "falta-java" y la UI ofrece bajarlo
6. nucleo arma el comando     -> JVM + mainClass + argumentos + quickPlay
7. subprocess.Popen           -> stdout/stderr a logs/arranque.log
8. /api/estado consulta el PID -> botón cambia a "Jugando · salir"
```

Los pasos 4–7 corren en un hilo aparte: la interfaz nunca se bloquea.

## Modo teléfono

La app Android es una cáscara Tauri con una pantalla de conexión propia
(`movil/index.html`): no ejecuta Minecraft, solo muestra la UI de `ui/` contra
el backend de la PC.

```
Teléfono (Tauri Android)
  movil/index.html  ->  comando Rust conectar(url)
        |  ventana.navigate(http://IP:8765/?token=...)
        v
servidor.py --host 0.0.0.0 --puerto 8765
  /?token=   -> Set-Cookie focuscraft_token (HttpOnly) + 302 a /
  /api/*     -> exige cookie, cabecera X-FocusCraft-Token o ?token=
        |
        v
   misma API y ui/ que usa la PC
```

- `nucleo/remoto.py`: genera/lee `datos/token-telefono.txt`, valida cookie o
  cabecera con comparación de tiempo constante y arma el enlace de consola.
- En loopback (`--host 127.0.0.1`, valor por defecto) no hay clave: el
  launcher de PC sigue igual.
- En red local (`--host 0.0.0.0`) la clave es obligatoria; el enlace con
  `?token=` deja la cookie y limpia la URL.
- `ui/estilo.css` incluye un bloque `@media (max-width: 760px)`: rail como
  chips horizontales, una columna, sin hover y campos de 16 px.
- El APK debug permite HTTP en claro (`usesCleartextTraffic=true`); el proyecto
  Android se genera en `escritorio/gen/android/` (no versionado).
- Android 17+: `MainActivity.kt` pide `ACCESS_LOCAL_NETWORK` en tiempo de
  ejecución (declarado en el manifiesto); sin él la WebView da
  `ERR_LOCAL_NETWORK_PERMISSION_MISSING` al llamar a la IP de la PC. El parche
  reproducible vive en `escritorio/android/MainActivity.kt` + `parche.ps1`.
- `escritorio/.cargo/config.toml` compila el `.so` de `aarch64-linux-android`
  con `max-page-size=16384` para que Android 17 no marque incompatibilidad de
  16 KB. `compileSdk`/`targetSdk` quedan en 36 mientras el SDK local no tenga
  `android-37`.
- `remoto.ip_local()` ordena las IP del equipo (red doméstica antes que VPN)
  para que el enlace de consola apunte a la LAN real aunque WARP esté activo.

## Modelo de datos

```
datos/
  versions/<id>/          json + jar de cada versión instalada
  libraries/              dependencias por hash
  assets/                 recursos por hash
  java/temurin-<mayor>/   JRE bajados desde Adoptium
  instancias.json         ajustes + instancias
  instancias/<id>/juego/  .minecraft privado de esa instancia
      saves/              mundos
      mods/               mods (cuando se instalen)
      logs/               latest.log y arranque.log
  papelera/               instancias y mundos borrados
  respaldos/              .zip de mundos
  cache/                  manifiesto, Java detectado, descargas temporales
```

`instancias.json` guarda por instancia: nombre, versión, RAM, ancho, alto,
destino (`menu`, `mundo` o `servidor` con su valor), nota, `shaders`
(interruptor) y `graficos` (id de la placa elegida, vacío = automático). Si
existe el viejo `perfiles.json`, se migra una sola vez.

## Shaders

`nucleo/shaders.py` baja **Complementary Shaders - Reimagined** de Modrinth
(0.6 MB) y lo deja en `shaderpacks/` de la instancia. El interruptor no toca el
juego: escribe `config/oculus.properties`.

- `shaderPack=<archivo>.zip` y `enableShaders=true` → activados.
- `shaderPack=` vacío → apagados, el pack queda en disco.

Se aplica al instante desde Ajustes (`POST /api/shaders`) y otra vez antes de
lanzar (`sincronizar`), por si el juego estaba abierto y reescribió la config
al cerrarse. Si la descarga falla, el juego arranca igual sin shaders.

## Gráficos

Windows elige la placa **por ejecutable**, no por juego, en:

```
HKCU\Software\Microsoft\DirectX\UserGpuPreferences
    <ruta de java.exe>  =  "GpuPreference=2;"   alto rendimiento (dedicada)
    <ruta de java.exe>  =  "GpuPreference=1;"   ahorro de energía (integrada)
```

`nucleo/gpu.py` lista las placas con `Win32_VideoController`, las clasifica en
`dedicada` / `integrada` / `otra` y escribe esa clave para `java.exe` y
`javaw.exe` del runtime de la instancia. El selector guarda el id en
`graficos`; vacío borra la clave y deja decidir a Windows.

Se aplica al elegir (`POST /api/gpu`) y otra vez antes de lanzar, porque el
runtime puede cambiar si la instancia cambia de versión. Sin privilegios de
administrador: es `HKCU`, del usuario.

La VRAM no sale de `AdapterRAM`: ese campo es un entero de 32 bits y una placa
de 6 GB informa 4095 MB. `_vram_registro()` lee
`HardwareInformation.qwMemorySize` (QWORD) de la clase de vídeo y lo empareja
por `DriverDesc`; si no está esa clave, cae al valor de WMI.

## Fondo de pantalla

Ajustes → **Fondo de pantalla** → *Elegir imagen o vídeo*. El selector es el de
Windows (`System.Windows.Forms.OpenFileDialog`, sin dependencias nuevas) y el
archivo se **copia** a `datos/fondos/`, así que se puede borrar o mover el
original. Un solo fondo a la vez: al elegir otro se borra el anterior.

Formatos: `png jpg jpeg webp gif bmp` como imagen; `mp4 webm` como vídeo.
Máximo 250 MB. El ajuste vive en `instancias.json` (`ajustes.fondo`) y guarda
solo el nombre dentro de la carpeta, nunca la ruta elegida; `fondo.ruta()`
rechaza cualquier nombre que intente salir de `datos/fondos/`.

| ruta | qué hace |
| --- | --- |
| `GET /api/fondo` | tipo, nombre y si el archivo sigue existiendo |
| `GET /api/fondo/archivo` | sirve el archivo, con `Range` para que el vídeo no se baje entero |
| `POST /api/fondo/elegir` | abre el selector, copia y guarda |
| `POST /api/fondo/quitar` | vuelve al fondo de fábrica |

En la interfaz, un vídeo se monta como `<video muted loop autoplay>` dentro de
`#fondo`; una imagen va como `background-image`. `body.fondo-propio` suaviza el
velo radial para que el fondo se note.

## Registro

La pestaña **Registro** lee la cola de tres archivos, sin abrirlos para
escritura y sin bloquearlos aunque el juego esté escribiendo:

| fuente | archivo |
| --- | --- |
| `juego` | `instancias/<id>/juego/logs/latest.log` |
| `arranque` | `instancias/<id>/juego/logs/arranque.log` (stdout del proceso) |
| `servidor` | `cache/servidor.log` |

`nucleo/registro.py` se salta a los últimos 64 KB, descarta la primera línea
partida y devuelve como mucho 2000. La UI refresca cada 3 s mientras la pestaña
esté abierta y la casilla `auto` marcada; el filtro es local y colorea `WARN` y
`ERROR` sin interpretar nada.

El proceso del cliente se lanza con `CREATE_NO_WINDOW`: antes Java abría una
consola de Windows Terminal aparte porque es un ejecutable de consola.

## Panel del servidor

`panel.py` es un backend aparte, sin relación con el launcher grande. Levanta
su propio HTTP en `127.0.0.1`, sirve `panel/` y lo usa la ventana Tauri del
panel (`escritorio/panel-pc.bat`, 560×720). Al cerrar esa ventana se
mata el backend del panel, no el mundo: el servidor de Java queda vivo.

La interfaz tiene un solo botón principal que alterna: **Encender** cuando el
servidor está apagado y **Apagar** cuando está prendido o arrancando. Debajo
van dos botones secundarios: **Reiniciar servidor** (apaga guardando, levanta de
nuevo el túnel de playit y vuelve a prender) y **Desactivar VPN**, acompañado de
un selector con las opciones **Ambos**, **Proton** o **Cloudflare** (desactiva
solo la VPN elegida, sin cerrar sus apps, y después hace el mismo reinicio para
reconectar el servidor). Si hay jugadores
conectados, los dos piden confirmación antes de seguir. Mientras hay un reinicio
en curso los botones quedan deshabilitados y se muestra el error si algo falla.

`nucleo/control.py` es el que manda:

| fase | cómo se calcula |
| --- | --- |
| `apagado` | no responde el puerto y no hay proceso |
| `arrancando` | hay proceso (propio o externo) pero el puerto no contesta |
| `arriba` | el Server List Ping de `localhost:25565` responde |
| `deteniendo` | se mandó `stop` y el proceso todavía no terminó |

El arranque usa `dedicado.arrancar(..., entrada=True)`, que deja `stdin=PIPE`
para escribir `stop\n` y que el mundo se guarde. Si el servidor lo prendió otro
(consola, bat viejo, `vigilante.py`), se detecta por `Win32_Process` buscando
todos los `java.exe` cuya `CommandLine` trae `servidor-create` o la combinación
`user_jvm_args.txt` + `win_args.txt` + `nogui` + `datos\java` (el lanzador del
vigilante usa rutas relativas y `cwd` en `servidor-create`, por eso la línea de
comandos no nombra la carpeta). El panel maneja la lista completa de PIDs: puede
apagarlos guardando (ver abajo) o forzar con `POST /api/detener {"forzar": true}`,
que mata los procesos sin esperar el guardado.

Antes de prender el servidor, `control.agente()` levanta `playitd.exe` si está
apagado, con el secreto de `%LOCALAPPDATA%\playit_gg\playit.toml` y el log en
`datos/playit/daemon.log`. Así el túnel vuelve solo y el panel muestra
`Playit conectado/apagado` con un enlace para levantarlo a mano. Tanto el
agente como el dedicado se lanzan con el entorno de `nucleo/entorno.py`
(`sin_proxy()`), que quita `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`
y cualquier `*_PROXY` heredado: si WARP u otro VPN en modo proxy dejó esas
variables apuntando a `127.0.0.1:40000` y después se desconecta, los hijos no
quedan esperando a un proxy muerto.

### Estado deseado y vigilante

El autoarranque del vigilante quedó bajo un estado deseado explícito en
`datos/watchdog/deseado.txt`:

- `control.iniciar()` escribe `on` antes de lanzar el servidor y asegura el
  bucle del vigilante con `vigilante.py --ensure`.
- `control.detener()` escribe `off` desde el primer momento. Cuando el proceso
  del servidor termina de verdad, `_apagar_agente_al_terminar()` llama a
  `_soltar_agente_si_apagado()`, que cierra `playitd.exe` solo si el deseado
  sigue en `off` y no hay un reinicio en curso.
- Si el archivo no existe o vale `off`, `vigilante.py` no levanta servidor ni
  túnel. Al salir el bucle por esa condición borra `latido.txt` y libera el
  puerto candado `47654`, de modo que la tarea programada `FocusCraft-Vigilante`
  puede ejecutarse cada minuto sin prender nada al encender la PC.
- `vigilante.py --ensure` decide si falta el bucle por el puerto candado, no por
  la fecha de `latido.txt`: un latido reciente de un bucle ya muerto no impide
  relanzarlo después de un apagado y encendido rápido.
- Durante un reinicio, `_reiniciando_desde` impide que el `off` transitorio de
  `detener()` cierre el túnel; al volver a prender, `iniciar(..., _interno=True)`
  restaura `deseado.txt=on` y el agente se renueva una sola vez.

`control.reiniciar()` escribe antes el marcador
`datos/watchdog/pausa-panel.txt` con un token propio para que el vigilante no
toque servidor ni túnel (lo ignora mientras el archivo tenga menos de 300 s) y
corre `_reiniciar_en_hilo()` en un hilo: apaga guardando (por `stop` o por
parada externa), espera que muera el proceso y que el puerto deje de responder,
cierra a la fuerza cualquier `java.exe` del dedicado que haya quedado vivo,
relanza `playitd.exe` (`control.agente(datos, reiniciar=True)` mata todos los
agentes viejos, verifica que no quede ninguno y abre uno nuevo con entorno sin
proxies y flags `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP`) y vuelve a prender
el dedicado sin levantar el túnel dos veces. Al terminar borra el marcador solo
si el token sigue siendo el suyo. Si algo falla, guarda el motivo en
`error_reinicio` y lo muestra el panel.

### Desactivar VPN y reiniciar

`nucleo/vpn.py` (`apagar(cual)`) solo desconecta la conexión elegida: `proton`,
`cloudflare` o `ambos` (por defecto `ambos`), sin cerrar aplicaciones de VPN ni
detener sus servicios. WARP se consulta y desconecta con `warp-cli status` /
`warp-cli disconnect` cuando la opción incluye Cloudflare (si el CLI no está o
el demonio no responde, no hay nada que desconectar). Proton VPN se desconecta
por UI Automation sobre la ventana de `ProtonVPN.Client.exe` cuando la opción
incluye Proton. El guion de PowerShell `-STA` busca primero
`ConnectionCardDisconnectButton` (conectado) y después
`ConnectionCardConnectButton` (desconectado); para la ventana usa `EnumWindows`
sobre los PIDs de `ProtonVPN.Client`, la restaura con `ShowWindow` si estaba
oculta o minimizada y solo la vuelve a ocultar si fue él quien la abrió. Al
pulsar intenta `InvokePattern` y, si el control no lo expone, `TogglePattern`.
La confirmación se hace esperando hasta 25 s a que desaparezca el botón de
desconexión o a que `ProtectionTitle` deje de indicar protección; no usa
`LegacyIAccessiblePattern`. Nunca mata el proceso ni toca `ProtonVPN Service`.
La llamada externa tiene un límite de 75 s. Devuelve
`{"ok", "cual", "hechos", "fallos"}` con lo que hizo y lo que quedó pendiente.
`POST /api/vpn-reiniciar` acepta `{"cual": "proton"|"cloudflare"|"ambos"}` y
llama a `control.vpn_y_reiniciar()`, que ejecuta `vpn.apagar(cual)` y después
`control.reiniciar()` para reconectar servidor y túnel; el panel muestra el
detalle de la desconexión en el aviso.

### Apagar un servidor prendido fuera del panel

Un servidor lanzado por `servidor-oculto.py` o el `.bat` viejo puede no tener
tubo de entrada del panel. Para apagarlo guardando, `control._parar_externo()`
prueba primero `herramientas/parar-suave.py`, que le manda Ctrl+C a la consola
del proceso y espera el guardado; si el proceso no tiene una consola atacable,
usa `herramientas/parada/`:

```
datos\java\jdk-17\bin\java.exe --add-modules jdk.attach ^
  -cp herramientas\parada Cargador <pid> herramientas\parada\agente.jar
```

`Cargador` se pega a la JVM por el Attach API y le entrega `Agente`, que llama a
`System.exit(0)`. Eso dispara el shutdown hook del dedicado, que guarda jugadores,
mundos y las cuatro dimensiones. El log lo confirma con `Stopping server` y
`All dimensions are saved`. Necesita el JDK de `datos/java/jdk-17` porque el JRE
del juego no trae `jdk.attach`; el `runtime` sí.

### Servidor portable para otra PC

`herramientas/portable/` arma una carpeta autocontenida que se lleva el mundo a
cualquier Windows sin instalar nada:

```
python herramientas\portable\armar.py --jdk "C:\ruta\al\jdk-17"
```

Junta `Servidor` (mundo, 72 mods, configs), `java` (Temurin 17), `playit` con el
`playitd.exe` y el `playit.toml` del usuario, `parada` (agente y cargador), un
`java-parada` recortado con `jlink --add-modules java.base,jdk.attach` y los dos
.bat con su `LEEME.txt`. El `.bat` de arranque prende el túnel, comprueba que no
haya otro servidor de esa carpeta vivo y llama al Forge con `nogui`. El de
apagado busca el `java.exe` cuya línea de comandos contiene la carpeta, le
entrega el agente y espera a que el proceso muera antes de cerrar el túnel.

El túnel es el mismo secreto, así que **solo puede haber un playitd encendido a
la vez**. Al volver, se copia `Servidor\world` de la PC prestada antes de
prender el dedicado local, o el mundo se abre en dos lados y se pisan los
chunks.

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/api/estado` | fase, jugadores, ping, uptime, playit, reinicio y cola del log |
| POST | `/api/iniciar` | levanta playit y el dedicado; no espera el `Done` |
| POST | `/api/detener` | `stop` por stdin o guardado externo; con `forzar` mata un proceso externo |
| POST | `/api/reiniciar` | reinicia en segundo plano: apaga guardando, renueva túnel y prende |
| POST | `/api/vpn-reiniciar` | desactiva la VPN elegida (`cual`: `proton`, `cloudflare` o `ambos`) y después reinicia servidor y túnel |
| POST | `/api/agente` | levanta solo el agente de playit |

## Decisiones

- **Cero dependencias externas** en el motor: solo biblioteca estándar.
- **Idempotencia**: instalar dos veces no rompe nada; cada archivo se verifica
  por SHA-1 antes de darse por bueno.
- **Descarga paralela** con 8 hilos; 589 MB en 132 s medidos en este equipo.
- **Instancias aisladas**: cada una tiene su carpeta de juego. Un mundo roto no
  contamina a las demás.
- **Java por versión**: `catalogo.java_para()` traduce versión → Java mayor
  (8, 16, 17, 21, 25) y `java.elegir()` busca el exacto o uno más nuevo cuando
  el JSON lo permite.
- **NBT propio** para leer `level.dat` y `servers.dat` sin abrir el juego.
- **Descargas legales**: el repo nunca incluye jars ni assets; el launcher los
  pide a Mojang en el equipo del usuario.
- **Identidad offline** por ahora: UUID determinista. La build pública con
  OAuth de Microsoft irá aparte. El client id no se inventa: ver
  `docs/PUBLICAR.md`.
- **Datos del jugador** en `%APPDATA%\Vespera`, no junto al programa.
  Si hay una carpeta `datos/` vieja, se copia y se deja el original.

## API local

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/api/inicio` | ajustes, instancias (con Java), JVMs, últimas versiones |
| GET | `/api/versiones?tipo=&buscar=` | catálogo de Mojang filtrado |
| GET | `/api/java` | JVMs detectados (refresca) |
| GET | `/api/estado?instancia=` | fases y proceso de esa instancia |
| GET | `/api/mundos?instancia=` | mundos reales de la instancia |
| GET | `/api/shaders?instancia=` | pack instalado y si está activo |
| POST | `/api/shaders` | prende/apaga y baja el pack si falta |
| GET | `/api/gpu?instancia=` | placas detectadas, preferida y nivel actual |
| POST | `/api/gpu` | escribe la preferencia (`gpu` vacío = automático) |
| GET | `/api/log?instancia=&fuente=&lineas=` | cola del registro, solo lectura |
| GET | `/api/servidores?instancia=` | servidores guardados |
| GET | `/api/servidor?host=&puerto=` | latido real |
| POST | `/api/jugar` | prepara y arranca en un hilo |
| POST | `/api/matar` | cierra el proceso de la instancia |
| POST | `/api/instancias/crear` | nueva instancia |
| POST | `/api/instancias/ajustar` | nombre, versión, RAM, destino |
| POST | `/api/instancias/borrar` | a papelera |
| POST | `/api/ajustes` | nombre de jugador, última instancia |
| POST | `/api/java/instalar` | baja un Temurin en segundo plano |
| POST | `/api/mundos/subir?instancia=` | importa un .zip como cuerpo crudo |
| POST | `/api/mundos/respaldar` | .zip en `datos/respaldos` |
| POST | `/api/mundos/duplicar` | copia el mundo |
| POST | `/api/mundos/borrar` | a papelera |
| POST | `/api/servidores/agregar` | escribe `servers.dat` |
| POST | `/api/servidores/borrar` | quita el servidor |
| POST | `/api/abrir` | abre carpeta de juego, mundos o mods |

Todo se sirve solo en `127.0.0.1`. Las rutas que abren carpetas se validan
contra `datos/` para que la interfaz no pueda pedir cualquier ruta del disco.
