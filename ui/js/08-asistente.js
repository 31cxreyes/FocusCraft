// Vespera - asistente de primera vez y de instancia nueva.
// ------------------------------------------------------------------ asistente
const W = {
  abierto: false,
  modo: "primera",
  pasos: [],
  paso: 0,
  d: {},
  ocupado: false,
  cargadores: [],
  cargadoresError: "",
  instalacion: null,
  sesion: 0,
  javaListo: false,
  javaCargando: false,
  javaBajando: 0,
};

function pasosWizard(modo, interfaz) {
  const basica = interfaz !== "experto";
  if (modo === "nueva") {
    return basica ? ["version", "cargador", "ajustes", "instalar"] : ["java", "version", "cargador", "ajustes", "instalar"];
  }
  return basica
    ? ["modo", "jugador", "version", "cargador", "ajustes", "instalar"]
    : ["modo", "jugador", "java", "version", "cargador", "ajustes", "instalar"];
}
const ETIQUETAS_PASO = {
  modo: "modo", jugador: "jugador", java: "java", version: "versión",
  cargador: "cargador", ajustes: "detalles", instalar: "instalar",
};

async function esperarFase(clave, alProgreso, sigueVivo = () => true, intentos = 800) {
  for (let n = 0; n < intentos; n += 1) {
    if (!sigueVivo()) return { fase: "cancelado", detalle: "" };
    await new Promise((listo) => setTimeout(listo, n === 0 ? 400 : 1500));
    if (!sigueVivo()) return { fase: "cancelado", detalle: "" };
    let d;
    try { d = await pedir("/api/estado"); } catch { continue; }
    if (!sigueVivo()) return { fase: "cancelado", detalle: "" };
    const fase = (d.fases || {})[clave] || {};
    if (fase.fase && !["instalando", "bajando", "preparando", "arrancando"].includes(fase.fase)) {
      return fase;
    }
    if (alProgreso && fase.fase) alProgreso(fase);
  }
  return { fase: "error", detalle: "tardó demasiado" };
}

function abrirWizard(modo) {
  W.modo = modo === "nueva" ? "nueva" : "primera";
  W.pasos = pasosWizard(W.modo, S.ajustes.modo === "experto" ? "experto" : "guiado");
  W.paso = 0;
  W.ocupado = false;
  W.instalacion = null;
  W.cargadores = [];
  W.cargadoresError = "";
  W.javaListo = false;
  W.javaCargando = false;
  W.javaBajando = 0;
  W.sesion += 1;
  W.abierto = true;

  const nombreActual = S.ajustes.jugador && S.ajustes.jugador !== "Jugador" ? S.ajustes.jugador : "";
  W.d = {
    modo: S.ajustes.modo === "experto" ? "experto" : "guiado",
    jugador: nombreActual,
    version: "",
    java: 21,
    cargador: "vanilla",
    cargador_version: "",
    nombre: "",
    nota: "",
    ram: 6144,
    ancho: 1280,
    alto: 720,
  };

  $("wizard-modo-etiqueta").textContent = W.modo === "nueva" ? "nueva instancia" : "asistente";
  $("wz-jugador").value = W.d.jugador;
  $("wz-cuenta-modo").value = S.ajustes.cuenta === "microsoft" ? "microsoft" : "offline";
  $("wz-nombre").value = "";
  $("wz-nota").value = "";
  $("wz-ram").value = 6144;
  $("wz-ram-valor").textContent = "6.0 GB";
  $("wz-ancho").value = 1280;
  $("wz-alto").value = 720;
  $("wz-version-buscar").value = "";
  $("wz-version-tipo").textContent = "Solo estables";
  $("wz-version-java").textContent = "ninguna versión elegida";
  $("wz-java-estado").textContent = "";
  $("wz-error").textContent = "";
  $("wz-progreso").innerHTML = "";
  $("wz-resumen").innerHTML = "";
  $("wz-cargadores").innerHTML = "";
  $("wz-cargador-pista").textContent = "";
  $("wz-cargador-version-campo").classList.add("oculto");
  $("wz-instalar-titulo").textContent = "Todo listo para crear tu instancia";
  S.elegida = null;
  S.tipo = "release";
  S.versiones = [];
  document.querySelectorAll("#wz-modos .wz-opcion").forEach((b) => {
    b.classList.toggle("elegida", b.dataset.wmodo === W.d.modo);
  });
  $("wizard").classList.toggle("modo-experto", W.d.modo === "experto");
  $("wizard").classList.toggle("modo-basico", W.d.modo !== "experto");
  $("wizard").hidden = false;
  pintarCuenta(S.cuenta);
  pintarJavaWizard();
  irPasoWizard(0);
}

