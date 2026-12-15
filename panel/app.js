// FocusCraft · panel del servidor. Todo pasa por control.py vía panel.py.

const $ = (id) => document.getElementById(id);
const FASE = { apagado: "APAGADO", arrancando: "ARRANCANDO", arriba: "ARRIBA", deteniendo: "DETENIENDO" };
const TITULO = {
  apagado: "El mundo está dormido",
  arrancando: "Abriendo el mundo",
  arriba: "El mundo está arriba",
  deteniendo: "Guardando y cerrando",
};

let foto = null;
let ocupado = false;
let consultando = false;
let ultimoLog = "";
let relojAviso = null;

async function pedir(ruta) {
  const r = await fetch(ruta, { cache: "no-store" });
  const d = await r.json().catch(() => ({}));
  if (!r.ok || d.ok === false) throw new Error(d.motivo || `HTTP ${r.status}`);
  return d;
}

async function enviar(ruta, cuerpo) {
  const r = await fetch(ruta, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(cuerpo || {}),
  });
  const d = await r.json().catch(() => ({}));
  if (!r.ok || d.ok === false) throw new Error(d.motivo || `HTTP ${r.status}`);
  return d;
}

function decir(texto, mal = false) {
  const caja = $("aviso");
  caja.textContent = texto || "";
  caja.dataset.mal = mal ? "si" : "no";
  if (relojAviso) clearTimeout(relojAviso);
  if (texto) relojAviso = setTimeout(() => { caja.textContent = ""; }, 8000);
}

function hora(segundos) {
  if (!segundos) return "";
  const d = new Date(segundos * 1000);
  return d.toLocaleTimeString("es", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function nivel(linea) {
  if (/\/ERROR\]|\/FATAL\]/.test(linea)) return "ln-error";
  if (/\/WARN\]/.test(linea)) return "ln-warn";
  if (/\/INFO\]/.test(linea)) return "ln-info";
  return "ln-tenue";
}

function pintarLog(lineas) {
  const caja = $("log");
  const firma = lineas.join("\n");
  if (firma === ultimoLog) return;
  ultimoLog = firma;

  const alFinal = caja.scrollHeight - caja.scrollTop - caja.clientHeight < 40;
  caja.textContent = "";
  if (!lineas.length) {
    const sp = document.createElement("span");
    sp.className = "ln ln-tenue";
    sp.textContent = "todavía no hay líneas del servidor";
    caja.appendChild(sp);
    return;
  }
  const trozo = document.createDocumentFragment();
  lineas.forEach((texto) => {
    const sp = document.createElement("span");
    sp.className = `ln ${nivel(texto)}`;
    sp.textContent = texto || " ";
    trozo.appendChild(sp);
  });
  caja.appendChild(trozo);
  if (alFinal) caja.scrollTop = caja.scrollHeight;
}

function pintar(f) {
  foto = f;
  document.body.dataset.fase = f.fase;
  $("fase").textContent = FASE[f.fase] || f.fase.toUpperCase();
  $("titulo").textContent = TITULO[f.fase] || "Servidor";

  let meta = "";
  if (f.fase === "arriba") {
    meta = `${f.descripcion || "servidor arriba"} · ${f.version || "1.20.1"}`;
    if (f.externo) meta += " · prendido fuera del panel";
  } else if (f.fase === "arrancando") {
    meta = "Preparando el mundo. La primera vez puede tardar un minuto.";
  } else if (f.fase === "deteniendo") {
    meta = "Mandé stop. No cierres nada hasta que termine de guardar.";
  } else {
    meta = f.instalado
      ? "Prendé el servidor para que se conecten."
      : "Falta instalar el dedicado: usá el launcher una vez.";
  }
  $("meta").textContent = meta;

  $("jugadores").textContent = f.arriba ? `${f.jugadores}/${f.maximo}` : "—";
  $("ping").textContent = f.arriba && f.ms ? `${f.ms} ms` : "—";
  $("uptime").textContent = f.uptime_texto || "—";

  const agente = $("agente");
  agente.textContent = f.agente ? "conectado" : "apagado";
  agente.dataset.bueno = f.agente ? "si" : "no";
  $("agente-boton").classList.toggle("oculto", Boolean(f.agente));

  $("prender").disabled = ocupado || !f.puede.prender;
  $("apagar").disabled = ocupado || !f.puede.apagar;
  $("forzar").classList.toggle("oculto", !f.puede.forzar || ocupado);

  $("sello").textContent = f.revisado ? `actualizado ${hora(f.revisado)}` : "sin datos";
  $("log-meta").textContent = `${f.lineas.length} líneas · cada 2 s`;
  pintarLog(f.lineas);
}

async function consultar() {
  if (consultando) return;
  consultando = true;
  try {
    pintar(await pedir("/api/estado"));
  } catch (e) {
    $("sello").textContent = "sin conexión";
    decir(`perdí el panel: ${e.message}`, true);
  } finally {
    consultando = false;
  }
}

async function accion(ruta, cuerpo, mensaje) {
  if (ocupado) return;
  ocupado = true;
  if (foto) pintar(foto);
  decir("trabajando…");
  try {
    const d = await enviar(ruta, cuerpo);
    const tunel = d.tunel && d.tunel.ok === false ? `; túnel: ${d.tunel.motivo}` : "";
    const base = d.accion === "esperando" ? "ya se estaba prendiendo" : mensaje;
    decir(base + tunel, Boolean(tunel));
  } catch (e) {
    decir(e.message, true);
  } finally {
    ocupado = false;
    await consultar();
  }
}

function prender() {
  accion("/api/iniciar", {}, "Prendiendo el servidor…");
}

function apagar() {
  accion("/api/detener", {}, "Mandé stop; guardando el mundo.");
}

function forzar() {
  const seguir = window.confirm(
    "Esto termina el proceso sin guardar el mundo. Solo para cuando el servidor quedó colgado.\n\n¿Seguir?");
  if (!seguir) return;
  accion("/api/detener", { forzar: true }, "Proceso terminado a la fuerza.");
}

function prenderAgente() {
  accion("/api/agente", {}, "Levantando el túnel de playit…");
}

async function copiar() {
  const direccion = "cried-opening.tun.ply.gg";
  try {
    await navigator.clipboard.writeText(direccion);
    decir("dirección copiada al portapapeles");
  } catch {
    const caja = document.createElement("textarea");
    caja.value = direccion;
    document.body.appendChild(caja);
    caja.select();
    document.execCommand("copy");
    caja.remove();
    decir("dirección copiada");
  }
}

$("prender").addEventListener("click", prender);
$("apagar").addEventListener("click", apagar);
$("forzar").addEventListener("click", forzar);
$("agente-boton").addEventListener("click", prenderAgente);
$("copiar").addEventListener("click", copiar);

consultar();
setInterval(consultar, 2000);
