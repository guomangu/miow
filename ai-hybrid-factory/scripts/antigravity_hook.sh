#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FACTORY_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$FACTORY_DIR"

LOG_PREFIX="hook"
# shellcheck source=common.sh
source "$SCRIPT_DIR/common.sh"
load_factory_config "$FACTORY_DIR"
PROJECT_DIR="$(resolve_target_project_dir "$FACTORY_DIR")"

CYCLE_FILE="$FACTORY_DIR/.CYCLE_COUNT"
DONE_FILE="$FACTORY_DIR/.DONE"

should_run() {
  if [ -f "$DONE_FILE" ]; then
    log "Marqueur .DONE present : arret."
    return 1
  fi
  local max_c="${MAX_CYCLES:-6}"
  local cur_c
  cur_c="$(current_cycle "$CYCLE_FILE")"
  if [ "$max_c" -gt 0 ] && [ "$cur_c" -ge "$max_c" ]; then
    warn "MAX_CYCLES ($cur_c >= $max_c) atteint : cycle non declenche."
    return 1
  fi
  if command -v git >/dev/null 2>&1 && git -C "$FACTORY_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    local last_msg
    last_msg="$(git -C "$FACTORY_DIR" log -1 --pretty=%B 2>/dev/null || true)"
    if [[ "$last_msg" == *"[skip-factory]"* ]]; then
      log "Commit marque [skip-factory] : cycle ignore."
      return 1
    fi
  fi
  return 0
}

case "${1:-hook}" in
  --qa)
    TARGET_PROJECT_DIR="$PROJECT_DIR" bash "$SCRIPT_DIR/localhost_browseros_qa.sh"
    FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/improvement_loop.py" --workdir "$PROJECT_DIR" --factory-dir "$FACTORY_DIR" --sync
    ;;
  --improve)
    FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/improvement_loop.py" --workdir "$PROJECT_DIR" --factory-dir "$FACTORY_DIR" --sync --update-sprint
    ;;
  --plan)
    FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/neo_doc_planner.py" --workdir "$PROJECT_DIR" --factory-dir "$FACTORY_DIR"
    ;;
  --autonomous)
    if should_run; then
      exec bash "$SCRIPT_DIR/vast_supervisor.sh" --autonomous
    fi
    ;;
  --watch)
    while true; do
      if git status --porcelain 2>/dev/null | grep -q . && should_run; then
        bash "$SCRIPT_DIR/vast_supervisor.sh" || true
      fi
      sleep "${WATCH_INTERVAL_SEC:-60}"
    done
    ;;
  *)
    if should_run; then
      exec bash "$SCRIPT_DIR/vast_supervisor.sh"
    fi
    ;;
esac
