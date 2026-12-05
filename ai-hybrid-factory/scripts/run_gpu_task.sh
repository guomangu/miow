#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKDIR="${WORKDIR:-/workspace}"
cd "$WORKDIR"
mkdir -p logs output

if [ -f "$WORKDIR/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "$WORKDIR/.env"
  set +a
fi

if [ -f "$WORKDIR/.vast_remote_env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "$WORKDIR/.vast_remote_env"
  set +a
fi

if [ -z "${CYCLE_TIMEOUT_GPU:-}" ] || [ "${CYCLE_TIMEOUT_GPU:-}" = "auto" ]; then
  _cyc_min="${CYCLE_DURATION_MIN:-30}"
  _mar_min="${CYCLE_GPU_MARGIN_MIN:-4}"
  _gpu_min=$(( _cyc_min - _mar_min ))
  if [ "$_gpu_min" -lt 1 ]; then
    _gpu_min=1
  fi
  CYCLE_TIMEOUT_GPU="${_gpu_min}m"
fi

TASK_MODE="${TASK_MODE:-code}"
OLLAMA_DIAGNOSTICS_TMP_DIR="${OLLAMA_DIAGNOSTICS_TMP_DIR:-/tmp}"
CYCLE_TIMEOUT_GPU="${CYCLE_TIMEOUT_GPU:-26m}"
INFERENCE_ENGINE="${INFERENCE_ENGINE:-ollama}"
INFERENCE_ENGINE_FALLBACK="${INFERENCE_ENGINE_FALLBACK:-true}"
OLLAMA_MODEL="${OLLAMA_MODEL:-${MODEL_NAME:-qwen3-coder:30b}}"
OLLAMA_API_URL="${OLLAMA_API_URL:-http://127.0.0.1:11434}"
LOCAL_LLM_STYLE="${LOCAL_LLM_STYLE:-auto}"
VLLM_MODEL="${VLLM_MODEL:-Qwen/Qwen3-Coder-30B-A3B-Instruct-FP8}"
VLLM_API_URL="${VLLM_API_URL:-http://127.0.0.1:8000}"
VLLM_MAX_MODEL_LEN="${VLLM_MAX_MODEL_LEN:-32768}"
VLLM_MAX_NUM_SEQS="${VLLM_MAX_NUM_SEQS:-4}"
VLLM_ENABLE_NGRAM_SPEC="${VLLM_ENABLE_NGRAM_SPEC:-true}"
VLLM_NGRAM_PROMPT_LOOKUP_MAX="${VLLM_NGRAM_PROMPT_LOOKUP_MAX:-4}"
VLLM_NGRAM_NUM_SPECULATIVE_TOKENS="${VLLM_NGRAM_NUM_SPECULATIVE_TOKENS:-5}"
OLLAMA_FLASH_ATTENTION="${OLLAMA_FLASH_ATTENTION:-1}"
FULL_REWRITE_MAX_LINES="${FULL_REWRITE_MAX_LINES:-150}"
GPU_GIT_WORKTREES="${GPU_GIT_WORKTREES:-auto}"
GPU_GIT_WORKTREE_ISOLATION="${GPU_GIT_WORKTREE_ISOLATION:-auto}"
OLLAMA_FALLBACK_MODELS="${OLLAMA_FALLBACK_MODELS:-}"
OLLAMA_NUM_CTX="${OLLAMA_NUM_CTX:-16384}"
OLLAMA_TEMPERATURE="${OLLAMA_TEMPERATURE:-0.1}"
OLLAMA_KV_CACHE_TYPE="${OLLAMA_KV_CACHE_TYPE:-q8_0}"
OLLAMA_KEEP_ALIVE="${OLLAMA_KEEP_ALIVE:-60m}"
OLLAMA_NUM_PARALLEL="${OLLAMA_NUM_PARALLEL:-3}"
MAX_LOOP_ITER="${MAX_LOOP_ITER:-10}"
GPU_LLM_TIMEOUT_SEC="${GPU_LLM_TIMEOUT_SEC:-180}"
GPU_COMMAND_TIMEOUT_SEC="${GPU_COMMAND_TIMEOUT_SEC:-90}"
GPU_BUILD_TIMEOUT_SEC="${GPU_BUILD_TIMEOUT_SEC:-240}"
GPU_CONTEXT_MAX_CHARS="${GPU_CONTEXT_MAX_CHARS:-48000}"
GPU_MAX_OUTPUT_TOKENS="${GPU_MAX_OUTPUT_TOKENS:-12000}"
GPU_PROTECT_TESTS="${GPU_PROTECT_TESTS:-true}"
GPU_ALLOW_NEW_TESTS="${GPU_ALLOW_NEW_TESTS:-true}"
GPU_ALLOW_SCHEMA_EDIT="${GPU_ALLOW_SCHEMA_EDIT:-false}"
GPU_MULTIAGENT_ENABLED="${GPU_MULTIAGENT_ENABLED:-true}"
GPU_WORKERS="${GPU_WORKERS:-3}"
GPU_LOCAL_PLANNER="${GPU_LOCAL_PLANNER:-true}"
GPU_QA_AUDITOR="${GPU_QA_AUDITOR:-true}"
GPU_MAX_MICRO_SPRINTS="${GPU_MAX_MICRO_SPRINTS:-6}"
GPU_MAX_FILE_LINES="${GPU_MAX_FILE_LINES:-100}"
VAST_AUTO_INSTALL_TOOLS="${VAST_AUTO_INSTALL_TOOLS:-true}"

unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY 2>/dev/null || true

log() { printf '[gpu-task] %s\n' "$*"; }

preflight_gpu_host() {
  local min_free_gb="${VAST_MIN_FREE_DISK_GB:-10}"
  if command -v df >/dev/null 2>&1; then
    local free_mb free_gb
    free_mb="$(df -Pm "$WORKDIR" 2>/dev/null | awk 'NR==2 {print $4}' || echo 0)"
    free_gb=$(( ${free_mb:-0} / 1024 ))
    log "Espace disque disponible sur $WORKDIR : ${free_gb} Go (seuil=${min_free_gb} Go)"
    if [ "${free_mb:-0}" -gt 0 ] && [ "$free_gb" -lt "$min_free_gb" ]; then
      log "ERREUR preflight: espace disque insuffisant (${free_gb} Go < ${min_free_gb} Go)"
      return 1
    fi
  fi
  if command -v nvidia-smi >/dev/null 2>&1; then
    local gpu_info
    gpu_info="$(nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader 2>/dev/null || true)"
    if [ -n "$gpu_info" ]; then
      log "GPU CUDA detecte : ${gpu_info}"
    fi
  fi
  return 0
}

ensure_native_tools() {
  if [ "$VAST_AUTO_INSTALL_TOOLS" != "true" ]; then
    return 0
  fi

  if command -v apt-get >/dev/null 2>&1; then
    local pkgs=()
    if ! command -v psql >/dev/null 2>&1; then
      pkgs+=(postgresql postgis)
    fi
    if ! command -v redis-server >/dev/null 2>&1; then
      pkgs+=(redis-server)
    fi
    if ! command -v curl >/dev/null 2>&1; then
      pkgs+=(curl)
    fi
    if ! command -v zstd >/dev/null 2>&1; then
      pkgs+=(zstd)
    fi
    if ! command -v sqlite3 >/dev/null 2>&1; then
      pkgs+=(sqlite3)
    fi
    if ! command -v git >/dev/null 2>&1; then
      pkgs+=(git)
    fi
    if ! command -v shellcheck >/dev/null 2>&1; then
      pkgs+=(shellcheck)
    fi
    if [ -f "$WORKDIR/backend/package.json" ] && grep -q '"argon2"' "$WORKDIR/backend/package.json"; then
      command -v g++ >/dev/null 2>&1 || pkgs+=(build-essential python3)
    fi
    if [ "${#pkgs[@]}" -gt 0 ]; then
      log "Installation des outils natifs (${pkgs[*]})..."
      if ! timeout "${APT_UPDATE_TIMEOUT_SEC:-240}s" apt-get update -qq; then
        log "ERREUR: apt-get update a echoue ou depasse ${APT_UPDATE_TIMEOUT_SEC:-240}s; preparation GPU arretee"
        return 1
      fi
      if ! DEBIAN_FRONTEND=noninteractive timeout "${APT_INSTALL_TIMEOUT_SEC:-600}s" apt-get install -y -qq "${pkgs[@]}"; then
        log "ERREUR: installation des outils natifs impossible; verifier les depots APT et l'acces reseau"
        return 1
      fi
      if command -v pg_lsclusters >/dev/null 2>&1; then
        local pg_ver
        pg_ver="$(pg_lsclusters -h | awk '{print $1; exit}' || true)"
        if [ -n "$pg_ver" ]; then
          if ! DEBIAN_FRONTEND=noninteractive timeout "${APT_INSTALL_TIMEOUT_SEC:-600}s" apt-get install -y -qq "postgresql-${pg_ver}-postgis-3" "postgresql-${pg_ver}-pgvector"; then
            log "AVERTISSEMENT: pgvector indisponible; reprise avec PostGIS seul"
            if ! DEBIAN_FRONTEND=noninteractive timeout "${APT_INSTALL_TIMEOUT_SEC:-600}s" apt-get install -y -qq "postgresql-${pg_ver}-postgis-3"; then
              log "ERREUR: installation PostGIS impossible; preparation GPU arretee"
              return 1
            fi
          fi
        fi
      fi
    fi

    if [ -d "$WORKDIR/fossbilling" ] && ! command -v php >/dev/null 2>&1; then
      if ! DEBIAN_FRONTEND=noninteractive timeout "${APT_INSTALL_TIMEOUT_SEC:-600}s" apt-get install -y -qq php-cli; then
        log "ERREUR: PHP requis par fossbilling mais installation impossible"
        return 1
      fi
    fi
  fi

  local need_node=0
  if ! command -v node >/dev/null 2>&1; then
    need_node=1
  else
    local node_major
    node_major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
    if [ "${node_major:-0}" -lt 20 ] 2>/dev/null; then
      need_node=1
    fi
  fi

  if [ "$need_node" -eq 1 ] && command -v curl >/dev/null 2>&1 && command -v apt-get >/dev/null 2>&1; then
    log "Installation de Node.js 22..."
    local node_setup
    node_setup="$(mktemp /tmp/nodesource.XXXXXX.sh)"
    if curl -fsSL --connect-timeout 8 --max-time 25 --retry 1 --retry-all-errors https://deb.nodesource.com/setup_22.x -o "$node_setup" >/dev/null 2>&1; then
      if ! timeout "${NODE_SETUP_TIMEOUT_SEC:-180}s" bash "$node_setup" >/dev/null 2>&1; then
        rm -f "$node_setup"
        log "ERREUR: configuration NodeSource echouee ou expiree"
        return 1
      fi
    else
      rm -f "$node_setup"
      log "ERREUR: telechargement du script NodeSource impossible"
      return 1
    fi
    rm -f "$node_setup"
    if ! DEBIAN_FRONTEND=noninteractive timeout "${APT_INSTALL_TIMEOUT_SEC:-600}s" apt-get install -y -qq nodejs; then
      log "ERREUR: installation de Node.js impossible"
      return 1
    fi
    if ! command -v node >/dev/null 2>&1 || [ "$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)" -lt 20 ]; then
      log "ERREUR: Node.js 20+ reste indisponible apres installation"
      return 1
    fi
  fi

  if ! command -v ollama >/dev/null 2>&1 && command -v curl >/dev/null 2>&1; then
    log "Installation d'Ollama..."
    local ollama_setup
    ollama_setup="$(mktemp /tmp/ollama_install.XXXXXX.sh)"
    if curl -fsSL --connect-timeout 8 --max-time 25 --retry 1 --retry-all-errors https://ollama.com/install.sh -o "$ollama_setup" >/dev/null 2>&1; then
      local install_status=0
      timeout --kill-after=10s "${OLLAMA_INSTALL_TIMEOUT_SEC:-600}s" sh "$ollama_setup" >/dev/null 2>&1 || install_status=$?
      if [ "$install_status" -ne 0 ]; then
        rm -f "$ollama_setup"
        if [ "$install_status" -eq 124 ]; then
          log "ERREUR: installation Ollama depassee ${OLLAMA_INSTALL_TIMEOUT_SEC:-600}s (telechargement/runtime bloque)"
        else
          log "ERREUR: installation Ollama echouee (code ${install_status})"
        fi
        return 1
      fi
    else
      rm -f "$ollama_setup"
      log "ERREUR: telechargement du script Ollama impossible"
      return 1
    fi
    rm -f "$ollama_setup"
    if ! command -v ollama >/dev/null 2>&1; then
      log "ERREUR: installation terminee sans executable ollama"
      return 1
    fi
  fi

  if command -v python3 >/dev/null 2>&1; then
    if ! python3 -c 'import pytest' >/dev/null 2>&1; then
      python3 -m pip install -q pytest >/dev/null 2>&1 || true
    fi
    if { [ -d "$WORKDIR/control-plane" ] || [ -d "$WORKDIR/mcp-server" ]; } && ! command -v ruff >/dev/null 2>&1; then
      python3 -m pip install -q ruff >/dev/null 2>&1 || true
    fi
  fi
  return 0
}

start_native_postgres() {
  if ! command -v psql >/dev/null 2>&1; then
    log "PostgreSQL absent : saut de l'initialisation SQL"
    return 0
  fi

  local pg_ver
  pg_ver="$(pg_lsclusters -h 2>/dev/null | awk '{print $1; exit}' || true)"
  if [ -z "$pg_ver" ] && [ -d /usr/lib/postgresql ]; then
    pg_ver="$(ls -1 /usr/lib/postgresql | sort -Vr | awk 'NR==1 {print $1; exit}' || true)"
    if [ -n "$pg_ver" ] && command -v pg_createcluster >/dev/null 2>&1; then
      pg_createcluster "$pg_ver" main --start || true
    fi
  fi

  if ! pg_isready -h 127.0.0.1 -p "${DB_PORT:-5432}" >/dev/null 2>&1; then
    if [ -n "$pg_ver" ] && command -v pg_ctlcluster >/dev/null 2>&1; then
      pg_ctlcluster "$pg_ver" main start || true
    fi
    if ! pg_isready -h 127.0.0.1 -p "${DB_PORT:-5432}" >/dev/null 2>&1 && [ -n "$pg_ver" ]; then
      su - postgres -c "/usr/lib/postgresql/${pg_ver}/bin/pg_ctl -D /var/lib/postgresql/${pg_ver}/main -l /tmp/pg.log start" || true
    fi
  fi

  local tries=0
  while [ "$tries" -lt 30 ]; do
    if pg_isready -h 127.0.0.1 -p "${DB_PORT:-5432}" >/dev/null 2>&1; then
      break
    fi
    sleep 1
    tries=$((tries + 1))
  done

  local pg_user="${POSTGRES_USER:-postgres}"
  local pg_pass="${POSTGRES_PASSWORD:-postgres_password}"
  local pg_db="${POSTGRES_DB:-universal_db}"

  su - postgres -c "psql -c \"ALTER USER ${pg_user} WITH PASSWORD '${pg_pass}';\"" >/dev/null 2>&1 || true
  su - postgres -c "psql -tc \"SELECT 1 FROM pg_database WHERE datname = '${pg_db}'\" | grep -q 1 || psql -c \"CREATE DATABASE ${pg_db};\"" >/dev/null 2>&1 || true
  su - postgres -c "psql -d ${pg_db} -c \"CREATE EXTENSION IF NOT EXISTS postgis;\"" >/dev/null 2>&1 || true
  log "PostgreSQL + PostGIS natif pret sur 127.0.0.1:${DB_PORT:-5432}/${pg_db}"
  return 0
}

start_native_redis() {
  if ! command -v redis-server >/dev/null 2>&1; then
    log "redis-server absent : saut de Redis"
    return 0
  fi

  if ! redis-cli -h 127.0.0.1 -p "${REDIS_PORT:-6379}" ping >/dev/null 2>&1; then
    mkdir -p /tmp/redis-data
    # Hors du depot : evite de committer appendonlydir/ dans les worktrees.
    redis-server --daemonize yes --appendonly yes --dir /tmp/redis-data --bind 127.0.0.1 --port "${REDIS_PORT:-6379}"
  fi

  local tries=0
  while [ "$tries" -lt 20 ]; do
    if redis-cli -h 127.0.0.1 -p "${REDIS_PORT:-6379}" ping >/dev/null 2>&1; then
      log "Redis natif pret sur 127.0.0.1:${REDIS_PORT:-6379}"
      return 0
    fi
    sleep 1
    tries=$((tries + 1))
  done
  log "Redis indisponible apres attente"
  return 0
}

setup_monorepo_deps_and_schema() {
  if [ -d "$WORKDIR/harvester" ] && [ -d "$WORKDIR/backend/src/db" ]; then
    if [ ! -L "$WORKDIR/harvester/shared-db" ]; then
      rm -rf "$WORKDIR/harvester/shared-db"
      ln -sfn ../backend/src/db "$WORKDIR/harvester/shared-db"
    fi
  fi

  if [ -f "$WORKDIR/package.json" ] && command -v npm >/dev/null 2>&1; then
    local pkg_hash_file="$WORKDIR/logs/.pkg_lock.sha256"
    local cur_hash=""
    if command -v sha256sum >/dev/null 2>&1; then
      if [ -f "$WORKDIR/package-lock.json" ]; then
        cur_hash="$(sha256sum "$WORKDIR/package.json" "$WORKDIR/package-lock.json" | sha256sum | awk '{print $1}')"
      else
        cur_hash="$(sha256sum "$WORKDIR/package.json" | awk '{print $1}')"
      fi
    fi
    if [ -n "$cur_hash" ] && [ -d "$WORKDIR/node_modules" ] && [ -f "$pkg_hash_file" ] && [ "$(cat "$pkg_hash_file" 2>/dev/null || true)" = "$cur_hash" ]; then
      log "Dependances Node deja en cache (hash $cur_hash) : npm ci ignore"
    else
      log "Installation des dependances Node du monorepo..."
      if [ -f "$WORKDIR/package-lock.json" ]; then
        npm ci --no-audit --no-fund || npm install --no-audit --no-fund || true
      else
        npm install --no-audit --no-fund || true
      fi
      if [ -n "$cur_hash" ] && [ -d "$WORKDIR/node_modules" ]; then
        printf '%s\n' "$cur_hash" > "$pkg_hash_file"
      fi
    fi
  fi

  if [ -d "$WORKDIR/backend" ] && command -v npx >/dev/null 2>&1; then
    if [ -x "$WORKDIR/node_modules/.bin/drizzle-kit" ] || [ -x "$WORKDIR/backend/node_modules/.bin/drizzle-kit" ]; then
      npx --workspace=backend drizzle-kit push --force >/dev/null 2>&1 || true
    elif [ -f "$WORKDIR/backend/src/db/migrate.ts" ]; then
      (cd "$WORKDIR/backend" && npx tsx -e "import * as m from './src/db/migrate.ts'; import { closeDb } from './src/db/client.ts'; if (typeof m.runMigrations === 'function') { await m.runMigrations(); } if (typeof closeDb === 'function') { await closeDb(); }") >/dev/null 2>&1 \
        || npm run db:migrate -w backend >/dev/null 2>&1 || true
    fi
  fi
  if [ -f "$WORKDIR/scripts/generate_openapi.mjs" ] && command -v node >/dev/null 2>&1; then
    node "$WORKDIR/scripts/generate_openapi.mjs" >/dev/null 2>&1 || true
  fi
  return 0
}

wait_llm_ready() {
  local url="$1" max_tries="${2:-60}" tries=0
  while [ "$tries" -lt "$max_tries" ]; do
    if command -v curl >/dev/null 2>&1; then
      if curl -sf --connect-timeout 2 --max-time 3 "$url" >/dev/null 2>&1; then
        return 0
      fi
    elif python3 - "$url" <<'PY' >/dev/null 2>&1
import sys, urllib.request
with urllib.request.urlopen(sys.argv[1], timeout=2) as r:
    sys.exit(0 if r.status < 500 else 1)
PY
    then
      return 0
    fi
    sleep 2
    tries=$((tries + 1))
  done
  return 1
}

wait_ollama_ready() {
  wait_llm_ready "${OLLAMA_API_URL}/api/tags" 30
}

start_ollama_watchdog() {
  local pid_file="/tmp/ollama-watchdog.pid"
  if [ -s "$pid_file" ] && kill -0 "$(cat "$pid_file")" 2>/dev/null; then
    return 0
  fi
  nohup bash -c '
    api="$1"
    failures=0
    while :; do
      if curl -fsS --connect-timeout 2 --max-time 3 "$api/api/tags" >/dev/null 2>&1; then
        failures=0
      else
        failures=$((failures + 1))
        if [ "$failures" -ge 3 ]; then
          printf "[%s] API Ollama indisponible; redemarrage du serveur\\n" "$(date -u +%FT%TZ)" >>/tmp/ollama-watchdog.log
          server_pid="$(pgrep -fo "^ollama serve$" || true)"
          [ -z "$server_pid" ] || kill "$server_pid" 2>/dev/null || true
          sleep 2
          nohup ollama serve >>/tmp/ollama.log 2>&1 </dev/null &
          failures=0
        fi
      fi
      sleep 5
    done
  ' ollama-watchdog "$OLLAMA_API_URL" >/tmp/ollama-watchdog.log 2>&1 </dev/null &
  echo "$!" >"$pid_file"
  log "Surveillance Ollama activee"
}

stop_ollama_watchdog() {
  local pid_file="/tmp/ollama-watchdog.pid"
  if [ -s "$pid_file" ]; then
    kill "$(cat "$pid_file")" 2>/dev/null || true
    rm -f "$pid_file"
  fi
}

persist_ollama_diagnostics() {
  local name source_path diag_dir="$WORKDIR/logs/ollama"
  mkdir -p "$diag_dir" || return 0
  for name in ollama.log ollama-watchdog.log ollama_probe.log ollama_install.log; do
    source_path="$OLLAMA_DIAGNOSTICS_TMP_DIR/$name"
    if [ -f "$source_path" ]; then
      tail -n 200 "$source_path" >"$diag_dir/$name" 2>/dev/null || true
    fi
  done
  return 0
}

install_ollama_diagnostic_traps() {
  trap persist_ollama_diagnostics EXIT
  trap 'persist_ollama_diagnostics; exit 143' TERM HUP
  trap 'persist_ollama_diagnostics; exit 130' INT
}

probe_ollama_model() {
  python3 - "${OLLAMA_API_URL}/api/chat" "$OLLAMA_MODEL" <<'PY'
import json
import sys
import urllib.error
import urllib.request

url, model = sys.argv[1:]
payload = {
    "model": model,
    "stream": False,
    "format": "json",
    "options": {"num_ctx": 2048, "num_predict": 8},
    "messages": [{"role": "user", "content": 'Return JSON: {"ready":true}'}],
}
req = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)
try:
    with urllib.request.urlopen(req, timeout=120) as response:
        data = json.loads(response.read().decode("utf-8"))
    if not data.get("message", {}).get("content"):
        raise RuntimeError("reponse Ollama vide")
except (urllib.error.URLError, TimeoutError, OSError, ValueError, RuntimeError) as exc:
    print(str(exc)[:1200], file=sys.stderr)
    if isinstance(exc, urllib.error.HTTPError):
        try:
            print(exc.read().decode("utf-8", errors="replace")[:1200], file=sys.stderr)
        except OSError:
            pass
    raise SystemExit(1)
PY
}

install_ollama_runtime() {
  local ollama_setup install_status=0
  ollama_setup="$(mktemp /tmp/ollama_install.XXXXXX.sh)"
  if ! curl -fsSL --connect-timeout 8 --max-time 25 --retry 1 --retry-all-errors \
      https://ollama.com/install.sh -o "$ollama_setup"; then
    rm -f "$ollama_setup"
    log "Telechargement de l'installateur Ollama echoue"
    return 1
  fi
  timeout --kill-after=10s "${OLLAMA_INSTALL_TIMEOUT_SEC:-600}s" sh "$ollama_setup" >>/tmp/ollama_install.log 2>&1 || install_status=$?
  if [ "$install_status" -ne 0 ]; then
    rm -f "$ollama_setup"
    log "Reparation Ollama echouee (code ${install_status}; voir /tmp/ollama_install.log)"
    return 1
  fi
  rm -f "$ollama_setup"
  return 0
}

start_vllm() {
  if ! python3 -c 'import vllm' >/dev/null 2>&1; then
    log "vLLM absent (pip install vllm) : fallback Ollama"
    return 1
  fi
  local port
  port="$(python3 -c 'import urllib.parse,sys; u=urllib.parse.urlparse(sys.argv[1]); print(u.port or 8000)' "$VLLM_API_URL")"
  local args=(
    -m vllm.entrypoints.openai.api_server
    --model "$VLLM_MODEL"
    --host 127.0.0.1
    --port "$port"
    --max-model-len "$VLLM_MAX_MODEL_LEN"
    --max-num-seqs "$VLLM_MAX_NUM_SEQS"
    --enable-prefix-caching
  )
  if [ "$VLLM_ENABLE_NGRAM_SPEC" = "true" ]; then
    args+=(--speculative-config "{\"method\":\"ngram\",\"num_speculative_tokens\":${VLLM_NGRAM_NUM_SPECULATIVE_TOKENS},\"prompt_lookup_max\":${VLLM_NGRAM_PROMPT_LOOKUP_MAX}}")
  fi
  log "Demarrage vLLM OpenAI-compatible (${VLLM_MODEL}, continuous batching, ngram=${VLLM_ENABLE_NGRAM_SPEC})"
  python3 "${args[@]}" >/tmp/vllm.log 2>&1 &
  local vllm_pid=$!
  if wait_llm_ready "${VLLM_API_URL}/v1/models" 300; then
    log "vLLM pret sur ${VLLM_API_URL}"
    return 0
  fi
  if [ "$VLLM_ENABLE_NGRAM_SPEC" = "true" ]; then
    log "Echec vLLM avec speculative-config : nouvelle tentative sans n-gram"
    kill "$vllm_pid" 2>/dev/null || true
    python3 "${args[@]:0:${#args[@]}-2}" >/tmp/vllm.log 2>&1 &
    vllm_pid=$!
    if wait_llm_ready "${VLLM_API_URL}/v1/models" 180; then
      log "vLLM pret (sans speculative-config) sur ${VLLM_API_URL}"
      return 0
    fi
  fi
  kill "$vllm_pid" 2>/dev/null || true
  log "vLLM indisponible (voir /tmp/vllm.log)"
  return 1
}

start_inference_engine() {
  if [ "$INFERENCE_ENGINE" = "vllm" ]; then
    if start_vllm; then
      OLLAMA_API_URL="$VLLM_API_URL"
      OLLAMA_MODEL="$VLLM_MODEL"
      LOCAL_LLM_STYLE="openai"
      return 0
    fi
    if [ "$INFERENCE_ENGINE_FALLBACK" != "true" ]; then
      log "ERREUR: INFERENCE_ENGINE=vllm indisponible et fallback desactive"
      return 1
    fi
    log "Fallback automatique vers Ollama"
    INFERENCE_ENGINE="ollama"
    OLLAMA_API_URL="http://127.0.0.1:11434"
  fi
  start_ollama
}

start_ollama() {
  if ! command -v ollama >/dev/null 2>&1; then
    log "Ollama absent : execution des verifications seules"
    return 0
  fi

  export OLLAMA_FLASH_ATTENTION
  export OLLAMA_KV_CACHE_TYPE
  export OLLAMA_KEEP_ALIVE
  if command -v nvidia-smi >/dev/null 2>&1; then
    local total_vram_mb
    total_vram_mb="$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | awk '{sum += $1} END {print int(sum)}' || echo 0)"
    if [ "${total_vram_mb:-0}" -ge 45000 ] 2>/dev/null && [ "${OLLAMA_NUM_PARALLEL:-3}" -lt 4 ]; then
      OLLAMA_NUM_PARALLEL=4
    fi
  fi
  export OLLAMA_NUM_PARALLEL

  if ! wait_ollama_ready >/dev/null 2>&1; then
    nohup ollama serve >/tmp/ollama.log 2>&1 </dev/null &
  fi

  if wait_ollama_ready; then
    local expected_tag="$OLLAMA_MODEL"
    case "$expected_tag" in
      *:*) ;;
      *) expected_tag="${expected_tag}:latest" ;;
    esac
    if ollama list 2>/dev/null | awk 'NR>1 {print $1}' | grep -Fxq "$expected_tag"; then
      log "Modele $OLLAMA_MODEL deja en cache"
    else
      log "Tirage du modele $OLLAMA_MODEL..."
      local pull_status=0
      timeout --kill-after=10s "${OLLAMA_PULL_TIMEOUT_SEC:-720}s" ollama pull "$OLLAMA_MODEL" >>/tmp/ollama.log 2>&1 || pull_status=$?
      if [ "$pull_status" -ne 0 ]; then
        if [ "$pull_status" -eq 124 ]; then
          log "ERREUR: telechargement du modele depasse ${OLLAMA_PULL_TIMEOUT_SEC:-720}s"
        else
          log "ERREUR: telechargement du modele echoue (code ${pull_status})"
        fi
        return 1
      fi
    fi
    local probe_log="/tmp/ollama_probe.log"
    if ! probe_ollama_model >"$probe_log" 2>&1; then
      if grep -qi "llama-server binary not found" "$probe_log"; then
        log "Runtime Ollama incomplet (llama-server absent) : reinstallation"
        if ! install_ollama_runtime; then
          cat "$probe_log" >&2
          return 1
        fi
        pkill -f '[o]llama serve' >/dev/null 2>&1 || true
        nohup ollama serve >>/tmp/ollama.log 2>&1 </dev/null &
        if ! wait_ollama_ready || ! probe_ollama_model >"$probe_log" 2>&1; then
          log "Modele Ollama indisponible apres reparation"
          cat "$probe_log" >&2
          return 1
        fi
      else
        log "Modele Ollama non operationnel; arret du cycle GPU"
        cat "$probe_log" >&2
        return 1
      fi
    fi
    log "Modele Ollama charge et operationnel"
  else
    log "Ollama injoignable"
    return 1
  fi
  return 0
}

