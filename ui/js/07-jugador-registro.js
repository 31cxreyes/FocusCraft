// Vespera - avatar del jugador y registro del juego.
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
