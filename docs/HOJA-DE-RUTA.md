# Hoja de ruta

## Hecho

### Motor
- [x] Manifiesto de Mojang, descarga paralela y verificación SHA-1.
- [x] Resolución de `inheritsFrom` (base para Fabric y Quilt).
- [x] Reglas de librerías por sistema operativo y arquitectura.
- [x] Assets por hash, extracción de nativos, configuración de registro.
- [x] Argumentos JVM y de juego modernos y formato antiguo
      (`minecraftArguments`, `-cp` y `java.library.path` añadidos).
- [x] Nativos de 1.12.2 extraídos aunque el jar del cliente ya exista.
- [x] UUID offline determinista.
- [x] Arranque verificado: 26.3 (Java 25), 1.20.6 (Java 21) y 1.8.9 (Java 8).
- [x] Aviso de error al cerrar el juego con código de salida.

### Catálogo y Java
- [x] Catálogo completo de releases y snapshots, con buscador.
- [x] Manifiesto cacheado 6 h y respaldo sin internet.
- [x] Versión → Java mayor (8, 16, 17, 21, 25).
- [x] Detección de todos los JVM del equipo, con caché por fecha.
- [x] Descarga de Temurin JRE desde Adoptium a `datos/java`.
- [x] Botón "Instalar Java" en la interfaz cuando falta.

### Instancias
- [x] Crear, editar, borrar (a la papelera) y duplicar instancias.
- [x] Exportar una instancia a zip desde Ajustes (modo experto).
- [x] RAM por instancia (mínimo 1 GB) y argumentos JVM propios (modo experto).
- [x] Versión, resolución y GPU preferida por instancia (modo experto).

### Cargadores
- [x] Vanilla para cualquier versión publicada.
- [x] Forge y NeoForge con instalador oficial y perfiles generados.
- [x] Fabric y Quilt con perfil generado.
- [x] Detección de cargador por instancia y reinstalación desde Ajustes.

### Mundos y servidores
- [x] Lista de mundos reales (`saves/`), con nivel, última fecha y tamaño.
- [x] Abrir un mundo en el juego, copiarlo como respaldo o eliminarlo a la papelera.
- [x] Importar mundo `.zip` como cuerpo crudo.
- [x] Lista de servidores guardados en `servers.dat` (formato NBT de Minecraft).
- [x] Agregar y quitar servidores; ping real en segundo plano.
- [x] Conectar al servidor desde la lista o desde el menú Jugar.
- [x] Entrada directa a mundo o servidor (`--quickPlay*`).

### Interfaz
- [x] Ventana nativa Tauri 1320x820 sobre WebView2, centrada.
- [x] Backend Python en loopback, apagado al cerrar la ventana.
- [x] Tema oscuro con estilo cristal activable desde Ajustes.
- [x] Barra superior con marca y jugador; rail lateral de 6 secciones (8 en experto).
- [x] Asistente por pasos en modo Básico y Experto.
- [x] Vistas Inicio, Instancias, Mundos, Servidores, Mods y Ajustes; Registro y Música en experto.
- [x] Fondo propio (imagen o video) con intensidad de oscurecido regulable.
- [x] Botón Jugar con estados: jugando, descargando, instalando, error.
- [x] Menú desplegable en Jugar con mundos y servidores guardados.
- [x] Tipografía local: Marcellus, Manrope y JetBrains Mono.
- [x] Modo Básico/Experto con botón Guardar propio.
- [x] Filtro del registro por nivel y fuente, en tiempo real.
- [x] Atajos: Enter juega, Esc cierra menú o asistente.
- [x] Sistema de diseño: tokens de color, tipografía, espaciado, radios, sombras, movimiento y capas; estados de foco/hover/activo/deshabilitado en todos los controles; placeholder y selección tematizados; iconos SVG de navegación consistentes.
- [x] Cobertura de clases CSS contra HTML/JS como test, y regresión visual automática (capturas headless en 3 tamaños sobre 23 estados, incluidos actualizador en Ajustes, job `visual` en CI).
- [x] `ui/app.js` (4060 líneas) dividido en 13 módulos numerados en `ui/js/` (núcleo, instancias, mundos, servidores/cuenta, jugar, ajustes/fondo, jugador/registro, asistente, música, Spotify/reproductor, actualizador, eventos, arranque), cargados en orden y sin duplicados.
- [x] Tests de arquitectura de módulos (orden en `index.html`, sin `app.js`, sin declaraciones repetidas, arranque único) y `node --check` sobre cada módulo y `web/app.js` en CI.
- [x] Bloque **Actualizaciones** en Ajustes: versión actual, buscar, ver cambios, descargar instalador verificado.

