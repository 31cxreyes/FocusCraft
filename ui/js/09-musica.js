// Vespera - cola, busqueda, listas y controles de musica.
// ------------------------------------------------------------------ música
const M = {
  canciones: [],
  cola: [],
  indice: -1,
  actual: null,
  sonando: false,
  cargando: false,
  favoritos: [],
  listas: [],
  abiertas: new Set(),
  tab: "buscar",
  listasCargadas: false,
  sesion: 0,
  reintento: "",
  fallos: 0,
  arrastrando: false,
  buscando: false,
  buscado: false,
  aleatorio: false,
  autoplay: true,
  sugerencias: [],
  sugerenciasPara: "",
  pidiendoSug: false,
  sonadas: new Set(),
  historial: [],
  urls: new Map(),
  pidiendo: new Map(),
  prefetchCola: [],
  bombeando: false,
  prelisto: null,
  siguiente: null,
  prefetchToken: 0,
  activo: null,
  otro: null,
  volumen: 0.8,
  spotify: {
    resultado: null,
    volver: null,
    buscando: false,
    preparando: false,
    error: "",
    seleccion: "",
  },
};

const SPOTIFY_LOTE = 12;

const SVG_PLAY = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>';
const SVG_PAUSE = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/></svg>';

function fmtTiempo(seg) {
  const total = Math.max(0, Math.floor(Number(seg) || 0));
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

function mEstado(texto, malo = false) {
  const nodo = $("musica-estado");
  if (!nodo) return;
  nodo.textContent = texto || "";
  nodo.classList.toggle("mal", Boolean(malo));
}

function seleccionarTabMusica(tab) {
  const valido = ["buscar", "cola", "favoritos", "listas", "spotify"].includes(tab) ? tab : "buscar";
  M.tab = valido;
  if (valido === "spotify") pintarSpotify();
  document.querySelectorAll(".m-tab[data-mtab]").forEach((b) => {
    b.classList.toggle("activa", b.dataset.mtab === valido);
  });
  document.querySelectorAll(".m-panel").forEach((p) => {
    p.classList.toggle("activa", p.id === `musica-panel-${valido}`);
  });
}

function cancionGuardada(c) {
  return {
    id: c.id, titulo: c.titulo || "Sin titulo", canal: c.canal || "",
    duracion: Number(c.duracion) || 0, miniatura: c.miniatura || "",
  };
}

async function cargarListasMusica() {
  try {
    const d = await pedir("/api/musica/listas");
    M.favoritos = (d.favoritos || []).map(cancionGuardada);
    M.listas = (d.listas || []).map((l) => ({
      nombre: l.nombre,
      canciones: (l.canciones || []).map(cancionGuardada),
    }));
    M.listasCargadas = true;
  } catch (e) {
    mEstado("no se pudieron leer tus listas", true);
  }
  llenarSelectListas();
  pintarMusica();
  actualizarPlayerUI();
}

async function guardarListasMusica() {
  try {
    const d = await enviar("/api/musica/listas", { favoritos: M.favoritos, listas: M.listas });
    M.favoritos = (d.favoritos || []).map(cancionGuardada);
    M.listas = (d.listas || []).map((l) => ({
      nombre: l.nombre,
      canciones: (l.canciones || []).map(cancionGuardada),
    }));
    M.listasCargadas = true;
  } catch (e) {
    mEstado(`no se pudieron guardar las listas: ${e.message}`, true);
  }
  llenarSelectListas();
  pintarMusica();
  actualizarPlayerUI();
}

function llenarSelectListas() {
  const sel = $("player-lista");
  if (!sel) return;
  const anterior = sel.value;
  sel.innerHTML = "";
  const base = document.createElement("option");
  base.value = "";
  base.textContent = "guardar en lista…";
  sel.appendChild(base);
  M.listas.forEach((l) => {
    const o = document.createElement("option");
    o.value = l.nombre;
    o.textContent = l.nombre;
    sel.appendChild(o);
  });
  if (anterior && M.listas.some((l) => l.nombre === anterior)) sel.value = anterior;
}

function esFavorito(id) {
  return M.favoritos.some((c) => c.id === id);
}

async function alternarFavorito(c) {
  const i = M.favoritos.findIndex((x) => x.id === c.id);
  if (i >= 0) {
    M.favoritos.splice(i, 1);
    await guardarListasMusica();
    mEstado("quitada de favoritos");
  } else {
    M.favoritos.unshift(cancionGuardada(c));
    await guardarListasMusica();
    mEstado("guardada en favoritos");
  }
}

async function crearLista(nombre) {
  const limpio = String(nombre || "").trim().slice(0, 60);
  if (!limpio) { mEstado("poné un nombre a la lista", true); return; }
  if (M.listas.some((l) => l.nombre.toLowerCase() === limpio.toLowerCase())) {
    mEstado("ya existe una lista con ese nombre", true);
    return;
  }
  M.listas.push({ nombre: limpio, canciones: [] });
  M.abiertas.add(limpio);
  await guardarListasMusica();
  mEstado(`lista "${limpio}" creada`);
}

async function borrarLista(nombre) {
  if (!confirm(`¿Borrar la lista "${nombre}"?`)) return;
  M.listas = M.listas.filter((l) => l.nombre !== nombre);
  M.abiertas.delete(nombre);
  await guardarListasMusica();
  mEstado(`lista "${nombre}" borrada`);
}

async function agregarAPlaylist(nombre, c) {
  const lista = M.listas.find((l) => l.nombre === nombre);
  if (!lista) return;
  if (lista.canciones.some((x) => x.id === c.id)) {
    mEstado(`ya estaba en "${nombre}"`);
    return;
  }
  lista.canciones.push(cancionGuardada(c));
  await guardarListasMusica();
  mEstado(`guardada en "${nombre}"`);
}

async function quitarDeLista(nombre, id) {
  const lista = M.listas.find((l) => l.nombre === nombre);
  if (!lista) return;
  lista.canciones = lista.canciones.filter((c) => c.id !== id);
  await guardarListasMusica();
  mEstado("quitada de la lista");
}

async function buscarMusica(consulta) {
  const q = String(consulta || "").trim();
  if (!q) { mEstado("escribí una canción, artista o álbum", true); return; }
  if (M.buscando) return;
  M.buscando = true;
  const boton = $("musica-buscar-btn");
  boton.disabled = true;
  boton.textContent = "Buscando…";
  mEstado(`buscando "${q}"…`);
  seleccionarTabMusica("buscar");
  try {
    const d = await pedir(`/api/musica/buscar?q=${encodeURIComponent(q)}&limite=12`);
    M.canciones = (d.canciones || []).map(cancionGuardada);
    M.buscado = true;
    mEstado(M.canciones.length ? `${M.canciones.length} resultados` : "sin resultados", !M.canciones.length);
  } catch (e) {
    M.canciones = [];
    M.buscado = true;
    mEstado(`falló la búsqueda: ${e.message}`, true);
  } finally {
    M.buscando = false;
    boton.disabled = false;
    boton.textContent = "Buscar";
    pintarMusica();
  }
}

function botonM(texto, titulo, clase, accion) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = `m-btn ${clase || ""}`.trim();
  b.textContent = texto;
  b.title = titulo || texto;
  b.addEventListener("click", (ev) => {
    ev.stopPropagation();
    accion(ev);
  });
  return b;
}

