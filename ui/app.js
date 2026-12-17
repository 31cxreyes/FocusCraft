// FocusCraft - interfaz. Todo pasa por servidor.py.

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
  logLineas: [],
  relojLog: null,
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
  if (!r.ok || d.ok === false) throw new Error(d.motivo || `HTTP ${r.status}`);
  return d;
}

// ------------------------------------------------------------------ motas
function sembrarTinta() {
  for (let i = 0; i < 12; i++) {
    const m = document.createElement("i");
    const t = 1 + Math.random() * 3;
    m.style.width = `${t}px`; m.style.height = `${t}px`;
    m.style.left = `${32 + Math.random() * 36}%`;
    m.style.top = `${56 + Math.random() * 30}%`;
    m.style.setProperty("--x", `${(Math.random() - 0.5) * 60}px`);
    m.style.animationDuration = `${10 + Math.random() * 10}s`;
    m.style.animationDelay = `${-Math.random() * 12}s`;
    $("tinta").appendChild(m);
  }
}

// ------------------------------------------------------------------ rail
function pintarRail() {
  const caja = $("lista-instancias");
  const aguja = S.filtro.toLowerCase();
  caja.innerHTML = "";

  const visibles = S.instancias.filter((i) =>
    !aguja || i.nombre.toLowerCase().includes(aguja) || i.version.toLowerCase().includes(aguja));

  if (!visibles.length) {
    const vacio = document.createElement("p");
    vacio.className = "pista";
    vacio.textContent = S.instancias.length ? "sin coincidencias" : "todavía no hay instancias";
    caja.appendChild(vacio);
    return;
  }

  visibles.forEach((i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = `item-instancia${S.activa && i.id === S.activa.id ? " activo" : ""}`;
    const nombre = document.createElement("span");
    nombre.className = "item-nombre";
    nombre.textContent = i.nombre;
    const meta = document.createElement("span");
    meta.className = "item-meta";
    meta.textContent = `${i.version} · ${(i.ram / 1024).toFixed(1)} GB`;
    b.append(nombre, meta);
    b.addEventListener("click", () => seleccionar(i.id));
    caja.appendChild(b);
  });
}

// ------------------------------------------------------------------ hero
function pintarHero() {
  const i = S.activa;
  if (!i) return;
  $("hero-etiqueta").textContent = i.nota || "Instancia";
  $("hero-titulo").textContent = i.nombre;
  $("hero-meta").textContent = `${i.version}  ·  ${(i.ram / 1024).toFixed(1)} GB`;
  $("ajuste-nombre").value = i.nombre;
  $("ajuste-version").value = i.version;
  $("ajuste-ram").value = i.ram;
  $("ram-valor").textContent = `${(i.ram / 1024).toFixed(1)} GB`;
  $("ajuste-shaders").checked = Boolean(i.shaders);
  $("shaders-estado").textContent = i.shaders ? "activados" : "apagados";
  pintarJava();
  mirarSalud();
  document.title = `${i.nombre} · FocusCraft`;
}

async function mirarSalud() {
  const nodo = $("hero-salud");
  if (!nodo) return;
  try {
    const d = await pedir("/api/salud");
    nodo.textContent = d.resumen || "";
    nodo.dataset.estado = d.local && d.local.online ? "arriba" : "abajo";
  } catch {
    nodo.textContent = "";
  }
}

function pintarJava() {
  const i = S.activa;
  if (!i) return;
  const mayor = i.java ?? javaDe(i.version);
  const exacto = (S.java || []).find((j) => j.mayor === mayor);
  $("ajuste-java").textContent = exacto
    ? `Java ${mayor} disponible · ${exacto.origen}`
    : `Java ${mayor} no encontrado · se puede bajar aquí`;
}

