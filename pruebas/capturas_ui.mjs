// Capturas visuales de Vespera con Edge headless por CDP.
// Uso: node pruebas/capturas_ui.mjs <url> <carpeta-salida> [ruta-edge]
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, rmSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const URL_BASE = process.argv[2] || "http://127.0.0.1:8811";
const SALIDA = resolve(process.argv[3] || "pruebas/capturas-salida");
const EDGE = process.argv[4] || process.env.EDGE_PATH
  || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";

const TAMANOS = [
  { id: "escritorio", width: 1320, height: 820 },
  { id: "compacto", width: 980, height: 640 },
  { id: "angosto", width: 720, height: 860 },
];

const PERFIL = join(tmpdir(), `vespera-capturas-${process.pid}-${Date.now()}`);
const PUERTO = 9300 + Math.floor(Math.random() * 500);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

mkdirSync(SALIDA, { recursive: true });
const edge = spawn(EDGE, [
  "--headless=new", "--disable-gpu", "--mute-audio", "--hide-scrollbars",
  "--disable-extensions", "--no-first-run", "--no-default-browser-check",
  `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${PERFIL}`,
  "--window-size=1320,820", "about:blank",
], { stdio: "ignore" });

let ws;
let cmd;
let evalJs;
let id = 0;
const pendientes = new Map();
const erroresJs = [];
const peticionesFallidas = [];

async function conectar() {
  for (let i = 0; i < 80; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PUERTO}/json/version`);
      if (r.ok) break;
    } catch { /* todavia arrancando */ }
    await sleep(200);
  }
  const t = await (await fetch(`http://127.0.0.1:${PUERTO}/json/new?about:blank`, { method: "PUT" })).json();
  ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pendientes.has(m.id)) {
      pendientes.get(m.id)(m);
      pendientes.delete(m.id);
    } else if (m.method === "Runtime.exceptionThrown") {
      const d = m.params.exceptionDetails;
      erroresJs.push((d.exception?.description || d.text || "error").split("\n")[0]);
    } else if (m.method === "Network.loadingFailed" && !m.params.canceled) {
      peticionesFallidas.push(m.params.errorText || "fallo de red");
    }
  };
  cmd = (method, params = {}) => new Promise((res) => {
    const i = ++id;
    pendientes.set(i, res);
    ws.send(JSON.stringify({ id: i, method, params }));
  });
  evalJs = async (expression) => {
    const r = await cmd("Runtime.evaluate", {
      expression, awaitPromise: true, returnByValue: true,
    });
    if (r.result?.exceptionDetails) {
      throw new Error(r.result.exceptionDetails.exception?.description
        || r.result.exceptionDetails.text || "excepcion en evaluate");
    }
    return r.result?.result?.value;
  };
  await cmd("Page.enable");
  await cmd("Runtime.enable");
  await cmd("Network.enable");
}

const DEMO = {
  canciones: [
    { id: "demo1", titulo: "Brasas de medianoche", canal: "Vespera Sessions", duracion: 213, miniatura: "" },
    { id: "demo2", titulo: "Cristal y polvo", canal: "Aurora Boreal", duracion: 187, miniatura: "" },
    { id: "demo3", titulo: "Un titulo bastante largo para probar como se corta en la lista", canal: "Colectivo Norte", duracion: 264, miniatura: "" },
  ],
  versiones: [
    { id: "26.3", fecha: "2026-12-01", java: 25 },
    { id: "1.21.11", fecha: "2026-10-12", java: 21 },
    { id: "1.21.1", fecha: "2024-08-08", java: 21 },
    { id: "1.20.1", fecha: "2023-06-12", java: 17 },
  ],
  modsBuscar: [
    { slug: "lithium", titulo: "Lithium", autor: "CaffeineMC", descargas: 92000000, descripcion: "Optimiza la logica del juego sin cambiar su comportamiento." },
    { slug: "ferrite-core", titulo: "FerriteCore", autor: "malte0811", descargas: 41000000, descripcion: "Reduce el uso de memoria de la instancia." },
  ],
};

