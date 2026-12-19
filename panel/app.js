// FocusCraft · panel del servidor. Todo pasa por control.py vía panel.py.

const $ = (id) => document.getElementById(id);
const FASE = { apagado: "APAGADO", arrancando: "ARRANCANDO", arriba: "ARRIBA", deteniendo: "DETENIENDO" };
const VPN_NOMBRE = { proton: "Proton VPN", cloudflare: "Cloudflare WARP", ambos: "las VPNs" };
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
let ultimoErrorReinicio = "";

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

function nombreVpn(cual) {
  return VPN_NOMBRE[cual] || "las VPNs";
}

function avisoSinVpn(cual) {
  if (!cual || cual === "ambos") return "no había VPN conectados";
  return `no había ${nombreVpn(cual)} conectado`;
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
  const reiniciando = Boolean(f.reiniciando);
  $("titulo").textContent = reiniciando ? "Reiniciando el mundo" : (TITULO[f.fase] || "Servidor");

  let meta = "";
  if (reiniciando) {
    meta = "Apaga guardando el mundo, levanta el túnel de playit y vuelve a abrir. No cierres el panel.";
  } else if (f.fase === "arriba") {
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

  const principal = $("servidor");
  if (reiniciando) {
    principal.textContent = "Reiniciando…";
    principal.dataset.modo = "apagar";
    principal.disabled = true;
  } else if (f.fase === "apagado") {
    principal.textContent = "Encender";
    principal.dataset.modo = "encender";
    principal.disabled = ocupado || !f.puede.prender;
  } else if (f.fase === "deteniendo") {
    principal.textContent = "Apagando…";
    principal.dataset.modo = "apagar";
    principal.disabled = true;
  } else {
    principal.textContent = "Apagar";
    principal.dataset.modo = "apagar";
    principal.disabled = ocupado || !f.puede.apagar;
  }
  $("reiniciar").disabled = ocupado || !f.puede.reiniciar;
  $("vpn").disabled = ocupado || !f.puede.vpn;
  $("vpn-cual").disabled = ocupado || !f.puede.vpn;
  const jugar = $("jugar-directo");
  jugar.disabled = ocupado || f.fase !== "arriba";
  jugar.title = f.fase === "arriba"
    ? "Abre Minecraft directo a localhost, al servidor de este panel."
    : "Prendé el servidor para jugar directo.";
  $("forzar").classList.toggle("oculto", !f.puede.forzar || ocupado || reiniciando);

  if (f.error_reinicio && f.error_reinicio !== ultimoErrorReinicio) {
    decir(f.error_reinicio, true);
  }
  ultimoErrorReinicio = f.error_reinicio || "";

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
    const base = d.accion === "esperando" ? "ya se estaba prendiendo"
      : d.accion === "ya"
        ? (ruta === "/api/agente" ? "el túnel ya estaba prendido" : "ya había un reinicio en marcha")
        : mensaje;
    let texto = base;
    let mal = Boolean(tunel);
    if (d.vpn) {
      const v = d.vpn;
      if (v.hechos && v.hechos.length) texto += " · " + v.hechos.join(" · ");
      if (v.fallos && v.fallos.length) {
        texto += " · quedó pendiente: " + v.fallos.join(", ");
        mal = true;
      } else if (!v.hechos || !v.hechos.length) {
        texto += " · " + avisoSinVpn(v.cual);
      }
    }
    decir(texto + tunel, mal);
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

function alternarServidor() {
  if (!foto || ocupado) return;
  if (foto.fase === "apagado") prender();
  else apagar();
}

function confirmarSiJuegan(accionTexto) {
  if (!foto || !foto.jugadores) return true;
  const cuantos = foto.jugadores === 1
    ? "1 jugador conectado"
    : `${foto.jugadores} jugadores conectados`;
  return window.confirm(`Hay ${cuantos}. ¿${accionTexto} igual?`);
}

function reiniciar() {
  if (ocupado || !confirmarSiJuegan("Reiniciar el servidor")) return;
  accion("/api/reiniciar", {}, "Reiniciando: guarda el mundo, levanta el túnel y vuelve a prender…");
}

function desactivarVpnYReiniciar() {
  const cual = $("vpn-cual").value;
  const nombre = nombreVpn(cual);
  if (ocupado || !confirmarSiJuegan(`Desactivar ${nombre} y reiniciar el servidor`)) return;
  accion("/api/vpn-reiniciar", { cual }, `Desactivando ${nombre} y reiniciando el servidor…`);
}

function forzar() {
  const seguir = window.confirm(
    "Esto termina el proceso sin guardar el mundo. Solo para cuando el servidor quedó colgado.\n\n¿Seguir?");
  if (!seguir) return;
  accion("/api/detener", { forzar: true }, "Proceso terminado a la fuerza.");
}

function jugarDirecto() {
  if (ocupado || !foto || foto.fase !== "arriba") {
    decir("Prendé el servidor para jugar directo.", true);
    return;
  }
  accion("/api/jugar", {}, "Abriendo Minecraft directo al servidor.");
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

$("servidor").addEventListener("click", alternarServidor);
$("jugar-directo").addEventListener("click", jugarDirecto);
$("reiniciar").addEventListener("click", reiniciar);
$("vpn").addEventListener("click", desactivarVpnYReiniciar);
$("forzar").addEventListener("click", forzar);
$("agente-boton").addEventListener("click", prenderAgente);
$("copiar").addEventListener("click", copiar);

consultar();
setInterval(consultar, 2000);