// respaldo por si el motor no manda el campo; el motor manda.
function javaDe(version) {
  const n = String(version).match(/\d+(?:\.\d+)*/);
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
  cerrarMenuJugar();
  pintarRail();
  pintarHero();
  pintarBoton("jugar", null);
  aviso("");
  await Promise.all([cargarMundos(), cargarServidores(), cargarPaquete()]);
  S.logLineas = [];
  if ($("vista-registro").classList.contains("activa")) cargarLog();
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
    await jugar();
  } catch (e) { aviso(String(e.message), true); }
}

function pintarMundos() {
  const caja = $("lista-mundos");
  caja.innerHTML = "";
  $("mundos-cuenta").textContent = `${S.mundos.length} mundo${S.mundos.length === 1 ? "" : "s"}`;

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
      <div class="tarjeta-meta">${esc(m.version || "sin versión")} · ${m.peso_mb} MB${m.jugado ? " · " + esc(m.jugado) : ""}${m.modo ? " · " + esc(m.modo) : ""}</div>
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

// ------------------------------------------------------------------- pack
async function cargarPaquete() {
  if (!S.activa) return;
  try {
    S.paquete = await pedir(`/api/paquete?instancia=${encodeURIComponent(S.activa.id)}`);
  } catch { S.paquete = null; }
  pintarPaquete();
}

function pintarPaquete() {
  const d = S.paquete;
  const caja = $("lista-mods");
  const estado = $("mods-estado");
  const boton = $("mods-instalar");
  const amigo = $("mods-amigo");

  if (!d) {
    $("mods-cuenta").textContent = "Paquete";
    estado.textContent = "sin datos";
    caja.innerHTML = "";
    boton.disabled = true;
    amigo.textContent = "";
    return;
  }

  const p = d.paquete || {};
  const fase = d.fase || {};
  const instalando = fase.fase === "instalando";
  boton.disabled = instalando || !d.compatible;
  boton.textContent = !d.compatible ? "No compatible"
    : (d.instalado ? "Reinstalar" : "Instalar paquete");

  $("mods-cuenta").textContent = d.instalado ? `${p.total} mods` : "sin instalar";

  if (!d.compatible) {
    estado.textContent = `esta instancia usa ${S.activa.version}; el paquete pide ${d.esperado.forge}`;
  } else if (instalando) {
    estado.textContent = `instalando · ${fase.detalle || "preparando"}`;
  } else if (fase.fase === "error") {
    estado.textContent = `falló · ${fase.detalle}`;
  } else if (d.instalado) {
    estado.textContent = `${p.nombre} · ${p.activos} activos · ${p.forja}`;
  } else {
    estado.textContent = `sin instalar · ${d.esperado.forge} · Java ${d.esperado.java}`;
  }

  amigo.textContent = d.instalado
    ? "Tu amigo: misma instancia en FocusCraft (1.20.1 Forge) y pulsa Instalar paquete. Tú: crea el mundo, pulsa Esc, Abrir al LAN y comparte la dirección e4mc."
    : "";

  caja.innerHTML = "";
  if (!d.instalado) return;
  (p.mods || []).forEach((m) => {
    const fila = document.createElement("div");
    fila.className = "fila-mod";
    const titulo = document.createElement("span");
    titulo.className = "fila-mod-titulo";
    titulo.textContent = m.titulo;
    const meta = document.createElement("span");
    meta.className = "fila-mod-meta";
    meta.textContent = m.version;
    fila.append(titulo, meta);
    caja.appendChild(fila);
  });
}

async function instalarPaquete() {
  if (!S.activa || !S.paquete) return;
  try {
    await enviar("/api/paquete/instalar", { instancia: S.activa.id });
    aviso("instalando paquete · puede tardar varios minutos");
    for (let paso = 0; paso < 600; paso += 1) {
      await new Promise((listo) => setTimeout(listo, 2000));
      await cargarPaquete();
      const fase = (S.paquete && S.paquete.fase) || {};
      if (fase.fase === "listo") { aviso("paquete completo"); return; }
      if (fase.fase === "error") { aviso(String(fase.detalle).toUpperCase(), true); return; }
    }
    aviso("el paquete tarda demasiado", true);
  } catch (e) {
    aviso(String(e.message).toUpperCase(), true);
  }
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
      MODOS.set(s.ip, "libre");
    }
    await enviar("/api/instancias/ajustar", {
      id: S.activa.id, destino: { tipo: "servidor", valor: s.ip },
    });
    await recargarInstancias();
    await jugar();
  } catch (e) { aviso(String(e.message), true); }
}

