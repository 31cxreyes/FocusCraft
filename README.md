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
- Interfaz personalizable: fondo, tipografía y estilo propios.

## Qué no hace

- No incluye ni redistribuye archivos del juego. Todo se descarga en el equipo
  del usuario, desde los servidores oficiales.
- No incluye assets, texturas, sonidos, fuentes ni logotipos de Mojang.
- No vende nada ni acepta pagos.

## Estado

| Parte | Estado |
|---|---|
| Motor (versiones, descargas, arranque) | Funcionando |
| Perfiles | Pendiente |
| Interfaz personalizada | En diseño |
| Shaders (Iris + Sodium) | Pendiente |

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
lanzar_cli.py       prueba del motor desde consola
ui/                 interfaz (HTML/CSS sobre WebView2)
docs/               reglas de uso, arquitectura y hoja de ruta
pruebas/            pruebas del motor
herramientas/       scripts auxiliares
datos/              descargas y partidas (no se versiona)
```

## Licencia

MIT. Ver [LICENSE](LICENSE).

El código es propio. Minecraft es una marca de Mojang Studios / Microsoft.
Este proyecto no está afiliado a ellos. Antes de publicar o distribuir, lee
[docs/LEGAL.md](docs/LEGAL.md).