run_code_mode() {
  preflight_gpu_host
  ensure_native_tools || return 1
  start_native_postgres
  start_native_redis
  setup_monorepo_deps_and_schema
  start_inference_engine || return 1
  if [ "$INFERENCE_ENGINE" = "ollama" ]; then
    start_ollama_watchdog
  fi

  local loop_status=0
  WORKDIR="$WORKDIR" \
  INFERENCE_ENGINE="$INFERENCE_ENGINE" \
  VLLM_MODEL="$VLLM_MODEL" \
  VLLM_API_URL="$VLLM_API_URL" \
  VLLM_ENABLE_NGRAM_SPEC="$VLLM_ENABLE_NGRAM_SPEC" \
  OLLAMA_FLASH_ATTENTION="$OLLAMA_FLASH_ATTENTION" \
  FULL_REWRITE_MAX_LINES="$FULL_REWRITE_MAX_LINES" \
  GPU_GIT_WORKTREES="$GPU_GIT_WORKTREES" \
  GPU_GIT_WORKTREE_ISOLATION="${GPU_GIT_WORKTREE_ISOLATION:-auto}" \
  OLLAMA_MODEL="$OLLAMA_MODEL" \
  MODEL_NAME="$OLLAMA_MODEL" \
  OLLAMA_API_URL="$OLLAMA_API_URL" \
  LOCAL_LLM_STYLE="$LOCAL_LLM_STYLE" \
  OLLAMA_FALLBACK_MODELS="$OLLAMA_FALLBACK_MODELS" \
  OLLAMA_NUM_CTX="$OLLAMA_NUM_CTX" \
  OLLAMA_TEMPERATURE="$OLLAMA_TEMPERATURE" \
  OLLAMA_NUM_PARALLEL="$OLLAMA_NUM_PARALLEL" \
  MAX_LOOP_ITER="$MAX_LOOP_ITER" \
  GPU_LLM_TIMEOUT_SEC="$GPU_LLM_TIMEOUT_SEC" \
  GPU_COMMAND_TIMEOUT_SEC="$GPU_COMMAND_TIMEOUT_SEC" \
  GPU_BUILD_TIMEOUT_SEC="$GPU_BUILD_TIMEOUT_SEC" \
  GPU_CONTEXT_MAX_CHARS="$GPU_CONTEXT_MAX_CHARS" \
  GPU_MAX_OUTPUT_TOKENS="$GPU_MAX_OUTPUT_TOKENS" \
  GPU_PROTECT_TESTS="$GPU_PROTECT_TESTS" \
  GPU_ALLOW_NEW_TESTS="$GPU_ALLOW_NEW_TESTS" \
  GPU_ALLOW_SCHEMA_EDIT="$GPU_ALLOW_SCHEMA_EDIT" \
  GPU_MULTIAGENT_ENABLED="$GPU_MULTIAGENT_ENABLED" \
  GPU_WORKERS="$GPU_WORKERS" \
  GPU_LOCAL_PLANNER="$GPU_LOCAL_PLANNER" \
  GPU_QA_AUDITOR="$GPU_QA_AUDITOR" \
  GPU_MAX_MICRO_SPRINTS="$GPU_MAX_MICRO_SPRINTS" \
  GPU_MAX_FILE_LINES="$GPU_MAX_FILE_LINES" \
  GPU_PREFIX_MAX_CHARS="${GPU_PREFIX_MAX_CHARS:-16000}" \
  GPU_CONDENSER_KEEP_SPRINTS="${GPU_CONDENSER_KEEP_SPRINTS:-6}" \
  GPU_ITERATIVE_EXPANSION="${GPU_ITERATIVE_EXPANSION:-true}" \
  GPU_MIN_REMAINING_SEC="${GPU_MIN_REMAINING_SEC:-180}" \
  GPU_DEADLINE_MARGIN_SEC="${GPU_DEADLINE_MARGIN_SEC:-90}" \
  GPU_TASK_WALL_DEADLINE_EPOCH="${GPU_TASK_WALL_DEADLINE_EPOCH:-0}" \
  GPU_WORKER_MAX_ITER="${GPU_WORKER_MAX_ITER:-5}" \
  GPU_QA_FIX_ITER="${GPU_QA_FIX_ITER:-2}" \
  GPU_QUERY="${GPU_QUERY:-RTX_3090}" \
  CYCLE_TIMEOUT_GPU="$CYCLE_TIMEOUT_GPU" \
  CYCLE_DURATION_MIN="${CYCLE_DURATION_MIN:-30}" \
  AUTONOMOUS_MAX_HOURS="${AUTONOMOUS_MAX_HOURS:-72}" \
  MOCK_API_PORT="${MOCK_API_PORT:-3999}" \
  CONTINUOUS_IMPROVEMENT_ENABLED="${CONTINUOUS_IMPROVEMENT_ENABLED:-true}" \
  IMPROVEMENT_MIN_DNA_ALIGN="${IMPROVEMENT_MIN_DNA_ALIGN:-5}" \
  PROJECT_LICENSE="${PROJECT_LICENSE:-MIT}" \
  PROJECT_SUBJECT="${PROJECT_SUBJECT:-}" \
  COMPETITOR_REPOS="${COMPETITOR_REPOS:-}" \
  FACTORY_DOCS_DIR="${FACTORY_DOCS_DIR:-$WORKDIR/docs}"
  timeout "${CYCLE_TIMEOUT_GPU}" python3 "$SCRIPTS_DIR/gpu_dev_loop.py" || loop_status=$?
  stop_ollama_watchdog
  return "$loop_status"
}

