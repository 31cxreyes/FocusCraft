"""Arranca el servidor dedicado para probar el launcher en tu propia PC.

    python herramientas\\jugar-servidor.py
    python herramientas\\jugar-servidor.py --probar
    python herramientas\\jugar-servidor.py --ram 4G --limite 300

Que hace, en orden:
  1. Si el puerto 25565 ya responde, no toca nada: solo dice que ya esta arriba
     (asi no pisa un servidor/tunel que ya este corriendo con jugadores).
  2. Si falta, lo prepara con `nucleo.dedicado.preparar` (instalador Forge,
     mods del servidor y config). Si ya estaba instalado, no reinstala.
  3. Lo prende con la consola conectada a un tubo (`entrada=True`) y espera a
     que el log diga que el mundo abrio.
  4. Queda ahi mostrando el estado. Ctrl+C manda `stop` por la consola para que
     el mundo se guarde y el servidor se apague limpio. Si no obedece en
     `--apagar` segundos (90 por defecto), lo termina.

No toca playit ni el tunel: para jugar con amigos usa `iniciar-servidor.bat`.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from nucleo import dedicado, estado  # noqa: E402
from nucleo.rutas import preparar_datos  # noqa: E402

DATOS = preparar_datos(RAIZ)
DIRECCION = f"127.0.0.1:{dedicado.PUERTO}"


def decir(*partes) -> None:
    print("  ", *partes, flush=True)


def servidor_arriba(direccion: str = DIRECCION, limite: float = 2.0) -> dict:
    """Pregunta por el latido de Minecraft. Nunca lanza: si falla, online=False."""
    try:
        return estado.latido(direccion, limite=limite)
    except Exception as fallo:  # el latido ya atrapa casi todo; esto es cinturon
        return {"online": False, "error": str(fallo)}


def enviar_stop(proceso, espera: float = 90.0) -> bool:
    """Manda 'stop' por stdin y espera a que el proceso cierre solo."""
    try:
        if proceso.stdin and not proceso.stdin.closed:
            proceso.stdin.write(b"stop\n")
            proceso.stdin.flush()
    except (BrokenPipeError, OSError, ValueError):
        pass
    try:
        proceso.wait(timeout=espera)
        return True
    except Exception:
        try:
            proceso.terminate()
            proceso.wait(timeout=10)
        except Exception:
            pass
        return False


def esperar_listo(proceso, log: Path, limite: float = 300.0, decir_fn=decir) -> bool:
    """Espera a que el log diga 'Done' o a que el proceso muera."""
    inicio = time.time()
    ultimo_aviso = inicio
    while time.time() - inicio < limite:
        if proceso.poll() is not None:
            decir_fn("servidor", f"se cerro solo (codigo {proceso.returncode})")
            return False
        if dedicado.listo(log):
            return True
        ahora = time.time()
        if ahora - ultimo_aviso >= 15:
            decir_fn("servidor", f"cargando… {int(ahora - inicio)}s")
            ultimo_aviso = ahora
        time.sleep(1.0)
    decir_fn("servidor", "no abrio a tiempo; mira el log")
    return False


def cola_log(log: Path, lineas: int = 14) -> list[str]:
    try:
        texto = Path(log).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return texto.splitlines()[-lineas:]


def _mostrar_arriba(latido: dict) -> None:
    version = latido.get("version") or "Minecraft"
    if isinstance(version, dict):
        version = version.get("name") or "Minecraft"
    en_linea = latido.get("jugadores")
    maximo = latido.get("maximo")
    extra = f" · {en_linea}/{maximo} jugadores" if isinstance(en_linea, int) else ""
    decir("servidor", f"ya esta arriba en {DIRECCION} · {version}{extra}")


def preparar_si_falta(datos: Path, instancia: str) -> dict:
    resumen = dedicado.resumen(datos)
    if resumen["instalado"] and resumen["mods"] > 0:
        return resumen
    decir("preparando", "instalando Forge y copiando mods del servidor…")
    dedicado.preparar(datos, instancia, decir=decir)
    return dedicado.resumen(datos)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="jugar-servidor",
        description="Arranca el servidor local de pruebas del launcher.",
    )
    parser.add_argument("--datos", default=str(DATOS), help="carpeta datos (por defecto la del launcher)")
    parser.add_argument("--instancia", default="create", help="instancia de la que salen los mods")
    parser.add_argument("--ram", default="", help="memoria del servidor, ej. 5G o 3G (solo si hay que prenderlo)")
    parser.add_argument("--limite", type=float, default=300.0, help="segundos maximos de carga")
    parser.add_argument("--apagar", type=float, default=90.0, help="segundos de espera al mandar stop")
    parser.add_argument("--probar", action="store_true", help="solo revisa si el puerto responde y sale")
    parser.add_argument("--parar", action="store_true", help="revisa el estado; para apagar usa Ctrl+C en esta ventana")
    args = parser.parse_args(argv)

    datos = Path(args.datos)

    if args.probar:
        latido = servidor_arriba()
        resumen = dedicado.resumen(datos)
        if latido.get("online"):
            _mostrar_arriba(latido)
            decir("resumen", f"instalado={resumen['instalado']} mods={resumen['mods']} mundo={resumen['mundo']} memoria={resumen['memoria']}")
            return 0
        decir("servidor", f"apagado ({DIRECCION} no responde)")
        decir("resumen", f"instalado={resumen['instalado']} mods={resumen['mods']} mundo={resumen['mundo']} memoria={resumen['memoria']}")
        return 1

    if args.parar:
        latido = servidor_arriba()
        if latido.get("online"):
            _mostrar_arriba(latido)
            decir("aviso", "este comando no puede mandar stop a un servidor que no arranco el;")
            decir("aviso", "apagalo desde el panel del launcher o con Ctrl+C en la ventana que lo prendio.")
            return 2
        decir("servidor", "ya esta apagado")
        return 0

    latido = servidor_arriba()
    if latido.get("online"):
        _mostrar_arriba(latido)
        decir("nada que hacer", "ya podes entrar desde el launcher a localhost:25565")
        return 0

    try:
        resumen = preparar_si_falta(datos, args.instancia)
        if args.ram:
            dedicado.fijar_memoria(datos, args.ram)
            resumen = dedicado.resumen(datos)
        decir("memoria", resumen["memoria"], f"· mods {resumen['mods']} · mundo {'si' if resumen['mundo'] else 'nuevo'}")
        proceso = dedicado.arrancar(datos, entrada=True)
    except Exception as fallo:
        decir("error", str(fallo))
        return 1

    log = Path(proceso.registro)
    decir("arrancando", f"pid {proceso.pid} · log {log}")
    if not esperar_listo(proceso, log, args.limite):
        for linea in cola_log(log):
            print("   |", linea)
        if proceso.poll() is None:
            decir("aviso", "el proceso sigue vivo pero no abrio; se deja corriendo.")
        else:
            decir("pista", "revisa el log o corre otra vez con --ram 3G si te quedaste sin memoria.")
        return 1

    decir("listo", f"entra desde el launcher a localhost:{dedicado.PUERTO}")
    decir("consola", "Ctrl+C en esta ventana apaga el servidor guardando el mundo")
    try:
        while proceso.poll() is None:
            time.sleep(0.5)
    except KeyboardInterrupt:
        decir("apagando", "mandando stop al servidor…")
        ok = enviar_stop(proceso, args.apagar)
        decir("apagado", "limpio" if ok else "a la fuerza (no respondio al stop)")
        return 0 if ok else 1

    decir("servidor", f"termino con codigo {proceso.returncode}")
    return 0 if proceso.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
