# Servidor dedicado

El documento completo y actualizado del servidor local vive en:

```
C:\Users\31cxreyes\Documents\Minecraft\SERVIDOR-LOCAL.md
```

(relativo a este repo: `..\..\SERVIDOR-LOCAL.md`)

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
| Tunel | playit.gg `cried-opening.tun.ply.gg` |
| Datos | `..\Launcher Servidor\servidor-create` (junction en `datos\servidor-create`) |
| Watchdog | tarea `FocusCraft-Vigilante`, cada minuto |

La lista completa de mods esta en `C:\Users\31cxreyes\Documents\Minecraft\Listademods.txt`.
Regla de mantenimiento: no apagar, reiniciar ni mover el servidor ni `playitd` con jugadores conectados.
