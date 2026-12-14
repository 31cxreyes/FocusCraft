# Estilo FocusCraft — sistema visual

Documento autocontenido. Sirve para dos cosas: cambiar esta interfaz sin
romperla, y pedirle a una IA una interfaz nueva con el mismo carácter.

Si abres un chat nuevo, pega la sección **7. Prompt maestro** completa y
adjunta este archivo. Con eso la IA reproduce el estilo, no una aproximación.

---

## 1. La idea en una línea

Papel de grabado antiguo con tinta negra, un solo acento rojo sangre, y vacío
generoso. La interfaz no compite con la ilustración: se posa encima como
tipografía de portada.

Tres decisiones que definen todo lo demás:

- **Sin tarjetas, sin sombras, sin bordes redondeados.** Ni un `border-radius`
  en la interfaz. El único círculo es el aro del eclipse, y es decorativo.
- **El color no rellena, subraya.** El rojo aparece en un punto, un arco, un
  borde activo. Nunca en bloques grandes.
- **El vacío es parte del diseño.** Si dudas entre añadir o quitar, quita.

---

## 2. Paleta

| Token | Hex | Uso | Proporción |
|---|---|---|---|
| `--papel` | `#F2F0EC` | fondo base, relleno del botón al invertirse | 70 % |
| `--tinta` | `#0A0A0A` | títulos, texto, bordes, botón | 25 % |
| `--gris` | `#6B6B6B` | metadatos, versión, etiquetas | 4 % |
| `--sangre` | `#C2181B` | acento único: punto vivo, arco, estado activo | 1 % |
| `--humo` | `rgba(10,10,10,0.12)` | separadores de 1 px | — |

Reglas duras:

- Nada de azul, verde, morado, rosa. La paleta es **papel, negro y rojo**.
- El rojo nunca cubre más del 2 % de la pantalla.
- Los grises se hacen con negro al 42–62 % de opacidad, no con hex nuevos.
- Sobre el fondo ilustrado, el texto va siempre en `--tinta`; nunca blanco.

Variante invertida (solo para el botón al pasar el ratón): fondo `--tinta`,
texto `--papel`.

---

## 3. Tipografía

Tres familias, cada una con un trabajo y ninguno compartido.

| Familia | Rol | Dónde | Licencia |
|---|---|---|---|
| **Marcellus** | voz, títulos | nombre del perfil, marca | OFL |
| **Manrope** | lectura, acciones | pestañas, botón, cuerpo | OFL |
| **JetBrains Mono** | dato frío | versión, protocolo, RAM, latencia, hora | OFL |

### Escala real usada

| Elemento | Fuente | Tamaño | Peso | Tracking | Transform |
|---|---|---|---|---|---|
| Marca | Marcellus | 19 px | 400 | `0.22em` | mayúsculas |
| Marca, subtítulo | JetBrains Mono | 9.5 px | 400 | `0.30em` | mayúsculas |
| Pestañas | Manrope | 11 px | 600 | `0.18em` | mayúsculas |
| Título del perfil | Marcellus | `clamp(34px, 4.4vw, 58px)` | 400 | `0.05em` | normal |
| Metadatos | JetBrains Mono | 11 px | 400 | `0.16em` | mayúsculas |
| Botón | Manrope | 12 px | 700 | `0.34em` | mayúsculas |
| Aviso de estado | JetBrains Mono | 10.5 px | 400 | `0.14em` | mayúsculas |
| Barra inferior | JetBrains Mono | 10 px | 500 | `0.10em` | normal |

Reglas:

- **Nunca dos familias en la misma línea**, salvo la marca (Marcellus +
  JetBrains Mono separadas por una línea de 44 px).
- Los títulos van en caja normal, no en mayúsculas. Marcellus en mayúsculas
  grita; en caja baja sus remates respiran.
- El tracking alto (`0.18em` a `0.34em`) solo en mayúsculas pequeñas. En caja
  baja se ve roto.
