// FocusCraft - interfaz. Habla con servidor.py por HTTP local.

const $ = (id) => document.getElementById(id);
const estadoUI = {
  perfiles: [],
  activo: null,
  jugando: false,
  sondeo: null,
};

// ------------------------------------------------------------------ motas
function sembrarTinta() {
  const caja = $("tinta");
  const cantidad = 14;
  for (let i = 0; i < cantidad; i++) {
    const mota = document.createElement("i");
    const tam = 1 + Math.random() * 3.4;
    mota.style.width = `${tam}px`;
    mota.style.height = `${tam}px`;
    mota.style.left = `${28 + Math.random() * 44}%`;
    mota.style.top = `${52 + Math.random() * 34}%`;
    mota.style.setProperty("--x", `${(Math.random() - 0.5) * 70}px`);
    mota.style.animationDuration = `${9 + Math.random() * 11}s`;
    mota.style.animationDelay = `${-Math.random() * 14}s`;
    mota.style.opacity = `${0.18 + Math.random() * 0.3}`;
    caja.appendChild(mota);
  }
}

// ------------------------------------------------------------------ API
async function pedir(ruta, opciones) {
  const respuesta = await fetch(ruta, opciones);
  const datos = await respuesta.json().catch(() => ({}));
  if (!respuesta.ok) throw new Error(datos.motivo || datos.error || `HTTP ${respuesta.status}`);
  return datos;
}

function enviar(ruta, cuerpo) {
  return pedir(ruta, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(cuerpo || {}),
  });
}

// ------------------------------------------------------------------ pintura
function javaDe(version) {
  const mayor = parseInt(String(version).split(".")[0], 10);
  if (mayor >= 26) return "jdk-25";
  if (mayor >= 21) return "jdk-21";
  if (mayor >= 17) return "jdk-17";
  return "jdk-8";
}

function pintarPerfiles() {
  const nav = $("perfiles");
  nav.innerHTML = "";
  estadoUI.perfiles.forEach((perfil) => {
    const boton = document.createElement("button");
    boton.type = "button";
    boton.textContent = perfil.nombre;
    boton.className = perfil.id === estadoUI.activo?.id ? "activo" : "";
    boton.addEventListener("click", () => seleccionar(perfil.id));
    nav.appendChild(boton);
  });
}

function pintarActivo() {
  const perfil = estadoUI.activo;
  if (!perfil) return;
  $("titulo").textContent = perfil.nombre;
  $("meta").textContent = `${perfil.version}  ·  ${perfil.servidor ? perfil.servidor : "local"}  ·  ${(perfil.ram / 1024).toFixed(1)} GB`;
  $("barra-ram").textContent = `${(perfil.ram / 1024).toFixed(1)} GB`;
  $("barra-java").textContent = javaDe(perfil.version);
  $("barra-host").textContent = perfil.servidor || "sin servidor";
  document.title = `${perfil.nombre} · FocusCraft`;
  pintarPerfiles();
}

function pintarBoton(texto, modo) {
  $("jugar-texto").textContent = texto;
  const boton = $("jugar");
  boton.classList.toggle("corriendo", modo === "corriendo");
  boton.disabled = modo === "ocupado";
}

function aviso(texto, malo = false) {
  const nodo = $("aviso");
  nodo.textContent = texto || "";
  nodo.classList.toggle("mal", Boolean(malo));
}

// ------------------------------------------------------------------ acciones
function seleccionar(id) {
  const perfil = estadoUI.perfiles.find((p) => p.id === id);
  if (!perfil) return;
  estadoUI.activo = perfil;
  aviso("");
  pintarActivo();
  consultarEstado();
  latirServidor();
}

async function jugar() {
  const perfil = estadoUI.activo;
  if (!perfil) return;

  if (estadoUI.jugando) {
    await enviar("/api/matar", { perfil: perfil.id }).catch(() => {});
    aviso("cerrando");
    return;
  }

  try {
    pintarBoton("preparando", "ocupado");
    aviso("revisando archivos");
    await enviar("/api/jugar", { perfil: perfil.id });
    estadoUI.jugando = true;
    arrancarSondeo();
  } catch (fallo) {
    pintarBoton("jugar", null);
    estadoUI.jugando = false;
    aviso(String(fallo.message).toUpperCase(), true);
  }
}

