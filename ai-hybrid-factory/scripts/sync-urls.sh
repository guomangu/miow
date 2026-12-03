#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

if ! declare -F log >/dev/null 2>&1; then
  log() { printf '[sync-urls] %s\n' "$*"; }
fi

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

upsert_env_key() {
  local file="$1"
  local key="$2"
  local val="$3"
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
}

sync_urls() {
  local env_file="$PROJECT_DIR/.env"
  if [ ! -f "$env_file" ]; then
    return 0
  fi

  set -a
  # shellcheck disable=SC1091
  source "$env_file"
  set +a

  local api_port="${API_PORT:-3000}"
  local web_port="${PORT:-8081}"
  local pg_user="${POSTGRES_USER:-postgres}"
  local pg_pass="${POSTGRES_PASSWORD:-postgres_password}"
  local pg_db="${POSTGRES_DB:-universal_db}"

  local api_url="http://localhost:${api_port}"
  local cors_origins="http://localhost:${web_port},http://127.0.0.1:${web_port}"
  local db_url="postgres://${pg_user}:${pg_pass}@database:5432/${pg_db}"
  local redis_url="redis://redis:6379"

  upsert_env_key "$env_file" "EXPO_PUBLIC_API_URL" "$api_url"
  upsert_env_key "$env_file" "RS_API_BASE_URL" "$api_url"
  upsert_env_key "$env_file" "CORS_ORIGINS" "$cors_origins"
  upsert_env_key "$env_file" "DATABASE_URL" "$db_url"
  upsert_env_key "$env_file" "REDIS_URL" "$redis_url"

  export EXPO_PUBLIC_API_URL="$api_url"
  export RS_API_BASE_URL="$api_url"
  export CORS_ORIGINS="$cors_origins"
  export DATABASE_URL="$db_url"
  export REDIS_URL="$redis_url"

  if [ -d "$PROJECT_DIR/frontend" ]; then
    grep -E '^(EXPO_PUBLIC_[A-Za-z0-9_]+|PORT)=' "$env_file" > "$PROJECT_DIR/frontend/.env.tmp" || true
    mv "$PROJECT_DIR/frontend/.env.tmp" "$PROJECT_DIR/frontend/.env"
  fi

  log "URLs synchronisees (API=$api_url, CORS=$cors_origins)."
  return 0
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  sync_urls
fi