function pintarServidores() {
  const caja = $("lista-servidores");
  caja.innerHTML = "";
  $("servidores-cuenta").textContent =
    `${S.servidores.length} servidor${S.servidores.length === 1 ? "" : "es"}`;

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

// ------------------------------------------------------------------- cuenta
let sondeoCuenta = null;

function pintarCuenta(d) {
  S.cuenta = d || { estado: "fuera" };
  const estado = S.cuenta.estado || "fuera";
  const perfil = S.cuenta.perfil || {};
  const nodo = $("cuenta-estado");
  const boton = $("cuenta-entrar");
  const codigo = $("cuenta-codigo");
  const modo = $("cuenta-modo");

  modo.disabled = estado !== "listo";
  modo.value = S.ajustes.cuenta === "microsoft" ? "microsoft" : "offline";

  if (estado === "listo" && perfil.nombre) {
    nodo.textContent = `conectada como ${perfil.nombre}`;
    boton.textContent = "Salir";
    codigo.classList.add("oculto");
  } else if (estado === "esperando") {
    nodo.textContent = "esperando confirmación…";
    boton.textContent = "Cancelar";
    codigo.classList.remove("oculto");
    codigo.textContent = `código ${S.cuenta.codigo || "…"} · pega en ${S.cuenta.url || "microsoft.com/link"}`;
  } else if (estado === "error") {
    nodo.textContent = S.cuenta.motivo || "no se pudo entrar";
    boton.textContent = "Reintentar";
    codigo.classList.add("oculto");
  } else {
    nodo.textContent = S.cuenta.configurada === false
      ? "falta el id de aplicación de Microsoft"
      : "sin cuenta conectada";
    boton.textContent = "Entrar";
    codigo.classList.add("oculto");
  }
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
      if (paso % 6 === 5) aviso(`bajando Java ${mayor} · ${Math.round((paso + 1) * 1.5)} s`);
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

    if (proc.corriendo) {
      S.jugando = true;
      pintarBoton("jugando · salir", "corriendo");
      aviso(`PID ${proc.pid}`);
      return;
    }
    S.jugando = false;

    if (!fase) { pintarBoton("jugar", null); return; }

    const mapa = {
      preparando: ["preparando", "ocupado"],
      descargando: ["descargando", "ocupado"],
      arrancando: ["arrancando", "ocupado"],
      "falta-java": ["falta java", null],
      jugando: ["jugando · salir", "corriendo"],
    };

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
      pararSondeo();
      return;
    }

    S.faltaJava = null;

    const [texto, modo] = mapa[fase.fase] || ["jugar", null];
    pintarBoton(texto, modo);
    aviso(fase.detalle || "");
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
  S.activa = S.instancias.find((i) => S.activa && i.id === S.activa.id) || S.instancias[0] || null;
  pintarRail();
}

