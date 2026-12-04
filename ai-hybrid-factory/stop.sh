#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

FACTORY_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$FACTORY_ROOT"

log() { printf '[stop] %s\n' "$*"; }
die() { printf '[stop] ERREUR: %s\n' "$*" >&2; exit 1; }

if [ "$#" -ne 0 ]; then
  die "Aucune option requise : lancez simplement ./stop.sh"
fi

# shellcheck source=scripts/compose-lib.sh
source "$FACTORY_ROOT/scripts/compose-lib.sh"
compose_down

if [ -f "$FACTORY_ROOT/.logs/frontend_static.pid" ]; then
  pid="$(tr -d '[:space:]' < "$FACTORY_ROOT/.logs/frontend_static.pid" || true)"
  if [ -n "$pid" ]; then
    kill "$pid" 2>/dev/null || true
  fi
  rm -f "$FACTORY_ROOT/.logs/frontend_static.pid"
fi

log "Stack arretee proprement."