function irPasoWizard(indice) {
  if (indice < 0 || indice >= W.pasos.length) return;
  W.paso = indice;
  const clave = W.pasos[indice];
  document.querySelectorAll("#wizard .wz-paso").forEach((s) => {
    s.classList.toggle("activa", s.dataset.paso === clave);
  });

  const ol = $("wizard-pasos");
  ol.innerHTML = "";
  W.pasos.forEach((p, n) => {
    const li = document.createElement("li");
    if (n < indice) li.className = "hecho";
    else if (n === indice) li.className = "actual";
    const sp = document.createElement("span");
    sp.textContent = ETIQUETAS_PASO[p] || p;
    li.appendChild(sp);
    ol.appendChild(li);
  });

  const creada = Boolean(W.instalacion && W.instalacion.creada);
  $("wizard-cerrar").hidden = W.ocupado || (W.modo === "primera" && !S.instancias.length && !creada);
  $("wizard-cerrar").disabled = W.ocupado;
  $("wizard-atras").disabled = W.ocupado || indice === 0 || creada;
  const cuerpo = document.querySelector(".wizard-cuerpo");
  if (cuerpo) cuerpo.scrollTop = 0;

  if (clave === "java") {
    if (!W.javaListo) refrescarJavaWizard();
    else pintarJavaWizard();
  }
  if (clave === "version") {
    if (!S.versiones.length) cargarVersiones();
    else pintarVersiones();
    actualizarJavaVersionTexto();
  }
  if (clave === "cargador") cargarCargadoresWizard();
  if (clave === "ajustes") {
    if (!$("wz-nombre").value.trim()) $("wz-nombre").value = nombreSugerido();
  }
  if (clave === "instalar" && !W.instalacion) iniciarInstalacion();
  wzActualizarPie();
}

function wzActualizarPie() {
  if (!W.abierto) return;
  const clave = W.pasos[W.paso];
  const boton = $("wizard-siguiente");
  let texto = "Siguiente";
  let habilitado = true;
  let pista = "";

  if (clave === "modo") texto = "Empezar";
  if (clave === "jugador") {
    const nombre = $("wz-jugador").value.trim();
    const modoCuenta = $("wz-cuenta-modo").value;
    const conectada = S.cuenta && S.cuenta.estado === "listo";
    habilitado = nombre.length > 0 && (modoCuenta !== "microsoft" || conectada);
    if (!nombre) pista = "escribí un nombre para continuar";
    else if (!habilitado) pista = "conectá tu cuenta de Microsoft o elegí Nombre libre";
    else if (modoCuenta === "microsoft" && conectada) pista = `vas a jugar como ${(S.cuenta.perfil || {}).nombre || nombre}`;
  }
  if (clave === "java") {
    pista = "podés seguir sin Java: se baja solo al instalar";
  }
  if (clave === "version") {
    habilitado = Boolean(W.d.version);
    if (!W.d.version) pista = "elegí una versión de la lista";
  }
  if (clave === "cargador") {
    habilitado = W.d.cargador === "vanilla" || Boolean(W.d.cargador_version);
    if (!habilitado) pista = "elegí una versión del cargador";
  }
  if (clave === "ajustes") {
    habilitado = $("wz-nombre").value.trim().length > 0;
    texto = "Crear instancia";
    if (!habilitado) pista = "la instancia necesita un nombre";
  }
  if (clave === "instalar") {
    const inst = W.instalacion || {};
    if (W.ocupado) { texto = "Instalando…"; habilitado = false; }
    else if (inst.estado === "listo") { texto = "Entrar a Vespera"; habilitado = true; }
    else if (inst.estado === "error") {
      texto = inst.creada ? "Entrar a Vespera" : "Reintentar";
      habilitado = true;
    } else { texto = "Crear instancia"; habilitado = false; }
  }
  if (W.ocupado && clave !== "instalar") { habilitado = false; texto = "Instalando…"; }

  boton.textContent = texto;
  boton.disabled = !habilitado;
  $("wizard-pista").textContent = pista;
}

