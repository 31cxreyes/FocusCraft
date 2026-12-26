// Vespera - interfaz. Todo pasa por servidor.py.

const $ = (id) => document.getElementById(id);
const S = {
  ajustes: {},
  instancias: [],
  activa: null,
  mundos: [],
  servidores: [],
  versiones: [],
  tipo: "release",
  elegida: null,
  jugando: false,
  sondeo: null,
  filtro: "",
  faltaJava: null,
  cuenta: {},
  paquete: null,
  gpus: [],
  java: [],
  logLineas: [],
  relojLog: null,
  vista: "inicio",
  configurado: false,
  modo: "guiado",
  dev: false,
  mods: [],
  busquedaMods: [],
};

const NOMBRE_CARGADOR = {
  vanilla: "Vanilla", forge: "Forge", neoforge: "NeoForge", fabric: "Fabric", quilt: "Quilt",
};

async function pedir(ruta) {
  const r = await fetch(ruta);
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.motivo || d.error || `HTTP ${r.status}`);
  return d;
}
async function enviar(ruta, cuerpo) {
  const r = await fetch(ruta, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(cuerpo || {}),
  });
  const d = await r.json().catch(() => ({}));
  if (!r.ok || d.ok === false) throw new Error(d.motivo || d.error || `HTTP ${r.status}`);
  return d;
}

function esc(texto) {
  return String(texto ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function sembrarTinta() {}

const TITULOS_VISTA = {
  inicio: "Inicio", instancias: "Instancias", mundos: "Mundos", servidores: "Servidores",
  mods: "Mods", registro: "Registro", musica: "Música", ajustes: "Ajustes",
};
const VISTAS_BASICAS = new Set(["inicio", "instancias", "mundos", "servidores", "mods", "ajustes"]);

function vistaPermitida(vista) {
  return S.ajustes.modo === "experto" || VISTAS_BASICAS.has(vista);
}

function mostrarDrawer(vista) {
  if (!TITULOS_VISTA[vista] || !vistaPermitida(vista)) return;
  S.vista = vista;
  S.drawer = vista === "inicio" ? null : vista;
  document.querySelectorAll(".contenido .vista").forEach((v) => {
    v.classList.toggle("activa", v.id === `vista-${vista}`);
  });
  document.querySelectorAll(".sb-item[data-vista]").forEach((b) => {
    b.classList.toggle("activo", b.dataset.vista === vista);
  });
  alAbrirVista(vista);
}

function cerrarDrawer() {
  mostrarDrawer("inicio");
}

function alternarDrawer(vista) {
  mostrarDrawer(vista);
}

function alAbrirVista(vista) {
  if (vista === "instancias") pintarRail();
  if (vista === "mundos") pintarMundos();
  if (vista === "servidores") pintarServidores();
  if (vista === "mods") { cargarMods(); pintarMods(); }
  if (vista === "inicio") pintarInicio();
  if (vista === "registro") {
    if (S.activa) cargarLog();
    else pintarLog();
    arrancarRelojLog();
  }
  if (vista === "musica") {
    if (!M.listasCargadas) cargarListasMusica();
    pintarMusica();
  }
  if (vista === "ajustes") {
    pintarAjustesGlobales();
    pintarAjustesInstancia();
    if (S.activa) cargarGpu();
  }
}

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

// ------------------------------------------------------------------ mundos
async function entrarMundo(m) {
  if (!S.activa) return;
  try {
    await enviar("/api/instancias/ajustar", {
      id: S.activa.id, destino: { tipo: "mundo", valor: m.carpeta },
    });
    await recargarInstancias();
    cerrarDrawer();
    await jugar();
  } catch (e) { aviso(String(e.message), true); }
}

function pintarMundos() {
  const caja = $("lista-mundos");
  caja.innerHTML = "";
  $("mundos-cuenta").textContent = `${S.mundos.length} mundo${S.mundos.length === 1 ? "" : "s"}`;

  if (!S.activa) {
    const p = document.createElement("p");
    p.className = "pista";
    p.textContent = "elegí una instancia para ver sus mundos.";
    caja.appendChild(p);
    return;
  }
  if (!S.mundos.length) {
    const p = document.createElement("p");
    p.className = "pista";
    p.textContent = "sin mundos todavía. Crea uno en el juego y aparecerá aquí.";
    caja.appendChild(p);
    return;
  }

  S.mundos.forEach((m) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    t.innerHTML = `
      <div class="tarjeta-nombre">${esc(m.nombre)}${m.roto ? " · dañado" : ""}</div>
      <div class="tarjeta-meta">${esc(m.version || "sin versión")} · ${esc(m.peso_mb)} MB${m.jugado ? " · " + esc(m.jugado) : ""}${m.modo ? " · " + esc(m.modo) : ""}</div>
      <div class="tarjeta-acciones">
        <button data-a="jugar">Jugar directo</button>
        <button data-a="carpeta">Carpeta</button>
        <button data-a="respaldo">Respaldo</button>
        <button data-a="duplicar">Duplicar</button>
        <button data-a="borrar" class="peligro">Borrar</button>
      </div>`;

    const accion = async (que) => {
      try {
        if (que === "jugar") {
          await entrarMundo(m);
        } else if (que === "carpeta") {
          await enviar("/api/mundos/abrir", { instancia: S.activa.id, carpeta: m.carpeta });
        } else if (que === "respaldo") {
          const r = await enviar("/api/mundos/respaldar", { instancia: S.activa.id, carpeta: m.carpeta });
          aviso(`respaldo listo: ${r.mb} MB`);
        } else if (que === "duplicar") {
          await enviar("/api/mundos/duplicar", { instancia: S.activa.id, carpeta: m.carpeta });
          await cargarMundos();
        } else if (que === "borrar") {
          if (!confirm(`¿Mover "${m.nombre}" a la papelera?`)) return;
          await enviar("/api/mundos/borrar", { instancia: S.activa.id, carpeta: m.carpeta });
          await cargarMundos();
        }
      } catch (e) { aviso(String(e.message), true); }
    };

    t.querySelectorAll("button[data-a]").forEach((b) =>
      b.addEventListener("click", () => accion(b.dataset.a)));
    caja.appendChild(t);
  });
}

async function cargarMods() {
  if (!S.activa) { S.mods = []; pintarMods(); return; }
  try {
    const d = await pedir(`/api/mods?instancia=${encodeURIComponent(S.activa.id)}`);
    S.mods = d.mods || [];
    const fase = d.fase || {};
    if (fase.fase === "instalando") $("mods-estado").textContent = `instalando · ${fase.detalle || ""}`;
    else if (fase.fase === "error") $("mods-estado").textContent = fase.detalle || "falló";
  } catch { S.mods = []; }
  pintarMods();
}

function pintarMods() {
  const caja = $("lista-mods");
  const estado = $("mods-estado");
  if (!caja) return;
  caja.innerHTML = "";
  if (!S.activa) {
    $("mods-cuenta").textContent = "Mods";
    estado.textContent = "elegí una instancia para ver sus mods.";
    return;
  }
  const cargador = String(S.activa.cargador || "vanilla").toLowerCase();
  $("mods-cuenta").textContent = `${S.mods.length} mods`;
  if (cargador === "vanilla") {
    estado.textContent = "esta instancia es Vanilla. Creá una con Fabric, Forge, NeoForge o Quilt para usar mods.";
  } else if (!estado.textContent || estado.textContent.startsWith("esta instancia")) {
    estado.textContent = `${S.activa.mc || S.activa.version} · ${NOMBRE_CARGADOR[cargador] || cargador} · búsqueda filtrada por versión y cargador`;
  }
  if (!S.mods.length) {
    const p = document.createElement("p");
    p.className = "pista";
    p.textContent = "todavía no hay mods en esta instancia.";
    caja.appendChild(p);
  }
  S.mods.forEach((m) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(m.titulo)}${m.activo ? "" : " · apagado"}</div>
        <div class="tarjeta-meta">${esc(m.archivo)}${m.version ? " · " + esc(m.version) : ""}</div>
      </div>
      <div class="tarjeta-acciones">
        <button data-a="toggle">${m.activo ? "Apagar" : "Prender"}</button>
        <button data-a="quitar" class="peligro">Quitar</button>
      </div>`;
    t.querySelector("[data-a=toggle]").addEventListener("click", async () => {
      try {
        await enviar("/api/mods/activar", { instancia: S.activa.id, archivo: m.archivo, activo: !m.activo });
        await cargarMods();
      } catch (e) { aviso(String(e.message), true); }
    });
    t.querySelector("[data-a=quitar]").addEventListener("click", async () => {
      if (!confirm(`¿Quitar ${m.titulo}?`)) return;
      try {
        await enviar("/api/mods/quitar", { instancia: S.activa.id, archivo: m.archivo });
        await cargarMods();
      } catch (e) { aviso(String(e.message), true); }
    });
    caja.appendChild(t);
  });
  pintarBusquedaMods();
}

function pintarBusquedaMods() {
  const caja = $("lista-mods-busqueda");
  if (!caja) return;
  caja.innerHTML = "";
  (S.busquedaMods || []).forEach((m) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(m.titulo)}</div>
        <div class="tarjeta-meta">${esc(m.autor || "")} · ${esc(m.descargas || 0)} descargas</div>
        <div class="pista">${esc(m.descripcion || "")}</div>
      </div>
      <div class="tarjeta-acciones"><button data-a="instalar">Instalar</button></div>`;
    t.querySelector("button").addEventListener("click", () => instalarMod(m.slug || m.id));
    caja.appendChild(t);
  });
}

