# Estilo Vespera — sistema visual

Documento autocontenido. Sirve para dos cosas: cambiar esta interfaz sin
romperla, y pedirle a una IA una pantalla nueva con el mismo carácter.

Si abres un chat nuevo, pega la sección **7. Prompt maestro** completa y
adjunta este archivo. Con eso la IA reproduce el estilo, no una aproximación.

---

## 1. La idea en una línea

Papel de grabado antiguo con tinta negra, un solo acento rojo sangre y vacío
generoso. La interfaz no compite con la ilustración: se posa encima como
tipografía de portada.

Tres decisiones que definen todo lo demás:

- **Sin tarjetas, sin sombras, sin bordes redondeados.** Ni un `border-radius`
  en la interfaz. Las listas se separan con líneas de 1 px, no con cajas.
- **El color no rellena, subraya.** El rojo aparece en un punto, una línea
  activa, un estado. Nunca en bloques grandes.
- **El vacío es parte del diseño.** Si dudas entre añadir o quitar, quita.

---

## 2. Paleta

| Token | Hex | Uso | Proporción |
|---|---|---|---|
| `--papel` | `#F2F0EC` | fondo base, relleno del botón al invertirse | 70 % |
| `--tinta` | `#0A0A0A` | títulos, texto, bordes, botón | 25 % |
| `--gris` | `#6B6B6B` | metadatos, versión, etiquetas | 4 % |
| `--sangre` | `#C2181B` | acento único: punto vivo, línea activa, error | 1 % |
| `--humo` | `rgba(10,10,10,0.12)` | separadores de 1 px | — |

Reglas duras:

- Nada de azul, verde, morado, rosa. La paleta es **papel, negro y rojo**.
- El rojo nunca cubre más del 2 % de la pantalla.
- Los grises se hacen con negro al 42–62 % de opacidad, no con hex nuevos.
- Sobre el fondo ilustrado, el texto va siempre en `--tinta`; nunca blanco.
- El papel translúcido (`rgba(242,240,236,0.94)`) solo en rail y panel, para
  que el fondo respire detrás.

Variante invertida (solo para el botón al pasar el ratón): fondo `--tinta`,
texto `--papel`.

---

## 3. Tipografía

Tres familias, cada una con un trabajo y ninguno compartido.

| Familia | Rol | Dónde | Licencia |
|---|---|---|---|
| **Marcellus** | voz, títulos | marca, nombre de instancia, cifras grandes | OFL |
| **Manrope** | lectura, acciones | elementos, pestañas, botón, cuerpo | OFL |
| **JetBrains Mono** | dato frío | versión, RAM, latencia, etiquetas | OFL |

### Escala real usada

| Elemento | Fuente | Tamaño | Peso | Tracking | Transform |
|---|---|---|---|---|---|
| Marca | Marcellus | 17 px | 400 | `0.22em` | mayúsculas |
| Marca, subtítulo | JetBrains Mono | 9 px | 400 | `0.28em` | mayúsculas |
| Etiqueta de jugador | JetBrains Mono | 9 px | 400 | `0.20em` | mayúsculas |
| Nombre de jugador | Manrope | 12 px | 400 | `0.06em` | normal |
| Etiquetas de panel | JetBrains Mono | 9 px | 400 | `0.24em` | mayúsculas |
| Nombre de instancia (rail) | Manrope | 13 px | 600 | `0.02em` | normal |
| Metadatos (rail) | JetBrains Mono | 9 px | 400 | `0.12em` | mayúsculas |
| Título del hero | Marcellus | `clamp(30px, 3.6vw, 46px)` | 400 | `0.03em` | normal |
| Metadatos del hero | JetBrains Mono | 10 px | 400 | `0.14em` | mayúsculas |
| Botón principal | Manrope | 11 px | 700 | `0.32em` | mayúsculas |
| Pestañas | Manrope | 10 px | 600 | `0.18em` | mayúsculas |
| Tarjeta, nombre | Manrope | 12.5 px | 600 | `0.02em` | normal |
| Tarjeta, meta | JetBrains Mono | 8.5 px | 400 | `0.10em` | mayúsculas |
| Acciones de tarjeta | JetBrains Mono | 8.5 px | 400 | `0.12em` | mayúsculas |
| Aviso de estado | JetBrains Mono | 9.5 px | 400 | `0.12em` | mayúsculas |