function wzSiguiente() {
  if (!W.abierto) return;
  const clave = W.pasos[W.paso];
  if (clave === "modo") {
    const sel = document.querySelector("#wz-modos .wz-opcion.elegida");
    W.d.modo = sel ? sel.dataset.wmodo : "guiado";
    $("wizard").classList.toggle("modo-experto", W.d.modo === "experto");
    $("wizard").classList.toggle("modo-basico", W.d.modo !== "experto");
    W.pasos = pasosWizard(W.modo, W.d.modo);
    return irPasoWizard(W.paso + 1);
  }
  if (clave === "jugador") {
    const nombre = $("wz-jugador").value.trim();
    if (!nombre) { wzActualizarPie(); return; }
    if ($("wz-cuenta-modo").value === "microsoft" && (!S.cuenta || S.cuenta.estado !== "listo")) {
      wzActualizarPie(); return;
    }
    W.d.jugador = nombre;
    return irPasoWizard(W.paso + 1);
  }
  if (clave === "java") {
    W.d.java = W.d.java || 21;
    return irPasoWizard(W.paso + 1);
  }
  if (clave === "version") {
    if (!W.d.version) return;
    return irPasoWizard(W.paso + 1);
  }
  if (clave === "cargador") {
    if (W.d.cargador !== "vanilla") {
      W.d.cargador_version = $("wz-cargador-version").value || W.d.cargador_version;
    }
    return irPasoWizard(W.paso + 1);
  }
  if (clave === "ajustes") {
    const nombre = $("wz-nombre").value.trim();
    if (!nombre) { wzActualizarPie(); return; }
    W.d.nombre = nombre;
    W.d.ram = Number($("wz-ram").value) || 6144;
    W.d.ancho = Number($("wz-ancho").value) || 1280;
    W.d.alto = Number($("wz-alto").value) || 720;
    W.d.nota = $("wz-nota").value.trim();
    W.instalacion = null;
    return irPasoWizard(W.paso + 1);
  }
  if (clave === "instalar") {
    const inst = W.instalacion || {};
    if (W.ocupado) return;
    if (inst.estado === "listo" || (inst.estado === "error" && inst.creada)) return finalizarWizard();
    if (inst.estado === "error" && !inst.creada) return iniciarInstalacion();
  }
}

function wzAtras() {
  if (!W.abierto || W.ocupado) return;
  if (W.instalacion && W.instalacion.creada) return;
  if (W.ocupado) return;
  if (W.pasos[W.paso] === "instalar") {
    W.instalacion = null;
    W.sesion += 1;
    $("wz-error").textContent = "";
    $("wz-progreso").innerHTML = "";
  }
  irPasoWizard(W.paso - 1);
}

function wzError(texto) {
  $("wz-error").textContent = texto || "";
}

// ------------------------------------------------------------------ java (asistente)
async function refrescarJavaWizard() {
  if (!W.abierto) return;
  const sesion = W.sesion;
  W.javaCargando = true;
  pintarJavaWizard();
  try {
    const d = await pedir("/api/java");
    if (W.sesion !== sesion) return;
    S.java = d.java || [];
  } catch { /* se queda la lista anterior */ }
  if (W.sesion !== sesion) return;
  W.javaCargando = false;
  W.javaListo = true;
  pintarJavaWizard();
  actualizarJavaVersionTexto();
  if (W.pasos[W.paso] === "java") wzActualizarPie();
}

function pintarJavaWizard() {
  const caja = $("wz-java-lista");
  if (!caja) return;
  caja.innerHTML = "";
  const lista = S.java || [];
  if (!lista.length) {
    const p = document.createElement("p");
    p.className = "pista";
    p.textContent = W.javaCargando ? "buscando Java en el equipo…" : "no se encontró ningún Java todavía";
    caja.appendChild(p);
  } else {
    lista.forEach((j) => {
      const fila = document.createElement("div");
      fila.className = "wz-java-fila";
      const texto = document.createElement("div");
      const nombre = document.createElement("div");
      nombre.className = "wz-java-nombre";
      nombre.textContent = `Java ${j.mayor}`;
      const meta = document.createElement("div");
      meta.className = "wz-java-meta";
      meta.textContent = j.ruta || "";
      texto.append(nombre, meta);
      const badge = document.createElement("span");
      badge.className = "wz-badge ok";
      badge.textContent = j.origen === "datos" ? "propio" : "sistema";
      fila.append(texto, badge);
      caja.appendChild(fila);
    });
  }
  document.querySelectorAll("#wz-java-botones button").forEach((b) => {
    const mayor = Number(b.dataset.java);
    const hay = lista.some((j) => j.mayor === mayor);
    b.disabled = hay || Boolean(W.javaBajando) || W.javaCargando;
    b.title = hay ? `Java ${mayor} ya está disponible` : `bajar Java ${mayor} de Adoptium`;
  });
  if (W.javaCargando) $("wz-java-estado").textContent = "detectando Java…";
}