async function buscarMods(evento) {
  if (evento) evento.preventDefault();
  if (!S.activa) return;
  const q = ($("mods-q") && $("mods-q").value) || "";
  try {
    const d = await pedir(`/api/mods/buscar?instancia=${encodeURIComponent(S.activa.id)}&q=${encodeURIComponent(q)}`);
    S.busquedaMods = d.resultados || [];
    pintarBusquedaMods();
    if (!S.busquedaMods.length) aviso("sin resultados en Modrinth para esta versión y cargador");
  } catch (e) { aviso(String(e.message), true); }
}

async function instalarMod(slug) {
  if (!S.activa || !slug) return;
  try {
    await enviar("/api/mods/instalar", { instancia: S.activa.id, slug });
    aviso(`instalando ${slug} y sus dependencias`);
    pintarEstadoTira({ fase: "descargando", detalle: slug });
    for (let paso = 0; paso < 180; paso += 1) {
      await new Promise((listo) => setTimeout(listo, 1000));
      const d = await pedir(`/api/mods?instancia=${encodeURIComponent(S.activa.id)}`);
      const fase = d.fase || {};
      if (fase.fase === "instalando") {
        $("mods-estado").textContent = fase.detalle || "instalando";
        pintarEstadoTira(fase);
      }
      if (fase.fase === "listo") {
        aviso(`listo · ${fase.detalle || slug}`);
        await cargarMods();
        pintarEstadoTira();
        return;
      }
      if (fase.fase === "error") {
        aviso(String(fase.detalle), true);
        pintarEstadoTira();
        return;
      }
    }
    aviso("la instalación tarda demasiado", true);
  } catch (e) { aviso(String(e.message), true); }
}

// --------------------------------------------------------------- servidores
async function conectarServidor(s) {
  if (!S.activa) return;
  try {
    const modo = await medirModo(s.ip);
    if (modo === "premium" && S.ajustes.cuenta !== "microsoft") {
      const actual = S.ajustes.jugador || "Jugador";
      aviso("ese nombre ya existe en Mojang · buscando uno libre", true);
      const libre = await nombreLibre(s.ip);
      if (!libre) {
        aviso("no hay nombre libre en ese servidor · prueba otro", true);
        return;
      }
      const seguir = confirm(
        `"${actual}" ya existe en Mojang y ${s.nombre} pide cuenta para ese nombre.\n\n` +
        `¿Entrar como "${libre}"?`);
      if (!seguir) { aviso("cancelado"); return; }
      const d = await enviar("/api/ajustes", { jugador: libre });
      S.ajustes = d.ajustes;
      $("jugador-nombre").value = d.ajustes.jugador;
      pintarAvatarJugador(d.ajustes.jugador);
      MODOS.set(s.ip, "libre");
    }
    await enviar("/api/instancias/ajustar", {
      id: S.activa.id, destino: { tipo: "servidor", valor: s.ip },
    });
    await recargarInstancias();
    cerrarDrawer();
    await jugar();
  } catch (e) { aviso(String(e.message), true); }
}

function pintarServidores() {
  const caja = $("lista-servidores");
  caja.innerHTML = "";
  $("servidores-cuenta").textContent =
    `${S.servidores.length} servidor${S.servidores.length === 1 ? "" : "es"}`;

  if (!S.activa) {
    const p = document.createElement("p");
    p.className = "pista";
    p.textContent = "elegí una instancia para ver sus servidores.";
    caja.appendChild(p);
    return;
  }
  if (!S.servidores.length) {
    const p = document.createElement("p");
    p.className = "pista";
    p.textContent = "sin servidores. Agrega uno y quedará guardado en esta instancia.";
    caja.appendChild(p);
    return;
  }

  S.servidores.forEach((s) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    t.innerHTML = `
      <div class="tarjeta-nombre"><i class="muerto"></i>${esc(s.nombre)}</div>
      <div class="tarjeta-meta" data-latido>${esc(s.ip)}</div>
      <div class="tarjeta-acciones">
        <button data-a="conectar">Conectar</button>
        <button data-a="borrar" class="peligro">Quitar</button>
      </div>`;

    t.querySelector('[data-a="conectar"]').addEventListener("click", () => conectarServidor(s));

    t.querySelector('[data-a="borrar"]').addEventListener("click", async () => {
      try {
        await enviar("/api/servidores/borrar", { instancia: S.activa.id, ip: s.ip });
        await cargarServidores();
      } catch (e) { aviso(String(e.message), true); }
    });

    caja.appendChild(t);
    medirServidor(s, t);
  });
}

const MODOS = new Map();
async function medirModo(ip) {
  if (MODOS.has(ip)) return MODOS.get(ip);
  try {
    const d = await pedir(`/api/servidor/modo?direccion=${encodeURIComponent(ip)}`);
    MODOS.set(ip, d.modo || "desconocido");
    return d.modo || "desconocido";
  } catch {
    MODOS.set(ip, "desconocido");
    return "desconocido";
  }
}

async function nombreLibre(ip) {
  try {
    const d = await pedir(`/api/servidor/nombre-libre?direccion=${encodeURIComponent(ip)}`);
    return d.nombre || "";
  } catch { return ""; }
}

async function medirServidor(s, tarjeta) {
  const nodo = tarjeta.querySelector("[data-latido]");
  const punto = tarjeta.querySelector("i");
  try {
    const [d, modo] = await Promise.all([
      pedir(`/api/servidor?direccion=${encodeURIComponent(s.ip)}`),
      medirModo(s.ip),
    ]);
    const marca = modo === "premium" ? " · con cuenta"
      : modo === "libre" ? " · sin cuenta" : "";
    if (d.online) {
      punto.className = "vivo";
      nodo.textContent = `${s.ip} · ${d.ms} ms · ${d.jugadores}/${d.maximo}${marca}`;
    } else {
      nodo.textContent = `${s.ip} · sin respuesta${marca}`;
    }
  } catch { /* se queda como está */ }
}

// ------------------------------------------------------------------- cuenta
let sondeoCuenta = null;

