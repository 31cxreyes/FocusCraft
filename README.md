# FocusCraft

Launcher de escritorio para Minecraft: Java Edition. Motor propio, sin
dependencias externas, con perfiles por versión y soporte de mods y shaders.

> **NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH
> MOJANG OR MICROSOFT.**

---

## Qué hace

- Descarga y arranca **cualquier versión publicada** de Minecraft: Java Edition
  desde los servidores oficiales de Mojang.
- Perfiles separados: una versión distinta por perfil, con su propia RAM,
  carpeta de juego y mods.
- Soporte de `inheritsFrom`, así que los cargadores (Fabric, Quilt) se resuelven
  igual que una versión normal.
- Interfaz personalizada: fondo, tipografía y estilo propios.
- Latido real del servidor (Server List Ping): versión, protocolo, jugadores y
  latencia en la barra inferior.

## Qué no hace

- No incluye ni redistribuye archivos del juego. Todo se descarga en el equipo
  del usuario, desde los servidores oficiales.
- No incluye assets, texturas, sonidos, fuentes ni logotipos de Mojang.
- No vende nada ni acepta pagos.

## Estado

| Parte | Estado |
|---|---|
| Motor (versiones, descargas, arranque) | Funcionando |
| Interfaz (ventana, perfiles, latido) | Funcionando |
| Mods y shaders (Iris + Sodium) | Pendiente |

## Cómo se abre

Doble clic en `iniciar.bat`. Levanta el servidor local, abre la ventana
1280x760 sobre Edge en modo aplicación y pinta la barra de título del mismo
color que la interfaz.

Para probar solo la interfaz en el navegador:

```bat
python servidor.py
:: abrir http://127.0.0.1:8765/
```

## Requisitos

- Windows 10 u 11 (x86_64)
- Python 3.12 o superior
- Una copia legítima del juego para jugar en servidores oficiales

## Uso

```bat
python lanzar_cli.py --listar
python lanzar_cli.py --version 26.3 --user <tu_nombre> --check
python lanzar_cli.py --version 26.3 --user <tu_nombre> --ram 4096
```

`--check` muestra el comando de arranque sin ejecutarlo.

## Estructura

```
nucleo/mojang.py    manifiesto, descargas, reglas, classpath, arranque
nucleo/perfiles.py  perfiles: versión, RAM, carpeta, servidor
nucleo/estado.py    latido del servidor y procesos vivos
servidor.py         API local en 127.0.0.1 y estáticos de ui/
ventana.py          ventana de Edge en modo app, sin marco visible
iniciar.bat         abre todo con doble clic
lanzar_cli.py       prueba del motor desde consola
ui/                 HTML, CSS y JS (fondo, tipografía, perfiles)
ui/fuentes/         Marcellus, Manrope, JetBrains Mono (no se versionan)
docs/               reglas de uso, arquitectura y hoja de ruta
pruebas/            23 pruebas del motor, perfiles y protocolo
herramientas/       revisión previa a publicar
datos/              descargas y partidas (no se versiona)
```

## Fondo

La interfaz usa `ui/fondo.png` si existe y cae a un fondo de papel si no.
No se versiona: es arte del usuario. `ui/fondo.mp4` también se detecta, pero
la animación sutil (motas de tinta, pulso del servidor) ya la hace el CSS.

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
Este proyecto no está afiliado a ellos. Antes de publicar o distribuir, lee
[docs/LEGAL.md](docs/LEGAL.md).
