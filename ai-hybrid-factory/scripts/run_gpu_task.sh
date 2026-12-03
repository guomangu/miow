#!/usr/bin/env bash
set -euo pipefail

WORKDIR="${WORKDIR:-/workspace}"
cd "$WORKDIR"
mkdir -p logs output

TASK_MODE="${TASK_MODE:-code}"
CYCLE_DURATION_MIN="${CYCLE_DURATION_MIN:-30}"
MODEL_NAME="${MODEL_NAME:-qwen2.5-coder:14b}"
OLLAMA_API_URL="${OLLAMA_API_URL:-http://127.0.0.1:11434}"
OLLAMA_NUM_CTX="${OLLAMA_NUM_CTX:-16384}"
OLLAMA_TEMPERATURE="${OLLAMA_TEMPERATURE:-0.1}"
OLLAMA_KV_CACHE_TYPE="${OLLAMA_KV_CACHE_TYPE:-q8_0}"
OLLAMA_KEEP_ALIVE="${OLLAMA_KEEP_ALIVE:-30m}"
GPU_LLM_TIMEOUT_SEC="${GPU_LLM_TIMEOUT_SEC:-180}"
GPU_CONTEXT_MAX_CHARS="${GPU_CONTEXT_MAX_CHARS:-48000}"
GPU_PROTECT_TESTS="${GPU_PROTECT_TESTS:-true}"
GPU_ALLOW_NEW_TESTS="${GPU_ALLOW_NEW_TESTS:-true}"
MAX_LOOP_ITER="${MAX_LOOP_ITER:-10}"
VAST_AUTO_INSTALL_TOOLS="${VAST_AUTO_INSTALL_TOOLS:-true}"

log() { printf '[gpu-task] %s\n' "$*"; }

if [ "${UNDER_TIMEOUT:-0}" != "1" ]; then
  log "Application du verrou temporel strict : ${CYCLE_DURATION_MIN} min"
  exec env UNDER_TIMEOUT=1 timeout "${CYCLE_DURATION_MIN}m" bash "$0" "$@"
fi

ensure_gpu_tools() {
  [ "$VAST_AUTO_INSTALL_TOOLS" = "true" ] || return 0
  if ! command -v curl >/dev/null 2>&1 && command -v apt-get >/dev/null 2>&1; then
    apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq curl zstd >/dev/null 2>&1 || true
  fi
  if ! command -v ollama >/dev/null 2>&1 && command -v curl >/dev/null 2>&1; then
    log "Installation automatique d'Ollama sur l'instance GPU"
    curl -fsSL https://ollama.com/install.sh | sh >/dev/null 2>&1 || log "Installation Ollama echouee"
  fi
  if command -v python3 >/dev/null 2>&1 && ! python3 -c 'import pytest' >/dev/null 2>&1; then
    python3 -m pip install -q pytest >/dev/null 2>&1 || true
  fi
  if [ -f docker-compose.yml ] && [ -f src/Dockerfile ] && ! command -v podman-compose >/dev/null 2>&1 && command -v python3 >/dev/null 2>&1; then
    python3 -m pip install -q podman-compose >/dev/null 2>&1 || true
  fi
}

setup_podman_rootless() {
  if command -v podman >/dev/null 2>&1; then
    mkdir -p "$HOME/.config/containers"
    if [ ! -f "$HOME/.config/containers/storage.conf" ]; then
      printf '[storage]\ndriver = "vfs"\n' > "$HOME/.config/containers/storage.conf"
      log "Podman rootless configure (storage driver vfs)"
    fi
  else
    log "podman absent : execution directe sans conteneur"
  fi
}

wait_ollama_ready() {
  local tries=0
  while [ "$tries" -lt 30 ]; do
    if python3 - "$OLLAMA_API_URL/api/tags" <<'PY' >/dev/null 2>&1
import sys, urllib.request
urllib.request.urlopen(sys.argv[1], timeout=2).close()
PY
    then
      return 0
    fi
    sleep 1
    tries=$((tries + 1))
  done
  return 1
}

start_llm() {
  if command -v ollama >/dev/null 2>&1; then
    export OLLAMA_FLASH_ATTENTION=1
    export OLLAMA_KV_CACHE_TYPE
    export OLLAMA_KEEP_ALIVE
    if ! wait_ollama_ready >/dev/null 2>&1; then
      ollama serve >/workspace/logs/ollama.log 2>&1 &
    fi
    if wait_ollama_ready; then
      local expected_tag="$MODEL_NAME"
      case "$expected_tag" in
        *:*) ;;
        *) expected_tag="${expected_tag}:latest" ;;
      esac
      log "Espace disque disponible : $(df -h "$WORKDIR" | awk 'NR==2 {print $4 " libres sur " $2}')"
      if ollama list 2>/dev/null | awk 'NR>1 {print $1}' | grep -Fxq "$expected_tag"; then
        log "Modele $MODEL_NAME deja en cache"
      elif ollama pull "$MODEL_NAME" >>/workspace/logs/ollama.log 2>&1; then
        log "Modele $MODEL_NAME pret (RTX 3090)"
      else
        log "Modele $MODEL_NAME indisponible : boucle de tests seule"
      fi
    else
      log "Serveur Ollama injoignable : boucle de tests seule"
    fi
  else
    log "Ollama absent : boucle de tests seule"
  fi
}

run_code_mode() {
  ensure_gpu_tools
  setup_podman_rootless
  start_llm
  if command -v podman-compose >/dev/null 2>&1 && [ -f docker-compose.yml ] && [ -f src/Dockerfile ]; then
    podman-compose --env-file .env up -d --build || log "podman-compose up en echec (poursuite)"
  fi
  WORKDIR="$WORKDIR" \
  CYCLE_DURATION_MIN="$CYCLE_DURATION_MIN" \
  MAX_LOOP_ITER="$MAX_LOOP_ITER" \
  MODEL_NAME="$MODEL_NAME" \
  OLLAMA_API_URL="$OLLAMA_API_URL" \
  OLLAMA_NUM_CTX="$OLLAMA_NUM_CTX" \
  OLLAMA_TEMPERATURE="$OLLAMA_TEMPERATURE" \
  GPU_LLM_TIMEOUT_SEC="$GPU_LLM_TIMEOUT_SEC" \
  GPU_CONTEXT_MAX_CHARS="$GPU_CONTEXT_MAX_CHARS" \
  GPU_PROTECT_TESTS="$GPU_PROTECT_TESTS" \
  GPU_ALLOW_NEW_TESTS="$GPU_ALLOW_NEW_TESTS" \
    python3 scripts/gpu_dev_loop.py
}

run_media_mode() {
  ensure_gpu_tools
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
