# Publicar Vespera

Guia para armar el instalador de Windows y dejar lista la cuenta de Microsoft.
El diseno visual queda para despues. El modo offline no se cambia aqui.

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