function filaMusica(c, opciones = {}) {
  const { contexto = "buscar", indice = -1, lista = "" } = opciones;
  const fila = document.createElement("div");
  const esActual = M.actual && M.actual.id === c.id;
  fila.className = `m-track${esActual ? " sonando" : ""}`;

  const img = document.createElement("img");
  img.className = "m-portada";
  img.alt = "";
  img.loading = "lazy";
  img.referrerPolicy = "no-referrer";
  if (c.miniatura) img.src = c.miniatura;
  img.addEventListener("error", () => { img.style.visibility = "hidden"; }, { once: true });

  const info = document.createElement("div");
  info.className = "m-info";
  const titulo = document.createElement("div");
  titulo.className = "m-titulo";
  titulo.textContent = c.titulo;
  titulo.title = c.titulo;
  const sub = document.createElement("div");
  sub.className = "m-sub";
  sub.textContent = `${c.canal || "YouTube"}${c.duracion ? " · " + fmtTiempo(c.duracion) : ""}`;
  info.append(titulo, sub);

  const acc = document.createElement("div");
  acc.className = "m-acciones";

  const sonandoEste = esActual && M.sonando;
  const botonPlay = botonM(sonandoEste ? "pausa" : "play", sonandoEste ? "Pausar" : "Reproducir", "play", () => {
    if (esActual) togglePlay();
    else if (contexto === "cola") playIndex(indice);
    else reproducirAhora(c);
  });
  botonPlay.addEventListener("pointerenter", () => { precargarUrl(c); });
  botonPlay.addEventListener("focus", () => { precargarUrl(c); });
  acc.appendChild(botonPlay);
  fila.addEventListener("click", (ev) => {
    if (ev.target.closest("button")) return;
    if (contexto === "cola") {
      if (M.actual && M.actual.id === c.id) reanudarActual();
      else playIndex(indice);
    } else {
      seleccionarCancion(c);
    }
  });

  if (contexto === "cola") {
    acc.appendChild(botonM("x", "Quitar de la cola", "", () => quitarDeCola(indice)));
  } else {
    acc.appendChild(botonM("+cola", "Agregar al final de la cola", "", () => agregarACola(c)));
  }

  if (contexto === "lista") {
    acc.appendChild(botonM("quitar", "Quitar de esta lista", "", () => quitarDeLista(lista, c.id)));
  }

  const fav = esFavorito(c.id);
  acc.appendChild(botonM("fav", fav ? "Quitar de favoritos" : "Agregar a favoritos", fav ? "fav activo" : "fav", () => alternarFavorito(c)));

  fila.append(img, info, acc);
  return fila;
}

