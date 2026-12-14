# Servidor dedicado

El launcher puede levantar un servidor Forge propio para que entren los amigos
sin depender de abrir un mundo LAN. Corre en esta PC, en la carpeta
`datos/servidor-create`, y comparte los mods con la instancia `create`.

## Que arma

| Pieza | Valor |
| --- | --- |
| Minecraft | 1.20.1 |
| Forge | 47.4.28 |
| Java | Temurin 17 (el que baja el propio launcher) |
| Puerto | 25565 |
| Memoria | 5 GB (`user_jvm_args.txt`) |
| Jugadores | 8 |
| Modo | offline (`online-mode=false`), nombres libres |

El servidor lleva **69 mods**: los 86 de la instancia menos 17 que solo pintan
en el cliente (Embeddium, Oculus, JEI, Jade, JourneyMap, EntityCulling,
ImmediatelyFast, AppleSkin, MouseTweaks, Controlling, Searchables,
BetterAdvancements, SimplyTooltips, Sound Physics, Traveller's Titles,
Falling Leaves y e4mc). La lista vive en `nucleo/dedicado.py` (`CLIENTE`).

El cliente puede tener los 86: Forge acepta mods de cliente que el servidor no
tiene. Lo que no acepta es un mod del servidor que le falte al cliente.

## Preparar

```powershell
python herramientas/dedicado.py preparar
```

Hace tres cosas idempotentes: corre el instalador de Forge en modo servidor,
copia los mods y escribe `server.properties`, `user_jvm_args.txt`, `eula.txt`
e `iniciar.bat`.

## Prender y apagar

```powershell
python herramientas/dedicado.py arrancar --esperar   # abre y espera el "Done"
python herramientas/dedicado.py estado               # resumen + ultimas lineas
python herramientas/dedicado.py detener              # cierra el java del servidor
```

Tambien se puede abrir `datos/servidor-create/iniciar.bat` con doble clic.
El log sale en `datos/cache/servidor.log`.

## Ajustes utiles

`datos/servidor-create/server.properties`:

- `allow-flight=true` — hace falta para el jetpack de Create.
- `view-distance=8` y `simulation-distance=6` — el equipo tambien corre el
  cliente con 6 GB, asi que no conviene subirlo.
- `max-tick-time=-1` — un tick largo de Create no tira el servidor abajo.
- `online-mode=false` — nombres sin premium. Mantener: los amigos entran sin
  cuenta de Microsoft.

## Tunel fijo (playit.gg)

El servidor se expone con el agente de playit, que queda corriendo como
proceso de usuario:

```powershell
datos/playit/playitd.exe --socket-path "\\.\pipe\focusplayit"
datos/playit/playit-v1.exe --socket-path "\\.\pipe\focusplayit" status
```

El primer uso pide reclamar el agente:

```powershell
datos/playit/playit-v1.exe --socket-path "\\.\pipe\focusplayit" setup
```

Imprime `https://playit.gg/claim/<codigo>`. Se abre, se inicia sesion y queda
vinculado. Despues, en el panel de playit.gg, se crea un tunel **Minecraft
Java** apuntando a `localhost:25565`. La direccion que da (algo como
`nombre.playit.gg`) es fija: no cambia al reiniciar el servidor ni la PC.

## Como entra cada uno

- **Esta PC**: `localhost` en Minecraft (o `localhost:25565`).
- **Amigo**: `cried-opening.tun.ply.gg`, Minecraft 1.20.1, Forge 47.4.28,
  Java 17 y los mismos mods. El `.mrpack` o el zip de `datos/compartir/` ya los
  trae, junto con `LEEME-ENTRAR.txt`.

## Prender todo junto

`iniciar-servidor.bat` en la raiz del proyecto: levanta el agente de playit si
no esta corriendo y despues el servidor en primer plano. Cerrar la ventana
apaga el mundo; el tunel sigue publicado pero sin respuesta hasta que vuelva a
arrancar.
