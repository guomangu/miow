#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

log() { printf '[stop] %s\n' "$*"; }
die() { printf '[stop] ERREUR: %s\n' "$*" >&2; exit 1; }

if [ "$#" -ne 0 ]; then
  die "Aucune option requise : lancez simplement ./stop.sh"
fi

# shellcheck source=scripts/compose-lib.sh
source "$SCRIPT_DIR/scripts/compose-lib.sh"
compose_down

if [ -f "$SCRIPT_DIR/.logs/frontend_static.pid" ]; then
  pid="$(tr -d '[:space:]' < "$SCRIPT_DIR/.logs/frontend_static.pid" || true)"
  if [ -n "$pid" ]; then
    kill "$pid" 2>/dev/null || true
  fi
  rm -f "$SCRIPT_DIR/.logs/frontend_static.pid"
fi

log "Stack arretee proprement."
