#!/usr/bin/env bash
# Prende el tunel y el servidor sin ventana. El proceso queda vivo aunque
# cierres la terminal: nohup lo despega de la sesion y le ignora el SIGHUP.
set -euo pipefail

RAIZ="$(cd "$(dirname "$0")" && pwd)"
cd "$RAIZ"
mkdir -p logs

if [ -f "$RAIZ/servidor.pid" ] && kill -0 "$(cat "$RAIZ/servidor.pid")" 2>/dev/null; then
    echo "ya hay un servidor prendido (pid $(cat "$RAIZ/servidor.pid"))"
    exit 1
fi

if ! pgrep -x playit >/dev/null 2>&1; then
    nohup "$RAIZ/playit/playit" \
        --secret-path "$RAIZ/playit/playit.toml" \
        --log-path "$RAIZ/playit/daemon.log" \
        >/dev/null 2>&1 &
    echo "playit arrancado"
else
    echo "playit ya estaba prendido"
fi

cd "$RAIZ/Servidor"
nohup "$RAIZ/java/bin/java" @user_jvm_args.txt \
    @libraries/net/minecraftforge/forge/1.20.1-47.4.28/unix_args.txt nogui \
    >> "$RAIZ/logs/servidor.log" 2>&1 &
echo $! > "$RAIZ/servidor.pid"

echo "servidor pid $(cat "$RAIZ/servidor.pid")"
echo "log: $RAIZ/logs/servidor.log"
echo "direccion: cried-opening.tun.ply.gg"
echo "esperando el Done (~40 s la primera vez)"
