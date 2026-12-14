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

### Parte 2 — Interfaz
- [ ] Ventana sin marco, 1280x760, redimensionable con límites.
- [ ] Fondo: video en bucle con imagen de respaldo y degradado de emergencia.
- [ ] Panel izquierdo translúcido con lista de perfiles.
- [ ] Tipografía local: Marcellus, Manrope, JetBrains Mono.
- [ ] Barra inferior: RAM, versión, estado del servidor.
- [ ] Botón Jugar con estado: descargando, arrancando, jugando.

### Parte 3 — Perfiles
- [ ] `perfiles.json` con nombre, versión, RAM, carpeta, mods.
- [ ] Crear, duplicar y borrar perfiles desde la interfaz.
- [ ] Perfil de servidor con dirección y latido cada 30 s.
- [ ] Selector de versión con las publicadas por Mojang.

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