- Números siempre en JetBrains Mono: `26.3`, `777`, `6.0 GB`, `286 ms`.
- Si faltan las fuentes: `"Marcellus", "Times New Roman", serif` y
  `"Manrope", "Segoe UI", sans-serif`. La página debe verse digna igual.

---

## 4. Geometría

Ventana de referencia: **1280 × 760**.

| Zona | Posición | Medida |
|---|---|---|
| Marca | `top: 34px`, centrada | alto 19 px |
| Pestañas | `top: 76px`, centradas | separación 26 px |
| Bloque central | centro exacto, `top: 50%` | ancho `min(520px, 46vw)` |
| Aro del eclipse | centrado, `translate(-50%,-50%)` | `min(540px, 58vw)` |
| Botón | 34 px debajo de los metadatos | `min-width 262px`, 56 px de alto |
| Barra inferior | `bottom: 0` | 46 px de alto, padding lateral 30 px |

Escala de espacio: **4, 8, 14, 18, 26, 34, 46 px**. Nada fuera de esa lista.

Alineación:

- Todo el bloque central está centrado en el eje vertical y horizontal.
- La marca y las pestañas viven arriba, nunca a los lados.
- La barra inferior ocupa todo el ancho y se separa con **una línea de 1 px**,
  no con sombra.

Márgenes mínimos: 30 px a los lados, 34 px arriba, 46 px abajo (la barra).

---

## 5. Componentes

### 5.1 Marca

```
FOCUSCRAFT ──── JAVA EDITION
```

Marcellus con tracking `0.22em`, línea de 44 × 1 px en `rgba(10,10,10,0.35)`,
subtítulo en mono 9.5 px color `--gris`. Separación entre piezas: 14 px.

### 5.2 Pestañas de perfil

Texto Manrope 11 px, `--gris` al 42 % de opacidad cuando está inactiva, negro
al 100 % cuando está activa. Subrayado de **1 px** que crece de izquierda a
derecha en `0.32 s` con `cubic-bezier(0.2, 0.8, 0.2, 1)`.

Sin fondo, sin caja, sin borde. La pestaña activa se distingue solo por color y
subrayado.

### 5.3 Aro del eclipse

Círculo de 1 px al 7 % de negro, con un arco rojo al 50 % girado `-28deg`.
Es el único adorno permitido y su función es atar la interfaz al fondo: el
mismo círculo que el eclipse de la ilustración.

Regla: **uno solo por pantalla**, siempre detrás del contenido (`z-index: -1`),
nunca sobre el texto.

### 5.4 Botón principal

- Fondo `rgba(242,240,236,0.35)`, borde 1 px `--tinta`, texto `--tinta`.
- Al pasar el ratón: un relleno negro entra de izquierda a derecha en
  `0.42 s` y el texto pasa a `--papel`.
- Al pulsar: `translateY(1px)`. Nada más.
- Deshabilitado: texto y borde al 25 %, cursor `progress`.

Estados del texto: `Jugar` → `preparando` → `descargando` → `arrancando` →
`jugando · salir`. Mientras corre, el borde y el texto pasan a `--sangre`.

### 5.5 Barra inferior

Fondo degradado del papel (94 % abajo, 62 % arriba), `backdrop-filter: blur(6px)`,
borde superior 1 px al 13 % de negro. Contenido, de izquierda a derecha:

```
RAM 6.0 GB   JAVA jdk-25   │   ● mc.diosesmc.net 286 ms · 299/7000       02:38
```

- Etiqueta en `--gris` con tracking `0.2em`; valor en blanco de tinta.
- Separador vertical de 1 × 13 px al 15 %.
- El punto del servidor mide 6 px. Cuando hay respuesta, es rojo y late cada
  `2.4 s` con una onda que se expande 7 px y se desvanece. Sin respuesta: gris,
  sin animación.
