// Vespera - mundos, mods y busqueda en Modrinth.
// ------------------------------------------------------------------ mundos
async function entrarMundo(m) {
  if (!S.activa) return;
  try {
    await enviar("/api/instancias/ajustar", {
      id: S.activa.id, destino: { tipo: "mundo", valor: m.carpeta },
    });
    await recargarInstancias();
    cerrarDrawer();
    await jugar();
  } catch (e) { aviso(String(e.message), true); }
}

function pintarMundos() {
  const caja = $("lista-mundos");
  caja.innerHTML = "";
  $("mundos-cuenta").textContent = `${S.mundos.length} mundo${S.mundos.length === 1 ? "" : "s"}`;

  if (!S.activa) {
    const p = document.createElement("p");
    p.className = "pista";
    p.textContent = "elegí una instancia para ver sus mundos.";
    caja.appendChild(p);
    return;
  }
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
      <div class="tarjeta-meta">${esc(m.version || "sin versión")} · ${esc(m.peso_mb)} MB${m.jugado ? " · " + esc(m.jugado) : ""}${m.modo ? " · " + esc(m.modo) : ""}</div>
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

async function cargarMods() {
  if (!S.activa) { S.mods = []; pintarMods(); return; }
  try {
    const d = await pedir(`/api/mods?instancia=${encodeURIComponent(S.activa.id)}`);
    S.mods = d.mods || [];
    const fase = d.fase || {};
    if (fase.fase === "instalando") $("mods-estado").textContent = `instalando · ${fase.detalle || ""}`;
    else if (fase.fase === "error") $("mods-estado").textContent = fase.detalle || "falló";
  } catch { S.mods = []; }
  pintarMods();
}

function pintarMods() {
  const caja = $("lista-mods");
  const estado = $("mods-estado");
  if (!caja) return;
  caja.innerHTML = "";
  if (!S.activa) {
    $("mods-cuenta").textContent = "Mods";
    estado.textContent = "elegí una instancia para ver sus mods.";
    return;
  }
  const cargador = String(S.activa.cargador || "vanilla").toLowerCase();
  $("mods-cuenta").textContent = `${S.mods.length} mods`;
  if (cargador === "vanilla") {
    estado.textContent = "esta instancia es Vanilla. Creá una con Fabric, Forge, NeoForge o Quilt para usar mods.";
  } else if (!estado.textContent || estado.textContent.startsWith("esta instancia")) {
    estado.textContent = `${S.activa.mc || S.activa.version} · ${NOMBRE_CARGADOR[cargador] || cargador} · búsqueda filtrada por versión y cargador`;
  }
  if (!S.mods.length) {
    const p = document.createElement("p");
    p.className = "pista";
    p.textContent = "todavía no hay mods en esta instancia.";
    caja.appendChild(p);
  }
  S.mods.forEach((m) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(m.titulo)}${m.activo ? "" : " · apagado"}</div>
        <div class="tarjeta-meta">${esc(m.archivo)}${m.version ? " · " + esc(m.version) : ""}</div>
      </div>
      <div class="tarjeta-acciones">
        <button data-a="toggle">${m.activo ? "Apagar" : "Prender"}</button>
        <button data-a="quitar" class="peligro">Quitar</button>
      </div>`;
    t.querySelector("[data-a=toggle]").addEventListener("click", async () => {
      try {
        await enviar("/api/mods/activar", { instancia: S.activa.id, archivo: m.archivo, activo: !m.activo });
        await cargarMods();
      } catch (e) { aviso(String(e.message), true); }
    });
    t.querySelector("[data-a=quitar]").addEventListener("click", async () => {
      if (!confirm(`¿Quitar ${m.titulo}?`)) return;
      try {
        await enviar("/api/mods/quitar", { instancia: S.activa.id, archivo: m.archivo });
        await cargarMods();
      } catch (e) { aviso(String(e.message), true); }
    });
    caja.appendChild(t);
  });
  pintarBusquedaMods();
}

function pintarBusquedaMods() {
  const caja = $("lista-mods-busqueda");
  if (!caja) return;
  caja.innerHTML = "";
  (S.busquedaMods || []).forEach((m) => {
    const t = document.createElement("div");
    t.className = "tarjeta";
    t.innerHTML = `
      <div>
        <div class="tarjeta-nombre">${esc(m.titulo)}</div>
        <div class="tarjeta-meta">${esc(m.autor || "")} · ${esc(m.descargas || 0)} descargas</div>
        <div class="pista">${esc(m.descripcion || "")}</div>
      </div>
      <div class="tarjeta-acciones"><button data-a="instalar">Instalar</button></div>`;
    t.querySelector("button").addEventListener("click", () => instalarMod(m.slug || m.id));
    caja.appendChild(t);
  });
}

async function buscarMods(evento) {
  if (evento) evento.preventDefault();
  if (!S.activa) return;
  const q = ($("mods-q") && $("mods-q").value) || "";
  try {
    const d = await pedir(`/api/mods/buscar?instancia=${encodeURIComponent(S.activa.id)}&q=${encodeURIComponent(q)}`);
    S.busquedaMods = d.resultados || [];
    pintarBusquedaMods();
    if (!S.busquedaMods.length) aviso("sin resultados en Modrinth para esta versión y cargador");
  } catch (e) { aviso(String(e.message), true); }
}

async function instalarMod(slug) {
  if (!S.activa || !slug) return;
  try {
    await enviar("/api/mods/instalar", { instancia: S.activa.id, slug });
    aviso(`instalando ${slug} y sus dependencias`);
    pintarEstadoTira({ fase: "descargando", detalle: slug });
    for (let paso = 0; paso < 180; paso += 1) {
      await new Promise((listo) => setTimeout(listo, 1000));
      const d = await pedir(`/api/mods?instancia=${encodeURIComponent(S.activa.id)}`);
      const fase = d.fase || {};
      if (fase.fase === "instalando") {
        $("mods-estado").textContent = fase.detalle || "instalando";
        pintarEstadoTira(fase);
      }
      if (fase.fase === "listo") {
        aviso(`listo · ${fase.detalle || slug}`);
        await cargarMods();
        pintarEstadoTira();
        return;
      }
      if (fase.fase === "error") {
        aviso(String(fase.detalle), true);
        pintarEstadoTira();
        return;
      }
    }
    aviso("la instalación tarda demasiado", true);
  } catch (e) { aviso(String(e.message), true); }
}
