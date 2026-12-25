"""Exporta la instancia Create para pasarle el paquete a un amigo."""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from nucleo import compartir  # noqa: E402
from nucleo.instancias import Instancias  # noqa: E402
from nucleo.rutas import preparar_datos  # noqa: E402

raiz = preparar_datos(RAIZ)
inst = Instancias(raiz)
juego = inst.juego("create")
salida = raiz / "compartir"
salida.mkdir(parents=True, exist_ok=True)

for nombre, funcion in (("mrpack", compartir.mrpack), ("zip", compartir.manual)):
    try:
        r = funcion(raiz, juego, salida / (
            "Create-Fabrica-1.20.1.mrpack" if nombre == "mrpack"
            else "Create-Fabrica-mods.zip"),
            decir=lambda *a: print("  ", *a, flush=True))
        print(nombre, r)
    except Exception as fallo:
        print(nombre, "FALLO", type(fallo).__name__, fallo)
