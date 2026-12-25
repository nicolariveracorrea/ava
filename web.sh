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
    case "${AVA_ALLOW_REMOTE:-0}" in
      1|true|TRUE|yes|YES|on|ON|sí|si) ;;
      *)
        echo "🛡️  Bloqueado: '$HOST' expondría Ava a la red."
        echo "   El escudo solo escucha en 127.0.0.1 por defecto y el token no es autenticación de usuarios."
        echo "   Si confías en tu LAN, autorízalo de forma explícita:"
        echo "     AVA_ALLOW_REMOTE=1 ./web.sh --host=$HOST"
        exit 1
        ;;
    esac
    echo "⚠️  Red autorizada por AVA_ALLOW_REMOTE=1: Ava escuchará en '$HOST'."
    echo "   No la publiques en Internet sin autenticación y un proxy inverso con HTTPS."
    ;;
esac

ARGS=(--host "$HOST" --port "$PORT")
if [ "$OPEN" = "1" ]; then
  ARGS+=(--open)
fi

exec python3 app/server.py "${ARGS[@]}" "${EXTRA[@]}"
