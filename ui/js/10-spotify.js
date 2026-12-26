// Vespera - Spotify+, reproduccion y reproductor inferior.
// ------------------------------------------------------------ Spotify +
function pistasSpotify(resultado) {
  return (resultado?.canciones || [])
    .filter((p) => p && p.id && p.titulo)
    .slice(0, SPOTIFY_LOTE)
    .map((p) => ({
      id: p.id,
      titulo: p.titulo,
      artista: p.artista || "",
      duracion_ms: Number(p.duracion_ms) || 0,
      portada: p.portada || "",
    }));
}

function imagenSpotify(url, clase) {
  const img = document.createElement("img");
  img.className = clase;
  img.alt = "";
  img.loading = "lazy";
  img.referrerPolicy = "no-referrer";
  if (url) {
    img.src = url;
    img.addEventListener("error", () => img.classList.add("sin-arte"), { once: true });
  } else {
    img.classList.add("sin-arte");
  }
  return img;
}

function etiquetaSpotify(tipo) {
  return ({
    track: "canción", album: "álbum", playlist: "playlist",
    artist: "artista", busqueda: "búsqueda",
  })[tipo] || "Spotify";
}

function pintarSpotify() {
  const caja = $("spotify-resultado");
  if (!caja) return;
  caja.textContent = "";
  const sp = M.spotify;

  if (sp.preparando) {
    const p = document.createElement("p");
    p.className = "m-spotify-cargando";
    p.textContent = "preparando audio de Spotify";
    caja.appendChild(p);
    return;
  }

  if (sp.buscando) {
    const p = document.createElement("p");
    p.className = "m-spotify-cargando";
    p.textContent = "consultando Spotify";
    caja.appendChild(p);
    return;
  }

  if (sp.error) {
    const p = document.createElement("p");
    p.className = "m-spotify-error";
    p.textContent = sp.error;
    caja.appendChild(p);
    return;
  }

  if (!sp.resultado) {
    const p = document.createElement("p");
    p.className = "m-spotify-error m-spotify-vacio";
    p.textContent = "Pegá un enlace de Spotify (canción, álbum, playlist o artista) o buscá por nombre.";
    caja.appendChild(p);
    return;
  }

  const r = sp.resultado;

  if (r.tipo === "busqueda") {
    const resultados = r.resultados || [];
    if (!resultados.length) {
      const p = document.createElement("p");
      p.className = "m-spotify-error m-spotify-vacio";
      p.textContent = "Spotify no devolvió resultados para esa búsqueda.";
      caja.appendChild(p);
      return;
    }
    resultados.forEach((item) => {
      const fila = document.createElement("div");
      fila.className = "m-spotify-card";
      fila.tabIndex = 0;
      fila.setAttribute("role", "button");
      fila.appendChild(imagenSpotify(item.portada, "m-portada"));
      const info = document.createElement("div");
      info.className = "m-info";
      const t = document.createElement("div");
      t.className = "m-titulo";
      t.textContent = item.nombre || "Spotify";
      const s = document.createElement("div");
      s.className = "m-sub";
      s.textContent = [etiquetaSpotify(item.tipo), item.descripcion].filter(Boolean).join(" · ");
      info.append(t, s);
      fila.appendChild(info);
      const chip = document.createElement("span");
      chip.className = "m-spotify-chip";
      chip.textContent = etiquetaSpotify(item.tipo);
      fila.appendChild(chip);
      const directa = item.directo && Array.isArray(item.canciones) && item.canciones[0];
      const abrir = () => {
        if (sp.buscando || sp.preparando) return;
        if (directa) {
          spotifyReproducirPista(directa);
          return;
        }
        abrirSpotify(item.uri || `spotify:${item.tipo}:${item.id}`, true);
      };
      fila.addEventListener("click", abrir);
      fila.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); abrir(); }
      });
      caja.appendChild(fila);
    });
    return;
  }

  const pistas = r.canciones || [];
  const ficha = document.createElement("div");
  ficha.className = "m-spotify-ficha";
  ficha.appendChild(imagenSpotify(r.portada, "m-spotify-portada"));
  const info = document.createElement("div");
  info.className = "m-spotify-ficha-info";
  const etiqueta = document.createElement("div");
  etiqueta.className = "m-spotify-etiqueta";
  etiqueta.textContent = etiquetaSpotify(r.tipo) + (pistas.length ? ` · ${pistas.length} pista${pistas.length === 1 ? "" : "s"}` : "");
  const nombre = document.createElement("h3");
  nombre.className = "m-spotify-nombre";
  nombre.textContent = r.nombre || "Spotify";
  const desc = document.createElement("div");
  desc.className = "m-spotify-desc";
  desc.textContent = r.descripcion || "";
  info.append(etiqueta, nombre, desc);

  const acciones = document.createElement("div");
  acciones.className = "m-spotify-acciones";
  if (pistas.length) {
    const lote = Math.min(pistas.length, SPOTIFY_LOTE);
    const reproducir = document.createElement("button");
    reproducir.type = "button";
    reproducir.className = "mini principal";
    reproducir.textContent = lote === 1 ? "Reproducir" : `Reproducir ${lote}`;
    reproducir.addEventListener("click", () => spotifyReproducir(r));
    const encolar = document.createElement("button");
    encolar.type = "button";
    encolar.className = "mini";
    encolar.textContent = "A la cola";
    encolar.addEventListener("click", () => spotifyAgregarCola(r));
    acciones.append(reproducir, encolar);
  }
  if (sp.volver) {
    const volver = document.createElement("button");
    volver.type = "button";
    volver.className = "mini";
    volver.textContent = "Resultados";
    volver.addEventListener("click", () => {
      M.spotify.resultado = M.spotify.volver;
      M.spotify.volver = null;
      M.spotify.error = "";
      mEstado("resultados de Spotify");
      pintarSpotify();
    });
    acciones.appendChild(volver);
  }
  info.appendChild(acciones);
  ficha.appendChild(info);
  caja.appendChild(ficha);

  if (pistas.length > SPOTIFY_LOTE) {
    const aviso = document.createElement("p");
    aviso.className = "pista m-spotify-nota";
    aviso.textContent = `Se preparan las primeras ${SPOTIFY_LOTE} pistas de ${pistas.length}.`;
    caja.appendChild(aviso);
  }

  if (r.tipo !== "track" && pistas.length) {
    const lista = document.createElement("div");
    lista.className = "m-spotify-lista";
    pistas.forEach((p) => {
      const fila = document.createElement("div");
      fila.className = "m-track";
      fila.appendChild(imagenSpotify(p.portada || r.portada, "m-portada"));
      const box = document.createElement("div");
      box.className = "m-info";
      const titulo = document.createElement("div");
      titulo.className = "m-titulo";
      titulo.textContent = p.titulo || "Sin título";
      const sub = document.createElement("div");
      sub.className = "m-sub";
      sub.textContent = [p.artista, p.duracion_ms ? fmtTiempo(p.duracion_ms / 1000) : ""].filter(Boolean).join(" · ");
      box.append(titulo, sub);
      const botones = document.createElement("div");
      botones.className = "m-acciones";
      const jugar = document.createElement("button");
      jugar.type = "button";
      jugar.className = "m-btn play";
      jugar.title = "Reproducir esta pista";
      jugar.setAttribute("aria-label", `Reproducir ${p.titulo || "pista"}`);
      jugar.innerHTML = SVG_PLAY;
      jugar.addEventListener("click", (ev) => { ev.stopPropagation(); spotifyReproducirPista(p); });
      const sumar = document.createElement("button");
      sumar.type = "button";
      sumar.className = "m-btn";
      sumar.textContent = "+";
      sumar.title = "Agregar a la cola";
      sumar.setAttribute("aria-label", `Agregar ${p.titulo || "pista"} a la cola`);
      sumar.addEventListener("click", (ev) => { ev.stopPropagation(); spotifyAgregarPista(p); });
      botones.append(jugar, sumar);
      fila.append(box, botones);
      fila.addEventListener("click", (ev) => {
        if (ev.target.closest("button")) return;
        spotifyReproducirPista(p);
      });
      lista.appendChild(fila);
    });
    caja.appendChild(lista);
  }
}

