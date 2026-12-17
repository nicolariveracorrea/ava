#!/usr/bin/env bash
# Lanzador de la CLI de Ava.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$DIR/ava.py" "$@"
