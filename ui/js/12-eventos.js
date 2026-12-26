// Vespera - conexion de eventos de la interfaz.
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
  cajaJugar.addEventListener("pointerdown", (e) => {
    if (e.pointerType !== "mouse" && e.target.closest("#jugar-flecha")) abrirMenuJugar();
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

  document.querySelectorAll(".sb-item[data-vista]").forEach((b) => {
    b.addEventListener("click", () => alternarDrawer(b.dataset.vista));
  });

  $("nueva").addEventListener("click", () => abrirWizard("nueva"));
  if ($("nueva-inicio")) $("nueva-inicio").addEventListener("click", () => abrirWizard("nueva"));
  $("buscar").addEventListener("input", (e) => {
    S.filtro = e.target.value;
    pintarRail();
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
      cerrarDrawer();
      await jugarMenu();
    } catch (e) { aviso(String(e.message), true); }
  });

  $("servidor-nuevo").addEventListener("click", () => $("form-servidor").classList.toggle("oculto"));
  $("form-servidor").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!S.activa) return;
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

  if ($("form-mods")) $("form-mods").addEventListener("submit", buscarMods);
  $("mods-carpeta").addEventListener("click", async () => {
    if (!S.activa) return;
    try {
      await enviar("/api/abrir", { instancia: S.activa.id, que: "mods" });
    } catch (e) { aviso(String(e.message), true); }
  });

  $("log-refrescar").addEventListener("click", () => cargarLog());
  $("log-fuente").addEventListener("change", () => cargarLog());
  $("log-filtro").addEventListener("input", pintarLog);
  $("log-auto").addEventListener("change", arrancarRelojLog);

  $("global-guardar").addEventListener("click", guardarAjustesGlobales);
  $("ajuste-modo-guardar").addEventListener("click", guardarModoInterfaz);
  $("ajuste-cristal").addEventListener("change", (e) => aplicarCristal(e.target.checked));
  $("shader-importar").addEventListener("click", () => $("archivo-shader").click());
  $("archivo-shader").addEventListener("change", async (e) => {
    const archivo = e.target.files && e.target.files[0];
    if (!archivo || !S.activa) return;
    const boton = $("shader-importar");
    boton.disabled = true;
    boton.textContent = "Importando…";
    try {
      aviso("importando shader…");
      const r = await fetch(
        `/api/shaders/importar?instancia=${encodeURIComponent(S.activa.id)}&nombre=${encodeURIComponent(archivo.name)}`,
        { method: "POST", headers: { "Content-Type": "application/zip" }, body: archivo },
      );
      const d = await r.json().catch(() => ({}));
      if (!r.ok || d.ok === false) throw new Error(d.motivo || `HTTP ${r.status}`);
      const estado = { ...S.activa, shaders: Boolean(d.activado) };
      S.activa = estado;
      S.instancias = S.instancias.map((i) => (i.id === estado.id ? estado : i));
      $("ajuste-shaders").checked = Boolean(d.activado);
      $("shaders-estado").textContent = d.activado ? "activados" : "apagados";
      $("shaders-pista").textContent = d.pack ? `shader activo · ${d.pack}` : "shader importado";
      aviso(`shader importado: ${d.pack || archivo.name}`);
    } catch (err) {
      aviso(String(err.message).toUpperCase(), true);
    } finally {
      boton.disabled = false;
      boton.textContent = "Importar shader (.zip)";
      e.target.value = "";
    }
  });
  $("reabrir-asistente").addEventListener("click", () => {
    cerrarDrawer();
    abrirWizard("primera");
  });
  $("probar-usuario-nuevo").addEventListener("click", async () => {
    try {
      const d = await enviar("/api/ajustes", { configurado: false });
      S.ajustes = d.ajustes || S.ajustes;
      S.configurado = false;
      cerrarDrawer();
      abrirWizard("primera");
    } catch (e) { aviso(String(e.message), true); }
  });

  $("fondo-elegir").addEventListener("click", elegirFondo);
  $("fondo-quitar").addEventListener("click", quitarFondo);
  $("fondo-oscuro-mando").addEventListener("input", (e) => {
    aplicarOscuridadFondo(e.target.value);
    clearTimeout(esperaOscuridad);
    esperaOscuridad = setTimeout(guardarOscuridadFondo, 350);
  });
  $("fondo-oscuro-mando").addEventListener("change", guardarOscuridadFondo);

  $("ajuste-ram").addEventListener("input", (e) => {
    $("ram-valor").textContent = `${(e.target.value / 1024).toFixed(1)} GB`;
  });
  $("ajuste-guardar").addEventListener("click", guardarAjustes);
  $("ajuste-borrar").addEventListener("click", borrarInstancia);
  if ($("ajuste-duplicar")) $("ajuste-duplicar").addEventListener("click", duplicarInstancia);
  if ($("ajuste-exportar")) $("ajuste-exportar").addEventListener("click", exportarInstancia);
  if ($("crash-log")) $("crash-log").addEventListener("click", () => mostrarDrawer("registro"));
  if ($("pack-importar")) $("pack-importar").addEventListener("click", () => $("archivo-pack").click());
  if ($("archivo-pack")) $("archivo-pack").addEventListener("change", importarPack);
  if ($("pack-confirmar")) $("pack-confirmar").addEventListener("click", confirmarPackZip);
  if ($("pack-mc")) $("pack-mc").addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); confirmarPackZip(); }
  });
  $("ajuste-shaders").addEventListener("change", alternarShaders);
  $("ajuste-gpu").addEventListener("change", guardarGpu);
  $("gpu-detectar").addEventListener("click", () => cargarGpu(true));
  $("ajuste-version-buscar").addEventListener("click", validarVersionAjuste);
  $("ajuste-cargador").addEventListener("click", reinstalarCargador);

  $("cuenta-entrar").addEventListener("click", alternarCuenta);
  $("wz-cuenta-entrar").addEventListener("click", alternarCuenta);
  $("cuenta-modo").addEventListener("change", (e) => cambiarCuentaModo(e.target.value));
  $("wz-cuenta-modo").addEventListener("change", (e) => cambiarCuentaModo(e.target.value));

  const nombreJugador = $("jugador-nombre");
  nombreJugador.addEventListener("input", () => pintarAvatarJugador(nombreJugador.value));
  nombreJugador.addEventListener("change", async () => {
    try {
      const d = await enviar("/api/ajustes", { jugador: nombreJugador.value });
      S.ajustes = d.ajustes;
      nombreJugador.value = d.ajustes.jugador;
      pintarAvatarJugador(d.ajustes.jugador);
    } catch (e) { aviso(String(e.message), true); }
  });

  // asistente
  $("wizard-atras").addEventListener("click", wzAtras);
  $("wizard-siguiente").addEventListener("click", wzSiguiente);
  $("wizard-cerrar").addEventListener("click", wzCancelar);
  document.querySelectorAll("#wz-modos .wz-opcion").forEach((b) => {
    b.addEventListener("click", () => {
      if (W.ocupado) return;
      W.d.modo = b.dataset.wmodo === "experto" ? "experto" : "guiado";
      document.querySelectorAll("#wz-modos .wz-opcion").forEach((x) => {
        x.classList.toggle("elegida", x === b);
      });
      $("wizard").classList.toggle("modo-experto", W.d.modo === "experto");
    });
  });
  $("wz-jugador").addEventListener("input", wzActualizarPie);
  $("wz-nombre").addEventListener("input", wzActualizarPie);
  $("wz-ram").addEventListener("input", (e) => {
    $("wz-ram-valor").textContent = `${(e.target.value / 1024).toFixed(1)} GB`;
  });
  let esperaVersiones;
  $("wz-version-buscar").addEventListener("input", () => {
    clearTimeout(esperaVersiones);
    esperaVersiones = setTimeout(cargarVersiones, 250);
  });
  $("wz-version-tipo").addEventListener("click", () => {
    S.tipo = S.tipo === "release" ? "snapshot" : "release";
    $("wz-version-tipo").textContent = S.tipo === "release" ? "Solo estables" : "Con snapshots";
    cargarVersiones();
  });
  document.querySelectorAll("#wz-java-botones button").forEach((b) => {
    b.addEventListener("click", () => bajarJavaWizard(Number(b.dataset.java)));
  });
  $("wz-java-refrescar").addEventListener("click", () => {
    W.javaListo = false;
    refrescarJavaWizard();
  });

  document.querySelectorAll("[data-accion]").forEach((b) => {
    b.addEventListener("click", async () => {
      const que = b.dataset.accion;
      if (que === "ver-mundos") { mostrarDrawer("mundos"); return; }
      if (que === "ver-ajustes") { mostrarDrawer("ajustes"); return; }
      if (!S.activa) return;
      try {
        if (que === "abrir-juego") await enviar("/api/abrir", { instancia: S.activa.id, que: "juego" });
        if (que === "abrir-mundos") await enviar("/api/abrir", { instancia: S.activa.id, que: "mundos" });
      } catch (e) { aviso(String(e.message), true); }
    });
  });

  conectarMusica();
  if (typeof conectarActualizador === "function") conectarActualizador();

  document.addEventListener("keydown", (e) => {
    const enCampo = e.target instanceof Element
      && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName);
    if (e.key === "Escape") {
      if ($("jugar-caja").classList.contains("abierto")) cerrarMenuJugar();
      else if (W.abierto) wzCancelar();
      else if (S.drawer) cerrarDrawer();
      return;
    }
    if (enCampo) return;
    if (e.key === "Enter" && !(e.target instanceof HTMLButtonElement)
        && !W.abierto && !S.drawer && !$("jugar").disabled) {
      e.preventDefault();
      jugarMenu();
    }
  });
}