async function abrirSpotify(consulta, conservar = false) {
  const q = String(consulta || "").trim();
  if (!q) { mEstado("pegá un enlace de Spotify o escribí qué querés escuchar", true); return; }
  const sp = M.spotify;
  if (sp.buscando) return;
  const anterior = sp.resultado;
  sp.buscando = true;
  sp.error = "";
  sp.seleccion = q;
  sp.volver = conservar && anterior && anterior.tipo === "busqueda" ? anterior : null;
  sp.resultado = null;
  const boton = $("spotify-buscar-btn");
  if (boton) { boton.disabled = true; boton.textContent = "Abriendo…"; }
  mEstado("consultando Spotify…");
  pintarSpotify();
  try {
    const d = await pedir(`/api/spotify/resolver?q=${encodeURIComponent(q)}`);
    sp.resultado = d;
    if (d.tipo === "busqueda") {
      const n = (d.resultados || []).length;
      const web = d.descripcion === "resultados web";
      mEstado(n ? `${n} resultado${n === 1 ? "" : "s"}${web ? " (búsqueda web)" : " en Spotify"}` : "sin resultados en Spotify");
    } else {
      const n = (d.canciones || []).length;
      mEstado(`${d.nombre || "Spotify"} · ${n} pista${n === 1 ? "" : "s"}`);
    }
  } catch (e) {
    sp.resultado = null;
    sp.error = `Spotify: ${e.message || e}`;
    mEstado(sp.error, true);
  } finally {
    sp.buscando = false;
    if (boton) { boton.disabled = false; boton.textContent = "Abrir +"; }
    pintarSpotify();
  }
}

async function convertirSpotify(pistas) {
  const d = await enviar("/api/spotify/audio", { pistas, limite: SPOTIFY_LOTE });
  const canciones = (d.canciones || []).map(cancionGuardada);
  const fallos = d.fallos || [];
  if (!canciones.length) throw new Error(fallos[0] || "no se pudo preparar el audio");
  return { canciones, fallos };
}

