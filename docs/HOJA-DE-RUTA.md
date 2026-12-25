# Hoja de ruta

## Hecho

### Motor
- [x] Manifiesto de Mojang, descarga paralela y verificación SHA-1.
- [x] Resolución de `inheritsFrom` (base para Fabric y Quilt).
- [x] Reglas de librerías por sistema operativo y arquitectura.
- [x] Assets por hash, extracción de nativos, configuración de registro.
- [x] Argumentos JVM y de juego modernos y formato antiguo
      (`minecraftArguments`, `-cp` y `java.library.path` añadidos).
- [x] UUID offline determinista.
- [x] Arranque verificado: 26.3 (Java 25), 1.20.6 (Java 21), 1.8.9 (Java 8).

### Catálogo y Java
- [x] Catálogo completo de releases y snapshots, con buscador.
- [x] Manifiesto cacheado 6 h y respaldo sin internet.
- [x] Versión → Java mayor (8, 16, 17, 21, 25).
- [x] Detección de todos los JVM del equipo, con caché por fecha.
- [x] Descarga de Temurin JRE desde Adoptium a `datos/java`.
- [x] Botón "Instalar Java" en la interfaz cuando falta.

### Instancias
- [x] `instancias.json` con ajustes e instancias por versión.
- [x] Crear, ajustar y borrar (a papelera).
- [x] Migración automática desde `perfiles.json`.
- [x] RAM, ancho, alto, nota y destino por instancia.
- [x] Rutas aisladas: `datos/instancias/<id>/juego`.

### Mundos y servidores
- [x] Lector/escritor NBT propio (`level.dat`, `servers.dat`).
- [x] Listar mundos con nombre, versión, modo, peso y última partida.
- [x] Abrir carpeta, respaldar `.zip`, duplicar, borrar a papelera.
- [x] Importar `.zip` subiéndolo desde la interfaz.
- [x] Agregar y quitar servidores.
- [x] Latido real: versión, protocolo, jugadores, latencia.

### Interfaz
- [x] Ventana nativa Tauri 1280x760 sobre WebView2, centrada.
- [x] Backend Python en loopback, apagado al cerrar la ventana.
- [x] Barra superior con marca y nombre de jugador.
- [x] Rail de instancias con filtro y botón de nueva instancia.
- [x] Hero central: nombre, versión y RAM.
- [x] Panel derecho con Mundos, Servidores y Ajustes.
- [x] Modal de nueva instancia con catálogo y búsqueda.
- [x] Botón Jugar con estados: preparando, descargando, arrancando,
      instalando Java, jugando, error.
- [x] Menú desplegable en Jugar con mundos y servidores guardados.
- [x] Entrada directa a mundo o servidor (`--quickPlay*`).
- [x] Motas de tinta en CSS y fondo de papel de respaldo.
- [x] Tipografía local: Marcellus, Manrope, JetBrains Mono.
- [x] `escritorio/iniciar-pc.bat` y `escritorio/panel-pc.bat` para abrir con doble clic.

### Teléfono
- [x] App Android Tauri (`movil/` + Rust) como control remoto de la PC.
- [x] Pantalla de conexión con servidor y clave; cookie HttpOnly y salto a la UI.
- [x] Backend con `--host`/`--token`, clave en `datos/token-telefono.txt` y
      `escritorio/servidor-telefono.bat` para la red local.
- [x] Interfaz adaptada a pantalla de teléfono (`@media max-width: 760px`).
- [x] APK debug para `aarch64` probado en el teléfono (POCO F3, Android 17).
- [x] Conexión real por Wi-Fi a la PC verificada desde la app (cookie HttpOnly,
      todas las pestañas cargan datos).
- [x] Permiso `ACCESS_LOCAL_NETWORK` de Android 17 pedido al abrir la app y
      parche reproducible en `escritorio/android/`.
- [x] `.so` alineado a páginas de 16 KB (`escritorio/.cargo/config.toml`).
- [x] `ip_local()` prefiere LAN sobre Cloudflare WARP para el enlace de consola.

## Siguiente

### Mods y shaders
- [x] Cargadores Fabric, Forge, NeoForge y Quilt por instancia.
- [x] Descarga de mods desde Modrinth filtrada por versión y cargador.
- [x] Importar `.mrpack` y zip como instancia nueva.
- [x] Shaders con Iris/Oculus según cargador; Vanilla queda avisado.
- [ ] Gestor de shaderpacks con presets de calidad.
- [ ] Canal de actualizaciones del launcher (todavía no hay feed publicado).

### Cuenta
- [ ] Inicio de sesión de Microsoft por código de dispositivo.
- [ ] Renovación de token y perfil asociado.
- [ ] Build privada offline separada de la pública.

### Publicación
- [ ] Build público sin modo local documentado.
- [ ] Instalador con icono propio (config NSIS y scripts listos; falta armarlo en Windows).
- [ ] Capturas y README final sin contenido de terceros.
- [ ] Revisión del historial de git antes de abrir el repo.
- [ ] Repo privado en GitHub y primer push.

### Extra
- [ ] Crear mundo desde el launcher (sin abrir el juego).
- [ ] Presets de RAM por versión (1.8.9 pide menos que 26.x).
- [ ] Copia de seguridad automática antes de actualizar una instancia.