function pintarCuenta(d) {
  S.cuenta = d || { estado: "fuera" };
  const estado = S.cuenta.estado || "fuera";
  const perfil = S.cuenta.perfil || {};
  const modoValor = S.ajustes.cuenta === "microsoft" ? "microsoft" : "offline";

  let textoEstado, textoBoton = "Entrar", mostrarCodigo = false, textoCodigo = "";
  if (estado === "listo" && perfil.nombre) {
    textoEstado = `conectada como ${perfil.nombre}`;
    textoBoton = "Salir";
  } else if (estado === "esperando") {
    textoEstado = "esperando confirmación…";
    textoBoton = "Cancelar";
    mostrarCodigo = true;
    textoCodigo = `código ${S.cuenta.codigo || "…"} · pega en ${S.cuenta.url || "microsoft.com/link"}`;
  } else if (estado === "error") {
    textoEstado = S.cuenta.motivo || "no se pudo entrar";
    textoBoton = "Reintentar";
  } else {
    textoEstado = S.cuenta.configurada === false
      ? "falta el id de aplicación de Microsoft"
      : "sin cuenta conectada";
  }

  [
    { estado: "cuenta-estado", boton: "cuenta-entrar", codigo: "cuenta-codigo", modo: "cuenta-modo" },
    { estado: "wz-cuenta-estado", boton: "wz-cuenta-entrar", codigo: "wz-cuenta-codigo", modo: "wz-cuenta-modo" },
  ].forEach((g) => {
    const nodo = $(g.estado), boton = $(g.boton), codigo = $(g.codigo), modo = $(g.modo);
    if (!nodo || !boton || !codigo || !modo) return;
    modo.disabled = estado !== "listo";
    modo.value = modoValor;
    nodo.textContent = textoEstado;
    const sinId = S.cuenta.configurada === false && estado !== "listo" && estado !== "esperando";
    boton.textContent = textoBoton;
    boton.classList.toggle("oculto", sinId);
    boton.disabled = sinId;
    codigo.classList.toggle("oculto", !mostrarCodigo);
    if (mostrarCodigo) codigo.textContent = textoCodigo;
  });
  if (W.abierto) wzActualizarPie();
}

async function mirarCuenta() {
  try { pintarCuenta(await pedir("/api/cuenta")); } catch { /* sin motor */ }
}

function esperarCuenta() {
  if (sondeoCuenta) return;
  sondeoCuenta = setInterval(async () => {
    try {
      const d = await pedir("/api/cuenta");
      pintarCuenta(d);
      if (d.estado !== "esperando") {
        clearInterval(sondeoCuenta);
        sondeoCuenta = null;
      }
    } catch { /* sigue esperando */ }
  }, 2000);
}

async function alternarCuenta() {
  const estado = S.cuenta && S.cuenta.estado;
  if (estado === "listo" || estado === "esperando") {
    try {
      if (sondeoCuenta) { clearInterval(sondeoCuenta); sondeoCuenta = null; }
      pintarCuenta(await enviar("/api/cuenta/salir", {}));
    } catch (e) { aviso(String(e.message), true); }
    return;
  }
  try {
    const d = await enviar("/api/cuenta/iniciar", {});
    pintarCuenta(d);
    if (d.estado === "esperando") esperarCuenta();
  } catch (e) { aviso(String(e.message), true); }
}

async function cambiarCuentaModo(valor) {
  try {
    const d = await enviar("/api/ajustes", { cuenta: valor === "microsoft" ? "microsoft" : "offline" });
    S.ajustes = d.ajustes;
  } catch (e) { aviso(String(e.message), true); }
  pintarCuenta(S.cuenta);
}

// ------------------------------------------------------------------ jugar
function pintarBoton(texto, modo) {
  $("jugar-texto").textContent = texto;
  const b = $("jugar");
  b.classList.toggle("corriendo", modo === "corriendo");
  b.disabled = modo === "ocupado";
  if (modo === "ocupado") cerrarMenuJugar();
}
function aviso(texto, malo = false) {
  $("aviso").textContent = texto || "";
  $("aviso").classList.toggle("mal", Boolean(malo));
}

async function jugar() {
  if (!S.activa) return;
  if (S.jugando) {
    await enviar("/api/matar", { instancia: S.activa.id }).catch(() => {});
    aviso("cerrando");
    return;
  }
  if (S.faltaJava) {
    await instalarJava(S.faltaJava);
    return;
  }
  try {
    pintarBoton("preparando", "ocupado");
    aviso("revisando archivos");
    await enviar("/api/jugar", { instancia: S.activa.id });
    S.jugando = true;
    arrancarSondeo();
  } catch (e) {
    pintarBoton("jugar", null);
    S.jugando = false;
    aviso(String(e.message).toUpperCase(), true);
  }
}

// El botón Jugar siempre abre el menú del juego; los accesos directos de
// mundos y servidores fijan su destino antes de llamar a jugar().
async function jugarMenu() {
  if (!S.activa) return;
  cerrarMenuJugar();
  if (S.jugando) {
    await jugar();
    return;
  }
  try {
    await enviar("/api/instancias/ajustar", {
      id: S.activa.id, destino: { tipo: "menu", valor: "" },
    });
  } catch (e) {
    aviso(String(e.message), true);
    return;
  }
  await jugar();
}

// ------------------------------------------------------------------ menú directo
// Al pasar el cursor por Jugar (o tocar la flecha en pantallas táctiles) se
// abre la lista de mundos y servidores para entrar directo.
function pintarMenuJugar() {
  const caja = $("jugar-menu");
  caja.innerHTML = "";
  if (!S.activa) return;

  const panel = document.createElement("div");
  panel.className = "jugar-menu-caja";

  const seccion = (titulo, items, vacio, armar, accion) => {
    const bloque = document.createElement("div");
    bloque.className = "jugar-menu-seccion";
    const h = document.createElement("div");
    h.className = "jugar-menu-titulo";
    h.textContent = titulo;
    bloque.appendChild(h);

    if (!items.length) {
      const p = document.createElement("p");
      p.className = "jugar-menu-vacio";
      p.textContent = vacio;
      bloque.appendChild(p);
    } else {
      items.forEach((item) => {
        const datos = armar(item);
        const b = document.createElement("button");
        b.type = "button";
        b.className = "jugar-menu-item";
        const nombre = document.createElement("span");
        nombre.className = "jugar-menu-nombre";
        nombre.textContent = datos.nombre;
        const meta = document.createElement("span");
        meta.className = "jugar-menu-meta";
        meta.textContent = datos.meta;
        b.append(nombre, meta);
        b.addEventListener("click", () => {
          cerrarMenuJugar();
          accion(item);
        });
        bloque.appendChild(b);
      });
    }
    panel.appendChild(bloque);
  };

  seccion("Mundos", S.mundos, "sin mundos todavía",
    (m) => ({ nombre: m.nombre, meta: m.version || "" }), entrarMundo);
  seccion("Servidores", S.servidores, "sin servidores guardados",
    (s) => ({ nombre: s.nombre, meta: s.ip }), conectarServidor);

  caja.appendChild(panel);
}

function refrescarMenuJugar() {
  if ($("jugar-caja").classList.contains("abierto")) pintarMenuJugar();
}

function abrirMenuJugar() {
  if (!S.activa || S.jugando || $("jugar").disabled) return;
  pintarMenuJugar();
  $("jugar-caja").classList.add("abierto");
  $("jugar-flecha").setAttribute("aria-expanded", "true");
}

function cerrarMenuJugar() {
  $("jugar-caja").classList.remove("abierto");
  $("jugar-flecha").setAttribute("aria-expanded", "false");
}

function arrancarSondeo() {
  if (S.sondeo) return;
  S.sondeo = setInterval(consultarEstado, 1400);
}