async function spotifyReproducir(resultado) {
  const pistas = pistasSpotify(resultado);
  if (!pistas.length || M.spotify.preparando) return;
  M.spotify.preparando = true;
  mEstado(`preparando ${pistas.length === 1 ? `"${pistas[0].titulo}"` : `${pistas.length} pistas`}…`);
  pintarSpotify();
  try {
    const { canciones, fallos } = await convertirSpotify(pistas);
    M.fallos = 0;
    M.cola = canciones;
    M.indice = -1;
    M.sonadas = new Set();
    M.historial = [];
    M.siguiente = null;
    M.prefetchToken += 1;
    if (M.prelisto) { limpiarElemento(M.prelisto.audio); M.prelisto = null; }
    pintarMusica();
    await playIndex(0);
    if (fallos.length) mEstado(`sonando desde Spotify · ${fallos.length} pista${fallos.length === 1 ? "" : "s"} sin preparar`, true);
  } catch (e) {
    mEstado(`Spotify: ${e.message || e}`, true);
  } finally {
    M.spotify.preparando = false;
    pintarSpotify();
  }
}

async function spotifyAgregarCola(resultado) {
  const pistas = pistasSpotify(resultado);
  if (!pistas.length || M.spotify.preparando) return;
  M.spotify.preparando = true;
  mEstado(`preparando ${pistas.length === 1 ? `"${pistas[0].titulo}"` : `${pistas.length} pistas`} para la cola…`);
  pintarSpotify();
  try {
    const { canciones, fallos } = await convertirSpotify(pistas);
    const enCola = new Set(M.cola.map((c) => c.id));
    let sumadas = 0;
    canciones.forEach((c) => {
      if (enCola.has(c.id)) return;
      enCola.add(c.id);
      M.cola.push(c);
      sumadas += 1;
    });
    if (M.indice < 0 && M.cola.length) M.indice = 0;
    if (M.actual && !M.cargando) planearSiguiente();
    mEstado(sumadas
      ? `${sumadas} pista${sumadas === 1 ? "" : "s"} de Spotify agregada${sumadas === 1 ? "" : "s"} a la cola`
      : "esas pistas ya estaban en la cola");
    if (fallos.length) mEstado(`${fallos.length} pista${fallos.length === 1 ? "" : "s"} no se pudieron preparar`, true);
    actualizarPlayerUI();
    pintarMusica();
  } catch (e) {
    mEstado(`Spotify: ${e.message || e}`, true);
  } finally {
    M.spotify.preparando = false;
    pintarSpotify();
  }
}

async function spotifyReproducirPista(pista) {
  if (!pista || !pista.id || M.spotify.preparando) return;
  M.spotify.preparando = true;
  mEstado(`preparando "${pista.titulo || "pista"}"…`);
  pintarSpotify();
  try {
    const { canciones } = await convertirSpotify([pista]);
    await reproducirAhora(canciones[0]);
  } catch (e) {
    mEstado(`Spotify: ${e.message || e}`, true);
  } finally {
    M.spotify.preparando = false;
    pintarSpotify();
  }
}

async function spotifyAgregarPista(pista) {
  if (!pista || !pista.id || M.spotify.preparando) return;
  M.spotify.preparando = true;
  mEstado(`preparando "${pista.titulo || "pista"}"…`);
  pintarSpotify();
  try {
    const { canciones } = await convertirSpotify([pista]);
    const c = canciones[0];
    if (M.cola.some((x) => x.id === c.id)) {
      mEstado(`"${c.titulo}" ya está en la cola`);
    } else {
      M.cola.push(c);
      if (M.indice < 0) M.indice = 0;
      if (M.actual && !M.cargando) planearSiguiente();
      mEstado(`"${c.titulo}" agregada a la cola`);
    }
    actualizarPlayerUI();
    pintarMusica();
  } catch (e) {
    mEstado(`Spotify: ${e.message || e}`, true);
  } finally {
    M.spotify.preparando = false;
    pintarSpotify();
  }
}

function limpiarElemento(el) {
  if (!el) return;
  try { el.pause(); } catch { /* nada */ }
  el.removeAttribute("src");
  try { el.load(); } catch { /* nada */ }
}

function detenerReproduccion() {
  M.sesion += 1;
  M.prefetchToken += 1;
  limpiarElemento($("audio-musica"));
  limpiarElemento($("audio-musica-b"));
  M.prelisto = null;
  M.siguiente = null;
  M.actual = null;
  M.sonando = false;
  M.cargando = false;
}

async function reproducirAhora(c) {
  M.fallos = 0;
  const existente = M.cola.findIndex((x) => x.id === c.id);
  if (existente >= 0) {
    await playIndex(existente);
    return;
  }
  const pos = (M.indice >= 0 && M.indice < M.cola.length) ? M.indice + 1 : M.cola.length;
  M.cola.splice(pos, 0, cancionGuardada(c));
  await playIndex(pos);
}

