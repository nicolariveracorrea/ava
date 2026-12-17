#!/usr/bin/env bash
# Lanza la aplicación de Ava
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

if [ -n "${WAYLAND_DISPLAY:-}${DISPLAY:-}" ] && python3 -c "import PySide6.QtWebEngineWidgets" >/dev/null 2>&1; then
  exec python3 app/desktop.py "$@"
fi

exec python3 app/server.py --open "$@"
