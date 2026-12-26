// Vespera - estado, utilidades y navegacion entre vistas.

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
  version: "",
  actualizacion: null,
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
    if (typeof actualizadorAlAbrir === "function") actualizadorAlAbrir();
  }
}
