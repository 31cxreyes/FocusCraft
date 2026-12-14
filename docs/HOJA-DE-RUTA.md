# Hoja de ruta

## Hecho

- [x] Motor de versiones: manifiesto, descarga paralela, verificación SHA-1.
- [x] Resolución de `inheritsFrom` (base para Fabric y Quilt).
- [x] Reglas de librerías por sistema operativo y arquitectura.
- [x] Assets por hash, extracción de nativos, configuración de registro.
- [x] Selección de Java según la versión pedida.
- [x] Argumentos JVM y de juego completos, incluido el formato antiguo
      (`minecraftArguments`).
- [x] UUID offline determinista.
- [x] Arranque verificado: Minecraft 26.3, RTX 4050, OpenGL, audio.

## Siguiente

### Parte 2 — Interfaz (hecha)
- [x] Ventana 1280x760 sobre Edge en modo aplicación, centrada.
- [x] Barra de título pintada del mismo color que la app.
- [x] Fondo por capas: `ui/fondo.png` con degradado de respaldo.
- [x] Panel central: perfil activo, versión, servidor, RAM.
- [x] Pestañas de perfiles con subrayado animado.
- [x] Tipografía local: Marcellus, Manrope, JetBrains Mono.
- [x] Barra inferior: RAM, Java, latido real del servidor, jugadores, hora.
- [x] Botón Jugar con estados: preparando, descargando, arrancando, jugando, error.
- [x] Motas de tinta en CSS y anillo del eclipse como motivo.
- [x] API local: `/api/perfiles`, `/api/estado`, `/api/servidor`, `/api/jugar`,
      `/api/matar`, `/api/ajustar`, `/api/borrar`.
- [x] `iniciar.bat` para abrir con doble clic.

### Parte 3 — Perfiles
- [x] `perfiles.json` con nombre, versión, RAM, carpeta, servidor.
- [x] Crear, ajustar y borrar desde la API.
- [x] Latido del servidor cada 30 s, con protocolo y jugadores.
- [ ] Selector de versión con las publicadas por Mojang, desde la interfaz.
- [ ] Duplicar perfil y editar RAM con deslizador.

### Parte 4 — Mods y shaders
- [ ] Instalación de Fabric por perfil.
- [ ] Descarga de mods desde Modrinth por proyecto y versión.
- [ ] Iris + Sodium para el perfil con shaders.
- [ ] Gestor de shaderpacks con presets de calidad.

### Parte 5 — Cuenta
- [ ] Inicio de sesión de Microsoft por código de dispositivo.
- [ ] Renovación de token y perfil asociado.
- [ ] Modo local separado, para uso personal.

### Parte 6 — Publicación
- [ ] Build público sin modo local documentado.
- [ ] Instalador con icono propio.
- [ ] README con descargo y capturas sin contenido de terceros.
- [ ] Revisión del historial de git antes de abrir el repo.
