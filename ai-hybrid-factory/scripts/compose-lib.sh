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

detect_compose() {
  if [ -n "${COMPOSE_CMD:-}" ]; then
    read -r -a COMPOSE <<< "$COMPOSE_CMD"
    if [ "${#COMPOSE[@]}" -eq 0 ]; then
      die "COMPOSE_CMD est vide ou invalide."
    fi
  elif command -v podman-compose >/dev/null 2>&1; then
    COMPOSE=(podman-compose)
  elif command -v podman >/dev/null 2>&1 && podman compose version >/dev/null 2>&1; then
    COMPOSE=(podman compose)
  elif command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    COMPOSE=(docker compose)
  elif command -v docker-compose >/dev/null 2>&1; then
    COMPOSE=(docker-compose)
  else
    die "Aucun moteur Compose disponible."
  fi

  if [ "${COMPOSE[0]}" = "podman" ] || [ "${COMPOSE[0]}" = "podman-compose" ]; then
    podman info >/dev/null 2>&1 || die "Podman ne repond pas (/etc/subuid et /etc/subgid requis en rootless)."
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
  timeout 30s "${COMPOSE[@]}" "${env_args[@]}" -f "$COMPOSE_FILE" down --remove-orphans >/dev/null 2>&1 || true
  return 0
}