function urlDeCancion(id, forzar = false) {
  if (!forzar && M.urls.has(id)) return Promise.resolve(M.urls.get(id));
  if (!forzar && M.pidiendo.has(id)) return M.pidiendo.get(id);
  const promesa = pedir(`/api/musica/resolver?id=${encodeURIComponent(id)}${forzar ? "&refrescar=1" : ""}`)
    .then((d) => {
      M.urls.set(id, d.url);
      return d.url;
    })
    .finally(() => {
      if (M.pidiendo.get(id) === promesa) M.pidiendo.delete(id);
    });
  M.pidiendo.set(id, promesa);
  return promesa;
}

function encolarPrefetch(canciones) {
  (canciones || []).forEach((c) => {
    if (!c || !c.id) return;
    if (M.urls.has(c.id) || M.pidiendo.has(c.id)) return;
    if (M.prefetchCola.includes(c.id)) return;
    M.prefetchCola.push(c.id);
  });
  bombearPrefetch();
}

async function bombearPrefetch() {
  if (M.bombeando) return;
  M.bombeando = true;
  try {
    while (M.prefetchCola.length) {
      const id = M.prefetchCola.shift();
      if (M.urls.has(id) || M.pidiendo.has(id)) continue;
      try { await urlDeCancion(id); } catch { /* se reintenta al pedirla */ }
    }
  } finally {
    M.bombeando = false;
  }
}

function precargarUrl(c) {
  if (!c || !c.id) return;
  if (M.urls.has(c.id) || M.pidiendo.has(c.id)) return;
  M.prefetchCola = M.prefetchCola.filter((id) => id !== c.id);
  M.prefetchCola.unshift(c.id);
  bombearPrefetch();
}

function elegirSugerencia() {
  const enCola = new Set(M.cola.map((c) => c.id));
  const vistas = new Set();
  const pool = [];
  const sumar = (c) => {
    if (!c || !c.id || enCola.has(c.id) || M.sonadas.has(c.id) || vistas.has(c.id)) return;
    vistas.add(c.id);
    pool.push(cancionGuardada(c));
  };
  // Primero las sugerencias relacionadas reales de YouTube (en orden de afinidad)
  M.sugerencias.forEach(sumar);
  if (pool.length) return pool[0];
  M.canciones.forEach(sumar);
  M.favoritos.forEach(sumar);
  M.listas.forEach((l) => l.canciones.forEach(sumar));
  if (!pool.length) return null;
  return pool[Math.floor(Math.random() * pool.length)];
}

async function cargarSugerencias(id, forzar = false) {
  if (!id || M.pidiendoSug) return [];
  if (!forzar && M.sugerenciasPara === id && M.sugerencias.length) return M.sugerencias;
  M.pidiendoSug = true;
  try {
    const evitar = [...new Set([...M.sonadas, ...M.cola.map((c) => c.id)])].slice(-40).join(",");
    const q = `/api/musica/sugerencias?id=${encodeURIComponent(id)}&limite=10${evitar ? "&evitar=" + encodeURIComponent(evitar) : ""}${forzar ? "&refrescar=1" : ""}`;
    const d = await pedir(q);
    M.sugerencias = (d.canciones || []).map(cancionGuardada);
    M.sugerenciasPara = id;
    pintarMusica();
    return M.sugerencias;
  } catch {
    return [];
  } finally {
    M.pidiendoSug = false;
  }
}

function alternarAutoplay() {
  M.autoplay = !M.autoplay;
  try { localStorage.setItem("fc-musica-autoplay", M.autoplay ? "1" : "0"); } catch { /* sin storage */ }
  mEstado(M.autoplay ? "autoplay activado · seguirá con canciones relacionadas" : "autoplay apagado");
  actualizarPlayerUI();
  if (M.autoplay && M.actual && !M.cargando) {
    cargarSugerencias(M.actual.id).then(() => { if (!M.siguiente) planearSiguiente(); });
  }
}

function elegirSiguiente() {
  if (!M.cola.length) return -1;
  if (!M.aleatorio) {
    if (M.indice + 1 < M.cola.length) return M.indice + 1;
    if (M.autoplay) {
      const sugerencia = elegirSugerencia();
      if (sugerencia) {
        M.cola.push(sugerencia);
        return M.cola.length - 1;
      }
    }
    return -1;
  }
  const pendientes = [];
  M.cola.forEach((c, i) => {
    if (i !== M.indice && !M.sonadas.has(c.id)) pendientes.push(i);
  });
  if (pendientes.length) return pendientes[Math.floor(Math.random() * pendientes.length)];
  const sugerencia = elegirSugerencia();
  if (sugerencia) {
    M.cola.push(sugerencia);
    return M.cola.length - 1;
  }
  const actual = M.indice >= 0 && M.cola[M.indice] ? M.cola[M.indice].id : "";
  M.sonadas = new Set(actual ? [actual] : []);
  M.cola.forEach((c, i) => {
    if (i !== M.indice) pendientes.push(i);
  });
  if (!pendientes.length) return -1;
  return pendientes[Math.floor(Math.random() * pendientes.length)];
}

