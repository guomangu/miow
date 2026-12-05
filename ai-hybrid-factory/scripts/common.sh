#!/usr/bin/env bash
# Helpers partages : chargement factory.conf + .env, logs, compteurs, ports et notifications.

LOG_PREFIX="${LOG_PREFIX:-factory}"

case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) export PATH="$HOME/.local/bin:$PATH" ;;
esac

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
  if [ -z "${AUTONOMOUS_MAX_HOURS:-}" ] && [ -n "${TOTAL_DEV_HOURS:-}" ]; then
    export AUTONOMOUS_MAX_HOURS="$TOTAL_DEV_HOURS"
  fi
  if [ -z "${GPU_QUERY:-}" ] && [ -n "${DEDICATED_GPU:-}" ]; then
    export GPU_QUERY="$DEDICATED_GPU"
  elif [ -z "${GPU_QUERY:-}" ] && [ -n "${GPU_CARD:-}" ]; then
    export GPU_QUERY="$GPU_CARD"
  fi
  if [ -z "${CYCLE_TIMEOUT_GPU:-}" ] || [ "${CYCLE_TIMEOUT_GPU:-}" = "auto" ]; then
    local cyc_min="${CYCLE_DURATION_MIN:-30}"
    local margin_min="${CYCLE_GPU_MARGIN_MIN:-4}"
    local gpu_min=$(( cyc_min - margin_min ))
    if [ "$gpu_min" -lt 1 ]; then
      gpu_min=1
    fi
    export CYCLE_TIMEOUT_GPU="${gpu_min}m"
  fi
  return 0
}

resolve_doc_path() {
  local docs_dir="$1" name="$2"
  local numbered=""
  case "$name" in
    WHITE_PAPER.md) numbered="01_WHITE_PAPER.md" ;;
    CAHIER_DES_CHARGES_BOUCLE_IA.md) numbered="02_CAHIER_DES_CHARGES_BOUCLE_IA.md" ;;
    CULTURE_COPIER_ET_FAIRE_MIEUX.md) numbered="03_CULTURE_COPIER_ET_FAIRE_MIEUX.md" ;;
    GUIDE_UX_UI_TDAH_ZERO_FRICTION.md) numbered="04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md" ;;
    ARCHITECTURE.md) numbered="05_ARCHITECTURE.md" ;;
    GUIDE_FACTORY_ET_SCRIPTS.md) numbered="06_GUIDE_FACTORY_ET_SCRIPTS.md" ;;
    IMPROVEMENT_AUDIT.md) numbered="07_IMPROVEMENT_AUDIT.md" ;;
    NEXT_SPRINT.md) numbered="08_NEXT_SPRINT.md" ;;
    CYCLE_REPORT.md) numbered="09_CYCLE_REPORT.md" ;;
    VISUAL_DEFECTS_REPORT.md) numbered="10_VISUAL_DEFECTS_REPORT.md" ;;
  esac
  if [ -n "$numbered" ] && [ -f "$docs_dir/$numbered" ]; then
    printf '%s\n' "$docs_dir/$numbered"
    return 0
  fi
  if [ -f "$docs_dir/$name" ]; then
    printf '%s\n' "$docs_dir/$name"
    return 0
  fi
  if [ -n "$numbered" ] && [ -d "$docs_dir" ] && compgen -G "$docs_dir/0[0-9]_*.md" >/dev/null 2>&1; then
    printf '%s\n' "$docs_dir/$numbered"
    return 0
  fi
  printf '%s\n' "$docs_dir/$name"
  return 0
}

