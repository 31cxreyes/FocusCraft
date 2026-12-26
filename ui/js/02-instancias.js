// Vespera - rail de instancias, hero y seleccion.
// ------------------------------------------------------------------ instancias
function pintarInicio() {
  pintarRail();
  pintarEstadoTira();
}

function pintarEstadoTira(fase) {
  const i = S.activa;
  const javaNodo = $("estado-java");
  const ramNodo = $("estado-ram");
  const bajaNodo = $("estado-descarga");
  if (!javaNodo) return;
  if (!i) {
    javaNodo.textContent = "Java · —";
    ramNodo.textContent = "RAM · —";
    bajaNodo.textContent = "Sin descargas";
    return;
  }
  const mayor = i.java ?? javaDe(i.mc || i.version);
  const exacto = (S.java || []).find((j) => j.mayor === mayor);
  javaNodo.textContent = exacto ? `Java ${mayor} listo` : `Java ${mayor} falta`;
  ramNodo.textContent = `RAM · ${(i.ram / 1024).toFixed(1)} GB`;
  if (fase && ["preparando", "descargando", "arrancando", "instalando"].includes(fase.fase)) {
    bajaNodo.textContent = fase.detalle || fase.fase;
  } else {
    bajaNodo.textContent = "Sin descargas";
  }
}

function tarjetaInstancia(i, alElegir) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = `item-instancia${S.activa && i.id === S.activa.id ? " activo" : ""}`;
  const texto = document.createElement("span");
  texto.className = "item-texto";
  const nombre = document.createElement("span");
  nombre.className = "item-nombre";
  nombre.textContent = i.nombre;
  const meta = document.createElement("span");
  meta.className = "item-meta";
  const cargador = String(i.cargador || "vanilla").toLowerCase();
  meta.textContent = `${i.mc || i.version} · ${NOMBRE_CARGADOR[cargador] || cargador} · ${(i.ram / 1024).toFixed(1)} GB`;
  texto.append(nombre, meta);
  const etiqueta = document.createElement("span");
  etiqueta.className = "item-etiqueta";
  etiqueta.textContent = NOMBRE_CARGADOR[cargador] || "Vanilla";
  b.append(texto, etiqueta);
  b.addEventListener("click", alElegir);
  return b;
}

function pintarRail() {
  const caja = $("lista-instancias");
  const cajaInicio = $("lista-instancias-inicio");
  const aguja = S.filtro.toLowerCase();
  if (caja) caja.innerHTML = "";
  if (cajaInicio) cajaInicio.innerHTML = "";
  $("instancias-cuenta").textContent = `${S.instancias.length} instancia${S.instancias.length === 1 ? "" : "s"}`;

  const visibles = S.instancias.filter((i) =>
    !aguja || i.nombre.toLowerCase().includes(aguja) || String(i.version).toLowerCase().includes(aguja)
    || String(i.mc || "").toLowerCase().includes(aguja));

  if (!visibles.length) {
    const vacio = document.createElement("p");
    vacio.className = "pista";
    vacio.textContent = S.instancias.length ? "sin coincidencias" : "todavía no hay instancias · creá una con el asistente";
    if (caja) caja.appendChild(vacio.cloneNode(true));
    if (cajaInicio) cajaInicio.appendChild(vacio);
    return;
  }

  visibles.forEach((i) => {
    const elegir = async () => {
      await seleccionar(i.id);
      mostrarDrawer("inicio");
    };
    if (caja) caja.appendChild(tarjetaInstancia(i, elegir));
    if (cajaInicio) cajaInicio.appendChild(tarjetaInstancia(i, elegir));
  });
}

// ------------------------------------------------------------------ hero
function pintarHero() {
  const i = S.activa;
  if (!i) {
    $("hero-etiqueta").textContent = "Sin instancia";
    $("hero-titulo").textContent = "—";
    $("hero-meta").textContent = "creá una instancia para empezar";
    if ($("hero-cargador")) $("hero-cargador").textContent = "";
    $("jugar-texto").textContent = "Jugar";
    $("jugar").classList.remove("corriendo");
    $("jugar").disabled = true;
    pintarAjustesInstancia();
    document.title = "Vespera";
    return;
  }
  $("hero-etiqueta").textContent = i.nota || "Instancia";
  $("hero-titulo").textContent = i.nombre;
  const cargador = String(i.cargador || "vanilla").toLowerCase();
  $("hero-meta").textContent = `${i.mc || i.version}  ·  ${(i.ram / 1024).toFixed(1)} GB`;
  if ($("hero-cargador")) {
    $("hero-cargador").textContent = `${NOMBRE_CARGADOR[cargador] || cargador}${i.cargador_version ? " " + i.cargador_version : ""}`;
  }
  pintarAjustesInstancia();
  pintarEstadoTira();
  document.title = `${i.nombre} · Vespera`;
}

function pintarJava() {
  const i = S.activa;
  const nodo = $("ajuste-java");
  const guiado = $("ajuste-java-guiado");
  if (!i) { if (nodo) nodo.textContent = ""; if (guiado) guiado.textContent = ""; return; }
  const mayor = i.java ?? javaDe(i.mc || i.version);
  const exacto = (S.java || []).find((j) => j.mayor === mayor);
  const texto = exacto
    ? `Java ${mayor} disponible · ${exacto.origen === "datos" ? "propio" : "sistema"}`
    : `Java ${mayor} no encontrado · se puede bajar aquí o al jugar`;
  if (nodo) nodo.textContent = texto;
  if (guiado) guiado.textContent = texto;
}

// respaldo por si el motor no manda el campo; el motor manda.
function javaDe(version) {
  const n = String(version || "").match(/\d+(?:\.\d+)*/);
  if (!n) return 21;
  const partes = n[0].split(".").map(Number);
  if (partes[0] >= 26) return 25;
  if (partes[0] === 1) {
    const menor = partes[1] || 0;
    const parche = partes[2] || 0;
    if (menor >= 21) return 21;
    if (menor === 20 && parche >= 5) return 21;
    if (menor >= 18) return 17;
    if (menor === 17) return 16;
    return 8;
  }
  return 21;
}

// ------------------------------------------------------------------ seleccion
async function seleccionar(id) {
  const i = S.instancias.find((x) => x.id === id);
  if (!i) return;
  S.activa = i;
  S.jugando = false;
  S.faltaJava = null;
  pararSondeo();
  cerrarMenuJugar();
  pintarRail();
  pintarHero();
  pintarAjustesInstancia();
  pintarBoton("jugar", null);
  $("jugar").disabled = false;
  aviso("");
  S.logLineas = [];
  if ($("caja-log")) pintarLog();
  await Promise.all([cargarMundos(), cargarServidores(), cargarMods()]);
  if (S.vista === "registro") cargarLog();
  if (S.vista === "ajustes") {
    pintarAjustesGlobales();
    cargarGpu();
  }
  consultarEstado();
}

async function cargarMundos() {
  if (!S.activa) return;
  try {
    const d = await pedir(`/api/mundos?instancia=${encodeURIComponent(S.activa.id)}`);
    S.mundos = d.mundos || [];
  } catch { S.mundos = []; }
  pintarMundos();
  refrescarMenuJugar();
}

async function cargarServidores() {
  if (!S.activa) return;
  try {
    const d = await pedir(`/api/servidores?instancia=${encodeURIComponent(S.activa.id)}`);
    S.servidores = d.servidores || [];
  } catch { S.servidores = []; }
  pintarServidores();
  refrescarMenuJugar();
}
