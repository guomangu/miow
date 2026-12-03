#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FACTORY_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$FACTORY_DIR"

LOG_PREFIX="browseros-qa"
# shellcheck source=common.sh
source "$SCRIPT_DIR/common.sh"
load_factory_config "$FACTORY_DIR"

BROWSEROS_ENABLED="${BROWSEROS_ENABLED:-auto}"
LOCALHOST_URL="${LOCALHOST_URL:-http://localhost:8080}"
LOCALHOST_WAIT_SEC="${LOCALHOST_WAIT_SEC:-30}"
LOCALHOST_ROUTES="${LOCALHOST_ROUTES:-/}"
BROWSEROS_VIEWPORTS="${BROWSEROS_VIEWPORTS:-1440x900 390x844}"
BROWSEROS_SESSION_NAME="${BROWSEROS_SESSION_NAME:-localhost visual qa}"
LOCALHOST_START_CMD="${LOCALHOST_START_CMD:-}"
STOP_LOCALHOST_AFTER_QA="${STOP_LOCALHOST_AFTER_QA:-true}"
BROWSEROS_AUTO_CMD="${BROWSEROS_AUTO_CMD:-}"

PID_FILE="$FACTORY_DIR/logs/localhost_server.pid"
STARTED_BG_PID=""
STARTED_COMPOSE=0

cleanup_localhost() {
  if [ "$STOP_LOCALHOST_AFTER_QA" = "true" ] && [ -n "$STARTED_BG_PID" ]; then
    log "Arret du serveur localhost temporaire (PID $STARTED_BG_PID)"
    pkill -P "$STARTED_BG_PID" 2>/dev/null || true
    kill "$STARTED_BG_PID" 2>/dev/null || true
    rm -f "$PID_FILE"
  fi
  if [ "$STOP_LOCALHOST_AFTER_QA" = "true" ] && [ "$STARTED_COMPOSE" -eq 1 ] && command -v podman-compose >/dev/null 2>&1; then
    local env_flag=()
    [ -f "$FACTORY_DIR/.env" ] && env_flag=(--env-file "$FACTORY_DIR/.env")
    podman-compose "${env_flag[@]}" down >/dev/null 2>&1 || true
  fi
}
trap cleanup_localhost EXIT

is_localhost_up() {
  python3 - "$LOCALHOST_URL" <<'PY' >/dev/null 2>&1
import sys, urllib.request, urllib.error
try:
    with urllib.request.urlopen(sys.argv[1], timeout=2) as r:
        sys.exit(0 if r.status < 500 else 1)
except urllib.error.HTTPError as e:
    e.close()
    sys.exit(0 if e.code < 500 else 1)
except Exception:
    sys.exit(1)
PY
}

has_web_target() {
  [ -n "$LOCALHOST_START_CMD" ] && return 0
  [ -f "$FACTORY_DIR/src/Dockerfile" ] && return 0
  [ -f "$FACTORY_DIR/src/package.json" ] && return 0
  [ -f "$FACTORY_DIR/src/index.html" ] && return 0
  is_localhost_up && return 0
  return 1
}

start_localhost_stack() {
  mkdir -p "$FACTORY_DIR/logs"
  if is_localhost_up; then
    log "Serveur localhost deja actif sur $LOCALHOST_URL"
    return 0
  fi

  if [ -f "$PID_FILE" ]; then
    local old_pid
    old_pid="$(tr -d '[:space:]' < "$PID_FILE" || true)"
    [ -n "$old_pid" ] && kill "$old_pid" 2>/dev/null || true
    rm -f "$PID_FILE"
  fi

  if [ -n "$LOCALHOST_START_CMD" ]; then
    log "Demarrage via LOCALHOST_START_CMD"
    bash -c "$LOCALHOST_START_CMD" >/dev/null 2>&1 &
    STARTED_BG_PID=$!
    printf '%s\n' "$STARTED_BG_PID" > "$PID_FILE"
    return 0
  fi

  if [ -f "$FACTORY_DIR/src/Dockerfile" ] && command -v podman-compose >/dev/null 2>&1; then
    local env_flag=()
    if [ -f "$FACTORY_DIR/.env" ]; then
      env_flag=(--env-file "$FACTORY_DIR/.env")
    elif [ -f "$FACTORY_DIR/.env.mock" ]; then
      env_flag=(--env-file "$FACTORY_DIR/.env.mock")
    fi
    log "Demarrage de la stack locale pour QA BrowserOS"
    if podman-compose "${env_flag[@]}" up -d --build; then
      STARTED_COMPOSE=1
    else
      warn "podman-compose up a retourne une erreur"
    fi
    return 0
  fi

  if [ -f "$FACTORY_DIR/src/package.json" ] && [ -z "$LOCALHOST_START_CMD" ]; then
    warn "src/package.json detecte sans Dockerfile ni LOCALHOST_START_CMD : renseigner LOCALHOST_START_CMD dans .env"
  fi

  if [ -f "$FACTORY_DIR/src/index.html" ]; then
    local port
    port="$(python3 -c 'import urllib.parse,sys; u=urllib.parse.urlparse(sys.argv[1]); print(u.port or 8080)' "$LOCALHOST_URL")"
    log "Serveur statique Python sur $LOCALHOST_URL (dossier src/)"
    python3 -m http.server "$port" --directory "$FACTORY_DIR/src" >/dev/null 2>&1 &
    STARTED_BG_PID=$!
    printf '%s\n' "$STARTED_BG_PID" > "$PID_FILE"
    return 0
  fi

  return 1
}

main() {
  if [ "$BROWSEROS_ENABLED" = "false" ]; then
    log "QA BrowserOS desactivee (BROWSEROS_ENABLED=false)"
    return 0
  fi

  if ! has_web_target; then
    if [ "$BROWSEROS_ENABLED" = "auto" ]; then
      log "Aucune cible web detectee dans src/ : QA localhost/BrowserOS ignoree (mode auto)"
      return 0
    fi
    die "BROWSEROS_ENABLED=true mais aucune cible web ni URL active detectee"
  fi

  start_localhost_stack || true

  if FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/visual_qa_probe.py" \
    --url "$LOCALHOST_URL" \
    --routes "$LOCALHOST_ROUTES" \
    --wait-sec "$LOCALHOST_WAIT_SEC" \
    --viewports "$BROWSEROS_VIEWPORTS" \
    --session-name "$BROWSEROS_SESSION_NAME" \
    --workdir "$FACTORY_DIR"; then
    if [ -n "$BROWSEROS_AUTO_CMD" ]; then
      log "Execution du hook BrowserOS automatise (BROWSEROS_AUTO_CMD)"
      BROWSEROS_MANIFEST="$FACTORY_DIR/logs/browseros_audit_manifest.json" \
      BROWSEROS_PROBE_SCRIPT="$FACTORY_DIR/logs/browseros_run_ready.js" \
        bash -c "$BROWSEROS_AUTO_CMD" || warn "BROWSEROS_AUTO_CMD a retourne une erreur"
    fi
    log "Sonde localhost OK. Manifeste BrowserOS pret : logs/browseros_audit_manifest.json"
    log "Rapport visuel mis a jour : docs/VISUAL_DEFECTS_REPORT.md"
    return 0
  else
    log "Serveur localhost indisponible sur $LOCALHOST_URL"
    [ "$BROWSEROS_ENABLED" = "auto" ] && return 0 || return 1
  fi
}

main "$@"
