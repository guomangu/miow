#!/usr/bin/env bash
# Helpers partages : chargement factory.conf + .env, logs, compteurs et notifications.

LOG_PREFIX="${LOG_PREFIX:-factory}"

log() { printf '[%s] %s\n' "$LOG_PREFIX" "$*"; }
warn() { printf '[%s] AVERTISSEMENT: %s\n' "$LOG_PREFIX" "$*" >&2; }
die() { printf '[%s] ERREUR: %s\n' "$LOG_PREFIX" "$*" >&2; exit 1; }

parse_kv_file() {
  local file="$1"
  [ -f "$file" ] || return 0
  local line key val
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    line="${line#"${line%%[![:space:]]*}"}"
    [ -z "$line" ] && continue
    case "$line" in
      \#*) continue ;;
      export\ *) line="${line#export }" ;;
    esac
    case "$line" in
      *=*) ;;
      *) continue ;;
    esac
    key="${line%%=*}"
    key="${key%"${key##*[![:space:]]}"}"
    val="${line#*=}"
    val="${val#"${val%%[![:space:]]*}"}"
    val="${val%"${val##*[![:space:]]}"}"
    if [[ "$val" =~ ^\"([^\"]*)\"([[:space:]]*#.*)?$ ]]; then
      val="${BASH_REMATCH[1]}"
    elif [[ "$val" =~ ^\'([^\']*)\'([[:space:]]*#.*)?$ ]]; then
      val="${BASH_REMATCH[1]}"
    else
      val="${val%% #*}"
      val="${val%"${val##*[![:space:]]}"}"
    fi
    if [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
      printf -v "$key" '%s' "$val"
      export "$key"
    fi
  done < "$file"
}

load_factory_config() {
  local factory_dir="$1"
  local conf_file="${CONFIG_FILE:-$factory_dir/config/factory.conf}"
  local env_file="${ENV_FILE:-$factory_dir/.env}"
  parse_kv_file "$conf_file"
  parse_kv_file "$env_file"
}

validate_factory_config() {
  local factory_dir="$1"
  local loader="$factory_dir/scripts/env_loader.py"
  if command -v python3 >/dev/null 2>&1 && [ -f "$loader" ]; then
    python3 "$loader" --workdir "$factory_dir" --validate >/dev/null || die "Configuration .env/factory.conf invalide"
  fi
}

current_cycle() {
  local cycle_file="${1:-$FACTORY_DIR/.CYCLE_COUNT}"
  if [ -f "$cycle_file" ]; then
    tr -d '[:space:]' < "$cycle_file"
  else
    echo 0
  fi
}

notify_webhook() {
  local title="$1"
  local body="$2"
  local url="${NOTIFY_WEBHOOK_URL:-}"
  [ -n "$url" ] || return 0
  if command -v python3 >/dev/null 2>&1; then
    python3 - "$url" "$title" "$body" <<'PY' >/dev/null 2>&1 || true
import json, sys, urllib.request
url, title, body = sys.argv[1:4]
payload = json.dumps({"title": title, "text": f"{title}: {body}", "content": f"{title}: {body}"}).encode("utf-8")
req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
urllib.request.urlopen(req, timeout=5).close()
PY
  fi
}