// ------------------------------------------------------------------ ajustes
async function guardarAjustes() {
  if (!S.activa) return;
  try {
    const d = await enviar("/api/instancias/ajustar", {
      id: S.activa.id,
      nombre: $("ajuste-nombre").value,
      version: $("ajuste-version").value,
      ram: Number($("ajuste-ram").value),
    });
    S.activa = d.instancia;
    S.instancias = S.instancias.map((i) => (i.id === d.instancia.id ? d.instancia : i));
    pintarRail(); pintarHero();
    aviso("guardado");
    await cargarMundos();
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
    $("gpu-pista").textContent = d.resumen || "no se detectaron gráficas";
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

// Mide el brillo del fondo y marca body.fondo-oscuro: los paneles de vidrio
// necesitan más leche encima cuando la imagen de atrás es oscura.
function medirFondo(origen) {
  try {
    const lienzo = document.createElement("canvas");
    lienzo.width = lienzo.height = 32;
    const ctx = lienzo.getContext("2d", { willReadFrequently: true });
    if (!ctx) return;
    ctx.drawImage(origen(), 0, 0, 32, 32);
    let suma = 0;
    const datos = ctx.getImageData(0, 0, 32, 32).data;
    for (let i = 0; i < datos.length; i += 4) {
      suma += 0.2126 * datos[i] + 0.7152 * datos[i + 1] + 0.0722 * datos[i + 2];
    }
    const brillo = suma / (datos.length / 4);
    document.body.classList.toggle("fondo-oscuro", brillo < 135);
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

// ------------------------------------------------------------------ paneles
function pintarPestillos() {
  const rail = document.body.classList.contains("rail-oculta");
  const panel = document.body.classList.contains("panel-oculto");
  const a = $("pestillo-rail");
  const b = $("pestillo-panel");
  if (a) {
    a.textContent = rail ? "›" : "‹";
    a.title = rail ? "Mostrar instancias" : "Ocultar instancias";
    a.setAttribute("aria-expanded", String(!rail));
  }
  if (b) {
    b.textContent = panel ? "‹" : "›";
    b.title = panel ? "Mostrar panel" : "Ocultar panel";
    b.setAttribute("aria-expanded", String(!panel));
  }
}

function alternarPanel(que) {
  const clase = que === "rail" ? "rail-oculta" : "panel-oculto";
  const oculto = document.body.classList.toggle(clase);
  try {
    localStorage.setItem(que === "rail" ? "fc-rail" : "fc-panel", oculto ? "0" : "1");
  } catch { /* perfil sin almacenamiento: solo dura la sesión */ }
  pintarPestillos();
}

function aplicarPaneles() {
  let rail = false;
  let panel = false;
  try {
    rail = localStorage.getItem("fc-rail") === "0";
    panel = localStorage.getItem("fc-panel") === "0";
  } catch { /* nada guardado */ }
  document.body.classList.toggle("rail-oculta", rail);
  document.body.classList.toggle("panel-oculto", panel);
  pintarPestillos();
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
      : "todavía no hay registro · jugá y volvé a mirar";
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
  if (!S.activa) return;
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
    if (S.activa && $("vista-registro").classList.contains("activa")) cargarLog(true);
  }, 3000);
}

// ------------------------------------------------------------------ modal
function abrirModal() {
  $("modal-nueva").hidden = false;
  $("nueva-nombre").value = "";
  $("nueva-buscar").value = "";
  S.elegida = null;
  $("nueva-crear").disabled = true;
  cargarVersiones();
  setTimeout(() => $("nueva-nombre").focus(), 50);
}

async function cargarVersiones() {
  const buscar = $("nueva-buscar").value.trim();
  try {
    const d = await pedir(`/api/versiones?tipo=${S.tipo}&buscar=${encodeURIComponent(buscar)}`);
    S.versiones = (d.versiones || []).slice(0, 120);
  } catch { S.versiones = []; }
  pintarVersiones();
}

function pintarVersiones() {
  const caja = $("lista-versiones");
  caja.innerHTML = "";
  S.versiones.forEach((v) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = `version${S.elegida === v.id ? " elegida" : ""}`;
    b.innerHTML = `<span class="version-id">${esc(v.id)}</span>
      <span class="version-meta">${v.fecha} · Java ${v.java}</span>`;
    b.addEventListener("click", () => {
      S.elegida = v.id;
      pintarVersiones();
      $("nueva-java").textContent = `Java ${v.java}`;
      $("nueva-crear").disabled = false;
      if (!$("nueva-nombre").value) $("nueva-nombre").value = `Minecraft ${v.id}`;
    });
    caja.appendChild(b);
  });
}

async function crearInstancia() {
  if (!S.elegida) return;
  try {
    const d = await enviar("/api/instancias/crear", {
      nombre: $("nueva-nombre").value || `Minecraft ${S.elegida}`,
      version: S.elegida,
    });
    $("modal-nueva").hidden = true;
    await recargarInstancias();
    await seleccionar(d.instancia.id);
  } catch (e) { aviso(String(e.message), true); }
}

function esc(texto) {
  return String(texto ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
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

  $("nueva").addEventListener("click", abrirModal);
  $("modal-cerrar").addEventListener("click", () => { $("modal-nueva").hidden = true; });
  $("modal-nueva").addEventListener("click", (e) => {
    if (e.target === $("modal-nueva")) $("modal-nueva").hidden = true;
  });
  $("nueva-crear").addEventListener("click", crearInstancia);
  $("nueva-tipo").addEventListener("click", () => {
    S.tipo = S.tipo === "release" ? "snapshot" : "release";
    $("nueva-tipo").textContent = S.tipo === "release" ? "Solo estables" : "Con snapshots";
    cargarVersiones();
  });

  let espera;
  $("nueva-buscar").addEventListener("input", () => {
    clearTimeout(espera);
    espera = setTimeout(cargarVersiones, 250);
  });
  $("buscar").addEventListener("input", (e) => {
    S.filtro = e.target.value;
    pintarRail();
  });

  document.querySelectorAll(".pestana").forEach((p) => {
    p.addEventListener("click", () => {
      document.querySelectorAll(".pestana").forEach((x) => x.classList.remove("activa"));
      document.querySelectorAll(".vista").forEach((v) => v.classList.remove("activa"));
      p.classList.add("activa");
      $(`vista-${p.dataset.panel}`).classList.add("activa");
      if (p.dataset.panel === "ajustes" && S.activa) cargarGpu();
      if (p.dataset.panel === "registro") {
        if (S.activa) cargarLog();
        arrancarRelojLog();
      } else {
        pararRelojLog();
      }
    });
  });

  $("ajuste-ram").addEventListener("input", (e) => {
    $("ram-valor").textContent = `${(e.target.value / 1024).toFixed(1)} GB`;
  });
  $("ajuste-guardar").addEventListener("click", guardarAjustes);
  $("pestillo-rail").addEventListener("click", () => alternarPanel("rail"));
  $("pestillo-panel").addEventListener("click", () => alternarPanel("panel"));
  $("fondo-elegir").addEventListener("click", elegirFondo);
  $("fondo-quitar").addEventListener("click", quitarFondo);
  $("ajuste-shaders").addEventListener("change", alternarShaders);
  $("ajuste-gpu").addEventListener("change", guardarGpu);
  $("gpu-detectar").addEventListener("click", () => cargarGpu(true));
  $("log-refrescar").addEventListener("click", () => cargarLog());
  $("log-fuente").addEventListener("change", () => cargarLog());
  $("log-filtro").addEventListener("input", pintarLog);
  $("log-auto").addEventListener("change", arrancarRelojLog);
  $("mods-instalar").addEventListener("click", instalarPaquete);
  $("mods-carpeta").addEventListener("click", async () => {
    if (!S.activa) return;
    try {
      await enviar("/api/abrir", { instancia: S.activa.id, que: "mods" });
    } catch (e) { aviso(String(e.message), true); }
  });
  $("cuenta-entrar").addEventListener("click", async () => {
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
  });
  $("cuenta-modo").addEventListener("change", async () => {
    try {
      const d = await enviar("/api/ajustes", { cuenta: $("cuenta-modo").value });
      S.ajustes = d.ajustes;
    } catch (e) { aviso(String(e.message), true); }
  });
  $("ajuste-version-buscar").addEventListener("click", async () => {
    const version = $("ajuste-version").value.trim();
    if (!version) return;
    try {
      const d = await pedir(`/api/versiones?buscar=${encodeURIComponent(version)}`);
      const exacta = (d.versiones || []).find((v) => v.id === version);
      aviso(exacta ? `versión válida · Java ${exacta.java}` : "esa versión no existe", !exacta);
    } catch (e) { aviso(String(e.message), true); }
  });
  $("ajuste-borrar").addEventListener("click", async () => {
    if (!S.activa || !confirm(`¿Eliminar "${S.activa.nombre}"? La carpeta va a la papelera.`)) return;
    try {
      await enviar("/api/instancias/borrar", { id: S.activa.id });
      S.activa = null;
      await recargarInstancias();
      if (S.instancias.length) await seleccionar(S.instancias[0].id);
      else { $("hero-titulo").textContent = "—"; aviso("crea una instancia para empezar"); }
    } catch (e) { aviso(String(e.message), true); }
  });

  document.querySelectorAll("[data-accion]").forEach((b) => {
    b.addEventListener("click", async () => {
      if (!S.activa) return;
      const que = b.dataset.accion;
      try {
        if (que === "abrir-juego") await enviar("/api/abrir", { instancia: S.activa.id, que: "juego" });
        if (que === "abrir-mundos") await enviar("/api/abrir", { instancia: S.activa.id, que: "mundos" });
        if (que === "editar") document.querySelector('[data-panel="ajustes"]').click();
      } catch (e) { aviso(String(e.message), true); }
    });
  });

  $("servidor-nuevo").addEventListener("click", () => $("form-servidor").classList.toggle("oculto"));
  $("form-servidor").addEventListener("submit", async (e) => {
    e.preventDefault();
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
      await jugarMenu();
    } catch (e) { aviso(String(e.message), true); }
  });

  const nombre = $("jugador-nombre");
  nombre.addEventListener("change", async () => {
    try {
      const d = await enviar("/api/ajustes", { jugador: nombre.value });
      S.ajustes = d.ajustes;
      nombre.value = d.ajustes.jugador;
    } catch (e) { aviso(String(e.message), true); }
  });

  document.addEventListener("keydown", (e) => {
    if (e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) {
      if (e.key !== "Escape") return;
    }
    if (e.key === "[") { alternarPanel("rail"); e.preventDefault(); return; }
    if (e.key === "]") { alternarPanel("panel"); e.preventDefault(); return; }
    if (e.key === "Escape") {
      if ($("jugar-caja").classList.contains("abierto")) cerrarMenuJugar();
      else if (!$("modal-nueva").hidden) $("modal-nueva").hidden = true;
      else window.close();
    }
    if (e.key === "Enter" && !(e.target instanceof HTMLButtonElement)
        && !$("jugar").disabled) jugarMenu();
  });
}

// ------------------------------------------------------------------ inicio
async function iniciar() {
  sembrarTinta();
  aplicarPaneles();
  conectarEventos();
  try {
    const d = await pedir("/api/inicio");
    S.instancias = d.instancias || [];
    S.ajustes = d.ajustes || {};
    S.java = d.java || [];
    $("jugador-nombre").value = S.ajustes.jugador || "Jugador";
    pintarCuenta(d.cuenta || { estado: "fuera" });
    pintarFondo(d.fondo || null);
    aplicarFondo(d.fondo || null);
    if (S.cuenta.estado === "esperando") esperarCuenta();
    pintarRail();
    const inicial = S.instancias.find((i) => i.id === S.ajustes.ultima) || S.instancias[0];
    if (inicial) await seleccionar(inicial.id);
    else abrirModal();
    setInterval(() => { if (S.activa) mirarSalud(); }, 45000);
  } catch (e) {
    aviso("sin conexión con el motor", true);
    console.error(e);
  }
}

iniciar();