function pintarMusica() {
  if (!$("musica-resultados")) return;
  $("m-cola-cuenta").textContent = String(M.cola.length);
  $("m-fav-cuenta").textContent = String(M.favoritos.length);
  $("m-listas-cuenta").textContent = String(M.listas.length);

  const resultados = $("musica-resultados");
  resultados.innerHTML = "";
  if (!M.canciones.length) {
    const p = document.createElement("p");
    p.className = "pista m-vacio";
    p.textContent = M.buscado ? "sin resultados · probá con otras palabras" : "buscá una canción, artista o álbum para empezar";
    resultados.appendChild(p);
  } else {
    M.canciones.forEach((c) => resultados.appendChild(filaMusica(c, { contexto: "buscar" })));
  }

  const cola = $("musica-cola");
  cola.innerHTML = "";
  if (!M.cola.length) {
    const p = document.createElement("p");
    p.className = "pista m-vacio";
    p.textContent = "la cola está vacía";
    cola.appendChild(p);
  } else {
    M.cola.forEach((c, idx) => cola.appendChild(filaMusica(c, { contexto: "cola", indice: idx })));
  }

  const sugCaja = $("musica-sugerencias-caja");
  const sugLista = $("musica-sugerencias");
  if (sugCaja && sugLista) {
    const enCola = new Set(M.cola.map((c) => c.id));
    const visibles = M.sugerencias.filter((c) => !enCola.has(c.id) && !M.sonadas.has(c.id)).slice(0, 6);
    sugLista.innerHTML = "";
    sugCaja.hidden = !visibles.length;
    visibles.forEach((c) => sugLista.appendChild(filaMusica(c, { contexto: "buscar" })));
  }

  const favoritos = $("musica-favoritos");
  favoritos.innerHTML = "";
  if (!M.favoritos.length) {
    const p = document.createElement("p");
    p.className = "pista m-vacio";
    p.textContent = "sin favoritos todavía · tocá fav en una canción";
    favoritos.appendChild(p);
  } else {
    M.favoritos.forEach((c) => favoritos.appendChild(filaMusica(c, { contexto: "favoritos" })));
  }

  const listas = $("musica-listas");
  listas.innerHTML = "";
  if (!M.listas.length) {
    const p = document.createElement("p");
    p.className = "pista m-vacio";
    p.textContent = "todavía no hay listas · creá una arriba";
    listas.appendChild(p);
  } else {
    M.listas.forEach((l) => listas.appendChild(bloqueLista(l)));
  }
}