function planearSiguiente() {
  M.prefetchToken += 1;
  if (M.prelisto) {
    limpiarElemento(M.prelisto.audio);
    M.prelisto = null;
  }
  M.siguiente = null;
  if (!M.cola.length || M.indice < 0 || !M.actual) return;
  const antes = M.cola.length;
  const i = elegirSiguiente();
  if (M.cola.length !== antes) pintarMusica();
  if (i < 0 || i >= M.cola.length) return;
  const c = M.cola[i];
  M.siguiente = { indice: i, id: c.id };
  prepararPrelisto(c);
}

async function prepararPrelisto(c) {
  const token = ++M.prefetchToken;
  if (Number(c.duracion) > 900) return;
  let url;
  try {
    url = await urlDeCancion(c.id);
  } catch {
    return;
  }
  if (token !== M.prefetchToken) return;
  const a = $("audio-musica");
  const b = $("audio-musica-b");
  if (!a || !b || !M.activo) return;
  const libre = M.activo === a ? b : a;
  if (M.prelisto && M.prelisto.audio !== libre) limpiarElemento(M.prelisto.audio);
  try {
    libre.preload = "auto";
    libre.src = url;
    libre.volume = M.volumen;
    libre.load();
  } catch { return; }
  M.prelisto = { id: c.id, audio: libre };
}

function alternarAleatorio() {
  M.aleatorio = !M.aleatorio;
  try { localStorage.setItem("fc-musica-aleatorio", M.aleatorio ? "1" : "0"); } catch { /* sin storage */ }
  mEstado(M.aleatorio ? "aleatorio activado · las canciones se mezclan solas" : "aleatorio apagado");
  actualizarPlayerUI();
  if (M.actual && !M.cargando) planearSiguiente();
}

function falloDefinitivo(mensaje) {
  M.cargando = false;
  M.sonando = false;
  M.fallos = (M.fallos || 0) + 1;
  mEstado(mensaje, true);
  actualizarPlayerUI();
  pintarMusica();
  if (M.fallos >= 3 || M.cola.length < 2) return;
  const i = elegirSiguiente();
  if (i < 0 || i === M.indice) return;
  playIndex(i);
}

async function playIndex(i, forzar = false, atras = false) {
  if (i < 0 || i >= M.cola.length) return;
  const sesion = ++M.sesion;
  const anterior = M.actual;
  if (!atras && anterior && anterior.id !== M.cola[i].id) {
    M.historial.push(anterior.id);
    if (M.historial.length > 100) M.historial.shift();
  }
  M.indice = i;
  M.actual = M.cola[i];
  M.cargando = true;
  M.sonando = false;
  M.reintento = forzar ? M.actual.id : "";
  mEstado(`cargando "${M.actual.titulo}"…`);
  actualizarPlayerUI();
  pintarMusica();

  const previo = M.activo;
  const pre = M.prelisto;
  M.prelisto = null;
  M.siguiente = null;
  M.prefetchToken += 1;
  let el = previo;
  let listo = false;
  if (pre && pre.id === M.actual.id && pre.audio !== previo) {
    el = pre.audio;
    listo = true;
    limpiarElemento(previo);
  } else {
    if (pre) limpiarElemento(pre.audio);
    if (!el) el = $("audio-musica");
    limpiarElemento(el);
  }
  M.activo = el;
  try {
    if (listo) {
      el.volume = M.volumen;
    } else {
      const url = await urlDeCancion(M.actual.id, forzar);
      if (sesion !== M.sesion) return;
      el.preload = "auto";
      el.src = url;
      el.volume = M.volumen;
      el.load();
    }
    await el.play();
    if (sesion !== M.sesion) return;
    M.cargando = false;
    M.sonando = true;
    M.reintento = "";
    M.fallos = 0;
    M.sonadas.add(M.actual.id);
    mEstado(`sonando · ${M.actual.titulo}`);
    actualizarPlayerUI();
    pintarMusica();
    actualizarMediaSession();
    planearSiguiente();
    if (M.autoplay && M.actual) {
      const idActual = M.actual.id;
      cargarSugerencias(idActual).then(() => {
        if (M.actual && M.actual.id === idActual && !M.siguiente) planearSiguiente();
      });
    }
  } catch (e) {
    if (sesion !== M.sesion) return;
    if (el.error) return;
    if (!forzar) {
      mEstado(`reintentando "${M.actual.titulo}"…`);
      playIndex(M.indice, true, atras);
      return;
    }
    M.urls.delete(M.actual.id);
    falloDefinitivo(`no se pudo reproducir: ${e.message || e}`);
  }
}