run_media_mode() {
  ensure_native_tools || return 1
  start_ollama
  mkdir -p "$WORKDIR/output"
  if command -v ollama >/dev/null 2>&1; then
    local sprint_hint="docs/NEXT_SPRINT.md"
    if [ -f "${FACTORY_DOCS_DIR:-$WORKDIR/docs}/08_NEXT_SPRINT.md" ]; then
      sprint_hint="docs/08_NEXT_SPRINT.md"
    elif [ -f "${FACTORY_DOCS_DIR:-$WORKDIR/docs}/07_NEXT_SPRINT.md" ]; then
      sprint_hint="docs/07_NEXT_SPRINT.md"
    fi
    timeout "${CYCLE_TIMEOUT_GPU}" ollama run "$OLLAMA_MODEL" \
      "Genere un manifeste JSON des taches media decrites dans $sprint_hint" \
      > "$WORKDIR/output/media_manifest.json" 2>/dev/null || true
  fi
  printf 'media task done\n' > "$WORKDIR/output/.ready"
  return 0
}

main() {
  install_ollama_diagnostic_traps
  log "Demarrage natif sur Vast.ai (mode=$TASK_MODE, timeout=${CYCLE_TIMEOUT_GPU})"
  case "$TASK_MODE" in
    code) run_code_mode ;;
    media) run_media_mode ;;
    *) log "TASK_MODE inconnu : $TASK_MODE"; return 1 ;;
  esac
  return 0
}

if [ "${GPU_TASK_LIBRARY_ONLY:-0}" != "1" ]; then
  main "$@"
fi
