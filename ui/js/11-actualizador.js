// Vespera - actualizador: consulta GitHub y descarga el instalador verificado.
const AZ = {
  datos: null,
  cargando: false,
  descargando: false,
  autoHecho: false,
  descarga: null,
  error: "",
  notasVisibles: false,
};

function mbActualizador(bytes) {
  const n = Number(bytes) || 0;
  if (n <= 0) return "";
  if (n < 1024 * 1024) return `${Math.max(1, Math.round(n / 1024))} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

function textoEstadoActualizador() {
  const actual = S.version || "0.1.0";
  if (AZ.cargando) return "consultando GitHub…";
  if (AZ.error) return `Vespera ${actual} · ${AZ.error}`;
  const d = AZ.datos;
  if (!d) return `Vespera ${actual} · actualizaciones sin comprobar`;
  if (d.disponible) {
    const peso = d.instalador && d.instalador.tamano
      ? ` · instalador ${mbActualizador(d.instalador.tamano)}` : "";
    return `Nueva versión ${d.ultima} disponible · tenés ${actual}${peso}`;
  }
  if (!d.comprobado) return `Vespera ${actual} · ${d.motivo || "sin comprobar"}`;
  if (d.ultima && /ya tienes/.test(d.motivo || "")) {
    return `Vespera ${actual} está al día · último release ${d.ultima}`;
  }
  return `Vespera ${actual} · ${d.motivo || "sin actualizaciones"}`;
}

function pintarNotasCambios(caja, d) {
  caja.textContent = "";
  const titulo = document.createElement("b");
  titulo.textContent = `Cambios de Vespera ${d.ultima || ""}`.trim();
  caja.appendChild(titulo);
  let lista = null;
  const cerrarLista = () => { lista = null; };
  const agregarParrafo = (texto) => {
    const p = document.createElement("p");
    p.textContent = texto;
    caja.appendChild(p);
  };
  for (const cruda of String(d.notas || "").split("\n")) {
    const linea = cruda.trim();
    if (!linea) { cerrarLista(); continue; }
    const encabezado = linea.match(/^#{1,6}\s+(.*)$/);
    if (encabezado) {
      cerrarLista();
      const h = document.createElement("h4");
      h.textContent = encabezado[1].replace(/\*\*?/g, "");
      caja.appendChild(h);
      continue;
    }
    const vineta = linea.match(/^[-*]\s+(.*)$/);
    if (vineta) {
      if (!lista) {
        lista = document.createElement("ul");
        caja.appendChild(lista);
      }
      const li = document.createElement("li");
      li.textContent = vineta[1].replace(/\*\*?/g, "");
      lista.appendChild(li);
      continue;
    }
    cerrarLista();
    agregarParrafo(linea.replace(/\*\*?/g, ""));
  }
}

function pintarActualizador() {
  const estado = $("actualizador-estado");
  if (!estado) return;
  const d = AZ.datos;
  const actual = S.version || "0.1.0";
  estado.textContent = textoEstadoActualizador();
  estado.classList.toggle("mal", Boolean(AZ.error));

  const buscar = $("actualizador-buscar");
  buscar.disabled = AZ.cargando || AZ.descargando;
  buscar.textContent = AZ.cargando ? "Buscando…" : "Buscar actualización";

  const descargar = $("actualizador-descargar");
  const puede = Boolean(d && d.disponible && d.verificable && d.instalador);
  descargar.classList.toggle("oculto", !puede);
  descargar.disabled = AZ.descargando;
  const peso = puede ? mbActualizador(d.instalador.tamano) : "";
  descargar.textContent = AZ.descargando
    ? "Descargando…"
    : `Descargar instalador${peso ? ` (${peso})` : ""}`;
  descargar.title = puede && d.instalador.sha256
    ? `SHA-256 ${d.instalador.sha256}` : "";

  const notasBtn = $("actualizador-notas-toggle");
  const tieneNotas = Boolean(d && d.disponible && d.notas);
  notasBtn.classList.toggle("oculto", !tieneNotas);
  notasBtn.textContent = AZ.notasVisibles ? "Ocultar cambios" : "Ver cambios";
  notasBtn.disabled = !tieneNotas;

  const cajaNotas = $("actualizador-notas");
  const mostrarNotas = tieneNotas && AZ.notasVisibles;
  cajaNotas.classList.toggle("oculto", !mostrarNotas);
  if (mostrarNotas) pintarNotasCambios(cajaNotas, d);

  const pie = $("actualizador-pie");
  let pieTexto = "";
  if (AZ.descarga) {
    pieTexto = `Instalador verificado en datos/actualizaciones/${AZ.descarga.archivo}`
      + ` · ${mbActualizador(AZ.descarga.bytes)} · SHA-256 ${AZ.descarga.sha256.slice(0, 16)}…`;
  } else if (d && d.disponible && !d.verificable) {
    pieTexto = "Este release no publica SHA-256 del instalador; no se descarga a ciegas.";
  } else if (d && d.disponible && d.publicado) {
    pieTexto = `publicado ${String(d.publicado).slice(0, 10)} · ${actual} → ${d.ultima}`;
  }
  pie.textContent = pieTexto;
  pie.classList.toggle("oculto", !pieTexto);
}

async function comprobarActualizacion(forzar = true) {
  if (AZ.cargando || AZ.descargando) return;
  AZ.cargando = true;
  AZ.error = "";
  pintarActualizador();
  try {
    const ruta = forzar ? "/api/actualizacion?forzar=1" : "/api/actualizacion";
    AZ.datos = await pedir(ruta);
    AZ.notasVisibles = false;
  } catch (e) {
    AZ.error = String(e.message || e);
    AZ.datos = null;
  } finally {
    AZ.cargando = false;
    pintarActualizador();
  }
}

async function descargarActualizacion() {
  const d = AZ.datos;
  if (AZ.descargando || AZ.cargando || !d || !d.disponible || !d.verificable) return;
  AZ.descargando = true;
  AZ.error = "";
  AZ.descarga = null;
  pintarActualizador();
  try {
    AZ.descarga = await enviar("/api/actualizacion/descargar", {});
    AZ.notasVisibles = false;
    aviso(`instalador ${AZ.descarga.archivo} descargado y verificado`);
  } catch (e) {
    AZ.error = String(e.message || e);
    aviso(AZ.error, true);
  } finally {
    AZ.descargando = false;
    pintarActualizador();
  }
}

function alternarNotasActualizacion() {
  const d = AZ.datos;
  if (!d || !d.disponible || !d.notas) return;
  AZ.notasVisibles = !AZ.notasVisibles;
  pintarActualizador();
}

function actualizadorAlAbrir() {
  if (!AZ.datos && S.actualizacion) AZ.datos = S.actualizacion;
  pintarActualizador();
  if (AZ.autoHecho || AZ.cargando || AZ.descargando) return;
  if (AZ.datos && AZ.datos.comprobado) return;
  AZ.autoHecho = true;
  comprobarActualizacion(false);
}

function conectarActualizador() {
  const buscar = $("actualizador-buscar");
  if (!buscar) return;
  buscar.addEventListener("click", () => {
    AZ.descarga = null;
    comprobarActualizacion(true);
  });
  $("actualizador-descargar").addEventListener("click", descargarActualizacion);
  $("actualizador-notas-toggle").addEventListener("click", alternarNotasActualizacion);
  AZ.datos = S.actualizacion || null;
  pintarActualizador();
}
