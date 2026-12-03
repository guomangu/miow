#!/usr/bin/env bash
set -euo pipefail

WORKDIR="${WORKDIR:-/workspace}"
cd "$WORKDIR"
mkdir -p logs output

TASK_MODE="${TASK_MODE:-code}"
CYCLE_DURATION_MIN="${CYCLE_DURATION_MIN:-30}"
MODEL_NAME="${MODEL_NAME:-qwen2.5-coder:32b}"
MAX_LOOP_ITER="${MAX_LOOP_ITER:-10}"

log() { printf '[gpu-task] %s\n' "$*"; }

if [ "${UNDER_TIMEOUT:-0}" != "1" ]; then
  log "Application du verrou temporel strict : ${CYCLE_DURATION_MIN} min"
  exec env UNDER_TIMEOUT=1 timeout "${CYCLE_DURATION_MIN}m" bash "$0" "$@"
fi

setup_podman_rootless() {
  if command -v podman >/dev/null 2>&1; then
    mkdir -p "$HOME/.config/containers"
    if [ ! -f "$HOME/.config/containers/storage.conf" ]; then
      printf '[storage]\ndriver = "vfs"\n' > "$HOME/.config/containers/storage.conf"
      log "Podman rootless configure (storage driver vfs)"
    fi
  else
    log "podman absent : conteneurs non demarres"
  fi
}

start_llm() {
  if command -v ollama >/dev/null 2>&1; then
    ollama serve >/dev/null 2>&1 &
    sleep 3
    if ollama pull "$MODEL_NAME" >/dev/null 2>&1; then
      log "Modele $MODEL_NAME pret"
    else
      log "Modele $MODEL_NAME indisponible : boucle de tests seule"
    fi
  else
    log "Ollama absent : boucle de tests seule"
  fi
}

run_code_mode() {
  setup_podman_rootless
  start_llm
  if command -v podman-compose >/dev/null 2>&1 && [ -f docker-compose.yml -o -f .env ]; then
    podman-compose --env-file .env up -d --build || log "podman-compose up en echec (poursuite)"
  fi
  WORKDIR="$WORKDIR" MAX_LOOP_ITER="$MAX_LOOP_ITER" MODEL_NAME="$MODEL_NAME" python3 scripts/gpu_dev_loop.py
}

run_media_mode() {
  start_llm
  log "Mode media : artefacts dans $WORKDIR/output (aspires par l'hote)"
  if command -v ollama >/dev/null 2>&1; then
    ollama run "$MODEL_NAME" "Genere un manifeste JSON des taches media decrites dans docs/NEXT_SPRINT.md" > output/media_manifest.json 2>/dev/null || true
  fi
  printf 'media task done\n' > output/.ready
}

main() {
  log "Demarrage (mode $TASK_MODE) dans $WORKDIR"
  case "$TASK_MODE" in
    code) run_code_mode ;;
    media) run_media_mode ;;
    *) log "TASK_MODE inconnu : $TASK_MODE"; return 1 ;;
  esac
}

main "$@"
