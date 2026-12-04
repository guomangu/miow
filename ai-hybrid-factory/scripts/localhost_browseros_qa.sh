#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FACTORY_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$FACTORY_DIR"

LOG_PREFIX="browseros-qa"
# shellcheck source=common.sh
source "$SCRIPT_DIR/common.sh"
load_factory_config "$FACTORY_DIR"
PROJECT_DIR="$(resolve_target_project_dir "$FACTORY_DIR")"

BROWSEROS_ENABLED="${BROWSEROS_ENABLED:-auto}"
LOCALHOST_URL="${LOCALHOST_URL:-http://localhost:${PORT:-8081}}"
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
    kill_process_tree "$STARTED_BG_PID"
    rm -f "$PID_FILE"
  fi
  if [ "$STOP_LOCALHOST_AFTER_QA" = "true" ] && [ "$STARTED_COMPOSE" -eq 1 ]; then
    if [ -x "$PROJECT_DIR/stop.sh" ]; then
      (cd "$PROJECT_DIR" && ./stop.sh) >/dev/null 2>&1 || true
    elif [ -f "$SCRIPT_DIR/compose-lib.sh" ]; then
      # shellcheck source=compose-lib.sh
      source "$SCRIPT_DIR/compose-lib.sh"
      COMPOSE_FILE="$PROJECT_DIR/compose.yaml" compose_down >/dev/null 2>&1 || true
    fi
  fi
  return 0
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
  if [ -n "$LOCALHOST_START_CMD" ]; then
    return 0
  fi
  if [ -f "$PROJECT_DIR/compose.yaml" ] || [ -f "$PROJECT_DIR/frontend/package.json" ] || [ -f "$PROJECT_DIR/frontend/dist/index.html" ] || [ -f "$SCRIPT_DIR/serve-static.mjs" ]; then
    return 0
  fi
  if is_localhost_up; then
    return 0
  fi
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
    if [ -n "$old_pid" ]; then
      kill "$old_pid" 2>/dev/null || true
    fi
    rm -f "$PID_FILE"
  fi

  if [ -n "$LOCALHOST_START_CMD" ]; then
    log "Demarrage via LOCALHOST_START_CMD"
    bash -c "$LOCALHOST_START_CMD" >/dev/null 2>&1 &
    STARTED_BG_PID=$!
    printf '%s\n' "$STARTED_BG_PID" > "$PID_FILE"
    return 0
  fi

  if [ -x "$PROJECT_DIR/start.sh" ] && [ -f "$PROJECT_DIR/compose.yaml" ]; then
    log "Demarrage de la stack via ./start.sh pour QA BrowserOS ($PROJECT_DIR)"
    if (cd "$PROJECT_DIR" && ./start.sh); then
      STARTED_COMPOSE=1
      if [ -f "$PROJECT_DIR/.env" ]; then
        set -a
        # shellcheck disable=SC1091
        source "$PROJECT_DIR/.env"
        set +a
        LOCALHOST_URL="http://localhost:${PORT:-8081}"
      fi
      return 0
    fi
  fi

  if [ -f "$SCRIPT_DIR/serve-static.mjs" ] && command -v node >/dev/null 2>&1; then
    local port
    port="$(python3 -c 'import urllib.parse,sys; u=urllib.parse.urlparse(sys.argv[1]); print(u.port or 8081)' "$LOCALHOST_URL")"
    log "Serveur statique Node sur $LOCALHOST_URL (scripts/serve-static.mjs)"
    PORT="$port" FRONTEND_DIST_DIR="$PROJECT_DIR/frontend/dist" RS_API_BASE_URL="${RS_API_BASE_URL:-http://localhost:${API_PORT:-3000}}" node "$SCRIPT_DIR/serve-static.mjs" >/dev/null 2>&1 &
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
      log "Aucune cible web detectee : QA localhost/BrowserOS ignoree (mode auto)"
      return 0
    fi
    die "BROWSEROS_ENABLED=true mais aucune cible web ni URL active detectee"
  fi

  start_localhost_stack || true

  local qa_args=(
    --url "$LOCALHOST_URL"
    --routes "$LOCALHOST_ROUTES"
    --wait-sec "$LOCALHOST_WAIT_SEC"
    --viewports "$BROWSEROS_VIEWPORTS"
    --session-name "$BROWSEROS_SESSION_NAME"
    --workdir "$FACTORY_DIR"
  )
  if [ -z "$BROWSEROS_AUTO_CMD" ]; then
    qa_args+=(--headless-check)
  fi

  if FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/visual_qa_probe.py" "${qa_args[@]}"; then
    if [ -n "$BROWSEROS_AUTO_CMD" ]; then
      log "Execution du hook BrowserOS automatise (BROWSEROS_AUTO_CMD)"
      BROWSEROS_MANIFEST="$FACTORY_DIR/logs/browseros_audit_manifest.json" \
      BROWSEROS_PROBE_SCRIPT="$FACTORY_DIR/logs/browseros_run_ready.js" \
      BROWSEROS_RESULTS_OUT="$FACTORY_DIR/logs/browseros_results.json" \
        bash -c "$BROWSEROS_AUTO_CMD" || warn "BROWSEROS_AUTO_CMD a retourne une erreur"
      if [ -f "$FACTORY_DIR/logs/browseros_results.json" ]; then
        FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/visual_qa_probe.py" \
          "${qa_args[@]}" --no-wait --ingest-browseros "$FACTORY_DIR/logs/browseros_results.json" || true
      fi
    fi
    log "Sonde localhost OK. Manifeste BrowserOS pret : logs/browseros_audit_manifest.json"
    local vis_doc
    vis_doc="$(basename "$(resolve_doc_path "$FACTORY_DIR/docs" "VISUAL_DEFECTS_REPORT.md")")"
    log "Rapport visuel mis a jour : docs/$vis_doc"
    return 0
  else
    log "Serveur localhost indisponible sur $LOCALHOST_URL"
    if [ "$BROWSEROS_ENABLED" = "auto" ]; then
      return 0
    fi
    return 1
  fi
}

main "$@"
