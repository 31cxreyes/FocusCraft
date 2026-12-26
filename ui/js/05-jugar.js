// Vespera - boton jugar, menu directo, Java y estado del motor.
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