- La hora va alineada a la derecha, separada por un `flex: 1`.

Este es el detalle que hace que la interfaz se sienta viva sin distraer: un
solo elemento animado permanentemente, y solo cuando hay datos reales.

### 5.6 Motas de tinta

14 puntos de 1 a 4.4 px, negro al 55 %, desenfocados 0.4 px, que suben 120 px
en 9–20 s con desplazamiento horizontal aleatorio. Solo en el 28–72 % del
ancho y el 52–86 % del alto: nunca sobre el título.

---

## 6. Movimiento

| Qué | Duración | Curva |
|---|---|---|
| Subrayado de pestaña | 0.32 s | `cubic-bezier(0.2, 0.8, 0.2, 1)` |
| Relleno del botón | 0.42 s | `cubic-bezier(0.2, 0.8, 0.2, 1)` |
| Cambio de color | 0.25–0.30 s | `ease` |
| Latido del servidor | 2.4 s | bucle `ease-out` |
| Motas de tinta | 9–20 s | lineal, bucle |
| Respiración del fondo | 42 s | `ease-in-out` alternado |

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
- Window 1280x760, single screen, no scrolling, no cards, no shadows,
  no rounded corners anywhere in the UI.
- Background: a full-bleed anime key visual provided by the user (two characters
  framing the edges, empty light paper-colored space in the center). The UI sits
  in that empty center. Never place text over a character's face.
- Colors only: paper #F2F0EC, ink #0A0A0A, grey #6B6B6B, blood #C2181B.
  No other hues. Red covers less than 2 percent of the screen.
- Fonts: Marcellus for titles (normal case, tracking 0.05em), Manrope for
  actions and tabs (uppercase, 11-12px, tracking 0.18-0.34em), JetBrains Mono
  for every number and technical label (10-11px, tracking 0.10-0.16em).
- Layout: brand at top center, profile tabs 42px below it, one centered block at
  exactly 50%/50% containing title, metadata line, and one bordered button.
  Bottom bar 46px tall, full width, 1px top border, not a shadow.
- Decoration: exactly one thin circle behind the central block (1px, 7 percent
  ink, with a 50 percent red arc rotated -28 degrees). Nothing else.
- Motion: underline grows in 0.32s, button fill sweeps in 0.42s, server dot
  pulses once every 2.4s, 14 ink motes drift upward slowly. No bounce, no
  rotation, no scale above 3 percent.
- Empty space is intentional. Do not fill it. Do not add badges, icons,
  gradients, glassmorphism, or extra panels.

Deliver: a single HTML file plus CSS, no frameworks, no external fonts except
local files. Spanish labels. Everything must degrade gracefully if the
background image is missing (fall back to #F2F0EC with a soft vignette).
```

---

## 8. Pedir un cambio sin destruir el estilo

Una frase, una cosa, con la captura actual adjunta.

```text
Keep everything identical. Change only the size of the main button: make it
20 percent wider, same height, same border, same hover.
```

```text
Keep everything identical. Change only the bottom bar: make it 8px taller and
add the current server player count after the latency.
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
- Rellenos de color en botones o pestañas.
- Degradados radiales claros detrás del texto.
- Más de un acento rojo en pantalla.
- Texto blanco sobre el fondo claro.
- Dos tipografías en la misma línea.
- Animaciones rápidas, rebotes, escalados.
- Rellenar el vacío con datos que nadie pidió.

---

## 10. Checklist antes de dar por buena una pantalla

```
[ ] Se lee a 1280x760 sin hacer scroll
[ ] Solo cuatro colores en pantalla
[ ] El rojo aparece una vez, pequeño
[ ] Títulos en Marcellus, caja normal
[ ] Todos los números en JetBrains Mono
[ ] El vacío central sigue vacío
[ ] Ningún texto sobre una cara
[ ] Un solo círculo decorativo
[ ] La barra inferior mide 46 px y separa con 1 px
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