const BASE = `(() => {
  const w = document.getElementById("wizard");
  if (w) w.hidden = true;
  if (typeof cerrarMenuJugar === "function") cerrarMenuJugar();
  const p = document.getElementById("player-bar");
  if (p) p.hidden = true;
  document.body.classList.remove("con-player");
  const av = document.getElementById("aviso");
  if (av) { av.textContent = ""; av.classList.remove("mal"); }
  const cajaCrash = document.getElementById("crash-caja");
  if (cajaCrash) cajaCrash.classList.add("oculto");
  if (typeof W !== "undefined") { W.abierto = false; W.ocupado = false; }
  if (typeof AZ !== "undefined") {
    AZ.datos = null; AZ.cargando = false; AZ.descargando = false; AZ.autoHecho = false;
    AZ.descarga = null; AZ.error = ""; AZ.notasVisibles = false;
    if (typeof pintarActualizador === "function") pintarActualizador();
  }
  if (typeof S !== "undefined") {
    S.ajustes.modo = "experto";
    if (typeof aplicarModoInterfaz === "function") aplicarModoInterfaz();
    if (window.__demoInstancias) S.instancias = JSON.parse(JSON.stringify(window.__demoInstancias));
    if (S.instancias.length) {
      S.activa = S.instancias[0];
      if (typeof pintarHero === "function") pintarHero();
      if (typeof pintarRail === "function") pintarRail();
    }
    const b = document.getElementById("buscar");
    if (b) { b.value = ""; S.filtro = ""; }
  }
  if (typeof M !== "undefined") {
    M.canciones = []; M.buscado = false; M.cola = []; M.sugerencias = [];
    M.spotify = { buscando: false, preparando: false, error: "", resultado: null };
    M.actual = null; M.sonando = false;
    if (typeof pintarMusica === "function") pintarMusica();
    if (typeof pintarSpotify === "function") pintarSpotify();
  }
  if (typeof mostrarDrawer === "function") mostrarDrawer("inicio");
  return true;
})()`;

