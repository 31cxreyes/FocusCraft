"""Servidores del jugador: lista propia del launcher, copiada a servers.dat.

Minecraft comparte servers.dat con el launcher y lo reescribe por su cuenta:
Quick Play agrega ahi entradas ocultas llamadas "Minecraft Server" cuando la
direccion no coincide letra por letra con una entrada guardada, y una partida
abierta vuelca su lista en memoria encima de lo que escriba el launcher. Por
eso la lista vive en servidores.json (misma carpeta del juego, Minecraft no lo
toca): el launcher la lee de ahi y la sincroniza a servers.dat antes de
arrancar y al cerrar el juego.

Las direcciones se guardan como 'host' o 'host:puerto'. La funcion normalizar()
tambien arregla el error tipico de pegar 'host25565' sin los dos puntos.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import nbt

ARCHIVO = "servers.dat"
REGISTRO = "servidores.json"
PUERTO = 25565

_ETIQUETA = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_HOST_UNIDO = re.compile(r"^([A-Za-z0-9.-]+\.[A-Za-z]{2,})(\d{1,5})$")


def _validar_host(host: str) -> None:
    if not host or len(host) > 253:
        raise ValueError("direccion de servidor invalida")
    if host.startswith(".") or host.endswith(".") or ".." in host:
        raise ValueError("direccion de servidor invalida")
    for etiqueta in host.split("."):
        if not _ETIQUETA.match(etiqueta):
            raise ValueError("direccion de servidor invalida")


def normalizar(direccion: str) -> str:
    """Devuelve 'host:puerto' y corrige lo que suele escribir la gente.

    Acepta 'mc.ejemplo.net', 'mc.ejemplo.net:25565', 'mc.ejemplo.net25565'
    (sin los dos puntos) y 'https://mc.ejemplo.net:25565/'.
    """
    texto = "".join(str(direccion).split())
    if not texto:
        raise ValueError("direccion vacia")
    if "://" in texto:
        texto = texto.split("://", 1)[1]
    if "@" in texto:
        texto = texto.rsplit("@", 1)[1]
    texto = texto.split("/", 1)[0]
    if not texto:
        raise ValueError("direccion vacia")

    # 'mc.ejemplo.net25565' -> 'mc.ejemplo.net:25565'
    if ":" not in texto:
        unido = _HOST_UNIDO.match(texto)
        if unido:
            puerto = int(unido.group(2))
            if not 1 <= puerto <= 65535:
                raise ValueError("puerto invalido")
            texto = f"{unido.group(1)}:{puerto}"

    # Un host sin puerto se guarda tal cual: Minecraft consulta el SRV
    # (_minecraft._tcp.host) y, si se le pone ':25565', ese registro se salta.
    if ":" not in texto:
        host = texto.rstrip(".")
        if not host:
            raise ValueError("falta el host")
        try:
            host = host.encode("idna").decode("ascii")
        except UnicodeError as fallo:
            raise ValueError("direccion de servidor invalida") from fallo
        _validar_host(host)
        return host

    host, _, puerto_texto = texto.rpartition(":")
    host = host.strip().rstrip(".")
    if not host:
        raise ValueError("falta el host")
    if not puerto_texto.isdigit():
        raise ValueError("puerto invalido")
    puerto = int(puerto_texto)
    if not 1 <= puerto <= 65535:
        raise ValueError("puerto invalido")

    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError as fallo:
        raise ValueError("direccion de servidor invalida") from fallo
    _validar_host(host)
    return f"{host}:{puerto}"


def _clave(direccion: str) -> str:
    """'host' y 'host:25565' cuentan como el mismo servidor para comparar."""
    limpia = normalizar(direccion)
    if ":" in limpia:
        host, _, puerto = limpia.rpartition(":")
    else:
        host, puerto = limpia, str(PUERTO)
    return f"{host.lower()}:{puerto}"


def _misma(uno: str, otro: str) -> bool:
    try:
        return _clave(uno) == _clave(otro)
    except ValueError:
        return uno.strip().lower() == otro.strip().lower()


def _entrada(nombre: str, ip: str, icono_datos=None, acepta_texturas=None) -> dict:
    icono = icono_datos if isinstance(icono_datos, str) and icono_datos else None
    return {
        "nombre": nombre,
        "ip": ip,
        "icono": bool(icono),
        "icono_datos": icono,
        "oculto": False,
        "acepta_texturas": acepta_texturas,
    }


# --------------------------------------------------------------------------
# servers.dat (lo que lee Minecraft)
# --------------------------------------------------------------------------
def _leer_dat(juego: Path) -> list[dict]:
    """Todo lo que hay en servers.dat, incluidas las entradas ocultas."""
    archivo = Path(juego) / ARCHIVO
    if not archivo.exists():
        return []

    try:
        datos = nbt.leer_archivo(archivo)
    except (ValueError, OSError, EOFError):
        return []

    crudos = datos.get("servers", [])
    if not isinstance(crudos, list):
        return []

    salida = []
    for servidor in crudos:
        if not isinstance(servidor, dict):
            continue
        icono = servidor.get("icon")
        salida.append({
            "nombre": str(servidor.get("name", "")),
            "ip": str(servidor.get("ip", "")),
            "icono": bool(icono),
            "icono_datos": icono if isinstance(icono, str) and icono else None,
            "oculto": bool(servidor.get("hidden", 0)),
            "acepta_texturas": servidor.get("acceptTextures"),
        })
    return salida


def _escribir(juego: Path, servidores: list[dict]) -> None:
    items = []
    for servidor in servidores:
        campos = {
            "name": (nbt.STRING, servidor["nombre"]),
            "ip": (nbt.STRING, servidor["ip"]),
        }
        if servidor.get("icono_datos"):
            campos["icon"] = (nbt.STRING, str(servidor["icono_datos"]))
        if servidor.get("oculto"):
            campos["hidden"] = (nbt.BYTE, 1)
        if servidor.get("acepta_texturas") is not None:
            campos["acceptTextures"] = (nbt.BYTE, 1 if servidor["acepta_texturas"] else 0)
        items.append(campos)

    datos = {"servers": (nbt.LIST, (nbt.COMPOUND, items))}
    nbt.escribir_archivo(Path(juego) / ARCHIVO, datos)


# --------------------------------------------------------------------------
# servidores.json (la lista del launcher, que Minecraft no toca)
# --------------------------------------------------------------------------
def _leer_registro(juego: Path) -> list[dict] | None:
    ruta = Path(juego) / REGISTRO
    if not ruta.exists():
        return None
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    crudos = datos.get("servers") if isinstance(datos, dict) else None
    if not isinstance(crudos, list):
        return None

    salida = []
    for servidor in crudos:
        if not isinstance(servidor, dict):
            continue
        try:
            ip = normalizar(str(servidor.get("ip", "")))
        except ValueError:
            continue
        icono = servidor.get("icono")
        salida.append(_entrada(
            str(servidor.get("nombre", "")).strip() or ip,
            ip,
            icono,
            servidor.get("acepta_texturas"),
        ))
    return salida


def _guardar_registro(juego: Path, servidores: list[dict]) -> None:
    ruta = Path(juego) / REGISTRO
    ruta.parent.mkdir(parents=True, exist_ok=True)
    crudos = []
    for servidor in servidores:
        item = {"nombre": servidor["nombre"], "ip": servidor["ip"]}
        if servidor.get("icono_datos"):
            item["icono"] = servidor["icono_datos"]
        if servidor.get("acepta_texturas") is not None:
            item["acepta_texturas"] = servidor["acepta_texturas"]
        crudos.append(item)
    temporal = ruta.with_suffix(".json.tmp")
    temporal.write_text(json.dumps({"version": 1, "servers": crudos}, indent=2,
                                   ensure_ascii=False), encoding="utf-8")
    temporal.replace(ruta)


def _migrar(juego: Path) -> list[dict]:
    """Primera vez: lo visible de servers.dat pasa al registro; lo oculto se tira.

    Las entradas con hidden=1 son las que crea Quick Play por su cuenta
    ("Minecraft Server"); el jugador nunca las agrego y no van en su lista.
    """
    lista: list[dict] = []
    vistos: set[str] = set()
    for servidor in _leer_dat(juego):
        if servidor["oculto"]:
            continue
        try:
            ip = normalizar(servidor["ip"])
            clave = _clave(ip)
        except ValueError:
            continue
        if clave in vistos:
            continue
        vistos.add(clave)
        lista.append(_entrada(servidor["nombre"] or ip, ip,
                              servidor["icono_datos"], servidor["acepta_texturas"]))
    return lista


def _iguales_dat(crudos: list[dict], deseados: list[dict]) -> bool:
    if len(crudos) != len(deseados):
        return False
    for actual, quiero in zip(crudos, deseados):
        if actual["oculto"]:
            return False
        if actual["nombre"] != quiero["nombre"] or actual["ip"] != quiero["ip"]:
            return False
        if (actual["icono_datos"] or None) != (quiero["icono_datos"] or None):
            return False
        if actual["acepta_texturas"] != quiero["acepta_texturas"]:
            return False
    return True


# --------------------------------------------------------------------------
# foto de servers.dat al arrancar (para no revivir lo que el jugador quito)
# --------------------------------------------------------------------------
LANZAMIENTO = "servidores.lanzamiento.json"


def _leer_lanzamiento(juego: Path) -> set[str] | None:
    ruta = Path(juego) / LANZAMIENTO
    if not ruta.exists():
        return None
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    ips = datos.get("ips") if isinstance(datos, dict) else None
    if not isinstance(ips, list):
        return None
    claves: set[str] = set()
    for ip in ips:
        try:
            claves.add(_clave(str(ip)))
        except ValueError:
            continue
    return claves


def _guardar_lanzamiento(juego: Path, servidores: list[dict]) -> None:
    ruta = Path(juego) / LANZAMIENTO
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ips = []
    for servidor in servidores:
        try:
            ips.append(_clave(servidor["ip"]))
        except ValueError:
            continue
    temporal = ruta.with_suffix(".json.tmp")
    temporal.write_text(json.dumps({"ips": ips}, indent=2, ensure_ascii=False),
                        encoding="utf-8")
    temporal.replace(ruta)


def _borrar_lanzamiento(juego: Path) -> None:
    try:
        (Path(juego) / LANZAMIENTO).unlink(missing_ok=True)
    except OSError:
        pass


def sincronizar(juego: Path, fusionar: bool = False,
                ignorar: set[str] | None = None) -> list[dict]:
    """Deja servers.dat como la lista del launcher y devuelve esa lista.

    - Descarta las entradas ocultas que haya metido Quick Play.
    - Con fusionar=True suma al registro lo que el jugador agrego dentro del
      juego; las claves de 'ignorar' ya existian al arrancar, asi que si ya no
      estan en el registro fue el jugador quien las quito (no se reviven).
    - Conserva los iconos que el juego haya guardado.
    """
    juego = Path(juego)
    tenia_archivo = (juego / ARCHIVO).exists()
    registro = _leer_registro(juego)
    cambios = False
    if registro is None:
        registro = _migrar(juego)
        cambios = tenia_archivo or bool(registro)

    por_clave: dict[str, dict] = {}
    for servidor in registro:
        try:
            por_clave[_clave(servidor["ip"])] = servidor
        except ValueError:
            continue

    if fusionar:
        for servidor in _leer_dat(juego):
            if servidor["oculto"]:
                continue
            try:
                ip = normalizar(servidor["ip"])
                clave = _clave(ip)
            except ValueError:
                continue
            existente = por_clave.get(clave)
            if existente is None:
                if ignorar is not None and clave in ignorar:
                    continue
                existente = _entrada(servidor["nombre"] or ip, ip,
                                     servidor["icono_datos"], servidor["acepta_texturas"])
                registro.append(existente)
                por_clave[clave] = existente
                cambios = True
                continue
            if servidor["icono_datos"] and existente.get("icono_datos") != servidor["icono_datos"]:
                existente["icono_datos"] = servidor["icono_datos"]
                existente["icono"] = True
                cambios = True
            if (servidor["acepta_texturas"] is not None
                    and existente.get("acepta_texturas") != servidor["acepta_texturas"]):
                existente["acepta_texturas"] = servidor["acepta_texturas"]
                cambios = True

    if cambios:
        try:
            _guardar_registro(juego, registro)
        except OSError:
            pass

    # si el juego esta abierto puede tener servers.dat tomado un instante;
    # se reintenta en la siguiente lectura o al cerrar la partida
    if not _iguales_dat(_leer_dat(juego), registro):
        try:
            _escribir(juego, registro)
        except OSError:
            pass
    return [dict(s) for s in registro]


def leer(juego: Path, reparar: bool = False) -> list[dict]:
    """Lista visible del launcher.

    Sale del registro propio. Si el registro no existe, se migra una vez desde
    servers.dat. Con reparar=True ademas sincroniza servers.dat con la lista.
    """
    if reparar:
        return sincronizar(juego)
    registro = _leer_registro(juego)
    if registro is not None:
        return [dict(s) for s in registro]
    lista = _migrar(juego)
    if lista or (Path(juego) / ARCHIVO).exists():
        try:
            _guardar_registro(juego, lista)
        except OSError:
            pass
    return [dict(s) for s in lista]


def agregar(juego: Path, nombre: str, direccion: str) -> dict:
    limpia = normalizar(direccion)
    servidores = leer(juego, reparar=True)
    if any(_misma(s["ip"], limpia) for s in servidores):
        raise ValueError("ese servidor ya esta en la lista")

    servidores.append(_entrada(nombre.strip() or limpia, limpia))
    _guardar_registro(juego, servidores)
    _escribir(juego, servidores)
    return {"nombre": nombre.strip() or limpia, "ip": limpia}


def borrar(juego: Path, direccion: str) -> bool:
    servidores = leer(juego, reparar=True)
    restantes = [s for s in servidores if not _misma(s["ip"], direccion)]
    if len(restantes) == len(servidores):
        return False
    _guardar_registro(juego, restantes)
    _escribir(juego, restantes)
    return True


def direccion_quickplay(servidores: list[dict], direccion: str) -> str:
    """La ip tal cual esta guardada, para que Quick Play encuentre la entrada.

    Quick Play compara el texto exacto de --quickPlayMultiplayer contra la ip
    de cada servidor; si no coincide crea su propia entrada oculta llamada
    "Minecraft Server". Por eso se lanza con la ip guardada (por ejemplo
    'localhost' y no 'localhost:25565').
    """
    try:
        clave = _clave(direccion)
    except ValueError:
        return direccion
    for servidor in servidores:
        try:
            if _clave(servidor["ip"]) == clave:
                return servidor["ip"]
        except ValueError:
            continue
    return direccion


def preparar_lanzamiento(juego: Path, direccion: str) -> str:
    """Sincroniza la lista al disco y devuelve la direccion exacta de Quick Play.

    Antes de abrir el juego se guarda una foto de las direcciones: al cerrar
    solo se suman las que aparezcan nuevas, para no revivir las que el jugador
    haya quitado mientras la partida estaba abierta.
    """
    lista = sincronizar(juego)
    try:
        _guardar_lanzamiento(juego, lista)
    except OSError:
        pass
    return direccion_quickplay(lista, direccion)


def cerrar_sesion(juego: Path) -> list[dict]:
    """Al cerrar el juego: suma lo agregado dentro de el y repara servers.dat."""
    juego = Path(juego)
    al_arrancar = _leer_lanzamiento(juego)
    lista = sincronizar(juego, fusionar=al_arrancar is not None,
                        ignorar=al_arrancar)
    _borrar_lanzamiento(juego)
    return lista


def unir(direccion: str) -> tuple[str, int]:
    """'host' o 'host:puerto' -> ('host', puerto); 25565 si falta."""
    limpia = normalizar(direccion)
    if ":" in limpia:
        host, _, puerto = limpia.rpartition(":")
        return host, int(puerto)
    return limpia, PUERTO
