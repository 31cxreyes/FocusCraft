//! Nucleo de Vespera para escritorio y telefono.
//!
//! En Windows Tauri abre una ventana sobre WebView2, arranca el backend Python
//! (`servidor.py` o `panel.py`) en un puerto libre de loopback y lo mata al
//! cerrar la ventana.
//!
//! En Android no hay Python: la app muestra la pantalla de conexion y salta al
//! servidor de la PC con la clave del telefono.
//!
//! Modos de escritorio:
//!   focuscraft-escritorio            launcher principal (1320x820)
//!   focuscraft-escritorio --panel    panel del servidor (560x720)
//!
//! Variables utiles para desarrollo o empaquetado:
//!   FOCUSCRAFT_RAIZ / VESPERA_RAIZ           carpeta con servidor.py y panel.py
//!   FOCUSCRAFT_PYTHON / VESPERA_PYTHON       ejecutable de Python a usar
//!   FOCUSCRAFT_BACKEND / VESPERA_BACKEND     ejecutable empaquetado que reemplaza al script

#[cfg(mobile)]
use tauri::{WebviewUrl, WebviewWindowBuilder};

#[cfg(desktop)]
mod escritorio {
    use std::env;
    use std::fs::OpenOptions;
    use std::io::Write;
    use std::net::{IpAddr, Ipv4Addr, SocketAddr, TcpStream};
    use std::path::PathBuf;
    use std::process::{Child, Command, Stdio};
    use std::sync::Mutex;
    use std::thread;
    use std::time::{Duration, Instant};

    use tauri::{Manager, WebviewUrl, WebviewWindowBuilder};

    const ESPERA_BACKEND: Duration = Duration::from_secs(20);
    const SONDEO: Duration = Duration::from_millis(100);

    /// Log de arranque: si el launcher se cierra solo, aca queda el motivo.
    fn ruta_log() -> PathBuf {
        let base = env::var_os("LOCALAPPDATA")
            .map(PathBuf::from)
            .unwrap_or_else(|| PathBuf::from("."));
        base.join("Vespera").join("launcher.log")
    }

    pub fn registrar(msg: &str) {
        let ruta = ruta_log();
        if let Some(carpeta) = ruta.parent() {
            let _ = std::fs::create_dir_all(carpeta);
        }
        if let Ok(mut fh) = OpenOptions::new().create(true).append(true).open(&ruta) {
            let _ = writeln!(fh, "[{}] {msg}", marca_tiempo());
        }
    }

    fn marca_tiempo() -> String {
        let ahora = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap_or_default();
        format!("{}s", ahora.as_secs())
    }

    /// Cartel nativo para que el usuario vea el fallo aunque no haya consola.
    #[cfg(windows)]
    fn aviso(titulo: &str, texto: &str) {
        use std::ffi::OsStr;
        use std::os::windows::ffi::OsStrExt;

        #[link(name = "user32")]
        extern "system" {
            fn MessageBoxW(hwnd: isize, texto: *const u16, titulo: *const u16, tipo: u32) -> i32;
        }

        let a_u16 = |s: &str| -> Vec<u16> {
            OsStr::new(s)
                .encode_wide()
                .chain(std::iter::once(0))
                .collect()
        };
        let cuerpo = a_u16(texto);
        let cabecera = a_u16(titulo);
        const MB_ICONERROR: u32 = 0x0000_0010;
        unsafe {
            MessageBoxW(0, cuerpo.as_ptr(), cabecera.as_ptr(), MB_ICONERROR);
        }
    }

    #[cfg(not(windows))]
    fn aviso(titulo: &str, texto: &str) {
        eprintln!("[{titulo}] {texto}");
    }

    /// Falla de arranque: log siempre, cartel al usuario y salida ordenada.
    pub fn reportar(fallo: &str) {
        let ruta = ruta_log();
        registrar(&format!("FALLO DE ARRANQUE: {fallo}"));
        aviso(
            "Vespera no pudo arrancar",
            &format!(
                "{fallo}\n\nDetalle completo en:\n{}",
                ruta.display()
            ),
        );
    }

    struct EstadoBackend {
        hijo: Mutex<Option<Child>>,
    }

    #[derive(Clone, Copy, Debug)]
    pub enum Modo {
        Launcher,
        Panel,
    }

    struct Ventana {
        titulo: &'static str,
        ancho: f64,
        alto: f64,
        minimo_ancho: f64,
        minimo_alto: f64,
    }

