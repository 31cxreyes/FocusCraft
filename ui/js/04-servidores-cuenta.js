// Vespera - servidores directos y cuenta.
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