Reglas:

- **Nunca dos familias en la misma línea**, salvo la marca (Marcellus +
  JetBrains Mono separadas por una línea de 34 px).
- Los títulos van en caja normal, no en mayúsculas. Marcellus en mayúsculas
  grita; en caja baja sus remates respiran.
- El tracking alto (`0.18em` a `0.32em`) solo en mayúsculas pequeñas. En caja
  baja se ve roto.
- Números siempre en JetBrains Mono: `26.3`, `777`, `6.0 GB`, `286 ms`.
- Si faltan las fuentes: `"Marcellus", "Times New Roman", serif` y
  `"Manrope", "Segoe UI", sans-serif`. La página debe verse digna igual.

---

## 4. Geometría

Ventana de referencia: **1280 × 760**. Sin scroll de página; solo scrollean
las listas internas.

| Zona | Posición | Medida |
|---|---|---|
| Barra superior | `top: 0` | 56 px de alto, padding lateral 24 px |
| Rail de instancias | `top: 56`, `left: 0`, `bottom: 0` | 288 px de ancho |
| Hero | entre rail y panel | centrado, máx. 460 px de contenido |
| Panel derecho | `top: 56`, `right: 0`, `bottom: 0` | 408 px de ancho |
| Modal | centrado | `min(620px, 88vw)`, máx. 84 vh |

Escala de espacio: **4, 8, 14, 18, 26, 34, 46 px**. Nada fuera de esa lista.

Alineación:

- La marca vive arriba a la izquierda; el jugador, arriba a la derecha.
- El rail ocupa todo el alto y se separa con **una línea de 1 px**.
- El panel derecho repite la operación al otro lado.
- El hero queda en el hueco central, centrado en ambos ejes.
- En ventanas de menos de 1120 px, el rail baja a 240 px y el panel a 360 px.

Márgenes mínimos: 18 px dentro del rail, 20 px dentro del panel, 24 px en el
hero.

---

## 5. Componentes

### 5.1 Marca

```
[V] VESPERA ──── JAVA EDITION
```

Monograma de 26 × 26 px (`ui/logo.svg`): cuadrado tinta redondeado (rx 8) con
una V en papel y un destello rojo sangre arriba. Después **VESPERA** en
Marcellus con tracking `0.22em`, línea de 34 × 1 px en `rgba(10,10,10,0.35)`,
subtítulo en mono 9 px color `--gris`. Separación entre piezas: 10 px.

### 5.2 Rail de instancias

Fondo `rgba(242,240,236,0.94)`, borde derecho de 1 px al 12 % de negro.
Arriba: rótulo **INSTANCIAS** y un buscador de 92 px con solo línea inferior.

Cada instancia es una fila de 10 px de padding, sin caja, con borde izquierdo
de 2 px transparente. La activa cambia ese borde a `--sangre` y suma un fondo
negro al 5 %. Debajo, el botón **+ Nueva instancia**: borde discontinuo de
1 px, mono 9.5 px, mayúsculas, tracking `0.18em`.

La lista scrollea con barra de 3 px al 18 % de negro.

### 5.3 Hero

Etiqueta en mono 9 px, tracking `0.30em`, color `--gris`. Título en Marcellus
`clamp(30px, 3.6vw, 46px)`, caja normal. Metadatos en mono 10 px separados por
puntos medios: versión, RAM, destino.

### 5.4 Botón principal

- Fondo `rgba(242,240,236,0.4)`, borde 1 px `--tinta`, texto `--tinta`.
- Al pasar el ratón: un relleno negro entra de izquierda a derecha en
  `0.42 s` y el texto pasa a `--papel`.
- Al pulsar: `translateY(1px)`. Nada más.
- Deshabilitado: texto y borde al 25 %.
- Mientras el juego corre: borde y texto en `--sangre`, con el relleno rojo.

Estados del texto: `Jugar` → `preparando` → `descargando` → `arrancando` →
`instalando java` → `jugando · salir`. Debajo, los enlaces **Abrir carpeta ·
Mundos · Ajustes** en mono 9 px con subrayado al pasar.

### 5.5 Panel derecho

