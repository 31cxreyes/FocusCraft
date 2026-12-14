# Arquitectura

## Capas

```
+-----------------------------------------------------------+
|  ui/  HTML + CSS + JS   (Edge en modo app / WebView2)     |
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
- La ventana se abre con `msedge --app=`, sin barra de navegador, y
  `ventana.py` pinta la barra de título con DWM.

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
destino (`menu`, `mundo` o `servidor` con su valor), nota y `shaders`
(interruptor). Si existe el viejo `perfiles.json`, se migra una sola vez.

## Shaders

`nucleo/shaders.py` baja **Complementary Shaders - Reimagined** de Modrinth
(0.6 MB) y lo deja en `shaderpacks/` de la instancia. El interruptor no toca el
juego: escribe `config/oculus.properties`.

- `shaderPack=<archivo>.zip` y `enableShaders=true` → activados.
- `shaderPack=` vacío → apagados, el pack queda en disco.

Se aplica al instante desde Ajustes (`POST /api/shaders`) y otra vez antes de
lanzar (`sincronizar`), por si el juego estaba abierto y reescribió la config
al cerrarse. Si la descarga falla, el juego arranca igual sin shaders.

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
  OAuth de Microsoft irá aparte.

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
