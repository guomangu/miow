#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FACTORY_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$FACTORY_DIR"

CONFIG_FILE="${CONFIG_FILE:-$FACTORY_DIR/config/factory.conf}"
# shellcheck source=../config/factory.conf
source "$CONFIG_FILE"

CYCLE_FILE="$FACTORY_DIR/.CYCLE_COUNT"
DONE_FILE="$FACTORY_DIR/.DONE"
REPORT_FILE="$FACTORY_DIR/docs/CYCLE_REPORT.md"
INSTANCE_ID=""
SSH_HOST=""
SSH_PORT=""
PULL_PID=""

log() { printf '[supervisor] %s\n' "$*"; }
die() { printf '[supervisor] ERREUR: %s\n' "$*" >&2; exit 1; }

cleanup() {
  if [ -n "$INSTANCE_ID" ]; then
    log "Destruction de l'instance Vast.ai $INSTANCE_ID"
    vastai destroy instance "$INSTANCE_ID" --force >/dev/null 2>&1 || true
    INSTANCE_ID=""
  fi
  if [ -n "$PULL_PID" ]; then
    kill "$PULL_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

current_cycle() {
  if [ -f "$CYCLE_FILE" ]; then cat "$CYCLE_FILE"; else echo 0; fi
}

check_guards() {
  if [ -f "$DONE_FILE" ]; then die "Fichier .DONE present : orchestration arretee"; fi
  local c
  c="$(current_cycle)"
  if [ "$c" -ge "$MAX_CYCLES" ]; then die "MAX_CYCLES=$MAX_CYCLES atteint"; fi
  command -v vastai >/dev/null 2>&1 || die "vastai CLI introuvable (pip install vastai)"
  command -v rsync >/dev/null 2>&1 || die "rsync introuvable"
  command -v ssh >/dev/null 2>&1 || die "ssh introuvable"
  command -v python3 >/dev/null 2>&1 || die "python3 introuvable"
  [ -f "$FACTORY_DIR/.env.mock" ] || die ".env.mock manquant"
  [ -f "$FACTORY_DIR/.env" ] || die ".env manquant (copier .env.mock puis renseigner les vraies cles)"
}

pick_offer() {
  local raw
  raw="$(vastai search offers --raw "verified=true reliability > $MIN_RELIABILITY inet_down > $MIN_INET_DOWN_MBPS dph < $MAX_PRICE_PER_HOUR num_gpus >= 1" 2>/dev/null || true)"
  [ -n "$raw" ] || return 1
  OFFER_ID="$(GPU_QUERY="$GPU_QUERY" MAX_PRICE="$MAX_PRICE_PER_HOUR" python3 - "$raw" <<'PY'
import json, os, sys
try:
    offers = json.loads(sys.argv[1])
except Exception:
    sys.exit(1)
allowed = set(os.environ.get("GPU_QUERY", "RTX_3090 RTX_4090").split())
maxp = float(os.environ.get("MAX_PRICE", "0.16"))
cands = [o for o in offers
         if str(o.get("gpu_name", "")) in allowed
         and float(o.get("dph_total", 1e9)) < maxp
         and int(o.get("num_gpus", 0)) >= 1]
cands.sort(key=lambda o: o["dph_total"])
print(cands[0]["id"] if cands else "")
PY
)"
  [ -n "${OFFER_ID:-}" ] || return 1
  log "Offre retenue : $OFFER_ID"
}

create_instance() {
  log "Creation de l'instance (image $VAST_IMAGE)"
  vastai create instance "$OFFER_ID" \
    --image "$VAST_IMAGE" \
    --disk "$VAST_DISK_GB" \
    --ssh \
    --env "TASK_MODE=$TASK_MODE" >/dev/null 2>&1 || true
  INSTANCE_ID="$(vastai show instances --raw 2>/dev/null | python3 -c '
import json, sys
try:
    inst = json.load(sys.stdin)
    items = sorted(inst.values(), key=lambda v: v.get("start_date", 0), reverse=True)
    print(str(items[0]["id"]) if items else "")
except Exception:
    print("")
')"
  [ -n "$INSTANCE_ID" ] || die "Impossible de determiner l'ID d'instance"
  log "Instance : $INSTANCE_ID"
}

wait_for_ssh() {
  local waited=0
  while [ "$waited" -lt "$SSH_TIMEOUT_SEC" ]; do
    local url
    url="$(vastai ssh-url "$INSTANCE_ID" 2>/dev/null || true)"
    if [ -n "$url" ]; then
      SSH_HOST="$(printf '%s' "$url" | awk '{print $(NF-2)}')"
      SSH_PORT="$(printf '%s' "$url" | awk '{print $NF}')"
      case "$SSH_HOST" in *@*) : ;; *) return 1 ;; esac
      return 0
    fi
    sleep 5
    waited=$((waited + 5))
  done
  return 1
}

ssh_cmd() {
  ssh -p "$SSH_PORT" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=15 "$SSH_HOST" "$@"
}

rsync_opts() {
  printf '%s' "-az --delete -e ssh -p $SSH_PORT -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
}