Fondo `rgba(242,240,236,0.95)`, borde izquierdo de 1 px. Arriba, tres pestañas
(Mundos, Servidores, Ajustes) en Manrope 10 px con subrayado de 1 px que crece
de izquierda a derecha en `0.32 s`.

Contenido:

- **Mundos**: cuenta, botones `Importar .zip` y `Crear mundo`, y filas con
  nombre, versión, MB, fecha, modo y acciones (Jugar directo, Carpeta,
  Respaldo, Duplicar, Borrar). Cada fila se separa con 1 px al 8 % de negro.
- **Servidores**: formulario en línea para nombre e `ip:puerto`, y filas con
  punto de estado, latido (ms y jugadores) y acciones Conectar / Quitar.
- **Ajustes**: nombre, versión con botón Buscar, RAM con deslizador, destino
  del botón Jugar y dos acciones al pie (Guardar, Eliminar instancia).

Los campos son rectángulos de 1 px al 18 % de negro, fondo blanco al 50 %,
radio 0. Al enfocar, el borde pasa a `--tinta`.

### 5.6 Modal de nueva instancia

Fondo `rgba(10,10,10,0.35)`. La caja es papel liso, borde 1 px, padding
20/22 px. Contiene nombre, buscador de versión, toggle **Solo estables**, lista
de versiones (fecha y Java) y pie con el Java elegido y el botón **Añadir
instancia**. La versión elegida se marca con borde izquierdo rojo.

### 5.7 Punto del servidor

Círculo de 5 px. Con respuesta: rojo y late cada `2.4 s` con una onda que se
expande 6 px y se desvanece. Sin respuesta: gris, quieto. Es el único elemento
animado permanente, y solo cuando hay datos reales.

### 5.8 Motas de tinta

12 puntos de 1 a 4 px, negro al 50 %, que suben 90 px en 10–20 s con
desplazamiento horizontal aleatorio. Solo entre el 32–68 % del ancho y el
56–86 % del alto: nunca sobre el título.

---

## 6. Movimiento

| Qué | Duración | Curva |
|---|---|---|
| Subrayado de pestaña | 0.32 s | `cubic-bezier(0.2, 0.8, 0.2, 1)` |
| Relleno del botón | 0.42 s | `cubic-bezier(0.2, 0.8, 0.2, 1)` |
| Cambio de color | 0.20–0.30 s | `ease` |
| Entrada del modal | 0.24 s | `cubic-bezier(0.2, 0.8, 0.2, 1)` |
| Latido del servidor | 2.4 s | bucle `ease-out` |
| Motas de tinta | 10–20 s | lineal, bucle |

Reglas: nada rebota, nada gira, nada escala más de un 3 %. Si una animación
tarda menos de 0.2 s se siente nerviosa; si tarda más de 0.5 s en responder a
un clic, se siente rota.

---

## 7. Prompt maestro

Pega esto en un chat nuevo, junto con este archivo.

```text
You are building a desktop launcher UI that must match an existing visual
system exactly. Read the attached ESTILO.md and follow it as a specification,
not as inspiration.

Hard constraints:
- Window 1280x760, single screen, no page scrolling, no shadows, no rounded
  corners anywhere in the UI.
- Background: a full-bleed anime key visual provided by the user (two characters
  framing the edges, empty light paper-colored space in the center). The UI sits
  in that empty center. Never place text over a character's face.
- Colors only: paper #F2F0EC, ink #0A0A0A, grey #6B6B6B, blood #C2181B.
  No other hues. Red covers less than 2 percent of the screen.
- Fonts: Marcellus for the brand and instance title (normal case, tracking
  0.03-0.22em), Manrope for actions and tabs (uppercase, 10-13px, tracking
  0.02-0.32em), JetBrains Mono for every number and technical label
  (8.5-10px, tracking 0.10-0.30em).
- Layout: top bar 56px tall with brand at left and player name at right.
  Left rail 288px wide, full height, translucent paper, 1px right border,
  holding a filter, the instance list (rows, 2px active left border in blood),
  and a dashed "+ Nueva instancia" button at the bottom.
  Center hero between rail and panel: small mono label, Marcellus title,
  one mono metadata line, one bordered button, three text links below.
  Right panel 408px wide, full height, translucent paper, 1px left border,
  with three underlined tabs (Mundos, Servidores, Ajustes) and lists of rows
  separated by 1px lines at 8 percent ink. No boxes.
- Modal: dimmed ink overlay, 620px paper panel, version search, list of versions
  with date and Java, selected row marked with a 2px blood left border.
- Decoration: 12 tiny ink motes drifting upward at 10-20s, only in the center
  area. Nothing else.
- Motion: tab underline grows in 0.32s, button fill sweeps in 0.42s, server dot
  pulses once every 2.4s, modal enters in 0.24s. No bounce, no rotation, no
  scale above 3 percent.
- Empty space is intentional. Do not add badges, icons, gradients,
  glassmorphism, or extra panels.

Deliver: a single HTML file plus CSS, no frameworks, no external fonts except
local files. Spanish labels. Everything must degrade gracefully if the
background image is missing (fall back to #F2F0EC with a soft vignette).
```

