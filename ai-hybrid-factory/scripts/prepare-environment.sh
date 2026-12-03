#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

if ! declare -F log >/dev/null 2>&1; then
  log() { printf '[prepare-env] %s\n' "$*"; }
fi
if ! declare -F die >/dev/null 2>&1; then
  die() { printf '[prepare-env] ERREUR: %s\n' "$*" >&2; exit 1; }
fi

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

generate_secret() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 32
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c 'import secrets; print(secrets.token_hex(32))'
  else
    die "Impossible de generer AUTH_SECRET (openssl ou python3 requis)."
  fi
}

create_default_env() {
  local secret
  secret="$(generate_secret)"
  if [ -f "$PROJECT_DIR/.env.example" ]; then
    cp "$PROJECT_DIR/.env.example" "$PROJECT_DIR/.env"
  else
    cat > "$PROJECT_DIR/.env" <<EOF
NODE_ENV=development
PORT=8081
API_PORT=3000
HARVESTER_PORT=3001
DB_PORT=5432
REDIS_PORT=6379
CORS_ORIGINS=http://localhost:8081,http://127.0.0.1:8081
AUTH_SECRET=${secret}
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres_password
POSTGRES_DB=universal_db
DATABASE_URL=postgres://postgres:postgres_password@database:5432/universal_db
REDIS_URL=redis://redis:6379
HARVESTER_DB_POOL=5
HARVESTER_ENABLE_EXAMPLE=0
HARVESTER_EXAMPLE_URL=
API_HEALTH_TIMEOUT=120
EXPO_PUBLIC_API_URL=http://localhost:3000
RS_API_BASE_URL=http://localhost:3000
EOF
  fi
  log "Fichier .env initialise."
}

persist_auth_secret() {
  local env_file="$PROJECT_DIR/.env"
  local secret
  secret="$(generate_secret)"
  export AUTH_SECRET="$secret"
  if grep -q '^AUTH_SECRET=' "$env_file" 2>/dev/null; then
    sed -i "s|^AUTH_SECRET=.*|AUTH_SECRET=${secret}|" "$env_file"
  else
    printf '\nAUTH_SECRET=%s\n' "$secret" >> "$env_file"
  fi
  log "AUTH_SECRET aleatoire enregistre dans .env."
}

prepare_frontend_env() {
  if [ ! -d "$PROJECT_DIR/frontend" ]; then
    return 0
  fi
  grep -E '^(EXPO_PUBLIC_[A-Za-z0-9_]+|PORT)=' "$PROJECT_DIR/.env" > "$PROJECT_DIR/frontend/.env.tmp" || true
  mv "$PROJECT_DIR/frontend/.env.tmp" "$PROJECT_DIR/frontend/.env"
  return 0
}

prepare_environment() {
  if [ ! -f "$PROJECT_DIR/.env" ]; then
    create_default_env
  fi
  chmod 600 "$PROJECT_DIR/.env" 2>/dev/null || true

  set -a
  # shellcheck disable=SC1091
  source "$PROJECT_DIR/.env"
  set +a

  API_PORT="${API_PORT:-3000}"
  HARVESTER_PORT="${HARVESTER_PORT:-3001}"
  DB_PORT="${DB_PORT:-5432}"
  REDIS_PORT="${REDIS_PORT:-6379}"
  PORT="${PORT:-8081}"
  export API_PORT HARVESTER_PORT DB_PORT REDIS_PORT PORT

  if [ -z "${AUTH_SECRET:-}" ] || [ "${AUTH_SECRET}" = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef" ] || [ "${AUTH_SECRET}" = "super_secret_changeme_for_production" ]; then
    persist_auth_secret
  fi

  mkdir -p "$PROJECT_DIR/data/postgres" "$PROJECT_DIR/data/redis" "$PROJECT_DIR/.logs" "$PROJECT_DIR/logs" "$PROJECT_DIR/outputs_ia"

  if [ -d "$PROJECT_DIR/harvester" ] && [ -d "$PROJECT_DIR/backend/src/db" ]; then
    if [ ! -L "$PROJECT_DIR/harvester/shared-db" ]; then
      rm -rf "$PROJECT_DIR/harvester/shared-db"
      ln -sfn ../backend/src/db "$PROJECT_DIR/harvester/shared-db"
    fi
  fi

  prepare_frontend_env
  log "Environnement local pret."
  return 0
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  prepare_environment
fi