resolve_target_project_dir() {
  local factory_dir="$1"
  local raw="${TARGET_PROJECT_DIR:-}"
  if [ -z "$raw" ]; then
    (cd "$factory_dir" && pwd)
    return 0
  fi
  case "$raw" in
    /*) ;;
    *) raw="$factory_dir/$raw" ;;
  esac
  if [ -d "$raw" ]; then
    (cd "$raw" && pwd)
    return 0
  fi
  printf '%s\n' "$raw"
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
  if command -v python3 >/dev/null 2>&1; then
    python3 - "$file" "$key" "$val" <<'PY'
import re, sys
from pathlib import Path
p, key, val = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
lines = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
out, found = [], False
for line in lines:
    if re.match(rf"^\s*{re.escape(key)}\s*=", line):
        out.append(f"{key}={val}")
        found = True
    else:
        out.append(line)
if not found:
    out.append(f"{key}={val}")
p.write_text("\n".join(out) + "\n", encoding="utf-8")
PY
  else
    local tmp="${file}.tmp.$$"
    if [ -f "$file" ]; then
      grep -v "^${key}=" "$file" > "$tmp" || true
    else
      : > "$tmp"
    fi
    printf '%s=%s\n' "$key" "$val" >> "$tmp"
    mv "$tmp" "$file"
  fi
  export "${key}=${val}"
  return 0
}

detect_os_family() {
  case "$(uname -s 2>/dev/null || echo unknown)" in
    Linux*)
      if [ -r /etc/fedora-release ] || command -v dnf >/dev/null 2>&1; then
        echo "fedora"
      elif [ -r /etc/debian_version ] || command -v apt-get >/dev/null 2>&1; then
        echo "debian"
      else
        echo "linux-other"
      fi
      ;;
    Darwin*) echo "macos" ;;
    MINGW*|MSYS*|CYGWIN*) echo "windows" ;;
    *) echo "unknown" ;;
  esac
}

ensure_symlink_or_copy() {
  local target_rel="$1"
  local link_path="$2"
  local src_dir="$3"
  if [ -L "$link_path" ]; then
    return 0
  fi
  rm -rf "$link_path"
  if ln -sfn "$target_rel" "$link_path" 2>/dev/null && [ -L "$link_path" ]; then
    return 0
  fi
  mkdir -p "$link_path"
  cp -R "$src_dir/." "$link_path/" 2>/dev/null || true
  return 0
}

kill_process_tree() {
  local pid="$1"
  if [ -z "$pid" ]; then
    return 0
  fi
  if command -v pkill >/dev/null 2>&1; then
    pkill -P "$pid" 2>/dev/null || true
  elif [ "$(detect_os_family)" = "windows" ] && command -v taskkill >/dev/null 2>&1; then
    taskkill //F //T //PID "$pid" >/dev/null 2>&1 || true
    return 0
  fi
  kill "$pid" 2>/dev/null || true
  return 0
}

PORTABLE_LOCK_DIR=""
PORTABLE_LOCK_FD=""

acquire_portable_lock() {
  local lock_file="$1"
  if command -v flock >/dev/null 2>&1; then
    # Verrou descripteur noyau : libere automatiquement par le noyau, meme sur kill -9.
    exec 200>"$lock_file"
    if ! flock -n 200; then
      exec 200>&-
      return 1
    fi
    PORTABLE_LOCK_FD=200
    return 0
  fi
  local lock_dir="${lock_file}.d"
  if mkdir "$lock_dir" 2>/dev/null; then
    printf '%s\n' "$$" > "$lock_dir/pid"
    PORTABLE_LOCK_DIR="$lock_dir"
    return 0
  fi
  if [ -f "$lock_dir/pid" ]; then
    local old_pid
    old_pid="$(tr -d '[:space:]' < "$lock_dir/pid" 2>/dev/null || true)"
    if [ -n "$old_pid" ] && ! kill -0 "$old_pid" 2>/dev/null; then
      rm -rf "$lock_dir"
      if mkdir "$lock_dir" 2>/dev/null; then
        printf '%s\n' "$$" > "$lock_dir/pid"
        PORTABLE_LOCK_DIR="$lock_dir"
        return 0
      fi
    fi
  fi
  return 1
}

release_portable_lock() {
  if [ -n "${PORTABLE_LOCK_FD:-}" ]; then
    eval "exec ${PORTABLE_LOCK_FD}>&-" 2>/dev/null || true
    PORTABLE_LOCK_FD=""
  fi
  if [ -n "${PORTABLE_LOCK_DIR:-}" ] && [ -d "$PORTABLE_LOCK_DIR" ]; then
    rm -rf "$PORTABLE_LOCK_DIR"
    PORTABLE_LOCK_DIR=""
  fi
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
