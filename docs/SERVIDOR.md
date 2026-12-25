# Servidor dedicado

El documento completo y actualizado del servidor local vive fuera del repo,
en la carpeta que contiene este proyecto:

```
..\SERVIDOR-LOCAL.md
```

Resumen rapido:

| Dato | Valor |
| --- | --- |
| Minecraft | 1.20.1 |
| Forge | 47.4.28 |
| Java | Temurin 17 (`datos\java\jdk-17`) |
| Puerto | 25565 |
| Jugadores | 8 |
| Cuentas | offline (`online-mode=false`) |
| Memoria | 5 GB (`-Xms2G -Xmx5G`) |
| Mods | 117 servidor / 137 cliente |
| Tunel | playit.gg (la direccion de tu tunel queda en tu copia local, no en el repo) |
| Datos | `..\Launcher Servidor\servidor-create` (junction en `datos\servidor-create`) |
| Watchdog | tarea `FocusCraft-Vigilante`, cada minuto |
| Autoarranque | `datos\watchdog\deseado.txt` (`on` solo si el panel encendió; `off` o ausente no prende nada) |

La lista completa de mods esta en `Listademods.txt`, junto a este proyecto.
Regla de mantenimiento: no apagar, reiniciar ni mover el servidor ni `playitd` con jugadores conectados.

El panel escribe `deseado.txt=on` al encender y `off` al apagar. El vigilante
solo actúa con `on`; al salir por `off` borra `latido.txt` y libera el puerto
candado `47654`. Su tarea programada puede seguir ejecutándose al encender la
PC sin levantar el servidor. En un reinicio desde el panel el deseado pasa
brevemente a `off`, pero el agente no se cierra hasta que el reinicio termina y
vuelve a quedar en `on`.