const ESTADOS = [
  { nombre: "inicio", js: BASE },
  {
    nombre: "inicio-menu",
    js: `(async () => { ${BASE}; document.getElementById("jugar-flecha").click(); await new Promise(r => setTimeout(r, 120)); return true; })()`,
  },
  {
    nombre: "inicio-aviso-error",
    js: `(async () => { ${BASE}; aviso("no se pudo preparar la instancia · falta Java 25", true); document.getElementById("crash-caja").classList.remove("oculto"); document.getElementById("crash-texto").textContent = "El proceso termino con codigo 1. Revisa el registro para mas detalle."; return true; })()`,
  },
  { nombre: "instancias", js: `(async () => { ${BASE}; mostrarDrawer("instancias"); await new Promise(r => setTimeout(r, 150)); return true; })()` },
  { nombre: "mundos", js: `(async () => { ${BASE}; mostrarDrawer("mundos"); await new Promise(r => setTimeout(r, 150)); return true; })()` },
  { nombre: "servidores", js: `(async () => { ${BASE}; mostrarDrawer("servidores"); await new Promise(r => setTimeout(r, 350)); return true; })()` },
  {
    nombre: "mods",
    js: `(async () => { ${BASE}; mostrarDrawer("mods"); await new Promise(r => setTimeout(r, 250));
      S.busquedaMods = ${JSON.stringify(DEMO.modsBuscar)}; pintarBusquedaMods(); return true; })()`,
  },
  { nombre: "registro", js: `(async () => { ${BASE}; mostrarDrawer("registro"); await new Promise(r => setTimeout(r, 300)); return true; })()` },
  {
    nombre: "musica-buscar",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("musica");
      M.canciones = ${JSON.stringify(DEMO.canciones)}; M.buscado = true; seleccionarTabMusica("buscar"); pintarMusica();
      await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  {
    nombre: "musica-cola",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("musica");
      M.cola = ${JSON.stringify(DEMO.canciones)}; M.sugerencias = ${JSON.stringify(DEMO.canciones.slice(1))};
      seleccionarTabMusica("cola"); pintarMusica(); await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  {
    nombre: "musica-listas",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("musica");
      seleccionarTabMusica("listas"); pintarMusica(); await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  {
    nombre: "musica-spotify-vacio",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("musica");
      M.spotify = { buscando: false, preparando: false, error: "", resultado: null };
      seleccionarTabMusica("spotify"); pintarSpotify(); await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  {
    nombre: "musica-spotify-error",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("musica");
      M.spotify = { buscando: false, preparando: false, error: "No se pudo resolver el enlace de Spotify en modo de prueba.", resultado: null };
      seleccionarTabMusica("spotify"); pintarSpotify(); await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  { nombre: "ajustes", js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); await new Promise(r => setTimeout(r, 500)); return true; })()` },
  {
    nombre: "ajustes-actualizacion",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); await new Promise(r => setTimeout(r, 500));
      const b = document.getElementById("actualizador-notas-toggle"); if (b && !b.classList.contains("oculto")) b.click();
      document.getElementById("actualizador-bloque").scrollIntoView({ block: "center" });
      await new Promise(r => setTimeout(r, 150)); return true; })()`,
  },
  {
    nombre: "ajustes-descarga",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); await new Promise(r => setTimeout(r, 500));
      const b = document.getElementById("actualizador-descargar"); if (b && !b.classList.contains("oculto")) b.click();
      await new Promise(r => setTimeout(r, 350));
      document.getElementById("actualizador-bloque").scrollIntoView({ block: "center" });
      return true; })()`,
  },
  {
    nombre: "ajustes-actualizador-error",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); await new Promise(r => setTimeout(r, 500));
      AZ.error = "sin conexion con GitHub, proba de nuevo"; AZ.cargando = false; pintarActualizador();
      document.getElementById("actualizador-bloque").scrollIntoView({ block: "center" });
      await new Promise(r => setTimeout(r, 100)); return true; })()`,
  },
  {
    nombre: "ajustes-basico",
    js: `(async () => { ${BASE}; S.ajustes.modo = "guiado"; aplicarModoInterfaz(); mostrarDrawer("ajustes"); await new Promise(r => setTimeout(r, 200)); return true; })()`,
  },
  {
    nombre: "asistente-modo",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); abrirWizard("nueva"); await new Promise(r => setTimeout(r, 180)); return true; })()`,
  },
  {
    nombre: "asistente-version",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); abrirWizard("nueva");
      S.versiones = ${JSON.stringify(DEMO.versiones)}; const i = W.pasos.indexOf("version");
      if (i >= 0) { irPasoWizard(i); pintarVersiones(); } await new Promise(r => setTimeout(r, 200)); return true; })()`,
  },
  {
    nombre: "asistente-instalar",
    js: `(async () => { ${BASE}; S.ajustes.modo = "experto"; aplicarModoInterfaz(); abrirWizard("nueva");
      W.d.nombre = "Vespera"; W.d.version = "26.3"; W.d.java = 25; W.d.ram = 6144; W.d.cargador = "fabric"; W.d.cargador_version = "0.16.9";
      const i = W.pasos.indexOf("instalar"); if (i >= 0) irPasoWizard(i);
      pintarResumenWizard(); filaProgreso("descarga", "Descargando archivos", "142 MB de 320 MB"); filaProgreso("cargador", "Instalando Fabric", "listo"); filaProgreso("java", "Java 25", "no se pudo descargar", "error");
      await new Promise(r => setTimeout(r, 200)); return true; })()`,
  },
  {
    nombre: "reproductor",
    js: `(async () => { ${BASE}; mostrarDrawer("inicio"); M.actual = ${JSON.stringify(DEMO.canciones[2])}; M.cola = ${JSON.stringify(DEMO.canciones)}; M.sonando = true; M.indice = 2;
      document.getElementById("player-bar").hidden = false; document.body.classList.add("con-player");
      if (typeof actualizarPlayerUI === "function") actualizarPlayerUI(); await new Promise(r => setTimeout(r, 200)); return true; })()`,
  },
  {
    nombre: "inicio-vacio",
    js: `(async () => { ${BASE}; S.instancias = []; S.activa = null; pintarRail(); pintarHero(); mostrarDrawer("inicio"); await new Promise(r => setTimeout(r, 120)); return true; })()`,
  },
];

