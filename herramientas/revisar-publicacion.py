"""Revisa el repositorio antes de publicarlo.

    python herramientas/revisar-publicacion.py

Mira solo lo que git tiene registrado y avisa si aparece algo que no debe
viajar: archivos del juego, referencias de terceros, archivos grandes,
credenciales, rutas con nombre de usuario. Tambien comprueba que el README
lleve el descargo obligatorio.

Sale con codigo 1 si encuentra algo, para poder colgarlo de CI.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# Artefactos propios que si viajan: el agente de parada se compila de
# Agente.java/Cargador.java (en el repo) y pesa 1.3 KB.
PERMITIDOS = {
    "herramientas/parada/agente.jar",
}

PROHIBIDOS = [
    (r"\.jar$", "archivo .jar (cliente, libreria o mod)"),
    (r"^(datos|versions|libraries|assets|natives|logs|saves)/", "carpeta generada"),
    (r"^Referencias/", "referencia de terceros"),
    (r"^ui/fondo\.(png|jpe?g|mp4|webm)$", "fondo personal"),
    (r"^ui/fuentes/.*\.(ttf|otf)$", "fuente fuera del repo"),
    (r"(^|/)\.env$|\.(pem|pfx|key)$", "credencial"),
    (r"(^|/)(perfiles|config\.local|.*\.local)\.json$", "configuracion local"),
    (r"\.part$", "descarga a medias"),
]

SOSPECHOSO = [
    (r"(access[_-]?token|refresh[_-]?token|client[_-]?secret)\s*[:=]\s*['\"]?[A-Za-z0-9._-]{16,}",
     "posible token en el codigo"),
    (r"C:\\+Users\\+(?!\\|<|usuario|user|tu[_-]?nombre)", "ruta de esta maquina"),
    (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "correo electronico"),
]

TEXTO = {".py", ".md", ".txt", ".json", ".yml", ".yaml", ".toml", ".cfg", ".html",
         ".css", ".js", ".bat", ".ps1", ".gitignore", ".gitattributes"}
LIMITE_MB = 5


def registrados() -> list[str]:
    """Archivos que git tiene en el indice; vacio si aun no hay repo."""
    try:
        salida = subprocess.run(
            ["git", "-C", str(RAIZ), "ls-files", "-z"],
            capture_output=True, text=True, check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    return [ruta for ruta in salida.split("\0") if ruta]


def revisar(rutas: list[str]) -> list[str]:
    problemas: list[str] = []

    for ruta in rutas:
        if ruta in PERMITIDOS:
            continue
        for patron, motivo in PROHIBIDOS:
            if re.search(patron, ruta, re.I):
                problemas.append(f"{ruta}: {motivo}")
                break

        archivo = RAIZ / ruta
        if not archivo.is_file():
            continue

        peso = archivo.stat().st_size
        if peso > LIMITE_MB * 1024 * 1024:
            problemas.append(f"{ruta}: {peso / 1048576:.1f} MB, limite {LIMITE_MB} MB")
            continue

        if archivo.suffix.lower() in TEXTO:
            try:
                texto = archivo.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for patron, motivo in SOSPECHOSO:
                hallado = re.search(patron, texto)
                if hallado:
                    linea = texto[: hallado.start()].count("\n") + 1
                    problemas.append(f"{ruta}:{linea}: {motivo}")

    return problemas


def descargo_ok() -> bool:
    readme = RAIZ / "README.md"
    if not readme.is_file():
        return False
    texto = readme.read_text(encoding="utf-8", errors="replace").upper()
    return "NOT AN OFFICIAL MINECRAFT PRODUCT" in texto and "NOT APPROVED BY OR ASSOCIATED" in texto


def main() -> int:
    rutas = registrados()
    if not rutas:
        print("git no tiene archivos registrados todavia; reviso la carpeta igual.")
        rutas = [
            str(p.relative_to(RAIZ)).replace("\\", "/")
            for p in RAIZ.rglob("*")
            if p.is_file() and ".git" not in p.parts and "datos" not in p.parts
            and "Referencias" not in p.parts and "__pycache__" not in p.parts
        ]

    problemas = revisar(rutas)
    if not descargo_ok():
        problemas.append("README.md: falta el descargo exacto de Mojang")

    print(f"archivos revisados: {len(rutas)}")
    if problemas:
        print(f"\n{len(problemas)} problema(s):")
        for linea in problemas:
            print("  - " + linea)
        return 1

    print("limpio: nada del juego, ningun secreto, ningun archivo grande.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