async function bajarJavaWizard(mayor) {
  if (W.javaBajando || W.javaCargando) return;
  const sesion = W.sesion;
  W.javaBajando = mayor;
  pintarJavaWizard();
  $("wz-java-estado").textContent = `bajando Java ${mayor}…`;
  try {
    await enviar("/api/java/instalar", { mayor });
    const res = await esperarFase(
      `java-${mayor}`,
      (f) => { if (W.sesion === sesion && W.abierto) $("wz-java-estado").textContent = f.detalle || `bajando Java ${mayor}…`; },
      () => W.sesion === sesion && W.abierto,
    );
    if (W.sesion !== sesion || !W.abierto) return;
    if (res.fase !== "listo") throw new Error(res.detalle || "no se pudo bajar Java");
    W.javaBajando = 0;
    $("wz-java-estado").textContent = `Java ${mayor} listo`;
    W.javaListo = false;
    await refrescarJavaWizard();
    if (W.abierto) $("wz-java-estado").textContent = `Java ${mayor} listo`;
  } catch (e) {
    if (W.sesion !== sesion) return;
    W.javaBajando = 0;
    pintarJavaWizard();
    $("wz-java-estado").textContent = `falló: ${e.message || e}`;
  }
}

// ------------------------------------------------------------------ version (asistente)
async function cargarVersiones() {
  const buscar = $("wz-version-buscar").value.trim();
  const sesion = W.sesion;
  try {
    const d = await pedir(`/api/versiones?tipo=${S.tipo}&buscar=${encodeURIComponent(buscar)}`);
    if (W.sesion !== sesion) return;
    S.versiones = (d.versiones || []).slice(0, 120);
  } catch { if (W.sesion === sesion) S.versiones = []; }
  pintarVersiones();
}

function pintarVersiones() {
  const caja = $("wz-lista-versiones");
  if (!caja) return;
  caja.innerHTML = "";
  if (!S.versiones.length) {
    const p = document.createElement("p");
    p.className = "pista";
    p.style.padding = "10px";
    p.textContent = "sin versiones con ese filtro";
    caja.appendChild(p);
    return;
  }
  S.versiones.forEach((v) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = `version${S.elegida === v.id ? " elegida" : ""}`;
    b.innerHTML = `<span class="version-id">${esc(v.id)}</span>
      <span class="version-meta">${esc(v.fecha || "")} · Java ${esc(v.java)}</span>`;
    b.addEventListener("click", () => elegirVersionWizard(v));
    caja.appendChild(b);
  });
}

function elegirVersionWizard(v) {
  const cambio = W.d.version !== v.id;
  S.elegida = v.id;
  W.d.version = v.id;
  W.d.java = v.java || javaDe(v.id);
  if (cambio) {
    W.d.cargador = "vanilla";
    W.d.cargador_version = "";
  }
  if (!$("wz-nombre").value.trim()) $("wz-nombre").value = `Minecraft ${v.id}`;
  actualizarJavaVersionTexto();
  pintarVersiones();
  wzActualizarPie();
}

function actualizarJavaVersionTexto() {
  const nodo = $("wz-version-java");
  if (!nodo) return;
  if (!W.d.version) { nodo.textContent = "ninguna versión elegida"; return; }
  const mayor = W.d.java || javaDe(W.d.version);
  const hay = (S.java || []).some((j) => j.mayor === mayor);
  nodo.textContent = `${W.d.version} · Java ${mayor} · ${hay ? "disponible" : "se baja automáticamente al instalar"}`;
}

function nombreSugerido() {
  const v = W.d.version || "Minecraft";
  const cargador = W.d.cargador || "vanilla";
  if (cargador !== "vanilla") return `Minecraft ${v} · ${NOMBRE_CARGADOR[cargador] || cargador}`;
  return `Minecraft ${v}`;
}