push_code() {
  log "Push du code non sensible vers l'instance"
  eval rsync $(rsync_opts) \
    --exclude '.git' --exclude '.env' --exclude 'outputs_ia' --exclude 'logs' \
    --exclude '.CYCLE_COUNT' --exclude '.DONE' \
    src/ tests/ fixtures/ config/ docs/NEXT_SPRINT.md scripts/run_gpu_task.sh scripts/gpu_dev_loop.py .env.mock \
    "$SSH_HOST:$REMOTE_WORKDIR/"
  ssh_cmd "cp -f '$REMOTE_WORKDIR/.env.mock' '$REMOTE_WORKDIR/.env'"
}

media_pull_loop() {
  log "Aspiration periodique des artefacts media vers outputs_ia/"
  while true; do
    eval rsync $(rsync_opts) --remove-source-files "$SSH_HOST:$REMOTE_WORKDIR/output/" "$FACTORY_DIR/outputs_ia/" || true
    sleep "$PULL_INTERVAL_SEC"
  done
}

run_remote() {
  log "Lancement de la tache GPU (mode $TASK_MODE, limite ${CYCLE_DURATION_MIN} min)"
  if [ "$TASK_MODE" = "media" ]; then
    media_pull_loop &
    PULL_PID=$!
  fi
  if ssh_cmd "cd '$REMOTE_WORKDIR' && TASK_MODE='$TASK_MODE' CYCLE_DURATION_MIN='$CYCLE_DURATION_MIN' MODEL_NAME='$MODEL_NAME' bash scripts/run_gpu_task.sh"; then
    log "Tache GPU terminee normalement"
  else
    log "Tache GPU terminee en erreur (code non nul) : rapatriement du code quand meme"
  fi
  if [ -n "$PULL_PID" ]; then
    kill "$PULL_PID" 2>/dev/null || true
    wait "$PULL_PID" 2>/dev/null || true
    PULL_PID=""
    eval rsync $(rsync_opts) --remove-source-files "$SSH_HOST:$REMOTE_WORKDIR/output/" "$FACTORY_DIR/outputs_ia/" || true
  fi
}

pull_back() {
  log "Rapatriement du code et des logs"
  eval rsync $(rsync_opts) "$SSH_HOST:$REMOTE_WORKDIR/src/" "$FACTORY_DIR/src/" || true
  eval rsync $(rsync_opts) "$SSH_HOST:$REMOTE_WORKDIR/tests/" "$FACTORY_DIR/tests/" || true
  eval rsync $(rsync_opts) "$SSH_HOST:$REMOTE_WORKDIR/logs/" "$FACTORY_DIR/logs/" || true
}

destroy_instance() {
  if [ -n "$INSTANCE_ID" ]; then
    log "Destruction de l'instance $INSTANCE_ID"
    vastai destroy instance "$INSTANCE_ID" --force >/dev/null 2>&1 || true
    INSTANCE_ID=""
  fi
}

run_integration() {
  local status="OK"
  {
    echo "# Rapport de cycle $(date -u +%Y-%m-%dT%H:%M:%SZ) (cycle $(current_cycle))"
    echo
    echo "Mode : $TASK_MODE"
    echo
    if command -v podman-compose >/dev/null 2>&1; then
      if podman-compose --env-file .env up -d --build; then
        echo "- Stack locale (vrai .env) : demarree"
      else
        status="ECHEC"
        echo "- Stack locale (vrai .env) : ECHEC du demarrage"
      fi
    else
      echo "- podman-compose absent : demarrage de la stack ignore"
    fi
    echo
    if [ -d tests/integration ]; then
      if python3 -c 'import pytest' >/dev/null 2>&1; then
        if python3 -m pytest tests/integration -q; then
          echo "- Tests d'integration : OK"
        else
          status="ECHEC"
          echo "- Tests d'integration : ECHEC"
        fi
      else
        for t in tests/integration/*; do
          [ -e "$t" ] || continue
          if [ -x "$t" ]; then
            if "$t"; then :; else status="ECHEC"; echo "- $t : ECHEC"; fi
          fi
        done
        echo "- Tests d'integration (shell) : voir logs ci-dessus"
      fi
    fi
    echo
    echo "Resultat global : $status"
  } > "$REPORT_FILE" 2>&1
  echo "$status"
}

bump_cycle() {
  local next
  next=$(( $(current_cycle) + 1 ))
  local tmp
  tmp="$(mktemp "$FACTORY_DIR/.CYCLE_COUNT.XXXXXX")"
  printf '%s\n' "$next" > "$tmp"
  mv "$tmp" "$CYCLE_FILE"
  log "Compteur de cycles : $next/$MAX_CYCLES"
}

main() {
  check_guards
  pick_offer || die "Aucune offre Vast.ai ne correspond aux criteres (prix < $MAX_PRICE_PER_HOUR \$/h, GPU : $GPU_QUERY)"
  create_instance
  wait_for_ssh || die "SSH de l'instance $INSTANCE_ID indisponible apres ${SSH_TIMEOUT_SEC}s"
  log "SSH pret : $SSH_HOST:$SSH_PORT"
  push_code
  run_remote
  pull_back
  destroy_instance
  local result
  result="$(run_integration)"
  bump_cycle
  log "Cycle termine (resultat integration : $result). Rapport : docs/CYCLE_REPORT.md"
}

main "$@"