    impl Modo {
        fn desde_args() -> Self {
            if env::args().any(|a| a == "--panel") {
                Modo::Panel
            } else {
                Modo::Launcher
            }
        }

        fn etiqueta(self) -> &'static str {
            match self {
                Modo::Launcher => "principal",
                Modo::Panel => "panel",
            }
        }

        fn ventana(self) -> Ventana {
            match self {
                Modo::Launcher => Ventana {
                    titulo: "Vespera",
                    ancho: 1320.0,
                    alto: 820.0,
                    minimo_ancho: 980.0,
                    minimo_alto: 640.0,
                },
                Modo::Panel => Ventana {
                    titulo: "Nodo — Servidor",
                    ancho: 560.0,
                    alto: 720.0,
                    minimo_ancho: 480.0,
                    minimo_alto: 600.0,
                },
            }
        }
    }

    fn archivo_puerto() -> PathBuf {
        let marca = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap_or_default()
            .as_nanos();
        env::temp_dir().join(format!("focuscraft-puerto-{}-{marca}.txt", std::process::id()))
    }

    fn raiz_proyecto() -> Option<PathBuf> {
        for clave in ["VESPERA_RAIZ", "FOCUSCRAFT_RAIZ"] {
            if let Ok(valor) = env::var(clave) {
                let ruta = PathBuf::from(valor);
                if ruta.join("servidor.py").is_file() && ruta.join("panel.py").is_file() {
                    return Some(ruta);
                }
            }
        }

        let mut bases: Vec<PathBuf> = Vec::new();
        if let Ok(cwd) = env::current_dir() {
            bases.push(cwd);
        }
        if let Ok(exe) = env::current_exe() {
            if let Some(carpeta) = exe.parent() {
                bases.push(carpeta.to_path_buf());
            }
        }

        for base in bases {
            for ancestro in base.ancestors().take(8) {
                if ancestro.join("servidor.py").is_file()
                    && ancestro.join("panel.py").is_file()
                    && ancestro.join("nucleo").is_dir()
                {
                    return Some(ancestro.to_path_buf());
                }
            }
        }
        None
    }

    fn nombres_backend() -> &'static [&'static str] {
        if cfg!(windows) {
            &["vespera-backend.exe", "focuscraft-backend.exe"]
        } else {
            &["vespera-backend", "focuscraft-backend"]
        }
    }

    fn backend_empaquetado() -> Option<PathBuf> {
        for clave in ["VESPERA_BACKEND", "FOCUSCRAFT_BACKEND"] {
            if let Ok(valor) = env::var(clave) {
                let ruta = PathBuf::from(valor);
                if ruta.is_file() {
                    return Some(ruta);
                }
            }
        }
        let exe = env::current_exe().ok()?;
        let carpeta = exe.parent()?;
        let mut candidatos = vec![carpeta.to_path_buf(), carpeta.join("resources")];
        if let Some(padre) = carpeta.parent() {
            candidatos.push(padre.to_path_buf());
        }
        for base in candidatos {
            for nombre in nombres_backend() {
                let ruta = base.join(nombre);
                if ruta.is_file() {
                    return Some(ruta);
                }
            }
        }
        None
    }

    fn python_sirve(ruta: &std::path::Path) -> bool {
        let mut prueba = Command::new(ruta);
        prueba.args(["-c", "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)"]);
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            prueba.creation_flags(CREATE_NO_WINDOW);
        }
        prueba
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .map(|s| s.success())
            .unwrap_or(false)
    }

    fn python_sistema() -> PathBuf {
        for clave in ["VESPERA_PYTHON", "FOCUSCRAFT_PYTHON"] {
            if let Ok(valor) = env::var(clave) {
                return PathBuf::from(valor);
            }
        }
        if cfg!(windows) {
            // pythonw evita la consola; se prueba que sea Python 3.10 o mas nuevo.
            let mut primero: Option<PathBuf> = None;
            for nombre in ["pythonw.exe", "python.exe", "py.exe"] {
                if let Some(ruta) = buscar_en_path(nombre) {
                    if primero.is_none() {
                        primero = Some(ruta.clone());
                    }
                    if python_sirve(&ruta) {
                        return ruta;
                    }
                }
            }
            if let Some(ruta) = primero {
                return ruta;
            }
        }
        PathBuf::from("python3")
    }

    fn buscar_en_path(nombre: &str) -> Option<PathBuf> {
        let path = env::var_os("PATH")?;
        for carpeta in env::split_paths(&path) {
            let candidato = carpeta.join(nombre);
            if candidato.is_file() {
                return Some(candidato);
            }
        }
        None
    }

    fn lanzar_backend(modo: Modo, archivo_puerto: &std::path::Path) -> Result<Child, String> {
        let mut comando;
        let descripcion: String;

        if let Some(empaquetado) = backend_empaquetado() {
            comando = Command::new(&empaquetado);
            match modo {
                Modo::Launcher => {
                    comando.arg("launcher");
                }
                Modo::Panel => {
                    comando.arg("panel");
                }
            }
            comando.arg("--puerto").arg("0");
            comando.arg("--puerto-archivo").arg(archivo_puerto);
            descripcion = format!("backend empaquetado {}", empaquetado.display());
        } else {
            let raiz = raiz_proyecto().ok_or_else(|| {
                "falta vespera-backend.exe junto a Vespera.exe. Reinstala Vespera con el instalador. En desarrollo, copia la carpeta completa del proyecto o define VESPERA_RAIZ.".to_string()
            })?;
            let script = match modo {
                Modo::Launcher => raiz.join("servidor.py"),
                Modo::Panel => raiz.join("panel.py"),
            };
            let python = python_sistema();
            comando = Command::new(&python);
            comando.arg(&script).arg("--puerto").arg("0");
            comando.arg("--puerto-archivo").arg(archivo_puerto);
            if matches!(modo, Modo::Panel) {
                comando.arg("--sin-ventana");
            }
            descripcion = format!(
                "python {} ejecutando {}",
                python.display(),
                script.display()
            );
        }

        registrar(&format!("lanzando backend: {descripcion} (puerto automatico)"));

        comando.stdin(Stdio::null());
        // stdout y stderr del backend van al mismo log: si Python muere, queda el rastro.
        match OpenOptions::new().create(true).append(true).open(ruta_log()) {
            Ok(salida) => {
                let copia = salida.try_clone();
                comando.stdout(Stdio::from(salida));
                if let Ok(copia) = copia {
                    comando.stderr(Stdio::from(copia));
                } else {
                    comando.stderr(Stdio::null());
                }
            }
            Err(_) => {
                comando.stdout(Stdio::null()).stderr(Stdio::null());
            }
        }

        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            comando.creation_flags(CREATE_NO_WINDOW);
        }

        comando
            .spawn()
            .map_err(|fallo| format!("no pude arrancar el backend ({descripcion}): {fallo}"))
    }

    /// Espera a que el backend escriba su puerto real y conteste en el.
    /// Ya no se elige puerto antes de lanzar: no hay carrera con otro proceso.
    fn esperar_backend(archivo: &std::path::Path, hijo: &mut Child) -> Result<u16, String> {
        let inicio = Instant::now();
        while inicio.elapsed() < ESPERA_BACKEND {
            if let Ok(Some(estado)) = hijo.try_wait() {
                return Err(format!("el backend termino antes de tiempo ({estado})"));
            }
            if let Ok(texto) = std::fs::read_to_string(archivo) {
                if let Ok(puerto) = texto.trim().parse::<u16>() {
                    if puerto > 0 {
                        let direccion = SocketAddr::new(IpAddr::V4(Ipv4Addr::LOCALHOST), puerto);
                        if TcpStream::connect_timeout(&direccion, Duration::from_millis(150)).is_ok() {
                            return Ok(puerto);
                        }
                    }
                }
            }
            thread::sleep(SONDEO);
        }
        Err("el backend no abrio su puerto a tiempo".to_string())
    }

    fn detener_backend(app: &tauri::AppHandle) {
        let estado = app.state::<EstadoBackend>();
        let Ok(mut guardia) = estado.hijo.lock() else {
            return;
        };
        if let Some(mut hijo) = guardia.take() {
            #[cfg(windows)]
            {
                use std::os::windows::process::CommandExt;
                const CREATE_NO_WINDOW: u32 = 0x0800_0000;
                let _ = Command::new("taskkill")
                    .args(["/PID", &hijo.id().to_string(), "/T", "/F"])
                    .stdin(Stdio::null())
                    .stdout(Stdio::null())
                    .stderr(Stdio::null())
                    .creation_flags(CREATE_NO_WINDOW)
                    .status();
            }
            let _ = hijo.kill();
            let _ = hijo.wait();
        }
    }

    fn abrir_ventana(
        app: &tauri::App,
        modo: Modo,
        puerto: u16,
    ) -> Result<(), Box<dyn std::error::Error>> {
        let url = format!("http://127.0.0.1:{puerto}/").parse()?;
        let ventana = modo.ventana();
        let mut constructor = WebviewWindowBuilder::new(app, modo.etiqueta(), WebviewUrl::External(url))
            .title(ventana.titulo)
            .inner_size(ventana.ancho, ventana.alto)
            .min_inner_size(ventana.minimo_ancho, ventana.minimo_alto)
            .additional_browser_args("--autoplay-policy=no-user-gesture-required")
            .center();
        if matches!(modo, Modo::Panel) {
            let rgba = include_bytes!("../icons/nodo.rgba").to_vec();
            constructor = constructor.icon(tauri::image::Image::new_owned(rgba, 128, 128))?;
        }
        constructor.build()?;
        Ok(())
    }

    pub fn configurar(app: &tauri::App) -> Result<(), Box<dyn std::error::Error>> {
        let modo = Modo::desde_args();
        registrar(&format!("arranque modo {modo:?} (pid {})", std::process::id()));
        let archivo = archivo_puerto();
        let _ = std::fs::remove_file(&archivo);
        let mut hijo = lanzar_backend(modo, &archivo)?;
        let puerto = match esperar_backend(&archivo, &mut hijo) {
            Ok(p) => p,
            Err(fallo) => {
                let _ = hijo.kill();
                let _ = hijo.wait();
                let _ = std::fs::remove_file(&archivo);
                return Err(fallo.into());
            }
        };
        let _ = std::fs::remove_file(&archivo);

        let pid = hijo.id();
        app.manage(EstadoBackend {
            hijo: Mutex::new(Some(hijo)),
        });
        registrar(&format!("backend {modo:?} pid {pid} escuchando en 127.0.0.1:{puerto}"));

        if let Err(fallo) = abrir_ventana(app, modo, puerto) {
            detener_backend(app.handle());
            return Err(fallo);
        }
        registrar("ventana abierta");

        // Si el backend muere solo, la ventana no sirve: cerramos todo.
        let handle = app.handle().clone();
        thread::spawn(move || loop {
            thread::sleep(Duration::from_millis(400));
            let estado = handle.state::<EstadoBackend>();
            let mut guardia = match estado.hijo.lock() {
                Ok(g) => g,
                Err(_) => break,
            };
            let Some(proceso) = guardia.as_mut() else {
                break;
            };
            match proceso.try_wait() {
                Ok(Some(codigo)) => {
                    drop(guardia);
                    registrar(&format!(
                        "el backend termino solo (codigo {codigo:?}); cierro la ventana"
                    ));
                    handle.exit(1);
                    break;
                }
                Err(fallo) => {
                    drop(guardia);
                    registrar(&format!(
                        "no pude consultar el backend ({fallo}); cierro la ventana"
                    ));
                    handle.exit(1);
                    break;
                }
                Ok(None) => {}
            }
        });

        Ok(())
    }

    pub fn al_salir(handle: &tauri::AppHandle) {
        detener_backend(handle);
    }
}

