#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

if ! declare -F log >/dev/null 2>&1; then
  log() { printf '[wait-up] %s\n' "$*"; }
fi
if ! declare -F die >/dev/null 2>&1; then
  die() { printf '[wait-up] ERREUR: %s\n' "$*" >&2; exit 1; }
fi

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

endpoint_ok() {
  local url="$1"
  local body
  body="$(curl -fsS --max-time 2 "$url" 2>/dev/null)" || return 1
  if [[ "$body" =~ \"status\"[[:space:]]*:[[:space:]]*\"ok\" ]]; then
    return 0
  fi
  return 1
}

wait_up() {
  local api_port="${API_PORT:-3000}"
  local harv_port="${HARVESTER_PORT:-3001}"
  local web_port="${PORT:-8081}"
  local timeout_sec="${API_HEALTH_TIMEOUT:-120}"
  local elapsed=0
  local interval=2

  log "Attente de la stack (API :${api_port}, Harvester :${harv_port}, Frontend :${web_port}, timeout=${timeout_sec}s)..."
  while [ "$elapsed" -lt "$timeout_sec" ]; do
    if endpoint_ok "http://127.0.0.1:${api_port}/health" \
      && endpoint_ok "http://127.0.0.1:${harv_port}/health" \
      && endpoint_ok "http://127.0.0.1:${web_port}/health"; then
      log "Tous les services repondent OK."
      return 0
    fi
    sleep "$interval"
    elapsed=$((elapsed + interval))
  done

  if declare -F detect_compose >/dev/null 2>&1 && [ "${#COMPOSE[@]}" -gt 0 ]; then
    "${COMPOSE[@]}" -f "${COMPOSE_FILE:-$PROJECT_DIR/compose.yaml}" ps || true
    "${COMPOSE[@]}" -f "${COMPOSE_FILE:-$PROJECT_DIR/compose.yaml}" logs --tail 40 || true
  fi
  die "Timeout (${timeout_sec}s) en attendant la disponibilite de la stack."
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  wait_up
fi
