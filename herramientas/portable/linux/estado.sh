#!/usr/bin/env bash
# Muestra si el servidor y el tunel estan prendidos, y las ultimas lineas.
cd "$(dirname "$0")"

if [ -f servidor.pid ] && kill -0 "$(cat servidor.pid)" 2>/dev/null; then
    echo "servidor: prendido (pid $(cat servidor.pid))"
else
    echo "servidor: apagado"
fi

if pgrep -x playit >/dev/null 2>&1; then
    echo "playit:   prendido"
else
    echo "playit:   apagado"
fi

echo
echo "--- ultimas lineas del servidor"
tail -n 10 logs/servidor.log 2>/dev/null || echo "sin log todavia"
echo
echo "--- ultimas lineas del tunel"
tail -n 5 playit/daemon.log 2>/dev/null || echo "sin log todavia"
