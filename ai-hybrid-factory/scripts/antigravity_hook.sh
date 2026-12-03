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

current_cycle() {
  if [ -f "$CYCLE_FILE" ]; then cat "$CYCLE_FILE"; else echo 0; fi
}

should_run() {
  if [ -f "$DONE_FILE" ]; then return 1; fi
  if [ "$(current_cycle)" -lt "$MAX_CYCLES" ]; then return 0; fi
  return 1
}

case "${1:-hook}" in
  --watch)
    while true; do
      if git status --porcelain 2>/dev/null | grep -q . && should_run; then
        bash "$SCRIPT_DIR/vast_supervisor.sh" || true
      fi
      sleep "$WATCH_INTERVAL_SEC"
    done
    ;;
  *)
    if should_run; then
      exec bash "$SCRIPT_DIR/vast_supervisor.sh"
    fi
    ;;
esac