async function instalarJava(mayor) {
  try {
    pintarBoton("instalando java", "ocupado");
    aviso(`bajando Java ${mayor} · puede tardar unos minutos`);
    await enviar("/api/java/instalar", { mayor });

    for (let paso = 0; paso < 240; paso += 1) {
      await new Promise((listo) => setTimeout(listo, 1500));
      const d = await pedir(`/api/estado?instancia=${encodeURIComponent(S.activa.id)}`);
      const fase = (d.fases || {})[`java-${mayor}`] || {};
      if (fase.fase === "listo") {
        S.faltaJava = null;
        S.java = (await pedir("/api/java")).java || S.java;
        aviso(`Java ${mayor} listo`);
        pintarBoton("jugar", null);
        await jugar();
        return;
      }
      if (fase.fase === "error") throw new Error(fase.detalle || "no se pudo bajar Java");
      if (paso % 6 === 5) aviso(fase.detalle || `bajando Java ${mayor} · ${Math.round((paso + 1) * 1.5)} s`);
    }
    throw new Error("Java tardó demasiado");
  } catch (e) {
    pintarBoton("jugar", null);
    aviso(String(e.message).toUpperCase(), true);
  }
}

async function consultarEstado() {
  if (!S.activa) return;
  try {
    const d = await pedir(`/api/estado?instancia=${encodeURIComponent(S.activa.id)}`);
    const fase = (d.fases || {})[S.activa.id];
    const proc = d.proceso || {};

    if (proc.arrancando) {
      S.jugando = true;
      pintarBoton("preparando", "ocupado");
      aviso((fase && fase.detalle) || "preparando");
      return;
    }
    if (proc.corriendo) {
      S.jugando = true;
      pintarBoton("jugando · salir", "corriendo");
      aviso(`PID ${proc.pid}`);
      return;
    }
    S.jugando = false;

    if (!fase) { pintarBoton("jugar", null); pararSondeo(); return; }

    const mapa = {
      preparando: ["preparando", "ocupado"],
      descargando: ["descargando", "ocupado"],
      arrancando: ["arrancando", "ocupado"],
      shaders: ["arrancando", "ocupado"],
      graficos: ["arrancando", "ocupado"],
      "falta-java": ["instalar java", null],
      jugando: ["jugando · salir", "corriendo"],
    };

    if (fase.fase === "inactivo") {
      S.faltaJava = null;
      pintarBoton("jugar", null);
      aviso(fase.detalle || "");
      ocultarCrash();
      pintarEstadoTira();
      pararSondeo();
      return;
    }

    if (fase.fase === "falta-java") {
      S.faltaJava = Number((fase.detalle || "").replace(/\D/g, "")) || 21;
      pintarBoton("instalar java", null);
      aviso(`hace falta Java ${S.faltaJava} · pulsa para bajarlo`, true);
      pararSondeo();
      return;
    }

    if (fase.fase === "falta-cuenta") {
      S.faltaJava = null;
      pintarBoton("jugar", null);
      aviso(fase.detalle || "vuelve a entrar con Microsoft", true);
      pararSondeo();
      return;
    }

    if (fase.fase === "error") {
      S.faltaJava = null;
      pintarBoton("jugar", null);
      aviso(fase.detalle, true);
      mostrarCrash(fase);
      pintarEstadoTira();
      pararSondeo();
      return;
    }

    S.faltaJava = null;
    const [texto, modo] = mapa[fase.fase] || ["jugar", null];
    pintarBoton(texto, modo);
    aviso(fase.detalle || "");
    pintarEstadoTira(fase);
  } catch { /* el servidor local está ocupado */ }
}

function pararSondeo() {
  if (S.sondeo) { clearInterval(S.sondeo); S.sondeo = null; }
}

async function recargarInstancias() {
  const d = await pedir("/api/inicio");
  S.instancias = d.instancias || [];
  S.ajustes = d.ajustes || {};
  S.java = d.java || [];
  S.configurado = d.configurado !== false;
  S.modo = d.modo || S.ajustes.modo || "guiado";
  S.dev = Boolean(d.dev);
  document.body.classList.toggle("dev", S.dev);
  const previa = S.activa && S.activa.id;
  S.activa = S.instancias.find((i) => previa && i.id === previa)
    || S.instancias.find((i) => i.id === S.ajustes.ultima)
    || S.instancias[0] || null;
  pintarRail();
  pintarHero();
  if (S.vista === "ajustes") { pintarAjustesGlobales(); pintarAjustesInstancia(); }
  return d;
}

// ------------------------------------------------------------------ ajustes
function pintarAjustesGlobales() {
  const modo = S.ajustes.modo === "experto" ? "experto" : "guiado";
  $("ajuste-modo-interfaz").value = modo;
  const cristal = S.ajustes.cristal !== false;
  const cajaCristal = $("ajuste-cristal");
  if (cajaCristal) cajaCristal.checked = cristal;
  aplicarOscuridadFondo(S.ajustes.oscurecer_fondo || 0);
  aplicarCristal(cristal);
}

function aplicarModoInterfaz() {
  const modo = S.ajustes.modo === "experto" ? "experto" : "guiado";
  S.modo = modo;
  const experto = modo === "experto";
  document.body.classList.toggle("modo-experto", experto);
  document.body.classList.toggle("modo-basico", !experto);
  if (!experto && S.vista && !VISTAS_BASICAS.has(S.vista)) mostrarDrawer("inicio");
  document.querySelectorAll(".solo-dev").forEach((n) => n.classList.toggle("oculto", !S.dev));
}

async function guardarModoInterfaz() {
  const boton = $("ajuste-modo-guardar");
  const modo = $("ajuste-modo-interfaz").value;
  boton.disabled = true;
  boton.textContent = "Guardando…";
  try {
    const d = await enviar("/api/ajustes", { modo });
    S.ajustes = d.ajustes;
    aplicarModoInterfaz();
    pintarAjustesGlobales();
    aviso("modo guardado");
  } catch (e) { aviso(String(e.message), true); }
  finally {
    boton.disabled = false;
    boton.textContent = "Guardar";
  }
}

function aplicarCristal(valor) {
  document.body.classList.toggle("cristal", Boolean(valor));
}

async function guardarAjustesGlobales() {
  try {
    const d = await enviar("/api/ajustes", {
      cristal: Boolean($("ajuste-cristal").checked),
    });
    S.ajustes = d.ajustes;
    pintarAjustesGlobales();
    aviso("ajustes guardados");
  } catch (e) { aviso(String(e.message), true); }
}

function pintarAjustesInstancia() {
  const i = S.activa;
  const sin = !i;
  ["ajuste-nombre", "ajuste-version", "ajuste-ram", "ajuste-ancho", "ajuste-alto", "ajuste-guardar", "ajuste-borrar"].forEach((id) => {
    $(id).disabled = sin;
  });
  if (sin) {
    $("ajuste-nombre").value = "";
    $("ajuste-version").value = "";
    $("ajuste-ancho").value = "";
    $("ajuste-alto").value = "";
    $("ajuste-cargador-estado").textContent = "—";
    $("ajuste-cargador").classList.add("oculto");
    $("ajuste-java").textContent = "";
    if ($("ajuste-java-guiado")) $("ajuste-java-guiado").textContent = "";
    $("ajuste-shaders").checked = false;
    $("ajuste-shaders").disabled = true;
    $("ajuste-gpu").disabled = true;
    $("gpu-actual").textContent = "automático";
    $("gpu-pista").textContent = "elegí una instancia para configurar sus gráficos";
    return;
  }
  $("ajuste-nombre").value = i.nombre;
  $("ajuste-version").value = i.version;
  $("ajuste-ram").value = i.ram;
  $("ram-valor").textContent = `${(i.ram / 1024).toFixed(1)} GB`;
  $("ajuste-ancho").value = i.ancho || 1280;
  $("ajuste-alto").value = i.alto || 720;
  $("ajuste-shaders").checked = Boolean(i.shaders);
  $("ajuste-shaders").disabled = false;
  $("ajuste-gpu").disabled = false;
  if ($("ajuste-jvm")) $("ajuste-jvm").value = i.jvm_args || "";
  $("shaders-estado").textContent = i.shaders ? "activados" : "apagados";
  $("shaders-pista").textContent = "Complementary Reimagined · se descarga la primera vez";
  const cargador = String(i.cargador || "vanilla").toLowerCase();
  const esVanilla = cargador === "" || cargador === "vanilla";
  $("ajuste-cargador-estado").textContent = esVanilla
    ? `Vanilla · Minecraft ${i.mc || i.version}`
    : `${NOMBRE_CARGADOR[cargador] || cargador} ${i.cargador_version || ""} · Minecraft ${i.mc || i.version}`;
  $("ajuste-cargador").classList.toggle("oculto", esVanilla);
  pintarJava();
  mirarShadersPista();
}

