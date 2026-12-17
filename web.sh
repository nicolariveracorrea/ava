#!/usr/bin/env bash
# Ava — Real-English Studio · modo web
# Sirve la app en el navegador (por defecto solo en este equipo).
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

HOST="${AVA_HOST:-127.0.0.1}"
PORT="${AVA_PORT:-8777}"
OPEN=1
EXTRA=()

for arg in "$@"; do
  case "$arg" in
    --no-browser) OPEN=0 ;;
    --host=*) HOST="${arg#*=}" ;;
    --port=*) PORT="${arg#*=}" ;;
    *) EXTRA+=("$arg") ;;
  esac
done

case "$HOST" in
  127.0.0.1|localhost|::1) ;;
  *)
    echo "⚠️  Estás exponiendo Ava en '$HOST'."
    echo "   No la publiques en Internet sin autenticación y un proxy inverso."
    ;;
esac

ARGS=(--host "$HOST" --port "$PORT")
if [ "$OPEN" = "1" ]; then
  ARGS+=(--open)
fi

exec python3 app/server.py "${ARGS[@]}" "${EXTRA[@]}"
