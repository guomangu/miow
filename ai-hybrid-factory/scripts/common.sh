#!/usr/bin/env bash
# Helpers partages : chargement factory.conf + .env, logs, compteurs, ports et notifications.

LOG_PREFIX="${LOG_PREFIX:-factory}"

log() { printf '[%s] %s\n' "$LOG_PREFIX" "$*"; }
warn() { printf '[%s] AVERTISSEMENT: %s\n' "$LOG_PREFIX" "$*" >&2; }
die() { printf '[%s] ERREUR: %s\n' "$LOG_PREFIX" "$*" >&2; exit 1; }

# Alias compatibles iCMSVPS
log_info() { log "$*"; }
log_success() { printf '[%s] OK: %s\n' "$LOG_PREFIX" "$*"; }
log_warn() { warn "$*"; }
log_error() { printf '[%s] ERREUR: %s\n' "$LOG_PREFIX" "$*" >&2; }

parse_kv_file() {
  local file="$1"
  if [ ! -f "$file" ]; then
    return 0
  fi
  local line key val
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    line="${line#"${line%%[![:space:]]*}"}"
    if [ -z "$line" ]; then
      continue
    fi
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
  return 0
}

load_factory_config() {
  local factory_dir="$1"
  local conf_file="${CONFIG_FILE:-$factory_dir/config/factory.conf}"
  local env_file="${ENV_FILE:-$factory_dir/.env}"
  parse_kv_file "$conf_file"
  parse_kv_file "$env_file"

  # Normalisation des alias nouveau/ancien format
  if [ -z "${OLLAMA_MODEL:-}" ] && [ -n "${MODEL_NAME:-}" ]; then
    export OLLAMA_MODEL="$MODEL_NAME"
  fi
  if [ -z "${MODEL_NAME:-}" ] && [ -n "${OLLAMA_MODEL:-}" ]; then
    export MODEL_NAME="$OLLAMA_MODEL"
  fi
  if [ -z "${VAST_MAX_DPH:-}" ] && [ -n "${MAX_PRICE_PER_HOUR:-}" ]; then
    export VAST_MAX_DPH="$MAX_PRICE_PER_HOUR"
  fi
  if [ -z "${MAX_PRICE_PER_HOUR:-}" ] && [ -n "${VAST_MAX_DPH:-}" ]; then
    export MAX_PRICE_PER_HOUR="$VAST_MAX_DPH"
  fi
  if [ -z "${VAST_MIN_DISK_GB:-}" ] && [ -n "${VAST_DISK_GB:-}" ]; then
    export VAST_MIN_DISK_GB="$VAST_DISK_GB"
  fi
  if [ -z "${VAST_MIN_INET_DOWN:-}" ] && [ -n "${MIN_INET_DOWN_MBPS:-}" ]; then
    export VAST_MIN_INET_DOWN="$MIN_INET_DOWN_MBPS"
  fi
  return 0
}

load_env() {
  local env_file="${1:-.env}"
  parse_kv_file "$env_file"
  return 0
}

get_env_or_default() {
  local key="$1"
  local def="${2:-}"
  local cur="$def"
  if [[ -v "$key" ]]; then
    local val="${!key}"
    if [[ -n "$val" ]]; then
      cur="$val"
    fi
  fi
  echo "$cur"
}

update_env_var() {
  local key="$1" val="$2" file="$3"
  if grep -q "^${key}=" "$file" 2>/dev/null; then
    sed -i "s|^${key}=.*|${key}=${val}|" "$file"
  else
    echo "${key}=${val}" >> "$file"
  fi
  export "${key}=${val}"
  return 0
}

is_port_in_use() {
  local port="$1"
  if command -v python3 >/dev/null 2>&1; then
    if python3 -c "import socket,sys; s=socket.socket(); rc=0
try: s.bind(('127.0.0.1', int(sys.argv[1])))
except OSError: rc=1
finally: s.close()
sys.exit(rc)" "$port" 2>/dev/null; then
      return 1
    else
      return 0
    fi
  fi
  if command -v ss >/dev/null 2>&1 && ss -tuln | grep -E -q ":${port}\b"; then
    return 0
  fi
  return 1
}

find_free_port() {
  local p="$1"
  while is_port_in_use "$p"; do
    p=$((p + 1))
  done
  echo "$p"
}

validate_factory_config() {
  local factory_dir="$1"
  local loader="$factory_dir/scripts/env_loader.py"
  if command -v python3 >/dev/null 2>&1 && [ -f "$loader" ]; then
    python3 "$loader" --workdir "$factory_dir" --validate >/dev/null || die "Configuration .env/factory.conf invalide"
  fi
  return 0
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
  if [ -z "$url" ]; then
    return 0
  fi
  if command -v python3 >/dev/null 2>&1; then
    python3 - "$url" "$title" "$body" <<'PY' >/dev/null 2>&1 || true
import json, sys, urllib.request
url, title, body = sys.argv[1:4]
payload = json.dumps({"title": title, "text": f"{title}: {body}", "content": f"{title}: {body}"}).encode("utf-8")
req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
urllib.request.urlopen(req, timeout=5).close()
PY
  fi
  return 0
}