async function mirarShadersPista() {
  if (!S.activa) return;
  const id = S.activa.id;
  try {
    const d = await pedir(`/api/shaders?instancia=${encodeURIComponent(id)}`);
    if (S.activa && S.activa.id === id) {
      const req = d.requisito && d.requisito.texto ? ` · ${d.requisito.texto}` : "";
      $("shaders-pista").textContent = `${d.resumen || "apagados"}${req}`;
    }
  } catch { /* queda la pista base */ }
}

async function guardarAjustes() {
  if (!S.activa) return;
  try {
    const d = await enviar("/api/instancias/ajustar", {
      id: S.activa.id,
      nombre: $("ajuste-nombre").value,
      version: $("ajuste-version").value,
      ram: Number($("ajuste-ram").value),
      ancho: Number($("ajuste-ancho").value) || 1280,
      alto: Number($("ajuste-alto").value) || 720,
      jvm_args: $("ajuste-jvm") ? $("ajuste-jvm").value : "",
    });
    S.activa = d.instancia;
    S.instancias = S.instancias.map((i) => (i.id === d.instancia.id ? d.instancia : i));
    pintarRail();
    pintarHero();
    aviso("guardado");
    await Promise.all([cargarMundos(), cargarServidores(), cargarMods()]);
  } catch (e) { aviso(String(e.message), true); }
}

function ocultarCrash() {
  const caja = $("crash-caja");
  if (caja) caja.classList.add("oculto");
}

function mostrarCrash(fase) {
  const caja = $("crash-caja");
  if (!caja) return;
  const codigo = fase && fase.codigo != null ? ` Código de salida: ${fase.codigo}.` : "";
  $("crash-texto").textContent = `${fase.detalle || "El juego se cerró con un error."}${codigo} Podés abrir el registro para ver qué pasó.`;
  caja.classList.remove("oculto");
}

async function duplicarInstancia() {
  if (!S.activa) return;
  try {
    const d = await enviar("/api/instancias/duplicar", { id: S.activa.id });
    await recargarInstancias();
    if (d.instancia) await seleccionar(d.instancia.id);
    aviso("instancia duplicada");
  } catch (e) { aviso(String(e.message), true); }
}

async function exportarInstancia() {
  if (!S.activa) return;
  try {
    const d = await enviar("/api/instancias/exportar", { id: S.activa.id });
    aviso(`exportada · ${d.archivo || "listo"}`);
  } catch (e) { aviso(String(e.message), true); }
}

const PISTA_PACK = "Importá un .mrpack de Modrinth o un .zip con mods. Un zip de CurseForge que solo lista IDs no se puede bajar sin clave de API.";
let packZipPendiente = null;

async function subirPack(archivo, mc = "", cargador = "") {
  aviso("importando pack…");
  pintarEstadoTira({ fase: "descargando", detalle: archivo.name });
  try {
    const r = await fetch(
      `/api/modpacks/importar?nombre=${encodeURIComponent(archivo.name.replace(/\.(mrpack|zip)$/i, ""))}&mc=${encodeURIComponent(mc)}&cargador=${encodeURIComponent(cargador)}`,
      { method: "POST", headers: { "Content-Type": "application/zip" }, body: archivo },
    );
    const d = await r.json().catch(() => ({}));
    if (!r.ok || d.ok === false) throw new Error(d.motivo || `HTTP ${r.status}`);
    await recargarInstancias();
    if (d.instancia) await seleccionar(d.instancia.id);
    aviso(`pack importado · ${d.instancia.nombre}`);
    mostrarDrawer("inicio");
    return true;
  } catch (err) {
    aviso(String(err.message), true);
    return false;
  } finally {
    pintarEstadoTira();
  }
}

async function importarPack(e) {
  const archivo = e.target.files && e.target.files[0];
  e.target.value = "";
  if (!archivo) return;
  const zipSuelto = archivo.name.toLowerCase().endsWith(".zip");
  if (zipSuelto) {
    packZipPendiente = archivo;
    $("pack-zip-campos").classList.remove("oculto");
    $("pack-pista").textContent = `Zip elegido: ${archivo.name}. Indicá la versión de Minecraft y el cargador, y pulsá "Importar zip".`;
    $("pack-mc").focus();
    return;
  }
  packZipPendiente = null;
  $("pack-zip-campos").classList.add("oculto");
  $("pack-pista").textContent = PISTA_PACK;
  await subirPack(archivo);
}

async function confirmarPackZip() {
  const archivo = packZipPendiente;
  if (!archivo) {
    aviso("elegí primero un archivo .zip", true);
    return;
  }
  const mc = ($("pack-mc").value || "").trim();
  if (!mc) {
    aviso("falta la versión de Minecraft (ej. 1.20.1)", true);
    $("pack-mc").focus();
    return;
  }
  const cargador = $("pack-cargador").value || "fabric";
  const boton = $("pack-confirmar");
  boton.disabled = true;
  boton.textContent = "Importando…";
  try {
    const ok = await subirPack(archivo, mc, cargador);
    if (ok) {
      packZipPendiente = null;
      $("pack-zip-campos").classList.add("oculto");
      $("pack-pista").textContent = PISTA_PACK;
      $("pack-mc").value = "";
    }
  } finally {
    boton.disabled = false;
    boton.textContent = "Importar zip";
  }
}

async function borrarInstancia() {
  if (!S.activa || !confirm(`¿Eliminar "${S.activa.nombre}"? La carpeta va a la papelera.`)) return;
  try {
    await enviar("/api/instancias/borrar", { id: S.activa.id });
    S.activa = null;
    pararSondeo();
    await recargarInstancias();
    if (S.activa) await seleccionar(S.activa.id);
    else {
      pintarHero();
      aviso("crea una instancia para empezar");
    }
  } catch (e) { aviso(String(e.message), true); }
}

async function alternarShaders(evento) {
  if (!S.activa) return;
  const caja = evento.target;
  const activo = caja.checked;
  caja.disabled = true;
  $("shaders-estado").textContent = activo ? "instalando…" : "apagando…";
  try {
    const d = await enviar("/api/shaders", { instancia: S.activa.id, activo });
    const estado = { ...S.activa, shaders: d.activo };
    S.activa = estado;
    S.instancias = S.instancias.map((i) => (i.id === estado.id ? estado : i));
    caja.checked = d.activo;
    $("shaders-estado").textContent = d.activo ? "activados" : "apagados";
    $("shaders-pista").textContent = d.activo && d.pack
      ? `Complementary Reimagined · ${d.pack}`
      : "Complementary Reimagined · realismo · se descarga la primera vez";
    aviso(d.activo ? "shaders activados · reiniciá el juego si estaba abierto"
                   : "shaders apagados");
  } catch (e) {
    caja.checked = !activo;
    $("shaders-estado").textContent = activo ? "apagados" : "activados";
    aviso(String(e.message), true);
  } finally {
    caja.disabled = false;
  }
}

async function reinstalarCargador() {
  if (!S.activa) return;
  const i = S.activa;
  const cargador = String(i.cargador || "").toLowerCase();
  if (!cargador || cargador === "vanilla") return;
  const boton = $("ajuste-cargador");
  boton.disabled = true;
  boton.textContent = "Instalando…";
  try {
    await enviar("/api/instancias/cargador", { id: i.id });
    const res = await esperarFase(`cargador-${i.id}`, (f) => { boton.textContent = f.detalle || "Instalando…"; });
    if (res.fase !== "listo") throw new Error(res.detalle || "no se pudo instalar el cargador");
    aviso(`${NOMBRE_CARGADOR[cargador] || cargador} listo`);
  } catch (e) {
    aviso(String(e.message).toUpperCase(), true);
  } finally {
    boton.disabled = false;
    boton.textContent = "Reinstalar cargador";
  }
}