/// Navega la ventana al backend de la PC (llamada desde la pantalla de conexion).
#[tauri::command]
fn conectar(ventana: tauri::WebviewWindow, url: String) -> Result<(), String> {
    let limpio = url.trim();
    if !(limpio.starts_with("http://") || limpio.starts_with("https://")) {
        return Err("la direccion debe empezar con http:// o https://".into());
    }
    let destino: tauri::Url = limpio
        .parse()
        .map_err(|e| format!("direccion invalida: {e}"))?;
    ventana
        .navigate(destino)
        .map_err(|e| format!("no pude abrir el servidor: {e}"))
}

#[cfg(mobile)]
fn abrir_conexion(app: &tauri::App) -> Result<(), Box<dyn std::error::Error>> {
    WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
        .title("Vespera")
        .inner_size(420.0, 760.0)
        .build()?;
    Ok(())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![conectar])
        .setup(|app| {
            #[cfg(desktop)]
            {
                if let Err(fallo) = escritorio::configurar(app) {
                    escritorio::reportar(&fallo.to_string());
                    std::process::exit(1);
                }
            }
            #[cfg(mobile)]
            abrir_conexion(app)?;
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("no pude construir la aplicacion Tauri");

    #[cfg(desktop)]
    app.run(|handle, evento| match evento {
        tauri::RunEvent::ExitRequested { .. } | tauri::RunEvent::Exit => escritorio::al_salir(handle),
        _ => {}
    });

    #[cfg(mobile)]
    app.run(|_, _| {});
}
