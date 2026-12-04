#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

FACTORY_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$FACTORY_ROOT"

log() { printf '[start] %s\n' "$*"; }
die() { printf '[start] ERREUR: %s\n' "$*" >&2; exit 1; }

if [ "$#" -ne 0 ]; then
  die "Aucune option requise : lancez simplement ./start.sh"
fi

bash "$FACTORY_ROOT/scripts/git-update.sh"

# shellcheck source=scripts/ensure-dependencies.sh
source "$FACTORY_ROOT/scripts/ensure-dependencies.sh"
ensure_dependencies

# shellcheck source=scripts/prepare-environment.sh
source "$FACTORY_ROOT/scripts/prepare-environment.sh"
prepare_environment

# shellcheck source=scripts/select-ports.sh
source "$FACTORY_ROOT/scripts/select-ports.sh"
select_ports

# shellcheck source=scripts/sync-urls.sh
source "$FACTORY_ROOT/scripts/sync-urls.sh"
sync_urls

# shellcheck source=scripts/compose-lib.sh
source "$FACTORY_ROOT/scripts/compose-lib.sh"
compose_up

# shellcheck source=scripts/wait-up.sh
source "$FACTORY_ROOT/scripts/wait-up.sh"
wait_up

log "Stack operationnelle (API=${API_PORT:-3000}, Harvester=${HARVESTER_PORT:-3001}, Web=${PORT:-8081})."
