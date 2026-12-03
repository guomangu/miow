#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FACTORY_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$FACTORY_DIR"

LOG_PREFIX="hook"
# shellcheck source=common.sh
source "$SCRIPT_DIR/common.sh"
load_factory_config "$FACTORY_DIR"

CYCLE_FILE="$FACTORY_DIR/.CYCLE_COUNT"
DONE_FILE="$FACTORY_DIR/.DONE"

should_run() {
  if [ -f "$DONE_FILE" ]; then return 1; fi
  local max_c="${MAX_CYCLES:-0}"
  if [ "$max_c" -eq 0 ] || [ "$(current_cycle "$CYCLE_FILE")" -lt "$max_c" ]; then
    return 0
  fi
  return 1
}

case "${1:-hook}" in
  --qa)
    bash "$SCRIPT_DIR/localhost_browseros_qa.sh"
    FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/improvement_loop.py" --workdir "$FACTORY_DIR" --sync
    ;;
  --improve)
    FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/improvement_loop.py" --workdir "$FACTORY_DIR" --sync --update-sprint
    ;;
  --plan)
    FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/neo_doc_planner.py" --workdir "$FACTORY_DIR"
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
