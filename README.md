# Vespera

Launcher de escritorio para Minecraft: Java Edition. Motor propio, sin
dependencias externas, pensado para que cualquiera instale la versión que
quiera y juegue sin pelearse con carpetas.

> **NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH
> MOJANG OR MICROSOFT.**

---

## Descargar

- **Launcher para Windows x64**: [FocusCraft-Launcher-Windows-x64.zip](https://github.com/31cxreyes/FocusCraft/releases/download/v0.1.0/FocusCraft-Launcher-Windows-x64.zip) (2.91 MB). Descomprimir en una carpeta fija y doble clic en **`Vespera.exe`** (o en `INICIAR.bat`; si venís de un zip anterior, `FocusCraft.exe`). El ejecutable ya viene compilado en la raíz del zip.
- **Python 3.15.3 para Windows x64** (requisito): [python-3.15.3-amd64.exe](https://www.python.org/ftp/python/3.15.3/python-3.15.3-amd64.exe). En el instalador marcar **Add python.exe to PATH** y pulsar **Install Now**. Comprobar con `python --version` en `cmd`.
- Código fuente: [github.com/31cxreyes/FocusCraft](https://github.com/31cxreyes/FocusCraft) (repositorio histórico; el producto ahora se llama **Vespera**).

---

## Qué hace

- **Cualquier versión publicada**: lee el manifiesto oficial de Mojang y deja
  elegir entre todas las estables y snapshots, con buscador. No hay versión
  fija.
- **Instancias separadas**: cada una tiene su versión, su RAM, su carpeta de
  juego y sus mundos. Una instancia rota no toca a las demás.
- **Java automático**: detecta los Java del equipo, elige el que pide cada
  versión y, si falta, descarga un Temurin JRE de Adoptium dentro de `datos/`.
- **Mundos**: lista los mundos reales de la instancia (leyendo `level.dat`),
  abre su carpeta, hace respaldo `.zip`, duplica, borra a papelera e importa
  un `.zip` desde el navegador.
- **Servidores**: agrega y quita servidores de `servers.dat`, y mide el latido
  real (Server List Ping) con versión, jugadores y latencia.
- **Entrada directa**: el botón Jugar abre el menú del juego; desde Mundos se
  entra directo a un mundo y desde Servidores se conecta directo con
  `--quickPlay*` de Mojang.
- **Nombre de jugador** configurable, con UUID offline determinista.
- **Cargadores**: Vanilla, Forge, NeoForge, Fabric y Quilt para cualquier
  versión de Minecraft. El asistente lista las versiones disponibles de cada
  uno y el instalador oficial se encarga del resto.
- **Asistente de primera vez**: si no hay instancias, guía paso a paso
  (Java, versión, cargador, RAM y nombre) en modo guiado o experto. Se puede
  reabrir desde Ajustes.
- **Interfaz propia**: ventana nativa Tauri sobre WebView2, barra lateral de
  iconos, paneles desplegables, tipografía local y fondo intercambiable.
- **Música sin anuncios**: buscador integrado (yt-dlp baja solo a `datos/musica/`
  si falta), cola, favoritos y listas. Usa un solo `<audio>` del WebView para
  gastar poca RAM. Los directos en vivo se filtran porque el reproductor no
  soporta HLS.
- **Spotify +**: pestaña extra en Música para pegar enlaces o buscar canciones,
  álbumes, playlists y artistas de Spotify (metadatos públicos, sin cuenta).
  El audio se mapea a la mejor coincidencia de YouTube y suena en el mismo
  reproductor, sin anuncios.

## Qué no hace

- No incluye ni redistribuye archivos del juego. Todo se descarga en el equipo
  del usuario desde los servidores oficiales de Mojang.
- No incluye assets, texturas, sonidos, fuentes ni logotipos de Mojang.
- No vende nada ni acepta pagos.
- Esta build usa identidad offline. Sirve para un jugador y para servidores en
  modo offline; entrar a servidores premium requiere la build con OAuth de
  Microsoft (pendiente).

## Estado

| Parte | Estado |
|---|---|
| Motor: versiones, descargas, Java, arranque | Funcionando |
| Instancias, mundos y servidores | Funcionando |
| Interfaz (rail, hero, panel, modal) | Funcionando |
| App Android (control remoto por Wi-Fi) | Funcionando |
| Spotify + (enlaces, búsqueda y playlists) | Funcionando |
| Spotify + (enlaces, b?squeda y playlists) | Funcionando |
| Fabric + Iris + Sodium | Pendiente |
| Cuenta Microsoft (build pública) | Pendiente |

Probado en este equipo: 26.3 (Java 25), 1.20.6 (Java 21) y 1.8.9 (Java 8).

## Cómo se abre

En el zip publicado, doble clic en `Vespera.exe` (raíz de la carpeta
descomprimida) o en `INICIAR.bat`, que hace lo mismo. La ventana Tauri abre el
launcher y arranca su backend Python en un puerto libre de loopback; al
cerrarla se apaga ese backend.

En el repo de desarrollo, doble clic en `escritorio\iniciar-pc.bat` (o en
`escritorio\target\release\focuscraft-escritorio.exe`, nombre interno del crate).

El panel del servidor se abre con `escritorio\panel-pc.bat`.

Si falta el ejecutable, compilar una vez con `escritorio\compilar.bat`
(requiere Rust y las herramientas de compilación de Visual Studio).

Para probar solo la interfaz en el navegador:

```bat
python servidor.py
:: abrir http://127.0.0.1:8765/
```

### Desde el teléfono

La app Android (Tauri) es un control remoto de la PC: abre la misma interfaz
de `ui/` contra el backend de la PC; no ejecuta Minecraft en el teléfono.

1. En la PC: doble clic en `escritorio\servidor-telefono.bat`. Exige clave y
   muestra el enlace `http://IP-DE-TU-PC:8765/?token=...`.
2. En el teléfono: abrir la app Vespera, escribir la dirección de la PC y la
   clave que muestra la consola, y pulsar **Conectar**.
3. La app guarda la cookie de sesión y muestra el launcher completo.

La clave queda en `datos\token-telefono.txt` (no se versiona). El launcher de
PC en loopback sigue entrando sin clave. Detalles de compilación del APK en
`escritorio\LEEME.md`.

## Requisitos

- Windows 10 u 11 (x86_64)
- [Python 3.15.3 para Windows x64](https://www.python.org/ftp/python/3.15.3/python-3.15.3-amd64.exe) (cualquier 3.12 o superior sirve), instalado con **Add python.exe to PATH** marcado
- Microsoft Edge con WebView2 (viene con Windows 11)
- Rust y Visual Studio Build Tools solo para recompilar `escritorio/`
- Una copia legítima del juego para jugar en servidores oficiales

## Uso

1. La primera vez se abre el asistente: revisa Java, elige versión y cargador
   (Vanilla, Forge, NeoForge, Fabric o Quilt), poné nombre y RAM, y creá la
   instancia. En modo experto podés ajustar carpeta y detalles a mano.
2. Pulsa **Jugar**. La primera vez descarga esa versión, el cargador y, si
   hace falta, su Java. Las siguientes arranca en segundos.
3. La barra lateral de iconos abre **Instancias**, **Mundos**, **Servidores**,
   **Mods**, **Registro**, **Música** y **Ajustes**. Cada botón muestra su
   nombre al pasar el mouse.
4. En **Ajustes** puedes cambiar versión, RAM, shaders, GPU, o borrar
   la instancia (va a `datos/papelera`). Desde ahí también se reabre el
   asistente.
5. En **Música** buscás canciones, las agregás a la cola, las marcás como
   favoritas y armás listas. La barra del reproductor queda abajo mientras
   navegás.

Atajos: `Enter` juega, `Esc` cierra el menú desplegable, el modal o el panel.

### Servidor local para probar

Para probar el launcher contra un servidor propio sin tocar el que ya corre
con el túnel de playit:

```bat
jugar-servidor.bat
python herramientas\jugar-servidor.py --probar
```

- Si el puerto 25565 ya responde, el script no toca nada: solo informa que el
  servidor está arriba.
- Si no está, prepara el dedicado (Forge + mods del servidor), lo prende con
  la consola conectada y espera a que abra. `Ctrl+C` manda `stop` y guarda el
  mundo antes de cerrar.
- Opciones: `--ram 4G` (solo cuando hay que prenderlo), `--limite 300`,
  `--instancia create`.
- No inicia ni detiene `playitd`; para jugar con amigos se usa
  `iniciar-servidor.bat` como siempre.

## Estructura

```
nucleo/mojang.py     manifiesto, descargas, reglas, classpath, arranque
nucleo/catalogo.py   catálogo de versiones y Java que pide cada una
nucleo/java.py       detección de JVMs y descarga de Temurin
nucleo/instancias.py instancias y ajustes (migra perfiles.json)
nucleo/cargadores.py listas e instalacion de Vanilla/Forge/NeoForge/Fabric/Quilt
nucleo/musica.py     busqueda, resolucion de audio y listas (yt-dlp)
nucleo/dedicado.py   servidor dedicado del paquete Create (prender, parar, mods)
nucleo/mundos.py     listar, respaldar, duplicar, borrar e importar mundos
nucleo/servidores.py leer y escribir servers.dat
nucleo/nbt.py        lector/escritor NBT propio
nucleo/estado.py     procesos vivos y latido de servidores
servidor.py          API local en 127.0.0.1 y estáticos de ui/
panel.py             API local del panel del servidor
escritorio/          launcher nativo Tauri/WebView2 (fuente, bats, release)
escritorio/iniciar-pc.bat  abre el launcher
escritorio/panel-pc.bat    abre el panel del servidor
escritorio/servidor-telefono.bat  backend en red local para el telefono
escritorio/android/  parche reproducible del proyecto Android generado
escritorio/.cargo/config.toml  alineacion 16 KB del .so en aarch64
movil/               pantalla de conexion de la app Android
nucleo/remoto.py     clave, cookie y enlace para el telefono
lanzar_cli.py        prueba del motor desde consola
ui/                  HTML, CSS y JS (rail, hero, panel, modal)
ui/fuentes/          Marcellus, Manrope, JetBrains Mono (no se versionan)
panel/               HTML, CSS y JS del panel del servidor
docs/                estilo, arquitectura, legal y hoja de ruta
pruebas/             pruebas del motor, instancias y protocolo
herramientas/        revisión previa a publicar, servidor de prueba (jugar-servidor.py)
datos/               descargas, Java, instancias y partidas (no se versiona)
```

## Pruebas

```bat
python -m unittest discover -s pruebas -p "test_*.py"
```

Motor y backends Python usan solo la biblioteca estándar. Las pruebas de
NBT, instancias, mundos y servidores no necesitan internet.

## Fondo y tipografías

La interfaz usa `ui/fondo.png` si existe y cae a un fondo de papel si no. No se
versiona: es arte del usuario. Las fuentes van en `ui/fuentes/` y tampoco se
versionan; si faltan, el CSS cae a Times New Roman, Segoe UI y Consolas.

## Antes de publicar

- Sin archivos de Mojang en el repo.
- Sin datos de usuario ni partidas.
- Descargas siempre desde servidores oficiales o Adoptium.
- Revisar `herramientas/revisar-publicacion.py`.

Leé [docs/LEGAL.md](docs/LEGAL.md) antes de distribuir.

## Licencia

MIT. Ver [LICENSE](LICENSE).

## Documentación

- [docs/ESTILO.md](docs/ESTILO.md) — sistema visual completo, tokens y prompts
  para reproducir el estilo en cualquier chat.
- [docs/LEGAL.md](docs/LEGAL.md) — reglas de uso de Mojang y estrategia de
  publicación.
- [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) — capas y flujo de arranque.
- [docs/HOJA-DE-RUTA.md](docs/HOJA-DE-RUTA.md) — qué está hecho y qué sigue.

El código es propio. Minecraft es una marca de Mojang Studios / Microsoft.
Este proyecto no está afiliado a ellos.