async function reanudarActual() {
  if (!M.actual || M.cargando) return;
  const audio = M.activo || $("audio-musica");
  if (audio && audio.getAttribute("src") && !audio.error) {
    if (!audio.paused) return;
    if (audio.ended) {
      try { audio.currentTime = 0; } catch { /* nada */ }
    }
    try {
      await audio.play();
      return;
    } catch { /* recarga desde la URL */ }
  }
  if (M.indice >= 0 && M.cola[M.indice] && M.cola[M.indice].id === M.actual.id) {
    M.fallos = 0;
    await playIndex(M.indice, true);
    return;
  }
  await reproducirAhora(M.actual);
}

async function seleccionarCancion(c) {
  if (M.actual && M.actual.id === c.id) {
    await reanudarActual();
    return;
  }
  await reproducirAhora(c);
}

async function togglePlay() {
  const audio = M.activo || $("audio-musica");
  if (!M.actual) {
    if (M.cola.length) return playIndex(M.indice >= 0 && M.indice < M.cola.length ? M.indice : 0);
    if (M.canciones.length) return reproducirAhora(M.canciones[0]);
    mEstado("buscá una canción primero");
    return;
  }
  if (M.cargando) return;
  if (!audio || audio.paused) {
    if (!audio || !audio.getAttribute("src") || audio.error) {
      await reanudarActual();
      return;
    }
    try {
      await audio.play();
    } catch (e) {
      M.fallos = 0;
      if (M.indice >= 0 && M.cola[M.indice] && M.cola[M.indice].id === M.actual.id) {
        mEstado(`reintentando "${M.actual.titulo}"…`);
        await playIndex(M.indice, true);
      } else {
        await reproducirAhora(M.actual);
      }
    }
  } else {
    audio.pause();
  }
}

async function playSiguiente() {
  if (!M.cola.length) return;
  const planeado = M.siguiente;
  if (planeado && planeado.indice >= 0 && planeado.indice < M.cola.length
      && planeado.indice !== M.indice && M.cola[planeado.indice].id === planeado.id) {
    playIndex(planeado.indice);
    return;
  }
  let i = elegirSiguiente();
  if (i >= 0) {
    playIndex(i);
    return;
  }
  if (M.autoplay && M.actual) {
    mEstado("buscando canción sugerida…");
    await cargarSugerencias(M.actual.id, true);
    i = elegirSiguiente();
    if (i >= 0) {
      pintarMusica();
      playIndex(i);
      return;
    }
  }
  mEstado("fin de la cola");
}

function playAnterior() {
  const audio = M.activo || $("audio-musica");
  if (!M.actual) return;
  if (audio.currentTime > 3 && !audio.paused) {
    try { audio.currentTime = 0; } catch { /* nada */ }
    return;
  }
  if (M.aleatorio && M.historial.length) {
    let id = "";
    while (M.historial.length && !id) {
      const candidato = M.historial.pop();
      if (candidato !== M.actual.id && M.cola.some((c) => c.id === candidato)) id = candidato;
    }
    const i = id ? M.cola.findIndex((c) => c.id === id) : -1;
    if (i >= 0) {
      playIndex(i, false, true);
      return;
    }
  }
  if (M.indice - 1 >= 0) playIndex(M.indice - 1);
  else { try { audio.currentTime = 0; } catch { /* nada */ } }
}

function actualizarMediaSession() {
  if (!("mediaSession" in navigator) || !M.actual) return;
  try {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: M.actual.titulo,
      artist: M.actual.canal || "YouTube",
      artwork: M.actual.miniatura ? [{ src: M.actual.miniatura, sizes: "320x180", type: "image/jpeg" }] : [],
    });
  } catch { /* sin media session */ }
}