// ------------------------------------------------------------------ cargador (asistente)
async function cargarCargadoresWizard() {
  const mc = W.d.version;
  if (!mc) return;
  const sesion = W.sesion;
  W.cargadoresError = "";
  const caja = $("wz-cargadores");
  caja.innerHTML = `<p class="pista" style="grid-column:1/-1">buscando cargadores para ${esc(mc)}…</p>`;
  $("wz-cargador-pista").textContent = "";
  $("wz-cargador-version-campo").classList.add("oculto");
  try {
    const d = await pedir(`/api/cargadores?mc=${encodeURIComponent(mc)}`);
    if (W.sesion !== sesion || !W.abierto) return;
    W.cargadores = d.cargadores || [];
  } catch (e) {
    if (W.sesion !== sesion || !W.abierto) return;
    W.cargadoresError = e.message || "sin conexión";
    W.cargadores = [{ id: "vanilla", nombre: "Vanilla", versiones: [mc], recomendada: mc }];
  }
  const actual = W.cargadores.find((c) => c.id === W.d.cargador
    && (c.id === "vanilla" || (c.versiones || []).length));
  if (!actual) {
    W.d.cargador = "vanilla";
    W.d.cargador_version = "";
  } else if (W.d.cargador !== "vanilla" && !(actual.versiones || []).includes(W.d.cargador_version)) {
    W.d.cargador_version = actual.recomendada || (actual.versiones || [])[0] || "";
  }
  pintarCargadoresWizard();
  wzActualizarPie();
}

function pintarCargadoresWizard() {
  const caja = $("wz-cargadores");
  caja.innerHTML = "";
  W.cargadores.forEach((c) => {
    const versiones = c.versiones || [];
    const disponible = c.id === "vanilla" || versiones.length > 0;
    const b = document.createElement("button");
    b.type = "button";
    b.className = `wz-cargador${W.d.cargador === c.id ? " elegido" : ""}`;
    b.disabled = !disponible;
    const nombre = document.createElement("b");
    nombre.textContent = c.nombre || NOMBRE_CARGADOR[c.id] || c.id;
    const meta = document.createElement("span");
    meta.textContent = c.id === "vanilla" ? "sin mods"
      : (disponible ? `${versiones.length} ${versiones.length === 1 ? "versión" : "versiones"}` : "no disponible");
    b.append(nombre, meta);
    b.addEventListener("click", () => {
      if (!disponible) return;
      W.d.cargador = c.id;
      W.d.cargador_version = c.id === "vanilla" ? "" : (c.recomendada || versiones[0] || "");
      pintarCargadoresWizard();
      wzActualizarPie();
    });
    caja.appendChild(b);
  });
  pintarCargadorVersionWizard();
}

function pintarCargadorVersionWizard() {
  const campo = $("wz-cargador-version-campo");
  const sel = $("wz-cargador-version");
  const pista = $("wz-cargador-pista");
  const c = W.cargadores.find((x) => x.id === W.d.cargador);
  if (!c || W.d.cargador === "vanilla") {
    campo.classList.add("oculto");
    sel.innerHTML = "";
    pista.textContent = W.cargadoresError
      ? `no se pudieron leer los cargadores (${W.cargadoresError}); queda Vanilla`
      : "Vanilla: el Minecraft tal cual, sin mods.";
    return;
  }
  campo.classList.remove("oculto");
  sel.innerHTML = "";
  (c.versiones || []).forEach((v) => {
    const o = document.createElement("option");
    o.value = v;
    o.textContent = v === c.recomendada ? `${v} · recomendada` : v;
    sel.appendChild(o);
  });
  sel.value = W.d.cargador_version || c.recomendada || "";
  pista.textContent = `${c.nombre || NOMBRE_CARGADOR[c.id]}: se descarga e instala solo al crear la instancia · ${(c.versiones || []).length} versiones para ${W.d.version}.`;
  sel.onchange = () => {
    W.d.cargador_version = sel.value;
    wzActualizarPie();
  };
}

