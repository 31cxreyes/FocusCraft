"""Nativos de LWJGL: se extraen aunque el jar del cliente ya exista."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo.mojang import Version


NATIVO = {
    "path": "org/lwjgl/lwjgl/lwjgl-platform/2.9.4/lwjgl-platform-2.9.4-natives-windows.jar",
    "url": "https://ejemplo.invalid/lwjgl-natives.jar",
    "sha1": None,
}


def _version_1122(raiz: Path) -> Version:
    carpeta = raiz / "versions" / "1.12.2"
    carpeta.mkdir(parents=True)
    (carpeta / "1.12.2.jar").write_bytes(b"cliente")
    datos = {
        "id": "1.12.2",
        "mainClass": "net.minecraft.client.main.Main",
        "minecraftArguments": "--username ${auth_player_name}",
        "assetIndex": {"id": "1.12", "url": "https://ejemplo.invalid/1.12.json", "sha1": None},
        "downloads": {"client": {"url": "https://ejemplo.invalid/1.12.2.jar", "sha1": None}},
        "libraries": [{
            "name": "org.lwjgl.lwjgl:lwjgl-platform:2.9.4",
            "natives": {"windows": "natives-windows"},
            "downloads": {"classifiers": {"natives-windows": NATIVO}},
        }],
        "javaVersion": {"majorVersion": 8},
    }
    (carpeta / "1.12.2.json").write_text(json.dumps(datos), encoding="utf-8")
    jar = raiz / "libraries" / NATIVO["path"]
    jar.parent.mkdir(parents=True)
    with zipfile.ZipFile(jar, "w") as z:
        z.writestr("lwjgl64.dll", b"nativo")
        z.writestr("META-INF/MANIFEST.MF", b"ignorar")
    return Version(raiz, "1.12.2")


class NativosYaDescargados(unittest.TestCase):
    def test_extrae_aunque_el_jar_ya_exista(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            version = _version_1122(raiz)
            self.assertTrue((version.carpeta / "1.12.2.jar").is_file())
            self.assertFalse((version.carpeta / "natives").exists())

            destino_idx = raiz / "assets" / "indexes" / "1.12.json"

            def traer_falso(url, destino, sha1=None):
                destino = Path(destino)
                destino.parent.mkdir(parents=True, exist_ok=True)
                if destino == destino_idx or destino.name == "1.12.json":
                    destino.write_text('{"objects":{}}', encoding="utf-8")
                elif not destino.exists():
                    destino.write_bytes(b"x")

            with mock.patch("nucleo.mojang.traer", side_effect=traer_falso):
                version.instalar()

            dll = version.carpeta / "natives" / "lwjgl64.dll"
            self.assertTrue(dll.is_file())
            self.assertEqual(dll.read_bytes(), b"nativo")
            self.assertFalse((version.carpeta / "natives" / "MANIFEST.MF").exists())

    def test_extraer_nativos_solo_no_pide_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            version = _version_1122(Path(tmp))
            carpeta = version.extraer_nativos()
            self.assertTrue((carpeta / "lwjgl64.dll").is_file())

    def test_jinput_platform_no_pide_el_jar_principal(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            version = _version_1122(raiz)
            nativo = {
                "path": "net/java/jinput/jinput-platform/2.0.5/jinput-platform-2.0.5-natives-windows.jar",
                "url": "https://libraries.minecraft.net/net/java/jinput/jinput-platform/2.0.5/jinput-platform-2.0.5-natives-windows.jar",
                "sha1": None,
            }
            datos = json.loads((version.carpeta / "1.12.2.json").read_text(encoding="utf-8"))
            datos["libraries"].append({
                "name": "net.java.jinput:jinput-platform:2.0.5",
                "natives": {"windows": "natives-windows"},
                "downloads": {"classifiers": {"natives-windows": nativo}},
            })
            datos["libraries"].append({
                "name": "net.fabricmc:fabric-loader:0.16.0",
                "url": "https://maven.fabricmc.net/",
            })
            (version.carpeta / "1.12.2.json").write_text(json.dumps(datos), encoding="utf-8")
            version = Version(raiz, "1.12.2")
            jar = raiz / "libraries" / nativo["path"]
            jar.parent.mkdir(parents=True)
            with zipfile.ZipFile(jar, "w") as z:
                z.writestr("jinput-dx8_64.dll", b"jinput")

            pedidos = []

            def traer_falso(url, destino, sha1=None):
                pedidos.append(str(url))
                if str(url).endswith("/jinput-platform-2.0.5.jar"):
                    raise AssertionError("no hay que bajar el jar principal de jinput-platform")
                destino = Path(destino)
                destino.parent.mkdir(parents=True, exist_ok=True)
                if destino.name == "1.12.json":
                    destino.write_text('{"objects":{}}', encoding="utf-8")
                elif not destino.exists():
                    destino.write_bytes(b"x")

            with mock.patch("nucleo.mojang.traer", side_effect=traer_falso):
                version.instalar()

            self.assertTrue(any(u.endswith("fabric-loader-0.16.0.jar") for u in pedidos))
            self.assertFalse(any(u.endswith("/jinput-platform-2.0.5.jar") for u in pedidos))
            self.assertTrue((version.carpeta / "natives" / "lwjgl64.dll").is_file())
            self.assertTrue((version.carpeta / "natives" / "jinput-dx8_64.dll").is_file())

    def test_arranque_siempre_llama_instalar(self):
        fuente = Path(__file__).resolve().parent.parent / "servidor.py"
        texto = fuente.read_text(encoding="utf-8")
        self.assertIn("version.instalar(aviso)", texto)
        self.assertNotIn(
            'if not (version.carpeta / f"{version_pedida}.jar").exists():',
            texto,
        )


class SelectOscuro(unittest.TestCase):
    def test_css_pinta_option_y_color_scheme(self):
        css = (Path(__file__).resolve().parent.parent / "ui" / "estilo.css").read_text(encoding="utf-8")
        self.assertIn("color-scheme: dark", css)
        self.assertIn("select option", css)
        self.assertIn("background-color: #1c1726", css)


if __name__ == "__main__":
    unittest.main()
