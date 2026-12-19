# FocusCraft

Launcher de escritorio para Minecraft: Java Edition. Motor propio, sin
dependencias externas, pensado para que cualquiera instale la versión que
quiera y juegue sin pelearse con carpetas.

> **NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH
> MOJANG OR MICROSOFT.**

---

## Descargar

- **Launcher para Windows x64**: [FocusCraft-Launcher-Windows-x64.zip](https://github.com/31cxreyes/FocusCraft/releases/download/v0.1.0/FocusCraft-Launcher-Windows-x64.zip) (2.91 MB). Descomprimir en una carpeta fija y doble clic en **`FocusCraft.exe`** (o en `INICIAR.bat`). El ejecutable ya viene compilado en la raíz del zip.
- **Python 3.15.3 para Windows x64** (requisito): [python-3.15.3-amd64.exe](https://www.python.org/ftp/python/3.15.3/python-3.15.3-amd64.exe). En el instalador marcar **Add python.exe to PATH** y pulsar **Install Now**. Comprobar con `python --version` en `cmd`.
- Código fuente: [github.com/31cxreyes/FocusCraft](https://github.com/31cxreyes/FocusCraft).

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
- **Interfaz propia**: ventana nativa Tauri sobre WebView2, tipografía local,
  fondo intercambiable.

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
| Fabric + Iris + Sodium | Pendiente |
| Cuenta Microsoft (build pública) | Pendiente |

Probado en este equipo: 26.3 (Java 25), 1.20.6 (Java 21) y 1.8.9 (Java 8).

## Cómo se abre

En el zip publicado, doble clic en `FocusCraft.exe` (raíz de la carpeta
descomprimida) o en `INICIAR.bat`, que hace lo mismo. La ventana Tauri abre el
launcher y arranca su backend Python en un puerto libre de loopback; al
cerrarla se apaga ese backend.

En el repo de desarrollo, doble clic en `escritorio\iniciar-pc.bat` (o en
`escritorio\target\release\focuscraft-escritorio.exe`).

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
2. En el teléfono: abrir la app FocusCraft, escribir la dirección de la PC y la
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

1. Crea una instancia con **+ Nueva instancia**, elige versión y nombre.
2. Pulsa **Jugar**. La primera vez descarga esa versión y, si hace falta, su
   Java. Las siguientes arranca en segundos.
3. En el panel derecho están **Mundos**, **Servidores** y **Ajustes** de la
   instancia activa.
4. En **Ajustes** puedes cambiar versión, RAM y otros ajustes, o borrar
   la instancia (va a `datos/papelera`).

Atajos: `Enter` juega, `Esc` cierra el menú desplegable, el modal o la ventana.

## Estructura

```
nucleo/mojang.py     manifiesto, descargas, reglas, classpath, arranque
nucleo/catalogo.py   catálogo de versiones y Java que pide cada una
nucleo/java.py       detección de JVMs y descarga de Temurin
nucleo/instancias.py instancias y ajustes (migra perfiles.json)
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
herramientas/        revisión previa a publicar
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