async function cargarGpu(forzar = false) {
  if (!S.activa) return;
  const sel = $("ajuste-gpu");
  const boton = $("gpu-detectar");
  if (forzar) {
    boton.disabled = true;
    boton.textContent = "Buscando…";
  }
  try {
    const d = await pedir(`/api/gpu?instancia=${encodeURIComponent(S.activa.id)}`);
    S.gpus = d.gpus || [];
    sel.innerHTML = "";
    const auto = document.createElement("option");
    auto.value = "";
    auto.textContent = "automático · decide Windows";
    sel.appendChild(auto);
    S.gpus.forEach((g) => {
      const o = document.createElement("option");
      o.value = g.id;
      const vram = g.vram_gb ? ` · ${g.vram_gb} GB` : "";
      o.textContent = `${g.nombre}${vram}`;
      sel.appendChild(o);
    });
    const preferido = d.preferido || "";
    if (preferido && S.gpus.some((g) => g.id === preferido)) sel.value = preferido;
    else sel.value = "";
    $("gpu-actual").textContent = preferido
      ? (S.gpus.find((g) => g.id === preferido)?.tipo || "elegida")
      : "automático";
    $("gpu-pista").textContent = d.resumen || (d.ok === false ? d.motivo : "no se detectaron gráficas");
  } catch (e) {
    sel.innerHTML = '<option value="">automático · decide Windows</option>';
    $("gpu-actual").textContent = "automático";
    $("gpu-pista").textContent = "no se pudo leer las gráficas";
    if (forzar) aviso(String(e.message), true);
  } finally {
    boton.disabled = false;
    boton.textContent = "Detectar";
  }
}

async function guardarGpu() {
  if (!S.activa) return;
  const sel = $("ajuste-gpu");
  const gpu = sel.value;
  sel.disabled = true;
  $("gpu-pista").textContent = "aplicando…";
  try {
    const d = await enviar("/api/gpu", { instancia: S.activa.id, gpu });
    const nombre = gpu ? (S.gpus.find((g) => g.id === gpu)?.nombre || gpu) : "";
    $("gpu-actual").textContent = gpu ? (S.gpus.find((g) => g.id === gpu)?.tipo || "elegida") : "automático";
    $("gpu-pista").textContent = d.resumen || "";
    aviso(gpu ? `${nombre} · reiniciá el juego si estaba abierto` : "gráficos en automático");
  } catch (e) {
    aviso(String(e.message), true);
    await cargarGpu();
  } finally {
    sel.disabled = false;
  }
}

async function validarVersionAjuste() {
  const version = $("ajuste-version").value.trim();
  if (!version) return;
  try {
    const d = await pedir(`/api/versiones?buscar=${encodeURIComponent(version)}`);
    const exacta = (d.versiones || []).find((v) => v.id === version);
    aviso(exacta ? `versión válida · Java ${exacta.java}` : "esa versión no existe", !exacta);
  } catch (e) { aviso(String(e.message), true); }
}

// ------------------------------------------------------------------ fondo
function aplicarFondo(f) {
  const caja = $("fondo");
  if (!caja) return;
  const viejo = document.getElementById("fondo-video");
  if (viejo) viejo.remove();
  caja.style.backgroundImage = "";
  document.body.classList.remove("fondo-propio", "fondo-oscuro");
  if (!f || !f.tipo || !f.existe) return;  // queda el de fábrica del CSS
  document.body.classList.add("fondo-propio");

  const url = `/api/fondo/archivo?v=${encodeURIComponent(f.archivo || "")}`;
  if (f.tipo === "video") {
    const v = document.createElement("video");
    v.id = "fondo-video";
    v.src = url;
    v.muted = true;
    v.loop = true;
    v.autoplay = true;
    v.playsInline = true;
    v.setAttribute("aria-hidden", "true");
    caja.appendChild(v);
    const arrancar = () => {
      v.play().catch(() => {});
      medirFondo(() => v);
    };
    v.addEventListener("canplay", arrancar, { once: true });
    arrancar();
  } else {
    caja.style.backgroundImage = `url("${url}")`;
    const img = new Image();
    img.onload = () => medirFondo(() => img);
    img.onerror = () => {};
    img.src = url;
  }
}

// Mide el brillo del fondo y marca body.fondo-oscuro: sobre fondos oscuros el
// hero invierte a tinta papel y las piezas de vidrio ganan cuerpo. Pesa más la
// zona donde vive el texto que el promedio de toda la imagen.
function medirFondo(origen) {
  try {
    const lienzo = document.createElement("canvas");
    lienzo.width = lienzo.height = 32;
    const ctx = lienzo.getContext("2d", { willReadFrequently: true });
    if (!ctx) return;
    ctx.drawImage(origen(), 0, 0, 32, 32);
    const datos = ctx.getImageData(0, 0, 32, 32).data;
    let total = 0;
    let zona = 0;
    let nZona = 0;
    for (let i = 0; i < datos.length; i += 4) {
      const n = i / 4;
      const x = n % 32;
      const y = Math.floor(n / 32);
      const luz = 0.2126 * datos[i] + 0.7152 * datos[i + 1] + 0.0722 * datos[i + 2];
      total += luz;
      if (x >= 9 && x <= 24 && y >= 9 && y <= 23) { zona += luz; nZona += 1; }
    }
    const media = total / (datos.length / 4);
    const mediaZona = nZona ? zona / nZona : media;
    document.body.classList.toggle("fondo-oscuro", mediaZona * 0.68 + media * 0.32 < 132);
  } catch {
    /* imagen que el navegador no deja leer: se queda con el vidrio claro */
  }
}

function pintarFondo(f) {
  const pista = $("fondo-pista");
  if (!pista) return;
  if (f && f.tipo && f.existe) {
    pista.textContent = `${f.tipo === "video" ? "vídeo" : "imagen"} · ${f.nombre || f.archivo}`;
  } else if (f && f.archivo) {
    pista.textContent = "el archivo ya no está · elegí otro";
  } else {
    pista.textContent = "sin fondo propio · se usa el de fábrica";
  }
}

async function elegirFondo() {
  const boton = $("fondo-elegir");
  boton.disabled = true;
  boton.textContent = "Eligiendo…";
  try {
    const d = await enviar("/api/fondo/elegir", {});
    if (d.cancelado) return;
    pintarFondo(d);
    aplicarFondo(d);
    aviso(d.tipo === "video" ? "fondo de vídeo listo" : "fondo listo");
  } catch (e) {
    aviso(String(e.message), true);
  } finally {
    boton.disabled = false;
    boton.textContent = "Elegir imagen o vídeo";
  }
}

async function quitarFondo() {
  try {
    const d = await enviar("/api/fondo/quitar", {});
    pintarFondo(d);
    aplicarFondo(d);
    aviso("fondo de fábrica");
  } catch (e) { aviso(String(e.message), true); }
}

function valorOscuridad(valor) {
  const n = Number(valor);
  return Number.isFinite(n) ? Math.max(0, Math.min(100, Math.round(n))) : 0;
}

function aplicarOscuridadFondo(valor) {
  const n = valorOscuridad(valor);
  const capa = $("fondo-oscuro");
  if (capa) capa.style.opacity = String((n / 100) * 0.88);
  const mando = $("fondo-oscuro-mando");
  if (mando && valorOscuridad(mando.value) !== n) mando.value = String(n);
  const etiqueta = $("fondo-oscuro-valor");
  if (etiqueta) etiqueta.textContent = `${n}%`;
}

let esperaOscuridad;
async function guardarOscuridadFondo() {
  clearTimeout(esperaOscuridad);
  const valor = valorOscuridad($("fondo-oscuro-mando").value);
  try {
    const d = await enviar("/api/ajustes", { oscurecer_fondo: valor });
    S.ajustes = d.ajustes;
  } catch (e) { aviso(String(e.message), true); }
}

