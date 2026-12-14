# Arquitectura

## Capas

```
┌──────────────────────────────────────────────────────────┐
│  ui/  HTML + CSS + JS  (WebView2, ventana sin marco)      │
│  paneles, perfiles, latido del servidor                   │
└───────────────▲──────────────────────────┬───────────────┘
                │ HTTP local (127.0.0.1)   │
┌───────────────┴──────────────────────────▼───────────────┐
│  servidor.py  API mínima: /perfiles /estado /jugar        │
└───────────────▲──────────────────────────┬───────────────┘
                │                          │
┌───────────────┴──────────────────────────▼───────────────┐
│  nucleo/  mojang.py      versiones, descargas, arranque   │
│          perfiles.py     perfiles y ajustes por perfil    │
│          mods.py         Fabric, Iris, shaderpacks        │
│          estado.py       procesos vivos, latido servidor  │
└──────────────────────────────────────────────────────────┘
```

## Por qué WebView2 y no Tkinter

- El estilo se escribe en CSS: fondo, tipografía, desenfoques, animaciones.
- Se puede cambiar el diseño sin tocar Python.
- WebView2 viene con Windows 11; no hay dependencia que instalar.
- La ventana se dibuja sin marco de Windows (`--app=` de Edge o WebView2
  nativo), así que la interfaz ocupa toda la ventana.

## Flujo de arranque

```
1. ui pide /perfiles          -> lista con version, RAM, estado
2. usuario pulsa Jugar        -> POST /jugar {perfil}
3. servidor llama nucleo      -> instalar() si falta algo
4. nucleo arma el comando     -> jvm + mainClass + argumentos
5. subprocess.Popen           -> juego aparte, la interfaz no se bloquea
6. /estado consulta el PID    -> botón cambia a "Jugando"
```

## Decisiones de diseño

- **Cero dependencias externas** en el motor: solo librería estándar. Menos
  superficie de fallo y arranque instantáneo.
- **Idempotencia**: instalar dos veces no rompe nada; cada archivo se verifica
  por SHA-1 antes de darse por bueno.
- **Descarga paralela** con 8 hilos: 589 MB en 132 s medidos en este equipo.
- **Perfiles aislados**: cada perfil tiene su propia carpeta de juego, sus mods y
  su RAM. Un perfil roto no contamina a los demás.
- **El motor no sabe de interfaz**: `nucleo/` se puede usar desde consola, desde
  la API o desde pruebas sin abrir una ventana.

## Datos en disco

```
datos/
  versions/      json + jar por versión
  libraries/     dependencias
  assets/        recursos por hash
  perfiles/
    diosesmc/    juego, mods, opciones, partidas
    mundo/       juego, mods, opciones, partidas
```

La carpeta `datos/` nunca se versiona: son archivos de Mojang y partidas del
usuario.
