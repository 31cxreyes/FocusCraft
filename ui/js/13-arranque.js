// Vespera - arranque inicial.
// ------------------------------------------------------------------ inicio
async function iniciar() {
  sembrarTinta();
  conectarEventos();
  pintarRail();
  pintarHero();
  try {
    const d = await pedir("/api/inicio");
    S.instancias = d.instancias || [];
    S.ajustes = d.ajustes || {};
    S.java = d.java || [];
    S.configurado = d.configurado !== false;
    S.modo = d.modo || S.ajustes.modo || "guiado";
    S.dev = Boolean(d.dev);
    S.version = d.version_launcher || "";
    S.actualizacion = d.actualizacion || null;
    if (typeof AZ !== "undefined" && !AZ.datos) AZ.datos = S.actualizacion;
    if (typeof pintarActualizador === "function") pintarActualizador();
    document.body.classList.toggle("dev", S.dev);
    $("jugador-nombre").value = S.ajustes.jugador || "Jugador";
    pintarAvatarJugador(S.ajustes.jugador);
    pintarCuenta(d.cuenta || { estado: "fuera" });
    pintarFondo(d.fondo || null);
    aplicarFondo(d.fondo || null);
    aplicarOscuridadFondo(S.ajustes.oscurecer_fondo || 0);
    pintarAjustesGlobales();
    aplicarModoInterfaz();
    if (S.cuenta.estado === "esperando") esperarCuenta();
    cargarListasMusica();
    pintarRail();

    if (!S.instancias.length) {
      pintarHero();
      abrirWizard("primera");
    } else {
      const inicial = S.instancias.find((i) => i.id === S.ajustes.ultima) || S.instancias[0];
      await seleccionar(inicial.id);
    }
    mostrarDrawer("inicio");
  } catch (e) {
    aviso("sin conexión con el motor", true);
    console.error(e);
  }
}

iniciar();