function actualizarPlayerUI() {
  const hay = Boolean(M.actual);
  const barra = $("player-bar");
  if (!barra) return;
  const botonAleatorio = $("player-aleatorio");
  if (botonAleatorio) {
    botonAleatorio.classList.toggle("activo", M.aleatorio);
    botonAleatorio.setAttribute("aria-pressed", M.aleatorio ? "true" : "false");
    botonAleatorio.title = M.aleatorio ? "Aleatorio: activado" : "Aleatorio: apagado";
  }
  const botonAleatorioDrawer = $("musica-aleatorio");
  if (botonAleatorioDrawer) {
    botonAleatorioDrawer.classList.toggle("activo", M.aleatorio);
    botonAleatorioDrawer.setAttribute("aria-pressed", M.aleatorio ? "true" : "false");
    botonAleatorioDrawer.textContent = M.aleatorio ? "Aleatorio: encendido" : "Aleatorio: apagado";
    botonAleatorioDrawer.title = M.aleatorio ? "Las canciones se mezclan al azar" : "Siguen el orden de la cola";
  }
  const botonAutoplay = $("player-autoplay");
  if (botonAutoplay) {
    botonAutoplay.classList.toggle("activo", M.autoplay);
    botonAutoplay.setAttribute("aria-pressed", M.autoplay ? "true" : "false");
    botonAutoplay.title = M.autoplay ? "Autoplay: activado (sigue con sugerencias)" : "Autoplay: apagado";
  }
  const botonAutoplayDrawer = $("musica-autoplay");
  if (botonAutoplayDrawer) {
    botonAutoplayDrawer.classList.toggle("activo", M.autoplay);
    botonAutoplayDrawer.setAttribute("aria-pressed", M.autoplay ? "true" : "false");
    botonAutoplayDrawer.textContent = M.autoplay ? "Autoplay: encendido" : "Autoplay: apagado";
  }
  barra.hidden = !hay;
  document.body.classList.toggle("con-player", hay && S.ajustes.modo === "experto");
  document.body.classList.toggle("con-player", hay);
  if (!hay) {
    $("player-titulo").textContent = "sin reproducción";
    $("player-canal").textContent = "";
    $("player-actual").textContent = "0:00";
    $("player-duracion").textContent = "0:00";
    $("player-progreso").value = 0;
    return;
  }
  $("player-titulo").textContent = M.actual.titulo;
  $("player-titulo").title = M.actual.titulo;
  $("player-canal").textContent = `${M.actual.canal || "YouTube"}${M.cargando ? " · cargando…" : (M.sonando ? "" : " · en pausa")}`;
  const img = $("player-portada");
  if (M.actual.miniatura && img.dataset.id !== M.actual.id) {
    img.src = M.actual.miniatura;
    img.dataset.id = M.actual.id;
  }
  $("player-play").innerHTML = M.sonando ? SVG_PAUSE : SVG_PLAY;
  $("player-play").setAttribute("aria-label", M.sonando ? "Pausar" : "Reproducir");
  $("player-play").title = M.sonando ? "Pausar" : "Reproducir";
  const fav = $("player-fav");
  fav.classList.toggle("activo", esFavorito(M.actual.id));
  fav.title = esFavorito(M.actual.id) ? "Quitar de favoritos" : "Agregar a favoritos";
  if (!M.sonando && !M.cargando && M.actual.duracion) {
    $("player-duracion").textContent = fmtTiempo(M.actual.duracion);
  }
}

function prepararEventosAudio(audio) {
  audio.addEventListener("play", (e) => {
    if (e.currentTarget !== M.activo) return;
    M.sonando = true;
    M.cargando = false;
    actualizarPlayerUI();
    pintarMusica();
    actualizarMediaSession();
  });
  audio.addEventListener("pause", (e) => {
    if (e.currentTarget !== M.activo) return;
    if (!e.currentTarget.paused) return;
    M.sonando = false;
    actualizarPlayerUI();
    pintarMusica();
  });
  audio.addEventListener("timeupdate", (e) => {
    const el = e.currentTarget;
    if (el !== M.activo || !M.actual) return;
    const dur = Number.isFinite(el.duration) && el.duration > 0 ? el.duration : (M.actual.duracion || 0);
    $("player-actual").textContent = fmtTiempo(el.currentTime);
    $("player-duracion").textContent = fmtTiempo(dur);
    if (!M.arrastrando) {
      $("player-progreso").value = dur > 0 ? Math.round((el.currentTime / dur) * 1000) : 0;
    }
  });
  audio.addEventListener("ended", (e) => {
    if (e.currentTarget !== M.activo) return;
    M.sonando = false;
    playSiguiente();
    if (!M.cargando) {
      actualizarPlayerUI();
      pintarMusica();
    }
  });
  audio.addEventListener("error", (e) => {
    const el = e.currentTarget;
    if (el !== M.activo) {
      const pre = M.prelisto;
      if (pre && pre.audio === el) {
        M.prelisto = null;
        M.urls.delete(pre.id);
        limpiarElemento(el);
      }
      return;
    }
    if (!M.actual || !el.getAttribute("src")) return;
    if (M.reintento === M.actual.id) {
      M.urls.delete(M.actual.id);
      falloDefinitivo("no se pudo reproducir el audio");
      return;
    }
    if (M.indice >= 0) playIndex(M.indice, true);
  });
}

async function importarPlaylistYT(url, destino = "lista", nombre = "", boton = null) {
  const limpio = String(url || "").trim();
  if (!limpio) { mEstado("pega el enlace de una lista de YouTube", true); return false; }
  if (boton) { boton.disabled = true; boton.dataset.orig = boton.textContent; boton.textContent = "Importando…"; }
  mEstado("importando lista de YouTube…");
  try {
    const d = await enviar("/api/musica/importar", { url: limpio, destino, nombre: String(nombre || "").trim(), limite: 100 });
    M.favoritos = (d.favoritos || []).map(cancionGuardada);
    M.listas = (d.listas || []).map((l) => ({
      nombre: l.nombre,
      canciones: (l.canciones || []).map(cancionGuardada),
    }));
    M.listasCargadas = true;
    if (destino === "lista" && d.titulo) M.abiertas.add(d.titulo);
    llenarSelectListas();
    pintarMusica();
    actualizarPlayerUI();
    mEstado(`importadas ${d.agregadas} de ${d.total} canciones en "${d.titulo}"`);
    return true;
  } catch (e) {
    mEstado(`no se pudo importar: ${e.message}`, true);
    return false;
  } finally {
    if (boton) { boton.disabled = false; boton.textContent = boton.dataset.orig || "Importar"; }
  }
}

