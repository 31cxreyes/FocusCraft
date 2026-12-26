# Publicar Vespera

Guia para armar el instalador de Windows, publicar releases y actualizaciones,
mantener el sitio web y dejar lista la cuenta de Microsoft.
El modo offline no se cambia aqui.

> **NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH
> MOJANG OR MICROSOFT.**

## Que obtiene el jugador

- Un instalador NSIS (`Vespera_…_x64-setup.exe`) generado por Tauri.
- `Vespera.exe` (ventana) y `vespera-backend.exe` (motor). El backend lleva
  Python adentro: el jugador no instala Python.
- Datos en `%APPDATA%\Vespera` (instancias, mundos, Java, musica, cuenta).
  Si habia datos junto al programa, se copian ahi y la carpeta vieja se deja.

## Armar el instalador en Windows

Esta maquina de publicacion si necesita las herramientas de desarrollo.
El jugador no.

1. Python 3.12 o superior, en PATH.
2. Rust estable y Visual Studio Build Tools (carga de C++).
3. Node.js 22 (CLI de Tauri).
4. Opcional: `cliente_ms.txt` en la raiz del repo, con el Application
   (client) ID. Ver la seccion siguiente.

```bat
herramientas\construir-instalador.bat
```

Eso:

1. Empaqueta `backend.py` con PyInstaller (`dist\vespera-backend.exe`).
2. Compila la ventana Tauri con bundle NSIS e incluye `vespera-backend.exe`.
3. Copia el instalador y los `.exe` a `dist\`.

Tambien se puede disparar el workflow de GitHub **empaquetar**
(`workflow_dispatch`) en `windows-latest`.

Salida esperada:

```
dist\vespera-backend.exe
dist\Vespera.exe
dist\Vespera_0.1.0_x64-setup.exe
```

El nombre exacto del setup lo pone Tauri/NSIS.

### Si solo queres el backend

```bat
python -m pip install pyinstaller
python herramientas\empaquetar_backend.py
```

## Id de aplicacion de Microsoft

El codigo **no** trae un client id. `nucleo/cuenta.py` deja `CLIENTE = ""`.
No hay que inventar un GUID ni reutilizar el del launcher oficial.

Hace falta **tu** Application (client) ID, y Mojang tiene que aprobarlo.
Hasta entonces el inicio de sesion de Microsoft muestra que falta el id.
El modo de cuenta por defecto no se toca en este cambio.

### 1. Registrar la app en Azure / Microsoft Entra

1. Entra a [https://portal.azure.com](https://portal.azure.com) con una
   cuenta Microsoft personal.
2. Abri **App registrations** → **New registration**.
3. Nombre: `Vespera`. El formulario de Mojang rechaza nombres que
   contengan Mojang, Minecraft, Microsoft, Live, Xbox, Discord o Hypixel.
4. Tipos de cuenta: **Personal Microsoft accounts only**.
5. Redirect URI: plataforma **Mobile and desktop applications**, valor
   `https://login.microsoftonline.com/common/oauth2/nativeclient`.
   El flujo de codigo de dispositivo no usa redirect, pero Azure lo pide
   para clientes publicos.
6. En **Authentication**, pone **Allow public client flows** en **Yes**.
   Sin eso Microsoft responde `AADSTS70002`.
7. En **Overview**, copia:
   - **Application (client) ID** (GUID)
   - **Directory (tenant) ID** (GUID)

No hace falta client secret. El launcher es un cliente publico.

El codigo pide el scope `XboxLive.signin offline_access` contra
`https://login.microsoftonline.com/consumers/oauth2/v2.0`. Tiene que ser
el tenant `consumers`, no un tenant de organizacion.

### 2. Pedir aprobacion a Mojang

Las apps creadas despues de mayo 2023 no pueden canjear el token de
Minecraft hasta que Mojang las agrega a su lista.

