#!/usr/bin/env bash
# Pide el cierre con SIGTERM. La JVM corre su shutdown hook, que guarda a los
# jugadores y las cuatro dimensiones antes de terminar. En Linux esto es el
# camino normal: no hace falta attach ni matar el proceso a la fuerza.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f servidor.pid ]; then
    echo "no hay servidor prendido"
else
    PID="$(cat servidor.pid)"
    if ! kill -0 "$PID" 2>/dev/null; then
        echo "el pid $PID ya no existe"
    else
        echo "pid $PID: pidiendo cierre ordenado"
        kill -TERM "$PID"
        for _ in $(seq 1 45); do
            kill -0 "$PID" 2>/dev/null || break
            sleep 2
        done
        if kill -0 "$PID" 2>/dev/null; then
            echo "sigue vivo despues de 90 s: mira logs/servidor.log"
            exit 1
        fi
        echo "servidor apagado y mundo guardado"
    fi
    rm -f servidor.pid
fi

pkill -x playit 2>/dev/null || true
echo "tunel cerrado"
