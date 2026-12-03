#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

if ! declare -F log >/dev/null 2>&1; then
  log() { printf '[compose] %s\n' "$*"; }
fi
if ! declare -F die >/dev/null 2>&1; then
  die() { printf '[compose] ERREUR: %s\n' "$*" >&2; exit 1; }
fi

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_FILE="${COMPOSE_FILE:-$PROJECT_DIR/compose.yaml}"
COMPOSE=()

case "$(uname -s 2>/dev/null || echo unknown)" in
  MINGW*|MSYS*|CYGWIN*)
    export MSYS_NO_PATHCONV=1
    ;;
esac

_ensure_podman_ready() {
  if podman info >/dev/null 2>&1; then
    return 0
  fi
  local os_name
  os_name="$(uname -s 2>/dev/null || echo unknown)"
  if [ "$os_name" = "Darwin" ] || [[ "$os_name" == MINGW* ]] || [[ "$os_name" == MSYS* ]]; then
    log "Demarrage de la VM Podman (macOS/Windows)..."
    podman machine list --format '{{.Name}}' >/dev/null 2>&1 || true
    if [ -z "$(podman machine list --quiet 2>/dev/null || true)" ]; then
      podman machine init >/dev/null 2>&1 || true
    fi
    podman machine start >/dev/null 2>&1 || true
  fi
  podman info >/dev/null 2>&1
}

_docker_fallback() {
  if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    if docker compose version >/dev/null 2>&1; then
      COMPOSE=(docker compose)
      return 0
    fi
    if command -v docker-compose >/dev/null 2>&1; then
      COMPOSE=(docker-compose)
      return 0
    fi
  fi
  return 1
}

detect_compose() {
  if [ -n "${COMPOSE_CMD:-}" ]; then
    read -r -a COMPOSE <<< "$COMPOSE_CMD"
    if [ "${#COMPOSE[@]}" -eq 0 ]; then
      die "COMPOSE_CMD est vide ou invalide."
    fi
  elif command -v podman-compose >/dev/null 2>&1 && _ensure_podman_ready; then
    COMPOSE=(podman-compose)
  elif command -v podman >/dev/null 2>&1 && podman compose version >/dev/null 2>&1 && _ensure_podman_ready; then
    COMPOSE=(podman compose)
  elif _docker_fallback; then
    return 0
  elif command -v podman-compose >/dev/null 2>&1; then
    COMPOSE=(podman-compose)
  elif command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    COMPOSE=(docker compose)
  elif command -v docker-compose >/dev/null 2>&1; then
    COMPOSE=(docker-compose)
  else
    die "Aucun moteur Compose operationnel (Podman ou Docker Desktop requis)."
  fi

  if [ "${COMPOSE[0]}" = "podman" ] || [ "${COMPOSE[0]}" = "podman-compose" ]; then
    if ! _ensure_podman_ready; then
      if _docker_fallback; then
        log "Podman indisponible : bascule automatique sur ${COMPOSE[*]}."
        return 0
      fi
      die "Podman ne repond pas (Linux rootless : /etc/subuid+/etc/subgid ; Mac/Win : podman machine start ou Docker Desktop)."
    fi
  fi
  return 0
}

compose_up() {
  detect_compose
  if [ ! -f "$COMPOSE_FILE" ]; then
    die "Fichier compose introuvable : $COMPOSE_FILE"
  fi
  local env_args=()
  if [ -f "$PROJECT_DIR/.env" ]; then
    env_args=(--env-file "$PROJECT_DIR/.env")
  fi
  log "Demarrage Compose (${COMPOSE[*]}) : $COMPOSE_FILE"
  "${COMPOSE[@]}" "${env_args[@]}" -f "$COMPOSE_FILE" up --build -d
  return 0
}

compose_down() {
  detect_compose
  if [ ! -f "$COMPOSE_FILE" ]; then
    return 0
  fi
  local env_args=()
  if [ -f "$PROJECT_DIR/.env" ]; then
    env_args=(--env-file "$PROJECT_DIR/.env")
  fi
  if command -v timeout >/dev/null 2>&1; then
    timeout 30s "${COMPOSE[@]}" "${env_args[@]}" -f "$COMPOSE_FILE" down --remove-orphans >/dev/null 2>&1 || true
  else
    "${COMPOSE[@]}" "${env_args[@]}" -f "$COMPOSE_FILE" down --remove-orphans >/dev/null 2>&1 || true
  fi
  return 0
}