Formulario oficial: [https://aka.ms/mce-reviewappid](https://aka.ms/mce-reviewappid)

Completa, una sola vez:

- Application (client) ID
- Directory (tenant) ID
- el correo de la misma cuenta de Azure
- sitio o repo del proyecto
- justificacion: launcher de escritorio para Minecraft: Java Edition que
  autentica al jugador, comprueba que la cuenta posee el juego y lanza
  la sesion oficial

Mojang revisa una vez por semana. Mandar el formulario varias veces no
acelera nada. El contacto oficial esta en el articulo de ayuda de
Minecraft sobre la revision de AppID.

El propio formulario dice que no aprueban apps que salteen autenticacion,
la comprobacion de licencia u otras medidas de seguridad. Eso lo tenes
que tener en cuenta cuando decidas el modo offline; este cambio no lo
modifica.

### 3. Entregar el id al launcher

Cualquiera de estas vias, en este orden:

1. Variable de entorno `VESPERA_MS_CLIENT_ID`.
2. `%APPDATA%\Vespera\cliente_ms.txt`
3. `cliente_ms.txt` junto a `Vespera.exe`
4. `cliente_ms.txt` en la raiz del repo, en desarrollo
5. La constante `CLIENTE` en `nucleo/cuenta.py`, si algun dia se publica
   con el id ya aprobado

El archivo lleva el GUID en una linea. Las lineas que empiezan con `#`
se ignoran. Hay un modelo en `cliente_ms.example.txt`.

`cliente_ms.txt` no se versiona. El id es publico, pero cada publicacion
usa el tuyo, no uno de ejemplo.

Si armas el instalador con `cliente_ms.txt` en la raiz, el script lo
copia a `dist\` para dejarlo junto al backend.

## Actualizador del launcher

El actualizador vive en `nucleo/actualizador.py` y se expone en `servidor.py`.
No tiene servidor propio: lee el ultimo release publico de GitHub.

- Version actual: constante `VERSION` de `nucleo/actualizador.py` (`0.1.0`).
  `servidor.py` la importa desde ahi.
- Canal: `https://api.github.com/repos/31cxreyes/Vespera/releases/latest`.
- `/api/inicio` informa el estado sin salir a la red (`comprobado: false`,
  `motivo: "sin consultar"`) para no demorar el arranque.
- `GET /api/actualizacion?forzar=1` consulta el canal. Sin `forzar` reutiliza
  la respuesta durante 300 s por version y URL.
- `POST /api/actualizacion/descargar` baja el instalador del ultimo release a
  `datos/actualizaciones/`, verifica su SHA-256 y no lo ejecuta ni lo instala.
- En la interfaz: **Ajustes → Actualizaciones**. Muestra la version instalada,
  el boton **Buscar actualizacion**, **Ver cambios** y, si hay una version
  nueva con instalador verificable, **Descargar instalador**.

Que acepta y que rechaza:

- Solo releases estables: un release marcado como borrador o prerelease se
  ignora aunque tenga un tag mas alto.
- Compara versiones numericas (`v1.2.3` o `1.2.3`); un tag que no se pueda
  interpretar no se ofrece.
- El instalador tiene que ser un `.exe` cuyo nombre contenga `vespera` y
  `setup`; si hay varios, prefiere el que dice `x64`.
- Toma el SHA-256 del campo `digest` del asset que publica GitHub
  (`sha256:...`). Si el asset no trae digest, no se ofrece descarga.
- La descarga usa HTTPS, tiene un limite de 250 MB, escribe primero un
  `.part` y solo lo renombra si el SHA-256 coincide. Un archivo ya bajado con
  el mismo hash se reutiliza sin volver a bajarlo.
- Un error de red, un 404 (todavia no hay releases), un 403/429 (limite de
  consultas de GitHub) o un hash distinto se muestran como texto en Ajustes;
  nunca tiran el launcher ni borran datos.

Variables de entorno utiles:

| Variable | Efecto |
|---|---|
| `VESPERA_SIN_ACTUALIZACIONES=1` | Apaga la consulta y la descarga (`si`, `true`, `on` tambien) |
| `VESPERA_ACTUALIZACIONES_URL=...` | Cambia el canal JSON; solo HTTPS o HTTP en loopback |

Para probar sin tocar `datos/` real, apunta `VESPERA_DATOS` a una carpeta
temporal y usa el canal falso de `pruebas/test_actualizador.py`.

> El SHA-256 demuestra que el archivo es el mismo que publico GitHub, pero no
> demuestra quien lo firmo. Para eso esta la firma Authenticode, que es
> opcional.

## Firma Authenticode (opcional)

El instalador se puede firmar con un certificado de firma de codigo
(Authenticode). Sin certificado, SmartScreen puede mostrar un aviso de editor
desconocido y el jugador tiene que elegir **Mas informacion → Ejecutar de
todas formas**. La firma no cambia en nada el actualizador ni la interfaz.

Herramientas: `signtool.exe`, incluido en el Windows SDK (Visual Studio Build
Tools ya lo instala en `C:\Program Files (x86)\Windows Kits\10\bin\<version>\x64\`).

1. Conseguir un certificado de firma de codigo de una autoridad (DigiCert,
   Sectigo, GlobalSign, etc.) en `.pfx`, o instalarlo en el almacen
   **Personal** de Windows (`certmgr.msc`). Un certificado autofirmado sirve
   para probar el flujo, pero no elimina el aviso de SmartScreen.
2. Cerrar el instalador y firmar el setup que bajo el jugador:

   ```bat
   signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 ^
     /f certificado.pfx /p CONTRASENA dist\Vespera_0.1.0_x64-setup.exe
   ```

   Con el certificado en el almacen, en vez de `/f ... /p ...`:

   ```bat
   signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 ^
     /sha1 HUELLA_SHA1 dist\Vespera_0.1.0_x64-setup.exe
   ```

3. Verificar la firma y el timestamp:

   ```bat
   signtool verify /pa /v dist\Vespera_0.1.0_x64-setup.exe
   ```

4. Opcional: firmar tambien `dist\Vespera.exe` y `dist\vespera-backend.exe`
   antes de empaquetar, para que la cadena entera lleve el mismo editor.

El timestamp es importante: sin el, la firma caduca cuando vence el
certificado. El `.pfx` y su contrasena no se versionan (ver `.gitignore`).
`certificado.pfx` no esta en el repo y no hace falta para compilar.

## Sitio web

La landing publica es la carpeta `web/`: HTML, CSS y JavaScript estaticos,
sin build ni dependencias. Archivos:

| Archivo | Que es |
|---|---|
| `web/index.html` | Landing: hero, que trae, descarga, cambios y pie legal |
| `web/estilo.css` | Mismos tokens oscuros calidos que el launcher |
| `web/app.js` | Consulta el ultimo release de GitHub y rellena descarga, SHA y notas |
| `web/ventana.png` | Captura de la interfaz para el hero (actualizarla si cambia el diseño) |
| `web/favicon.png`, `web/logo.svg` | Icono y marca |

Para verla en local:

```bat
python -m http.server 8000 --directory web
:: abrir http://127.0.0.1:8000/
```

`web/index.html` trae valores de respaldo de `0.1.0`; cuando `web/app.js`
consigue el release, actualiza version, nombre del archivo, peso, SHA-256 y
las notas. Si la API de GitHub falla, la pagina sigue mostrando la descarga
actual y un enlace a los releases.

Publicarla con GitHub Pages: Pages no sirve la subcarpeta `/web` desde `main`.
Dos opciones:

1. **GitHub Actions**: en Settings → Pages, Source **GitHub Actions**; un
   workflow que suba `web/` con `actions/upload-pages-artifact` y la publique
   con `actions/deploy-pages`. El repo no trae ese workflow activado.
2. **Rama `gh-pages`**: copiar el contenido de `web/` a una rama `gh-pages` y
   elegir esa rama en Settings → Pages.

El repo no tiene dominio propio configurado; la URL de Pages es la que
muestre GitHub. El sitio no lleva analitica ni scripts de terceros; solo las
fuentes de Google Fonts.

## Changelog y version

- El changelog es `CHANGELOG.md`, en formato Keep a Changelog. La seccion
  **Sin publicar** junta lo que todavia no salio; cada release mueve esa
  seccion a `## [X.Y.Z] - AAAA-MM-DD`.
- El cuerpo del release de GitHub se escribe con las mismas notas: es lo que
  muestran **Ver cambios** en Ajustes y la seccion **Cambios** de la web.
- Al subir de version, mantener sincronizados:
  1. `VERSION` en `nucleo/actualizador.py`
  2. `version` en `escritorio/tauri.conf.json`
  3. `version` en `escritorio/Cargo.toml`
  4. `CHANGELOG.md`
  5. El tag del release, `vX.Y.Z` (sin `v` no es obligatorio, pero el
     actualizador acepta ambos)
- Publicar el release (no borrador, no prerelease) con el instalador
  `Vespera_X.Y.Z_x64-setup.exe` como asset. GitHub calcula el `digest`
  SHA-256 del asset; si el release es viejo y no lo tiene, el actualizador
  muestra la version nueva pero no ofrece descarga.
- Sin release nuevo, el actualizador no tiene nada que ofrecer y Ajustes
  muestra que ya tenes la ultima version.

## Datos del jugador

| Antes | Ahora |
|---|---|
| `datos\` junto al programa o al repo | `%APPDATA%\Vespera` |

La migracion copia; no borra. Si `%APPDATA%\Vespera` ya tiene
`instancias.json`, `cuenta.json`, Java u otras marcas, no se pisa.

Para forzar otra carpeta (pruebas, portable): `VESPERA_DATOS`.

El log de arranque de la ventana sigue en `%LOCALAPPDATA%\Vespera\launcher.log`.

## Desarrollo

```bat
escritorio\compilar.bat
escritorio\iniciar-pc.bat
```

En desarrollo la ventana puede seguir usando Python y `servidor.py`.
El instalador de jugadores usa `vespera-backend.exe`.

Herramientas internas: `Vespera.exe --dev`, `python servidor.py --dev`,
`VESPERA_DEV=1` o `%APPDATA%\Vespera\dev.flag`. Sin eso el jugador no ve
**Probar usuario nuevo**.

Pruebas:

```bat
python -m unittest discover -s pruebas -p "test_*.py"
```