function bloqueLista(l) {
  const bloque = document.createElement("div");
  bloque.className = `m-playlist${M.abiertas.has(l.nombre) ? " abierta" : ""}`;

  const cabeza = document.createElement("div");
  cabeza.className = "m-playlist-cabeza";
  const info = document.createElement("div");
  info.style.minWidth = "0";
  const nombre = document.createElement("div");
  nombre.className = "m-lista-nombre";
  nombre.textContent = l.nombre;
  const meta = document.createElement("div");
  meta.className = "m-lista-meta";
  meta.textContent = `${l.canciones.length} canci${l.canciones.length === 1 ? "ón" : "ones"}`;
  info.append(nombre, meta);

  const acc = document.createElement("div");
  acc.className = "m-acciones";
  acc.appendChild(botonM("play", "Reproducir la lista", "play", () => reproducirLista(l.nombre)));
  acc.appendChild(botonM(M.abiertas.has(l.nombre) ? "ocultar" : "ver", "Mostrar u ocultar canciones", "", () => {
    if (M.abiertas.has(l.nombre)) M.abiertas.delete(l.nombre);
    else M.abiertas.add(l.nombre);
    pintarMusica();
  }));
  acc.appendChild(botonM("x", "Borrar la lista", "", () => borrarLista(l.nombre)));
  cabeza.addEventListener("click", (ev) => {
    if (ev.target.closest("button")) return;
    reproducirLista(l.nombre);
  });
  cabeza.append(info, acc);

  const tracks = document.createElement("div");
  tracks.className = "m-lista-tracks";
  if (!l.canciones.length) {
    const p = document.createElement("p");
    p.className = "pista m-vacio";
    p.textContent = "lista vacía · reproducí una canción y guardala desde el reproductor";
    tracks.appendChild(p);
  } else {
    l.canciones.forEach((c) => tracks.appendChild(filaMusica(c, { contexto: "lista", lista: l.nombre })));
  }
  bloque.append(cabeza, tracks);
  return bloque;
}

async function reproducirLista(nombre) {
  const lista = M.listas.find((l) => l.nombre === nombre);
  if (!lista || !lista.canciones.length) { mEstado("esa lista está vacía", true); return; }
  M.fallos = 0;
  M.cola = lista.canciones.map(cancionGuardada);
  M.indice = -1;
  M.sonadas = new Set();
  M.historial = [];
  M.siguiente = null;
  M.prefetchToken += 1;
  if (M.prelisto) { limpiarElemento(M.prelisto.audio); M.prelisto = null; }
  pintarMusica();
  const primero = M.aleatorio ? Math.floor(Math.random() * M.cola.length) : 0;
  await playIndex(primero);
}

function agregarACola(c) {
  M.cola.push(cancionGuardada(c));
  mEstado(`"${c.titulo}" agregada a la cola`);
  pintarMusica();
  if (M.actual && !M.cargando && !M.siguiente) planearSiguiente();
}

function quitarDeCola(indice) {
  if (indice < 0 || indice >= M.cola.length) return;
  const eraActual = indice === M.indice;
  M.cola.splice(indice, 1);
  if (!M.cola.length) {
    detenerReproduccion();
    M.indice = -1;
  } else if (eraActual) {
    detenerReproduccion();
    M.indice = -1;
  } else if (indice < M.indice) {
    M.indice -= 1;
  }
  M.reintento = "";
  if (M.actual && !M.cargando) planearSiguiente();
  actualizarPlayerUI();
  pintarMusica();
}

function vaciarCola() {
  M.cola = [];
  M.indice = -1;
  detenerReproduccion();
  M.reintento = "";
  mEstado("cola vaciada");
  actualizarPlayerUI();
  pintarMusica();
}
