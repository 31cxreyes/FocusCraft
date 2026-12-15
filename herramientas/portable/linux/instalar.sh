#!/usr/bin/env bash
# Prepara el servidor en ~/FocusCraft usando lo que hay en este pendrive.
#
#   bash /media/$USER/MINT-SETUP/Para-Ubuntu/instalar.sh
#
# Copia el mundo y los mods desde FocusCraft-Servidor\Servidor, descomprime
# el Java 17 de Linux, deja el agente de playit y los scripts en su lugar.
set -euo pipefail

USB="$(cd "$(dirname "$0")" && pwd)"
ORIGEN="$(cd "$USB/../FocusCraft-Servidor" && pwd)"
DESTINO="${1:-$HOME/FocusCraft}"

echo "origen:  $ORIGEN"
echo "destino: $DESTINO"

if [ ! -d "$ORIGEN/Servidor" ]; then
    echo "no encuentro FocusCraft-Servidor/Servidor al lado de Para-Ubuntu"
    exit 1
fi
if [ ! -f "$USB/jdk17-linux.tar.gz" ]; then
    echo "no encuentro jdk17-linux.tar.gz en $USB"
    exit 1
fi

mkdir -p "$DESTINO"

echo "[1/4] mundo y mods (unos 700 MB, por USB tarda un rato)"
rm -rf "$DESTINO/Servidor"
cp -a "$ORIGEN/Servidor" "$DESTINO/"
rm -f "$DESTINO/Servidor/world/session.lock"

echo "[2/4] java 17 de linux"
if [ ! -x "$DESTINO/java/bin/java" ]; then
    rm -rf "$DESTINO"/jdk-17*
    tar -xzf "$USB/jdk17-linux.tar.gz" -C "$DESTINO"
    mv "$DESTINO"/jdk-17* "$DESTINO/java"
fi

echo "[3/4] playit y el secreto del tunel"
mkdir -p "$DESTINO/playit"
cp -f "$USB/playit-linux-amd64" "$DESTINO/playit/playit"
cp -f "$ORIGEN/playit/playit.toml" "$DESTINO/playit/playit.toml"
chmod +x "$DESTINO/playit/playit"

echo "[4/4] scripts"
cp -f "$USB/iniciar.sh" "$USB/apagar.sh" "$USB/estado.sh" "$DESTINO/"
chmod +x "$DESTINO/iniciar.sh" "$DESTINO/apagar.sh" "$DESTINO/estado.sh"

echo
echo "listo. para arrancar:"
echo "  $DESTINO/iniciar.sh"
echo "y para cortar:"
echo "  $DESTINO/apagar.sh"
