#!/usr/bin/env bash
# Instala Ava en el menú de aplicaciones y en el escritorio.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
APPS="$HOME/.local/share/applications"
mkdir -p "$APPS"

sed "s|/home/nicolas/ava|$DIR|g" "$DIR/app/Ava.desktop" > "$APPS/ava.desktop"
chmod +x "$APPS/ava.desktop"
chmod +x "$DIR/app.sh" "$DIR/app/desktop.py"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APPS" >/dev/null 2>&1 || true
fi

if [ -d "$HOME/Desktop" ]; then
  cp "$APPS/ava.desktop" "$HOME/Desktop/Ava.desktop"
  chmod +x "$HOME/Desktop/Ava.desktop"
fi

echo "✅ Ava instalada."
echo "   Menú: $APPS/ava.desktop"
if [ -d "$HOME/Desktop" ]; then
  echo "   Escritorio: $HOME/Desktop/Ava.desktop"
fi
echo "   Lanzador: $DIR/app.sh"