// ------------------------------------------------------------------ jugador
function pintarAvatarJugador(valor) {
  const avatar = $("jugador-avatar");
  if (!avatar) return;
  const nombre = String(valor || "").trim();
  avatar.textContent = (nombre ? nombre[0] : "?").toUpperCase();
}

// ------------------------------------------------------------------ registro
function nivelDe(linea) {
  if (/\/ERROR\]/.test(linea) || /\/FATAL\]/.test(linea)) return "ln-error";
  if (/\/WARN\]/.test(linea)) return "ln-warn";
  if (/\/INFO\]/.test(linea)) return "ln-info";
  return "";
}

function pintarLog() {
  const caja = $("caja-log");
  const filtro = ($("log-filtro").value || "").trim().toLowerCase();
  const lineas = filtro
    ? S.logLineas.filter((l) => l.toLowerCase().includes(filtro))
    : S.logLineas;
  const alFinal = caja.scrollHeight - caja.scrollTop - caja.clientHeight < 40;
  caja.textContent = "";
  if (!lineas.length) {
    const sp = document.createElement("span");
    sp.className = "ln";
    sp.textContent = S.logLineas.length
      ? "ninguna línea coincide con el filtro"
      : (S.activa ? "todavía no hay registro · jugá y volvé a mirar" : "elegí una instancia para ver su registro");
    caja.appendChild(sp);
    return;
  }
  const trozo = document.createDocumentFragment();
  lineas.forEach((texto) => {
    const sp = document.createElement("span");
    sp.className = `ln ${nivelDe(texto)}`.trim();
    sp.textContent = texto || " ";
    trozo.appendChild(sp);
  });
  caja.appendChild(trozo);
  if (alFinal) caja.scrollTop = caja.scrollHeight;
}

async function cargarLog(silencioso = false) {
  if (!S.activa) { pintarLog(); return; }
  const fuente = $("log-fuente").value;
  try {
    const d = await pedir(
      `/api/log?instancia=${encodeURIComponent(S.activa.id)}&fuente=${fuente}&lineas=400`);
    S.logLineas = d.lineas || [];
    $("log-resumen").textContent = d.resumen || "registro";
    pintarLog();
  } catch (e) {
    if (!silencioso) aviso(String(e.message), true);
  }
}

function pararRelojLog() {
  if (S.relojLog) {
    clearInterval(S.relojLog);
    S.relojLog = null;
  }
}

function arrancarRelojLog() {
  pararRelojLog();
  if (!$("log-auto").checked) return;
  S.relojLog = setInterval(() => {
    if (S.activa && S.vista === "registro") cargarLog(true);
  }, 3000);
}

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