function arrancarSondeo() {
  if (estadoUI.sondeo) return;
  estadoUI.sondeo = setInterval(consultarEstado, 1400);
}

async function consultarEstado() {
  const perfil = estadoUI.activo;
  if (!perfil) return;
  try {
    const datos = await pedir(`/api/estado?perfil=${encodeURIComponent(perfil.id)}`);
    const fase = datos.fases?.[perfil.id];
    const proceso = datos.proceso || {};

    if (proceso.corriendo) {
      estadoUI.jugando = true;
      pintarBoton("jugando · salir", "corriendo");
      aviso(`PID ${proceso.pid}`, false);
      return;
    }

    estadoUI.jugando = false;

    if (!fase) {
      pintarBoton("jugar", null);
      aviso("");
      return;
    }

    if (fase.fase === "preparando") {
      pintarBoton("preparando", "ocupado");
      aviso(fase.detalle || "revisando archivos");
    } else if (fase.fase === "descargando") {
      pintarBoton("descargando", "ocupado");
      aviso(fase.detalle || "primera vez, tarda unos minutos");
    } else if (fase.fase === "arrancando") {
      pintarBoton("arrancando", "ocupado");
      aviso("abriendo ventana del juego");
    } else if (fase.fase === "jugando") {
      pintarBoton("jugando · salir", "corriendo");
      aviso(fase.detalle || "");
    } else if (fase.fase === "error") {
      pintarBoton("jugar", null);
      aviso(fase.detalle, true);
      estadoUI.jugando = false;
      clearInterval(estadoUI.sondeo);
      estadoUI.sondeo = null;
    }
  } catch {
    /* el servidor local puede estar ocupado; se reintenta solo */
  }
}

async function latirServidor() {
  const perfil = estadoUI.activo;
  if (!perfil) return;
  const punto = $("punto");
  const etiqueta = $("barra-servidor");

  if (!perfil.servidor) {
    punto.classList.remove("vivo");
    etiqueta.textContent = "local";
    return;
  }

  etiqueta.textContent = "consultando…";
  try {
    const datos = await pedir(
      `/api/servidor?host=${encodeURIComponent(perfil.servidor)}&puerto=${perfil.puerto || 25565}`
    );
    if (datos.online) {
      punto.classList.add("vivo");
      etiqueta.textContent = `${datos.ms} ms · ${datos.jugadores}/${datos.maximo}`;
      etiqueta.title = `protocolo ${datos.protocolo} · ${datos.version}`;
    } else {
      punto.classList.remove("vivo");
      etiqueta.textContent = "sin respuesta";
      etiqueta.title = datos.error || "";
    }
  } catch {
    punto.classList.remove("vivo");
    etiqueta.textContent = "sin respuesta";
  }
}

function reloj() {
  const ahora = new Date();
  $("barra-hora").textContent = ahora.toLocaleTimeString("es", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

// ------------------------------------------------------------------ arranque
async function iniciar() {
  sembrarTinta();
  reloj();
  setInterval(reloj, 20000);
  setInterval(latirServidor, 30000);
  $("jugar").addEventListener("click", jugar);

  try {
    const datos = await pedir("/api/perfiles");
    estadoUI.perfiles = datos.perfiles || [];
    if (!estadoUI.perfiles.length) {
      aviso("no hay perfiles", true);
      return;
    }
    seleccionar(estadoUI.perfiles[0].id);
  } catch (fallo) {
    aviso("sin conexion con el motor", true);
    console.error(fallo);
  }

  document.addEventListener("keydown", (evento) => {
    if (evento.key === "Enter" && !$("jugar").disabled) jugar();
    if (evento.key === "Escape") window.close();
  });
}

iniciar();