function conectarMusica() {
  const audioA = $("audio-musica");
  const audioB = $("audio-musica-b");
  M.otro = audioB || null;
  M.activo = audioA || null;
  try { M.aleatorio = localStorage.getItem("fc-musica-aleatorio") === "1"; } catch { M.aleatorio = false; }
  try {
    const ap = localStorage.getItem("fc-musica-autoplay");
    M.autoplay = ap === null ? true : ap === "1";
  } catch { M.autoplay = true; }
  if (audioA) audioA.volume = M.volumen;
  if (audioB) audioB.volume = M.volumen;
  if (audioA) prepararEventosAudio(audioA);
  if (audioB) prepararEventosAudio(audioB);

  document.querySelectorAll(".m-tab[data-mtab]").forEach((b) => {
    b.addEventListener("click", () => seleccionarTabMusica(b.dataset.mtab));
  });
  $("form-musica").addEventListener("submit", (e) => {
    e.preventDefault();
    buscarMusica($("musica-q").value);
  });
  const formSpotify = $("form-spotify");
  if (formSpotify) {
    formSpotify.addEventListener("submit", (e) => {
      e.preventDefault();
      abrirSpotify($("spotify-q").value);
    });
  }
  $("musica-vaciar-cola").addEventListener("click", vaciarCola);
  const botonAutoplayDrawer = $("musica-autoplay");
  if (botonAutoplayDrawer) botonAutoplayDrawer.addEventListener("click", alternarAutoplay);
  const botonAleatorioDrawer = $("musica-aleatorio");
  if (botonAleatorioDrawer) botonAleatorioDrawer.addEventListener("click", alternarAleatorio);
  $("form-lista").addEventListener("submit", async (e) => {
    e.preventDefault();
    const nombre = $("musica-lista-nombre").value;
    await crearLista(nombre);
    if (!M.listas.every((l) => l.nombre.toLowerCase() !== String(nombre).trim().toLowerCase())) return;
    $("musica-lista-nombre").value = "";
    seleccionarTabMusica("listas");
  });
  const formImportarFav = $("form-importar-fav");
  if (formImportarFav) {
    formImportarFav.addEventListener("submit", async (e) => {
      e.preventDefault();
      const ok = await importarPlaylistYT($("musica-importar-fav-url").value, "favoritos", "", $("musica-importar-fav-btn"));
      if (ok) $("musica-importar-fav-url").value = "";
    });
  }
  const formImportarLista = $("form-importar-lista");
  if (formImportarLista) {
    formImportarLista.addEventListener("submit", async (e) => {
      e.preventDefault();
      const ok = await importarPlaylistYT(
        $("musica-importar-url").value, "lista",
        $("musica-importar-nombre").value, $("musica-importar-btn"),
      );
      if (ok) {
        $("musica-importar-url").value = "";
        $("musica-importar-nombre").value = "";
      }
    });
  }

  $("player-play").addEventListener("click", togglePlay);
  $("player-prev").addEventListener("click", playAnterior);
  $("player-next").addEventListener("click", playSiguiente);
  const botonAutoplay = $("player-autoplay");
  if (botonAutoplay) botonAutoplay.addEventListener("click", alternarAutoplay);
  const botonAleatorio = $("player-aleatorio");
  if (botonAleatorio) botonAleatorio.addEventListener("click", alternarAleatorio);
  $("player-fav").addEventListener("click", () => { if (M.actual) alternarFavorito(M.actual); });
  $("player-cola").addEventListener("click", () => {
    mostrarDrawer("musica");
    seleccionarTabMusica("cola");
  });
  $("player-lista").addEventListener("change", async (e) => {
    const nombre = e.target.value;
    e.target.value = "";
    if (nombre && M.actual) await agregarAPlaylist(nombre, M.actual);
  });
  $("player-volumen").addEventListener("input", (e) => {
    M.volumen = Math.max(0, Math.min(1, Number(e.target.value) / 100));
    if (M.activo) M.activo.volume = M.volumen;
    if (M.otro) M.otro.volume = M.volumen;
  });
  const progreso = $("player-progreso");
  progreso.addEventListener("pointerdown", () => { M.arrastrando = true; });
  progreso.addEventListener("pointerup", () => { M.arrastrando = false; });
  progreso.addEventListener("change", () => {
    const audio = M.activo || audioA;
    if (!audio) return;
    const dur = Number.isFinite(audio.duration) ? audio.duration : (M.actual ? M.actual.duracion : 0);
    if (dur > 0) audio.currentTime = (Number(progreso.value) / 1000) * dur;
    M.arrastrando = false;
  });

  actualizarPlayerUI();

  if ("mediaSession" in navigator) {
    try {
      navigator.mediaSession.setActionHandler("play", () => togglePlay());
      navigator.mediaSession.setActionHandler("pause", () => { if (M.activo) M.activo.pause(); });
      navigator.mediaSession.setActionHandler("previoustrack", () => playAnterior());
      navigator.mediaSession.setActionHandler("nexttrack", () => playSiguiente());
    } catch { /* versión sin handlers */ }
  }
}