// ------------------------------------------------------------------ instalar (asistente)
function pintarResumenWizard() {
  const d = W.d;
  const caja = $("wz-resumen");
  caja.innerHTML = "";
  const cargador = d.cargador || "vanilla";
  const filas = [
    ["Nombre", d.nombre],
    ["Minecraft", d.version],
    ["Cargador", cargador === "vanilla" ? "Vanilla" : `${NOMBRE_CARGADOR[cargador] || cargador} ${d.cargador_version}`],
    ["Java", `Java ${d.java || javaDe(d.version)}`],
    ["RAM", `${(Number(d.ram) / 1024).toFixed(1)} GB`],
    ["Ventana", `${d.ancho} × ${d.alto}`],
    ["Cuenta", S.ajustes.cuenta === "microsoft" ? "Microsoft" : "nombre libre"],
  ];
  if (d.nota) filas.push(["Nota", d.nota]);
  filas.forEach(([k, v]) => {
    const f = document.createElement("div");
    f.className = "wz-resumen-fila";
    const a = document.createElement("span");
    a.textContent = k;
    const b = document.createElement("b");
    b.textContent = v;
    f.append(a, b);
    caja.appendChild(f);
  });
}

function filaProgreso(clave, etiqueta, texto, estado = "") {
  const caja = $("wz-progreso");
  let fila = caja.querySelector(`[data-fila="${clave}"]`);
  if (!fila) {
    fila = document.createElement("div");
    fila.dataset.fila = clave;
    const nombre = document.createElement("b");
    nombre.className = "wz-progreso-nombre";
    const detalle = document.createElement("span");
    fila.append(nombre, detalle);
    caja.appendChild(fila);
  }
  fila.className = `wz-progreso-fila ${estado}`.trim();
  fila.querySelector(".wz-progreso-nombre").textContent = etiqueta;
  fila.querySelector("span").textContent = texto;
}

function falloInstalacion(mensaje) {
  W.ocupado = false;
  W.instalacion = W.instalacion || { creada: false, instancia: null };
  W.instalacion.estado = "error";
  W.instalacion.error = mensaje;
  wzError(mensaje);
  $("wz-instalar-titulo").textContent = "No se pudo completar";
  $("wizard-cerrar").hidden = W.modo === "primera" && !S.instancias.length && !W.instalacion.creada;
  $("wizard-cerrar").disabled = false;
  $("wizard-atras").disabled = false;
  wzActualizarPie();
}

