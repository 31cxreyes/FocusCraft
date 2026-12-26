// Vespera · sitio público: toma el último release de GitHub para descarga y cambios.
(() => {
  const REPO = "31cxreyes/Vespera";
  const API = `https://api.github.com/repos/${REPO}/releases/latest`;
  const RELEASES = `https://github.com/${REPO}/releases`;
  const CAJA = document.getElementById("web-cambios");
  const BOTON_COPIAR = document.getElementById("copiar-sha");
  const SHA = document.getElementById("sha-instalador");

  const seguro = (url) => typeof url === "string" && /^https:\/\/github\.com\//.test(url);
  const bytesLegibles = (n) => {
    const valor = Number(n) || 0;
    if (valor <= 0) return "";
    if (valor < 1024 * 1024) return `${Math.max(1, Math.round(valor / 1024))} KB`;
    return `${(valor / (1024 * 1024)).toFixed(1).replace(".", ",")} MB`;
  };

  function poner(selector, texto) {
    document.querySelectorAll(selector).forEach((el) => { el.textContent = texto; });
  }

  function instaladorDe(release) {
    const candidatos = (release.assets || []).filter((a) => {
      const nombre = String(a.name || "").toLowerCase();
      return nombre.endsWith(".exe") && nombre.includes("setup") && seguro(a.browser_download_url);
    });
    candidatos.sort((a, b) => (
      Number(!String(a.name).toLowerCase().includes("x64")) - Number(!String(b.name).toLowerCase().includes("x64"))
      || String(a.name).localeCompare(String(b.name))
    ));
    return candidatos[0] || null;
  }

  function shaDe(asset) {
    const m = String(asset && asset.digest || "").match(/^sha256:([0-9a-f]{64})$/i);
    return m ? m[1].toLowerCase() : "";
  }

  function textoPlano(linea) {
    return String(linea || "").replace(/\*\*(.+?)\*\*/g, "$1").replace(/`(.+?)`/g, "$1");
  }

  function bloqueConEnlaces(texto) {
    // Enlaces markdown simples [texto](https://...) y `codigo`; todo lo demas es texto.
    const frag = document.createDocumentFragment();
    const patron = /\[([^\]]+)\]\((https:\/\/[^)\s]+)\)|`([^`]+)`/g;
    let ultimo = 0;
    let m;
    while ((m = patron.exec(texto))) {
      if (m.index > ultimo) frag.appendChild(document.createTextNode(texto.slice(ultimo, m.index)));
      if (m[1] && m[2]) {
        const a = document.createElement("a");
        a.textContent = m[1];
        a.href = m[2];
        a.rel = "noopener";
        frag.appendChild(a);
      } else {
        const code = document.createElement("code");
        code.textContent = m[3];
        frag.appendChild(code);
      }
      ultimo = patron.lastIndex;
    }
    if (ultimo < texto.length) frag.appendChild(document.createTextNode(texto.slice(ultimo)));
    return frag;
  }

  function pintarCambios(release) {
    CAJA.textContent = "";
    const version = String(release.tag_name || release.name || "").replace(/^v/i, "");
    const titulo = document.createElement("h3");
    titulo.textContent = release.name || `Vespera ${version}`;
    CAJA.appendChild(titulo);

    if (release.published_at) {
      const fecha = document.createElement("p");
      fecha.className = "release-fecha";
      const d = new Date(release.published_at);
      fecha.textContent = Number.isNaN(d.getTime())
        ? release.published_at
        : `Publicado el ${d.toLocaleDateString("es-AR", { day: "numeric", month: "long", year: "numeric" })}`
          + (version ? ` · versión ${version}` : "");
      CAJA.appendChild(fecha);
    }

    const cuerpo = String(release.body || "").replace(/\r\n/g, "\n").split("\n");
    let lista = null;
    let parrafo = [];
    const cerrarLista = () => { lista = null; };
    const cerrarParrafo = () => {
      if (!parrafo.length) return;
      const p = document.createElement("p");
      parrafo.forEach((linea, i) => {
        if (i) p.appendChild(document.createElement("br"));
        p.appendChild(bloqueConEnlaces(linea));
      });
      CAJA.appendChild(p);
      parrafo = [];
    };
    for (const cruda of cuerpo) {
      const linea = cruda.trim();
      if (!linea) { cerrarParrafo(); cerrarLista(); continue; }
      const h1 = linea.match(/^#\s+(.*)$/);
      if (h1) { cerrarParrafo(); cerrarLista(); continue; }
      const h2 = linea.match(/^#{2,3}\s+(.*)$/);
      if (h2) {
        cerrarParrafo(); cerrarLista();
        const h = document.createElement("h4");
        h.textContent = textoPlano(h2[1]);
        CAJA.appendChild(h);
        continue;
      }
      const vineta = linea.match(/^[-*]\s+(.*)$/);
      if (vineta) {
        cerrarParrafo();
        if (!lista) { lista = document.createElement("ul"); CAJA.appendChild(lista); }
        const li = document.createElement("li");
        li.appendChild(bloqueConEnlaces(vineta[1]));
        lista.appendChild(li);
        continue;
      }
      cerrarLista();
      parrafo.push(linea);
    }
    cerrarParrafo();
  }

  function pintarError() {
    CAJA.textContent = "";
    const caja = document.createElement("div");
    caja.className = "cambios-error";
    const p = document.createElement("p");
    p.textContent = "No pudimos leer el último release de GitHub ahora mismo. "
      + "La descarga y las notas completas siguen disponibles en el repositorio.";
    const a = document.createElement("a");
    a.href = RELEASES;
    a.rel = "noopener";
    a.textContent = "Ver releases en GitHub";
    caja.append(p, a);
    CAJA.appendChild(caja);
  }

  async function cargar() {
    let release;
    try {
      const r = await fetch(API, { headers: { Accept: "application/vnd.github+json" } });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      release = await r.json();
    } catch {
      if (CAJA) pintarError();
      return;
    }
    const version = String(release.tag_name || "").replace(/^v/i, "");
    if (version) poner("[data-version]", version);
    const asset = instaladorDe(release);
    if (asset) {
      const href = asset.browser_download_url;
      document.querySelectorAll("[data-descargar]").forEach((a) => { a.href = href; });
      poner("[data-archivo]", asset.name);
      const peso = bytesLegibles(asset.size);
      if (peso) poner("[data-peso]", peso);
      const sha = shaDe(asset);
      if (sha && SHA) {
        SHA.textContent = sha;
        SHA.dataset.sha = sha;
        if (BOTON_COPIAR) BOTON_COPIAR.disabled = false;
      }
    }
    if (CAJA && release && (release.body || release.name)) pintarCambios(release);
    else if (CAJA) pintarError();
  }

  if (BOTON_COPIAR) {
    BOTON_COPIAR.disabled = true;
    BOTON_COPIAR.addEventListener("click", async () => {
      const sha = SHA && SHA.dataset.sha;
      if (!sha) return;
      let copiado = false;
      try {
        await navigator.clipboard.writeText(sha);
        copiado = true;
      } catch {
        const rango = document.createRange();
        rango.selectNodeContents(SHA);
        const sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(rango);
        try { copiado = document.execCommand("copy"); } catch { copiado = false; }
      }
      BOTON_COPIAR.textContent = copiado ? "Copiado" : "Seleccionado";
      window.setTimeout(() => { BOTON_COPIAR.textContent = "Copiar"; }, 1800);
    });
  }

  cargar();
})();