async function metricas() {
  return evalJs(`(() => {
    const raiz = document.documentElement;
    const contenido = document.getElementById("contenido");
    const vista = document.querySelector(".vista.activa");
    const botones = [...document.querySelectorAll("button")]
      .filter((b) => {
        const r = b.getBoundingClientRect();
        const st = getComputedStyle(b);
        return r.width > 0 && r.height > 0 && st.visibility !== "hidden" && st.display !== "none";
      });
    const sinNombre = botones.filter((b) => !(b.innerText || b.getAttribute("aria-label") || b.title || "").trim()).length;
    const chicos = botones.filter((b) => {
      const r = b.getBoundingClientRect();
      return b.closest(".contenido") && (r.height < 24 || r.width < 24);
    }).length;
    return {
      overflowX: raiz.scrollWidth > window.innerWidth + 1,
      overflowContenido: contenido ? contenido.scrollWidth > contenido.clientWidth + 1 : false,
      vista: vista ? vista.id : null,
      altoVista: vista ? Math.round(vista.getBoundingClientRect().height) : 0,
      botonesVisibles: botones.length,
      botonesSinNombre: sinNombre,
      botonesChicos: chicos,
    };
  })()`);
}

async function main() {
  await conectar();
  await cmd("Page.navigate", { url: `${URL_BASE}/` });
  let lista = false;
  for (let i = 0; i < 80; i++) {
    await sleep(150);
    try {
      lista = await evalJs(`document.querySelectorAll("#lista-instancias-inicio .item-instancia").length > 0`);
      if (lista) break;
    } catch { /* cargando */ }
  }
  if (!lista) throw new Error("la interfaz no termino de cargar las instancias");
  await evalJs(`window.__demoInstancias = JSON.parse(JSON.stringify(S.instancias)); true`);

  const reporte = { url: URL_BASE, estados: [], errores: [], tamanos: TAMANOS.map((t) => t.id) };

  for (const tamano of TAMANOS) {
    await cmd("Emulation.setDeviceMetricsOverride", {
      width: tamano.width, height: tamano.height, deviceScaleFactor: 1, mobile: false,
    });
    mkdirSync(join(SALIDA, tamano.id), { recursive: true });
    for (const estado of ESTADOS) {
      const antesErrores = erroresJs.length;
      const antesRed = peticionesFallidas.length;
      let metrica;
      try {
        await evalJs(estado.js);
        await sleep(220);
        metrica = await metricas();
      } catch (e) {
        metrica = { error: String(e.message || e) };
      }
      const shot = await cmd("Page.captureScreenshot", { format: "png", fromSurface: true });
      const archivo = join(SALIDA, tamano.id, `${estado.nombre}.png`);
      writeFileSync(archivo, Buffer.from(shot.result.data, "base64"));
      reporte.estados.push({
        estado: estado.nombre, tamano: tamano.id, archivo, ...metrica,
        erroresNuevos: erroresJs.slice(antesErrores),
        redFallidaNueva: peticionesFallidas.slice(antesRed),
      });
    }
  }

  reporte.errores = [...new Set(erroresJs)];
  reporte.redFallida = [...new Set(peticionesFallidas)];
  writeFileSync(join(SALIDA, "reporte.json"), JSON.stringify(reporte, null, 2));
  console.log(`capturas=${reporte.estados.length} errores=${reporte.errores.length}`);
}

try {
  await main();
} catch (e) {
  console.error("FALLO_CAPTURAS:", e.message || e);
  process.exitCode = 1;
} finally {
  try { ws?.close(); } catch { /* nada */ }
  try { edge.kill(); } catch { /* nada */ }
  await sleep(300);
  for (let i = 0; i < 3; i++) {
    try { if (existsSync(PERFIL)) rmSync(PERFIL, { recursive: true, force: true }); break; } catch { await sleep(200); }
  }
}
