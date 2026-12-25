# Reglas de uso y estrategia de seguridad

Resumen práctico de lo que Mojang y Microsoft permiten y de lo que hay que
evitar en este proyecto. No es asesoría legal: es una guía de ingeniería para
no meterse en problemas.

Fuentes oficiales:

- Minecraft Usage Guidelines: <https://www.minecraft.net/en-us/usage-guidelines>
- EULA: <https://www.minecraft.net/en-us/eula>
- Marca y activos: <https://www.minecraft.net/en-us/brand>

---

## 1. La regla que engloba a todas

> El proyecto no debe dar a entender que es oficial, aprobado, patrocinado,
> asociado, respaldado o conectado con Mojang o Microsoft.

Si una decisión de diseño, nombre, ícono o texto puede hacer que alguien lo
crea oficial, está mal. Las guidelines dicen además que los permisos son
**revocables en cualquier momento**, y que lo que no está permitido
explícitamente "probablemente no lo quieren".

## 2. Descargo obligatorio

Texto exacto que debe ir visible en el README, la página de descarga y el
acerca de la aplicación si el repo es público:

```
NOT AN OFFICIAL MINECRAFT PRODUCT.
NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.
```

En español, para la interfaz:

```
NO ES UN PRODUCTO OFICIAL DE MINECRAFT.
NO ESTÁ APROBADO NI ASOCIADO CON MOJANG NI CON MICROSOFT.
```

## 3. Nombre y marca

| Se puede | No se puede |
|---|---|
| Usar "Minecraft" como descripción secundaria: *"un launcher para Minecraft: Java Edition"* | Poner Minecraft como nombre principal del producto |
| Nombrar la versión y el tipo de edición | Usar el logotipo de Minecraft o de Mojang |
| Decir "compatible con" | Usar la textura de pasto, la cara de creeper, el ícono del juego |
| Autoría propia clara | Imitar la tipografía o el estilo de la marca oficial |

Nombre del proyecto: **Vespera**. El nombre no contiene la marca. La
descripción sí puede nombrarla. El logo propio (monograma V con destello rojo)
no deriva de ningún activo de Mojang.

## 4. Archivos del juego: lo más importante

**Nunca** subir al repositorio, ni empaquetar en un instalador:

```
client.jar / versions/*/*.jar
assets/ (texturas, sonidos, idiomas)
libraries/
natives/
logs/ con datos de sesión
```

Esos archivos son de Mojang. Redistribuirlos es lo que tumba proyectos.
La estrategia correcta —y la que ya usa este motor— es **descargarlos en el
equipo del usuario desde los servidores oficiales**, verificando SHA-1. Eso no
es redistribución: es el mismo comportamiento que Prism Launcher o MultiMC.

## 5. Autenticación

Aquí está el punto sensible del proyecto.

| Modo | Uso | Riesgo |
|---|---|---|
| Inicio de sesión de Microsoft (OAuth) | Público, servidores oficiales | Ninguno: es el camino permitido |
| Instancia local sin cuenta | Uso personal, servidores que aceptan no premium | Alto si se distribuye como característica principal |

Un launcher público cuyo atractivo sea **saltarse la compra del juego** entra
en la zona que Mojang persigue: es lo que distingue a Prism de los launchers
"no premium" que reciben avisos de retirada.

**Estrategia de dos builds:**

- **Build personal (privado):** instancia local, sin cuenta, para jugar en
  servidores que lo permiten. Vive solo en el equipo del autor. No se documenta
  como característica y no se publica.
- **Build público:** inicio de sesión de Microsoft como vía por defecto y única
  documentada. El modo local queda como opción avanzada sin promoción, o se
  elimina del build publicado.

Cuando el repo pase a público, la rama `main` debe compilar el build público.
El build personal vive en una rama local que no se sube.

## 6. Contenido de terceros

- **Arte de fans** (por ejemplo, personajes de anime en el fondo): es obra
  derivada de otra franquicia. No se versiona ni se distribuye con el proyecto;
  queda como tema local del usuario.
- **Shaders y mods**: se descargan desde sus fuentes originales, con su licencia
  y su autor. No se reempaquetan.
- **Fuentes**: solo con licencia OFL o similar, incluyendo el archivo de licencia
  en `ui/fuentes/`.

## 7. Monetización

No se vende el launcher, no se cobra por funciones, no se aceptan pagos por
acceso. El EULA permite crear mods y herramientas, pero no venderlos ni sacar
dinero de ellos sin permiso. Donaciones sueltas sin contraprestación son otro
tema, pero para un repo público conviene evitarlas al principio.

## 8. Checklist antes de hacer público el repo

```
[ ] README con el descargo exacto, arriba y abajo
[ ] .gitignore cubriendo datos/, Referencias/, ui/fondo.*, *.log, __pycache__
[ ] git log sin rutas con nombre de usuario ni credenciales
[ ] ningún .jar, asset ni librería en el historial
[ ] ninguna captura con personajes de terceros
[ ] nombre del repo sin la marca como título
[ ] build público con inicio de sesión de Microsoft
[ ] licencia MIT y autor identificado
[ ] revisar que no haya tokens, contraseñas ni UUID de sesión en el código
```

Una advertencia útil: si algún día hay que reescribir el historial para borrar
un archivo grande o sensible, se hace con `git filter-repo` antes de publicar,
no después. Lo que se sube a un repo público queda en caché de terceros.