async function iniciarInstalacion() {
  if (W.ocupado) return;
  const d = W.d;
  if (!String(d.nombre || "").trim()) d.nombre = nombreSugerido();
  W.ocupado = true;
  W.sesion += 1;
  const sesion = W.sesion;
  W.instalacion = { estado: "corriendo", creada: false, instancia: null, error: "" };
  $("wz-progreso").innerHTML = "";
  wzError("");
  $("wz-instalar-titulo").textContent = "Creando tu instancia";
  pintarResumenWizard();
  $("wizard-atras").disabled = true;
  $("wizard-cerrar").disabled = true;
  $("wizard-cerrar").hidden = true;
  wzActualizarPie();
  const vivo = () => W.sesion === sesion && W.abierto;

  try {
    const cambios = { jugador: d.jugador || S.ajustes.jugador || "Jugador" };
    if (W.modo === "primera") cambios.modo = d.modo || "guiado";
    const aj = await enviar("/api/ajustes", cambios);
    if (!vivo()) return;
    S.ajustes = aj.ajustes;
    $("jugador-nombre").value = S.ajustes.jugador || "Jugador";
    pintarAvatarJugador(S.ajustes.jugador);
    if (W.modo === "primera") aplicarModoInterfaz();
  } catch (e) {
    if (vivo()) falloInstalacion("No se pudieron guardar los ajustes: " + (e.message || e));
    return;
  }

  const mayor = d.java || javaDe(d.version);
  const javaHay = (S.java || []).some((j) => j.mayor === mayor);
  filaProgreso("java", `Java ${mayor}`, javaHay ? "detectado" : "bajando…", javaHay ? "listo" : "");
  if (!javaHay) {
    try {
      await enviar("/api/java/instalar", { mayor });
      const res = await esperarFase(
        `java-${mayor}`,
        (f) => { if (vivo()) filaProgreso("java", `Java ${mayor}`, f.detalle || "bajando…"); },
        vivo,
      );
      if (!vivo()) return;
      if (res.fase !== "listo") throw new Error(res.detalle || "no se pudo bajar Java");
      try {
        const j = await pedir("/api/java");
        if (vivo()) S.java = j.java || S.java;
      } catch { /* la lista se refresca luego */ }
      filaProgreso("java", `Java ${mayor}`, "listo", "listo");
    } catch (e) {
      if (!vivo()) return;
      filaProgreso("java", `Java ${mayor}`, "error", "error");
      falloInstalacion("Java: " + (e.message || e));
      return;
    }
  }

  let inst = null;
  try {
    const r = await enviar("/api/instancias/crear", {
      nombre: d.nombre,
      version: d.version,
      mc: d.version,
      cargador: d.cargador || "vanilla",
      cargador_version: d.cargador && d.cargador !== "vanilla" ? d.cargador_version : "",
      nota: d.nota || "",
      ram: d.ram,
      ancho: d.ancho,
      alto: d.alto,
    });
    if (!vivo()) return;
    inst = r.instancia;
    W.instalacion.creada = true;
    W.instalacion.instancia = inst;
    filaProgreso("instancia", `Instancia ${inst.nombre}`, "creada", "listo");
  } catch (e) {
    if (vivo()) falloInstalacion("No se pudo crear la instancia: " + (e.message || e));
    return;
  }

  const cargador = String(d.cargador || "vanilla").toLowerCase();
  if (cargador === "vanilla" || cargador === "") {
    filaProgreso("cargador", "Vanilla", "sin mods", "listo");
  } else {
    const etiqueta = `${NOMBRE_CARGADOR[cargador] || cargador} ${d.cargador_version}`;
    filaProgreso("cargador", etiqueta, "instalando…");
    const res = await esperarFase(
      `cargador-${inst.id}`,
      (f) => { if (vivo()) filaProgreso("cargador", etiqueta, f.detalle || "instalando…"); },
      vivo,
    );
    if (!vivo()) return;
    if (res.fase !== "listo") {
      filaProgreso("cargador", etiqueta, "error", "error");
      W.instalacion.estado = "error";
      W.instalacion.error = res.detalle || "no se pudo instalar el cargador";
      try {
        const r = await enviar("/api/ajustes", { configurado: true });
        if (r && r.ajustes) S.ajustes = r.ajustes;
      } catch { /* queda para el próximo arranque */ }
      W.ocupado = false;
      $("wizard-cerrar").hidden = false;
      $("wizard-cerrar").disabled = false;
      $("wz-instalar-titulo").textContent = "Instancia creada con un aviso";
      wzError(`La instancia quedó creada, pero ${etiqueta} falló:\n${W.instalacion.error}\nPodés reintentar el cargador desde Ajustes → Reinstalar cargador.`);
      wzActualizarPie();
      return;
    }
    filaProgreso("cargador", etiqueta, "listo", "listo");
  }

  if (!vivo()) return;
  try {
    const r = await enviar("/api/ajustes", { configurado: true });
    if (r && r.ajustes) S.ajustes = r.ajustes;
  } catch { /* sin problema: se marca al primer arranque */ }
  if (!vivo()) return;
  W.instalacion.estado = "listo";
  W.ocupado = false;
  filaProgreso("final", "Todo listo", "instancia preparada", "listo");
  $("wz-instalar-titulo").textContent = "Listo: tu instancia está preparada";
  $("wizard-cerrar").hidden = false;
  $("wizard-cerrar").disabled = false;
  wzActualizarPie();
}

async function finalizarWizard() {
  const inst = W.instalacion && W.instalacion.instancia;
  const id = inst ? inst.id : null;
  const conError = Boolean(W.instalacion && W.instalacion.estado === "error" && W.instalacion.creada);
  cerrarWizard();
  cerrarDrawer();
  try {
    await recargarInstancias();
    if (id) {
      await seleccionar(id);
      aviso(conError ? "instancia creada · revisá el cargador en Ajustes" : "instancia lista", conError);
    }
  } catch (e) { aviso(String(e.message), true); }
}

function cerrarWizard() {
  if (!W.abierto) return;
  W.abierto = false;
  W.ocupado = false;
  W.sesion += 1;
  W.instalacion = null;
  $("wizard").hidden = true;
}

function wzCancelar() {
  if (!W.abierto || W.ocupado) return;
  if (W.modo === "primera" && !S.instancias.length && !(W.instalacion && W.instalacion.creada)) return;
  cerrarWizard();
}