---

## 8. Pedir un cambio sin destruir el estilo

Una frase, una cosa, con la captura actual adjunta.

```text
Keep everything identical. Change only the width of the right panel: make it
20 percent wider, same borders, same tabs.
```

```text
Keep everything identical. Change only the instance rows: add the Java version
after the RAM, same mono size, same grey.
```

Nunca pidas seis cambios en un mensaje: el modelo aplica uno y descarta el
resto. Y nunca vuelvas a pedir "hazlo otra vez mejor": eso regenera y pierde lo
que ya estaba bien.

Para reemplazar el fondo sin tocar el código: imagen 16:9, 3840×2160, PNG,
menos de 20 MB, con el tercio central vacío y claro, viñeta oscura en los
bordes, y nada importante por debajo de `y = 1880`.

---

## 9. Lo que rompe este estilo

- Sombras, desenfoques de tarjeta, esquinas redondeadas.
- Iconos. Ni de ajustes, ni de usuario, ni de flecha.
- Rellenos de color en botones, pestañas o filas.
- Degradados radiales claros detrás del texto.
- Más de un acento rojo en pantalla.
- Texto blanco sobre el fondo claro.
- Dos tipografías en la misma línea.
- Animaciones rápidas, rebotes, escalados.
- Rellenar el vacío con datos que nadie pidió.

---

## 10. Checklist antes de dar por buena una pantalla

```
[ ] Se lee a 1280x760 sin scroll de página
[ ] Solo cuatro colores en pantalla
[ ] El rojo aparece una vez, pequeño
[ ] Títulos en Marcellus, caja normal
[ ] Todos los números en JetBrains Mono
[ ] El rail mide 288 px y el panel 408 px
[ ] Las listas se separan con 1 px, no con cajas
[ ] Ningún texto sobre una cara
[ ] Un solo motivo animado permanente (el punto del servidor)
[ ] Con la imagen ausente, la pantalla sigue viéndose terminada
```

---

## 11. Tokens listos para pegar

```css
:root {
  --papel: #f2f0ec;
  --tinta: #0a0a0a;
  --gris: #6b6b6b;
  --sangre: #c2181b;
  --humo: rgba(10, 10, 10, 0.12);

  --serif: "Marcellus", "Times New Roman", serif;
  --texto: "Manrope", "Segoe UI", system-ui, sans-serif;
  --mono: "JetBrains Mono", "Consolas", monospace;

  --paso-1: 4px;
  --paso-2: 8px;
  --paso-3: 14px;
  --paso-4: 18px;
  --paso-5: 26px;
  --paso-6: 34px;
  --paso-7: 46px;

  --curva: cubic-bezier(0.2, 0.8, 0.2, 1);
  --rapido: 0.25s;
  --medio: 0.32s;
  --lento: 0.42s;
}
```

---

## 12. Reutilizarlo en otro proyecto

El sistema no depende de Minecraft ni de anime. Se sostiene en tres reglas
transportables:

1. **Una serif para la voz, una sans para la acción, una mono para el dato.**
2. **Papel, tinta y un acento.** El acento toca menos del 2 % de la pantalla.
3. **El vacío se respeta.** La jerarquía se hace con espacio y tamaño, no con
   cajas.

Cambia el acento por el color de la nueva ilustración y el resto aguanta.