// ------------------------------------------------------------------ eventos
function conectarEventos() {
  $("jugar").addEventListener("click", jugarMenu);

  const cajaJugar = $("jugar-caja");
  cajaJugar.addEventListener("pointerenter", (e) => {
    if (e.pointerType === "mouse") abrirMenuJugar();
  });
  cajaJugar.addEventListener("pointerleave", (e) => {
    if (e.pointerType === "mouse") cerrarMenuJugar();
  });
  cajaJugar.addEventListener("pointerdown", (e) => {
    if (e.pointerType !== "mouse" && e.target.closest("#jugar-flecha")) abrirMenuJugar();
  });
  $("jugar-flecha").addEventListener("click", (e) => {
    e.stopPropagation();
    if (cajaJugar.classList.contains("abierto")) cerrarMenuJugar();
    else abrirMenuJugar();
  });
  document.addEventListener("pointerdown", (e) => {
    if (!(e.target instanceof Element) || !e.target.closest("#jugar-caja")) {
      cerrarMenuJugar();
    }
  });

  document.querySelectorAll(".sb-item[data-vista]").forEach((b) => {
    b.addEventListener("click", () => alternarDrawer(b.dataset.vista));
  });

  $("nueva").addEventListener("click", () => abrirWizard("nueva"));
  if ($("nueva-inicio")) $("nueva-inicio").addEventListener("click", () => abrirWizard("nueva"));
  $("buscar").addEventListener("input", (e) => {
    S.filtro = e.target.value;
    pintarRail();
  });

  $("mundo-importar").addEventListener("click", () => $("archivo-mundo").click());
  $("archivo-mundo").addEventListener("change", async (e) => {
    const archivo = e.target.files && e.target.files[0];
    if (!archivo || !S.activa) return;
    try {
      aviso("importando mundo…");
      const r = await fetch(
        `/api/mundos/subir?instancia=${encodeURIComponent(S.activa.id)}`,
        { method: "POST", headers: { "Content-Type": "application/zip" }, body: archivo },
      );
      const d = await r.json().catch(() => ({}));
      if (!r.ok || d.ok === false) throw new Error(d.motivo || `HTTP ${r.status}`);
      aviso(`mundo importado: ${(d.mundo || {}).nombre || "listo"}`);
      await cargarMundos();
    } catch (err) {
      aviso(String(err.message).toUpperCase(), true);
    } finally {
      e.target.value = "";
    }
  });

  $("mundo-nuevo").addEventListener("click", async () => {
    if (!S.activa) return;
    try {
      aviso("crea el mundo en el juego y aparecerá aquí");
      cerrarDrawer();
      await jugarMenu();
    } catch (e) { aviso(String(e.message), true); }
  });

  $("servidor-nuevo").addEventListener("click", () => $("form-servidor").classList.toggle("oculto"));
  $("form-servidor").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!S.activa) return;
    try {
      await enviar("/api/servidores/agregar", {
        instancia: S.activa.id,
        nombre: $("servidor-nombre").value,
        ip: $("servidor-ip").value,
      });
      $("servidor-nombre").value = "";
      $("servidor-ip").value = "";
      $("form-servidor").classList.add("oculto");
      await cargarServidores();
    } catch (err) { aviso(String(err.message), true); }
  });

  if ($("form-mods")) $("form-mods").addEventListener("submit", buscarMods);
  $("mods-carpeta").addEventListener("click", async () => {
    if (!S.activa) return;
    try {
      await enviar("/api/abrir", { instancia: S.activa.id, que: "mods" });
    } catch (e) { aviso(String(e.message), true); }
  });

  $("log-refrescar").addEventListener("click", () => cargarLog());
  $("log-fuente").addEventListener("change", () => cargarLog());
  $("log-filtro").addEventListener("input", pintarLog);
  $("log-auto").addEventListener("change", arrancarRelojLog);

  $("global-guardar").addEventListener("click", guardarAjustesGlobales);
  $("ajuste-modo-guardar").addEventListener("click", guardarModoInterfaz);
  $("ajuste-cristal").addEventListener("change", (e) => aplicarCristal(e.target.checked));
  $("shader-importar").addEventListener("click", () => $("archivo-shader").click());
  $("archivo-shader").addEventListener("change", async (e) => {
    const archivo = e.target.files && e.target.files[0];
    if (!archivo || !S.activa) return;
    const boton = $("shader-importar");
    boton.disabled = true;
    boton.textContent = "Importando…";
    try {
      aviso("importando shader…");
      const r = await fetch(
        `/api/shaders/importar?instancia=${encodeURIComponent(S.activa.id)}&nombre=${encodeURIComponent(archivo.name)}`,
        { method: "POST", headers: { "Content-Type": "application/zip" }, body: archivo },
      );
      const d = await r.json().catch(() => ({}));
      if (!r.ok || d.ok === false) throw new Error(d.motivo || `HTTP ${r.status}`);
      const estado = { ...S.activa, shaders: Boolean(d.activado) };
      S.activa = estado;
      S.instancias = S.instancias.map((i) => (i.id === estado.id ? estado : i));
      $("ajuste-shaders").checked = Boolean(d.activado);
      $("shaders-estado").textContent = d.activado ? "activados" : "apagados";
      $("shaders-pista").textContent = d.pack ? `shader activo · ${d.pack}` : "shader importado";
      aviso(`shader importado: ${d.pack || archivo.name}`);
    } catch (err) {
      aviso(String(err.message).toUpperCase(), true);
    } finally {
      boton.disabled = false;
      boton.textContent = "Importar shader (.zip)";
      e.target.value = "";
    }
  });
  $("reabrir-asistente").addEventListener("click", () => {
    cerrarDrawer();
    abrirWizard("primera");
  });
  $("probar-usuario-nuevo").addEventListener("click", async () => {
    try {
      const d = await enviar("/api/ajustes", { configurado: false });
      S.ajustes = d.ajustes || S.ajustes;
      S.configurado = false;
      cerrarDrawer();
      abrirWizard("primera");
    } catch (e) { aviso(String(e.message), true); }
  });

  $("fondo-elegir").addEventListener("click", elegirFondo);
  $("fondo-quitar").addEventListener("click", quitarFondo);
  $("fondo-oscuro-mando").addEventListener("input", (e) => {
    aplicarOscuridadFondo(e.target.value);
    clearTimeout(esperaOscuridad);
    esperaOscuridad = setTimeout(guardarOscuridadFondo, 350);
  });
  $("fondo-oscuro-mando").addEventListener("change", guardarOscuridadFondo);

  $("ajuste-ram").addEventListener("input", (e) => {
    $("ram-valor").textContent = `${(e.target.value / 1024).toFixed(1)} GB`;
  });
  $("ajuste-guardar").addEventListener("click", guardarAjustes);
  $("ajuste-borrar").addEventListener("click", borrarInstancia);
  if ($("ajuste-duplicar")) $("ajuste-duplicar").addEventListener("click", duplicarInstancia);
  if ($("ajuste-exportar")) $("ajuste-exportar").addEventListener("click", exportarInstancia);
  if ($("crash-log")) $("crash-log").addEventListener("click", () => mostrarDrawer("registro"));
  if ($("pack-importar")) $("pack-importar").addEventListener("click", () => $("archivo-pack").click());
  if ($("archivo-pack")) $("archivo-pack").addEventListener("change", importarPack);
  if ($("pack-confirmar")) $("pack-confirmar").addEventListener("click", confirmarPackZip);
  if ($("pack-mc")) $("pack-mc").addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); confirmarPackZip(); }
  });
  $("ajuste-shaders").addEventListener("change", alternarShaders);
  $("ajuste-gpu").addEventListener("change", guardarGpu);
  $("gpu-detectar").addEventListener("click", () => cargarGpu(true));
  $("ajuste-version-buscar").addEventListener("click", validarVersionAjuste);
  $("ajuste-cargador").addEventListener("click", reinstalarCargador);

  $("cuenta-entrar").addEventListener("click", alternarCuenta);
  $("wz-cuenta-entrar").addEventListener("click", alternarCuenta);
  $("cuenta-modo").addEventListener("change", (e) => cambiarCuentaModo(e.target.value));
  $("wz-cuenta-modo").addEventListener("change", (e) => cambiarCuentaModo(e.target.value));

  const nombreJugador = $("jugador-nombre");
  nombreJugador.addEventListener("input", () => pintarAvatarJugador(nombreJugador.value));
  nombreJugador.addEventListener("change", async () => {
    try {
      const d = await enviar("/api/ajustes", { jugador: nombreJugador.value });
      S.ajustes = d.ajustes;
      nombreJugador.value = d.ajustes.jugador;
      pintarAvatarJugador(d.ajustes.jugador);
    } catch (e) { aviso(String(e.message), true); }
  });

  // asistente
  $("wizard-atras").addEventListener("click", wzAtras);
  $("wizard-siguiente").addEventListener("click", wzSiguiente);
  $("wizard-cerrar").addEventListener("click", wzCancelar);
  document.querySelectorAll("#wz-modos .wz-opcion").forEach((b) => {
    b.addEventListener("click", () => {
      if (W.ocupado) return;
      W.d.modo = b.dataset.wmodo === "experto" ? "experto" : "guiado";
      document.querySelectorAll("#wz-modos .wz-opcion").forEach((x) => {
        x.classList.toggle("elegida", x === b);
      });
      $("wizard").classList.toggle("modo-experto", W.d.modo === "experto");
    });
  });
  $("wz-jugador").addEventListener("input", wzActualizarPie);
  $("wz-nombre").addEventListener("input", wzActualizarPie);
  $("wz-ram").addEventListener("input", (e) => {
    $("wz-ram-valor").textContent = `${(e.target.value / 1024).toFixed(1)} GB`;
  });
  let esperaVersiones;
  $("wz-version-buscar").addEventListener("input", () => {
    clearTimeout(esperaVersiones);
    esperaVersiones = setTimeout(cargarVersiones, 250);
  });
  $("wz-version-tipo").addEventListener("click", () => {
    S.tipo = S.tipo === "release" ? "snapshot" : "release";
    $("wz-version-tipo").textContent = S.tipo === "release" ? "Solo estables" : "Con snapshots";
    cargarVersiones();
  });
  document.querySelectorAll("#wz-java-botones button").forEach((b) => {
    b.addEventListener("click", () => bajarJavaWizard(Number(b.dataset.java)));
  });
  $("wz-java-refrescar").addEventListener("click", () => {
    W.javaListo = false;
    refrescarJavaWizard();
  });

  document.querySelectorAll("[data-accion]").forEach((b) => {
    b.addEventListener("click", async () => {
      const que = b.dataset.accion;
      if (que === "ver-mundos") { mostrarDrawer("mundos"); return; }
      if (que === "ver-ajustes") { mostrarDrawer("ajustes"); return; }
      if (!S.activa) return;
      try {
        if (que === "abrir-juego") await enviar("/api/abrir", { instancia: S.activa.id, que: "juego" });
        if (que === "abrir-mundos") await enviar("/api/abrir", { instancia: S.activa.id, que: "mundos" });
      } catch (e) { aviso(String(e.message), true); }
    });
  });

  conectarMusica();

  document.addEventListener("keydown", (e) => {
    const enCampo = e.target instanceof Element
      && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName);
    if (e.key === "Escape") {
      if ($("jugar-caja").classList.contains("abierto")) cerrarMenuJugar();
      else if (W.abierto) wzCancelar();
      else if (S.drawer) cerrarDrawer();
      return;
    }
    if (enCampo) return;
    if (e.key === "Enter" && !(e.target instanceof HTMLButtonElement)
        && !W.abierto && !S.drawer && !$("jugar").disabled) {
      e.preventDefault();
      jugarMenu();
    }
  });
}

// ------------------------------------------------------------------ inicio
async function iniciar() {
  sembrarTinta();
  conectarEventos();
  pintarRail();
  pintarHero();
  try {
    const d = await pedir("/api/inicio");
    S.instancias = d.instancias || [];
    S.ajustes = d.ajustes || {};
    S.java = d.java || [];
    S.configurado = d.configurado !== false;
    S.modo = d.modo || S.ajustes.modo || "guiado";
    S.dev = Boolean(d.dev);
    document.body.classList.toggle("dev", S.dev);
    $("jugador-nombre").value = S.ajustes.jugador || "Jugador";
    pintarAvatarJugador(S.ajustes.jugador);
    pintarCuenta(d.cuenta || { estado: "fuera" });
    pintarFondo(d.fondo || null);
    aplicarFondo(d.fondo || null);
    aplicarOscuridadFondo(S.ajustes.oscurecer_fondo || 0);
    pintarAjustesGlobales();
    aplicarModoInterfaz();
    if (S.cuenta.estado === "esperando") esperarCuenta();
    cargarListasMusica();
    pintarRail();

    if (!S.instancias.length) {
      pintarHero();
      abrirWizard("primera");
    } else {
      const inicial = S.instancias.find((i) => i.id === S.ajustes.ultima) || S.instancias[0];
      await seleccionar(inicial.id);
    }
    mostrarDrawer("inicio");
  } catch (e) {
    aviso("sin conexión con el motor", true);
    console.error(e);
  }
}

iniciar();