### Mods y shaders
- [x] Buscar mods en Modrinth filtrados por versión y cargador.
- [x] Instalar mods con dependencias obligatorias y verificación SHA-512.
- [x] Activar, desactivar y quitar mods desde la interfaz.
- [x] Importar modpacks `.mrpack` de Modrinth y zips con `mods/` como instancia nueva.
- [x] Shaders con Iris/Oculus según cargador y aviso claro en Vanilla.
- [x] Importar shaderpacks `.zip` y activarlos por instancia.

### Música
- [x] Buscador por YouTube, cola, favoritos y listas.
- [x] Importar playlist de YouTube y guardar en `datos/musica/`.
- [x] Pestaña Spotify + (enlaces, búsqueda y playlists) con metadatos públicos.
- [x] Mini reproductor persistente en la barra inferior.

### Cuenta
- [x] Código de inicio de sesión de Microsoft por código de dispositivo.
- [x] Lectura del client id desde `cliente_ms.txt` o `VESPERA_MS_CLIENT_ID`.
- [ ] Client id aprobado por Azure y Mojang pegado en `cliente_ms.txt`.
- [ ] Renovación de token y perfil asociado verificados en la build pública.

### Teléfono
- [x] Pantalla de conexión Android (`movil/`) con clave y enlace.
- [x] Backend accesible en red local (`--host 0.0.0.0 --puerto 8765`).
- [x] Bloqueo opcional de acceso directo a la API con clave.
- [ ] Launcher completo de Minecraft dentro del teléfono (fuera de este repo).

### Publicación
- [x] Panel personal (Nodo), Playit y VPN fuera del launcher público.
- [x] Instalador NSIS y backend PyInstaller con `herramientas/construir-instalador.bat`.
- [x] Datos del jugador en `%APPDATA%\Vespera` con migración desde `datos/` sin borrar el original.
- [x] Repositorio `31cxreyes/Vespera` en GitHub con `main` y ramas de trabajo.
- [x] Workflow `verificar` en verde en `main` y primer release publicado: [v0.1.0](https://github.com/31cxreyes/Vespera/releases/tag/v0.1.0).
- [x] Actualizador del launcher: consulta `releases/latest` de GitHub, notas de cambios, SHA-256 del `digest` y descarga verificada a `datos/actualizaciones/` sin ejecutar nada.
- [x] `CHANGELOG.md` en formato Keep a Changelog, con sección `Sin publicar` y versión `0.1.0`.
- [x] Sitio web estático en `web/` (landing oscura, descarga, SHA-256 y cambios desde GitHub), listo para GitHub Pages.
- [x] Guía de firma Authenticode opcional con `signtool` en `docs/PUBLICAR.md`.
- [ ] Probar el workflow `empaquetar` de GitHub Actions (el instalador se armó y probó en Windows local).
- [ ] Publicar el sitio `web/` en GitHub Pages (requiere activar Pages en el repo).
- [ ] Firmar el instalador con un certificado Authenticode propio y volver a publicar un release.
- [ ] Decidir el modo offline por defecto de la build pública.
- [ ] Capturas y README final sin contenido de terceros.

### Extra
- [ ] Crear mundo sin abrir el juego (hoy el botón abre Minecraft para crearlo).
- [ ] Presets de RAM por versión (1.8.9 pide menos que 26.x).
- [ ] Copia de seguridad automática antes de actualizar una instancia.
- [ ] Autoinstalación del launcher al cerrar (hoy descarga el instalador verificado y el jugador lo abre a mano).
- [ ] Recompilar `Vespera.exe`/`vespera-backend.exe` con los cambios nuevos de interfaz y actualizador.
