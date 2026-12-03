#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ "${SUPERVISOR_LIBRARY_ONLY:-0}" != "1" ] || [ -z "${FACTORY_DIR:-}" ]; then
  FACTORY_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
fi
cd "$FACTORY_DIR"

LOG_PREFIX="supervisor"
# shellcheck source=common.sh
source "$SCRIPT_DIR/common.sh"
load_factory_config "$FACTORY_DIR"

CYCLE_FILE="$FACTORY_DIR/.CYCLE_COUNT"
DONE_FILE="$FACTORY_DIR/.DONE"
BUDGET_FILE="$FACTORY_DIR/.BUDGET_SPENT_USD"
STAGNATION_FILE="$FACTORY_DIR/.STAGNATION_COUNT"
LAST_ERR_FILE="$FACTORY_DIR/.LAST_ERROR_HASH"
ACTIVE_INST_FILE="$FACTORY_DIR/.ACTIVE_INSTANCE_ID"
REPORT_FILE="$FACTORY_DIR/docs/CYCLE_REPORT.md"
HISTORY_DIR="$FACTORY_DIR/logs/history"
BAD_OFFERS_FILE="$FACTORY_DIR/logs/.bad_vast_offers"
LOCK_FILE="/tmp/ai-hybrid-factory.lock"

OFFER_ID=""
INSTANCE_ID=""
INSTANCE_DPH="${VAST_MAX_DPH:-0.20}"
CYCLE_START_EPOCH=0
WARM_CYCLE_USED=0
GPU_HOST=""
GPU_PORT=""
SSH_HOST=""
SSH_PORT=""
MEDIA_SYNC_PID=""
CKPT_SYNC_PID=""

mkdir -p "$FACTORY_DIR/logs" "$HISTORY_DIR" "$FACTORY_DIR/outputs_ia"

cleanup() {
  local exit_code=$?
  trap - EXIT INT TERM
  if [[ -n "${MEDIA_SYNC_PID:-}" ]]; then
    kill "${MEDIA_SYNC_PID}" 2>/dev/null || true
    MEDIA_SYNC_PID=""
  fi
  if [[ -n "${CKPT_SYNC_PID:-}" ]]; then
    kill "${CKPT_SYNC_PID}" 2>/dev/null || true
    CKPT_SYNC_PID=""
  fi
  if [[ -n "${INSTANCE_ID:-}" ]]; then
    echo "[INFO] Destruction garantie de l'instance Vast.ai ${INSTANCE_ID}..."
    vastai destroy instance "${INSTANCE_ID}" --force >/dev/null 2>&1 || vastai destroy instance "${INSTANCE_ID}" >/dev/null 2>&1 || true
    INSTANCE_ID=""
    rm -f "$ACTIVE_INST_FILE"
  fi
  release_portable_lock
  exit "${exit_code}"
}

if [ "${SUPERVISOR_LIBRARY_ONLY:-0}" != "1" ]; then
  trap cleanup EXIT INT TERM
fi

acquire_lock() {
  if ! acquire_portable_lock "$LOCK_FILE"; then
    log "Un cycle est deja actif ($LOCK_FILE) : arret propre."
    exit 0
  fi
  return 0
}

cleanup_orphan_instances() {
  if [ -f "$ACTIVE_INST_FILE" ]; then
    local orphan
    orphan="$(tr -d '[:space:]' < "$ACTIVE_INST_FILE" || true)"
    if [ -n "$orphan" ]; then
      warn "Instance Vast.ai orpheline detectee ($orphan) : destruction de securite"
      vastai destroy instance "$orphan" --force >/dev/null 2>&1 || vastai destroy instance "$orphan" >/dev/null 2>&1 || true
    fi
    rm -f "$ACTIVE_INST_FILE"
  fi
  return 0
}

budget_spent() {
  if [ -f "$BUDGET_FILE" ]; then
    tr -d '[:space:]' < "$BUDGET_FILE"
  else
    echo "0.00"
  fi
}

record_cycle_cost() {
  local elapsed_sec="$1"
  local dph="$2"
  local spent
  spent="$(budget_spent)"
  python3 - "$BUDGET_FILE" "$spent" "$elapsed_sec" "$dph" <<'PY'
import sys
from pathlib import Path
path, spent, elapsed, dph = sys.argv[1:5]
new_spent = float(spent) + (float(dph) * (float(elapsed) / 3600.0))
Path(path).write_text(f"{new_spent:.4f}\n", encoding="utf-8")
PY
}

check_budget_guard() {
  local max_b="${MAX_BUDGET_USD:-0}"
  local spent
  spent="$(budget_spent)"
  python3 - "$spent" "$max_b" "${VAST_MAX_DPH:-0.20}" "${CYCLE_DURATION_MIN:-30}" <<'PY' || die "Plafond budgetaire MAX_BUDGET_USD=$max_b atteint (depense=$spent USD)"
import sys
spent, max_b, dph, mins = map(float, sys.argv[1:5])
if max_b > 0:
    est_next = dph * (mins / 60.0)
    if spent >= max_b or (spent + est_next) > (max_b * 1.05):
        sys.exit(1)
PY
}

check_guards() {
  validate_factory_config "$FACTORY_DIR"
  if [ -f "$DONE_FILE" ]; then
    notify_webhook "ai-hybrid-factory TERMINE" "Marqueur .DONE present"
    log "Marqueur .DONE present : arret immediat (code 0)."
    exit 0
  fi
  local c
  c="$(current_cycle "$CYCLE_FILE")"
  if [ "${MAX_CYCLES:-0}" -gt 0 ] && [ "$c" -ge "$MAX_CYCLES" ]; then
    notify_webhook "ai-hybrid-factory ARRET" "MAX_CYCLES=$MAX_CYCLES atteint"
    log "MAX_CYCLES=${MAX_CYCLES} atteint (${c}) : arret immediat (code 0)."
    exit 0
  fi
  local stag=0
  if [ -f "$STAGNATION_FILE" ]; then
    stag="$(tr -d '[:space:]' < "$STAGNATION_FILE" || echo 0)"
  fi
  if [ "${STAGNATION_LIMIT:-3}" -gt 0 ] && [ "$stag" -ge "${STAGNATION_LIMIT:-3}" ]; then
    notify_webhook "ai-hybrid-factory STAGNATION" "Meme echec repete $stag cycles"
    die "STAGNATION_LIMIT=${STAGNATION_LIMIT:-3} atteint : intervention requise"
  fi
  check_budget_guard
  if [ -n "${VAST_API_KEY:-}" ] && [[ "${VAST_API_KEY}" != mock-* ]]; then
    vastai set api-key "$VAST_API_KEY" >/dev/null 2>&1 || true
  elif [ ! -f "$HOME/.vast_api_key" ] && [ ! -f "$HOME/.config/vastai/vast_api_key" ]; then
    die "Cle Vast.ai manquante : renseigner VAST_API_KEY dans .env ou executer vastai set api-key"
  fi
  command -v vastai >/dev/null 2>&1 || die "vastai CLI introuvable (pip install vastai)"
  command -v ssh >/dev/null 2>&1 || die "ssh introuvable"
  command -v python3 >/dev/null 2>&1 || die "python3 introuvable"
  if ! command -v rsync >/dev/null 2>&1 && ! command -v tar >/dev/null 2>&1; then
    die "rsync ou tar+ssh requis pour synchroniser vers Vast.ai"
  fi
  if [ ! -f "$FACTORY_DIR/.env.mock" ]; then
    die ".env.mock manquant"
  fi
  if [ ! -f "$FACTORY_DIR/.env" ]; then
    die ".env manquant (copier .env.mock ou lancer ./start.sh)"
  fi
  return 0
}

mark_offer_bad() {
  local offer_id="${1:-}"
  if [ -n "$offer_id" ]; then
    mkdir -p "$FACTORY_DIR/logs"
    printf '%s\n' "$offer_id" >> "$BAD_OFFERS_FILE"
  fi
  return 0
}

pick_offer() {
  local raw parsed query
  query="verified=true reliability>${MIN_RELIABILITY:-0.99} gpu_ram>=${VAST_MIN_VRAM_GB:-24} disk_space>=${VAST_MIN_DISK_GB:-60} inet_down>=${VAST_MIN_INET_DOWN:-800} dph<=${VAST_MAX_DPH:-0.20}"
  raw="$(vastai search offers "$query" -o 'dph+' --raw 2>/dev/null || true)"
  if [ -z "$raw" ]; then
    return 1
  fi
  parsed="$(GPU_QUERY="${GPU_QUERY:-}" MAX_PRICE="${VAST_MAX_DPH:-0.20}" BAD_OFFERS_FILE="$BAD_OFFERS_FILE" python3 - "$raw" <<'PY'
import json, os, re, sys
from pathlib import Path
try:
    offers = json.loads(sys.argv[1])
except Exception:
    sys.exit(1)
if not isinstance(offers, list) or not offers:
    sys.exit(1)
bad_file = Path(os.environ.get("BAD_OFFERS_FILE", ""))
bad_ids = set()
if bad_file.exists():
    bad_ids = {ln.strip() for ln in bad_file.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()}
norm = lambda s: re.sub(r"[\s-]+", "_", str(s).strip()).upper()
allowed = {norm(g) for g in re.split(r"[\s,]+", os.environ.get("GPU_QUERY", "")) if g.strip()}
maxp = float(os.environ.get("MAX_PRICE", "0.20"))
cands = [
    o for o in offers
    if str(o.get("id", "")) not in bad_ids
    and float(o.get("dph_total", 1e9)) <= maxp
    and int(o.get("num_gpus", 1)) >= 1
    and (not allowed or norm(o.get("gpu_name", "")) in allowed)
]
if not cands:
    cands = [o for o in offers if str(o.get("id", "")) not in bad_ids and float(o.get("dph_total", 1e9)) <= maxp]
cands.sort(key=lambda o: float(o.get("dph_total", 1e9)))
if cands:
    print(f"{cands[0]['id']} {cands[0].get('dph_total', maxp)}")
PY
)"
  OFFER_ID="$(printf '%s' "$parsed" | awk '{print $1}')"
  INSTANCE_DPH="$(printf '%s' "$parsed" | awk '{print $2}')"
  if [ -z "${OFFER_ID:-}" ]; then
    return 1
  fi
  INSTANCE_DPH="${INSTANCE_DPH:-${VAST_MAX_DPH:-0.20}}"
  log "Offre Vast.ai retenue : $OFFER_ID ($INSTANCE_DPH \$/h)"
  return 0
}

create_instance() {
  local image="${VAST_IMAGE:-docker.io/pytorch/pytorch:2.4.0-cuda12.1-cudnn9-runtime}"
  local disk_gb="${VAST_MIN_DISK_GB:-60}"
  log "Creation de l'instance Vast.ai (image $image, disque ${disk_gb} Go)"
  local create_raw
  create_raw="$(vastai create instance "$OFFER_ID" \
    --image "$image" \
    --disk "$disk_gb" \
    --ssh \
    --direct \
    --raw 2>/dev/null || true)"
  INSTANCE_ID="$(python3 - "$create_raw" <<'PY'
import json, sys
try:
    data = json.loads(sys.argv[1])
    cid = data.get("new_contract") or data.get("id") or ""
    print(str(cid) if cid else "")
except Exception:
    print("")
PY
)"
  if [ -z "$INSTANCE_ID" ]; then
    INSTANCE_ID="$(vastai show instances --raw 2>/dev/null | python3 -c '
import json, sys
try:
    inst = json.load(sys.stdin)
    items = sorted(inst.values() if isinstance(inst, dict) else inst, key=lambda v: v.get("start_date", 0), reverse=True)
    print(str(items[0]["id"]) if items else "")
except Exception:
    print("")
')"
  fi
  if [ -z "$INSTANCE_ID" ]; then
    die "Impossible de determiner l'ID d'instance Vast.ai"
  fi
  printf '%s\n' "$INSTANCE_ID" > "$ACTIVE_INST_FILE"
  CYCLE_START_EPOCH="$(date +%s)"
  log "Instance Vast.ai creee : $INSTANCE_ID"
  return 0
}

ssh_rsh_str() {
  printf 'ssh -p %s -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=15 -o ServerAliveInterval=30 -o ServerAliveCountMax=3' "$GPU_PORT"
}

ssh_cmd() {
  ssh -p "$GPU_PORT" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=15 -o ServerAliveInterval=30 -o ServerAliveCountMax=3 "$SSH_HOST" "$@"
}

wait_for_ssh() {
  local waited=0
  local timeout_sec="${SSH_TIMEOUT_SEC:-300}"
  while [ "$waited" -lt "$timeout_sec" ]; do
    local inst_raw parsed=""
    inst_raw="$(vastai show instance "$INSTANCE_ID" --raw 2>/dev/null || true)"
    if [ -n "$inst_raw" ]; then
      parsed="$(python3 - "$inst_raw" <<'PY'
import json, sys
try:
    d = json.loads(sys.argv[1])
    if isinstance(d, list) and d:
        d = d[0]
    if d.get("actual_status") == "running" and d.get("ssh_host") and d.get("ssh_port"):
        print(f"{d['ssh_host']} {d['ssh_port']}")
except Exception:
    pass
PY
)"
    fi
    if [ -z "$parsed" ]; then
      local url
      url="$(vastai ssh-url "$INSTANCE_ID" 2>/dev/null || true)"
      if [ -n "$url" ]; then
        parsed="$(python3 - "$url" <<'PY'
import re, sys
raw = sys.argv[1].strip()
m_uri = re.search(r"ssh://(?:([^@\s]+)@)?([^:\s]+):(\d+)", raw)
if m_uri:
    user = m_uri.group(1) or "root"
    print(f"{m_uri.group(2)} {m_uri.group(3)} {user}@{m_uri.group(2)}")
    sys.exit(0)
m_host = re.search(r"([A-Za-z0-9._-]+@[A-Za-z0-9._-]+)", raw)
m_port = re.search(r"(?:-p\s*|:)(\d+)", raw)
if m_host and m_port:
    uh = m_host.group(1)
    host = uh.split("@", 1)[1]
    print(f"{host} {m_port.group(1)} {uh}")
PY
)"
      fi
    fi

    if [ -n "$parsed" ]; then
      GPU_HOST="$(printf '%s' "$parsed" | awk '{print $1}')"
      GPU_PORT="$(printf '%s' "$parsed" | awk '{print $2}')"
      SSH_HOST="$(printf '%s' "$parsed" | awk '{print ($3 != "" ? $3 : "root@" $1)}')"
      SSH_PORT="$GPU_PORT"
      if [ -n "$GPU_HOST" ] && [ -n "$GPU_PORT" ] && ssh_cmd "true" >/dev/null 2>&1; then
        return 0
      fi
    fi
    sleep 5
    waited=$((waited + 5))
  done
  return 1
}

sync_dir_push() {
  local src="$1" dst="$2"
  local rsh
  rsh="$(ssh_rsh_str)"
  if command -v rsync >/dev/null 2>&1; then
    rsync -az --delete -e "$rsh" \
      --exclude='node_modules/' \
      --exclude='dist/' \
      --exclude='.env' \
      --exclude='data/' \
      --exclude='.logs/' \
      --exclude='logs/' \
      --exclude='.expo/' \
      --exclude='.venv/' \
      --exclude='__pycache__/' \
      --exclude='.pytest_cache/' \
      "$src/" "${SSH_HOST}:${dst}/"
    return 0
  fi
  ssh_cmd "rm -rf '${dst}' && mkdir -p '${dst}'"
  tar -C "$src" \
    --exclude='node_modules' --exclude='dist' --exclude='.env' --exclude='data' \
    --exclude='.logs' --exclude='logs' --exclude='.expo' --exclude='.venv' \
    --exclude='__pycache__' --exclude='.pytest_cache' -cf - . \
    | ssh_cmd "tar -C '${dst}' -xf -"
  return 0
}

sync_file_push() {
  local src="$1" dst="$2"
  if command -v rsync >/dev/null 2>&1; then
    rsync -az -e "$(ssh_rsh_str)" "$src" "${SSH_HOST}:${dst}"
    return 0
  fi
  scp -P "$GPU_PORT" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -q "$src" "${SSH_HOST}:${dst}"
  return 0
}

sync_dir_pull() {
  local remote_src="$1" local_dst="$2"
  if command -v rsync >/dev/null 2>&1; then
    rsync -az --delete -e "$(ssh_rsh_str)" \
      --exclude='node_modules/' \
      --exclude='dist/' \
      --exclude='.env' \
      --exclude='data/' \
      --exclude='.logs/' \
      --exclude='logs/' \
      --exclude='.expo/' \
      --exclude='.venv/' \
      --exclude='__pycache__/' \
      --exclude='.pytest_cache/' \
      "${SSH_HOST}:${remote_src}/" "$local_dst/" || true
    return 0
  fi
  ssh_cmd "tar -C '${remote_src}' --exclude='node_modules' --exclude='dist' --exclude='.env' --exclude='data' --exclude='.logs' --exclude='logs' --exclude='.expo' --exclude='.venv' --exclude='__pycache__' --exclude='.pytest_cache' -cf - ." \
    | tar -C "$local_dst" -xf - || true
  return 0
}

push_code() {
  log "Synchronisation aller Hote -> Vast.ai (par repertoire cible, symlinks preserves)"
  local remote_dir="${REMOTE_WORKDIR:-/workspace}"
  ssh_cmd "mkdir -p '$remote_dir' '$remote_dir/docs'"

  local dir
  for dir in frontend backend harvester infra containers bootstrap control-plane templates mcp-server fossbilling database deploy scripts tests fixtures config; do
    if [[ -d "$FACTORY_DIR/$dir" ]]; then
      sync_dir_push "$FACTORY_DIR/${dir}" "${remote_dir}/${dir}"
    fi
  done

  local file
  for file in compose.yaml compose.prod.yaml package.json package-lock.json tsconfig.json pyproject.toml .env.example; do
    if [[ -f "$FACTORY_DIR/$file" ]]; then
      sync_file_push "$FACTORY_DIR/$file" "${remote_dir}/${file}"
    fi
  done

  local doc
  for doc in WHITE_PAPER.md NEXT_SPRINT.md ARCHITECTURE.md VISUAL_DEFECTS_REPORT.md IMPROVEMENT_AUDIT.md openapi.json CULTURE_COPIER_ET_FAIRE_MIEUX.md; do
    if [[ -f "$FACTORY_DIR/docs/$doc" ]]; then
      sync_file_push "$FACTORY_DIR/docs/${doc}" "${remote_dir}/docs/${doc}"
    fi
  done

  if [[ -f "$FACTORY_DIR/../culture_et_protocole_copier_et_faire_mieux.md" ]]; then
    sync_file_push "$FACTORY_DIR/../culture_et_protocole_copier_et_faire_mieux.md" "${remote_dir}/docs/CULTURE_COPIER_ET_FAIRE_MIEUX.md"
  elif [[ -f "$FACTORY_DIR/culture_et_protocole_copier_et_faire_mieux.md" ]]; then
    sync_file_push "$FACTORY_DIR/culture_et_protocole_copier_et_faire_mieux.md" "${remote_dir}/docs/CULTURE_COPIER_ET_FAIRE_MIEUX.md"
  fi

  if [[ -f "$FACTORY_DIR/logs/gpu_memory.json" ]]; then
    ssh_cmd "mkdir -p '${remote_dir}/logs'" || true
    sync_file_push "$FACTORY_DIR/logs/gpu_memory.json" "${remote_dir}/logs/gpu_memory.json" || true
  fi

  sync_file_push "$FACTORY_DIR/.env.mock" "${remote_dir}/.env"
  return 0
}

checkpoint_pull_loop() {
  local interval="${GPU_CHECKPOINT_INTERVAL_SEC:-1200}"
  if [ "$interval" -le 0 ] 2>/dev/null; then
    return 0
  fi
  local remote_dir="${REMOTE_WORKDIR:-/workspace}"
  local ckpt_dir="$FACTORY_DIR/logs/checkpoint_mirror"
  mkdir -p "$ckpt_dir"
  while true; do
    sleep "$interval"
    if command -v rsync >/dev/null 2>&1; then
      local rsh
      rsh="$(ssh_rsh_str)"
      rsync -az -e "$rsh" "${SSH_HOST}:${remote_dir}/logs/gpu_memory.json" "${SSH_HOST}:${remote_dir}/logs/qa_feedback.md" "${SSH_HOST}:${remote_dir}/logs/gpu_dev_loop.log" "$ckpt_dir/" >/dev/null 2>&1 || true
      rsync -az -e "$rsh" "${SSH_HOST}:${remote_dir}/docs/openapi.json" "$ckpt_dir/" >/dev/null 2>&1 || true
    else
      scp -P "$GPU_PORT" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -q "${SSH_HOST}:${remote_dir}/logs/gpu_memory.json" "$ckpt_dir/" >/dev/null 2>&1 || true
      scp -P "$GPU_PORT" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -q "${SSH_HOST}:${remote_dir}/docs/openapi.json" "$ckpt_dir/" >/dev/null 2>&1 || true
    fi
  done
}

sync_media_once() {
  local remote_dir="${REMOTE_WORKDIR:-/workspace}"
  if command -v rsync >/dev/null 2>&1; then
    rsync -az --remove-source-files -e "$(ssh_rsh_str)" "${SSH_HOST}:${remote_dir}/output/" "$FACTORY_DIR/outputs_ia/" || true
  else
    scp -P "$GPU_PORT" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -r -q "${SSH_HOST}:${remote_dir}/output/." "$FACTORY_DIR/outputs_ia/" >/dev/null 2>&1 || true
  fi
  return 0
}

media_pull_loop() {
  log "Synchronisation media en direct vers outputs_ia/"
  while true; do
    sync_media_once
    sleep "${PULL_INTERVAL_SEC:-15}"
  done
}

write_remote_env_file() {
  local out_file="$1"
  local remote_dir="$2"
  local model="$3"
  local timeout_gpu="$4"
  python3 - "$out_file" "$remote_dir" "$model" "$timeout_gpu" <<'PY'
import os, shlex, sys
from pathlib import Path

out_path, remote_dir, model, timeout_gpu = sys.argv[1:5]
pairs = {
    "WORKDIR": remote_dir,
    "TASK_MODE": os.environ.get("TASK_MODE", "code"),
    "CYCLE_TIMEOUT_GPU": timeout_gpu,
    "CYCLE_DURATION_MIN": os.environ.get("CYCLE_DURATION_MIN", "30"),
    "CYCLE_GPU_MARGIN_MIN": os.environ.get("CYCLE_GPU_MARGIN_MIN", "4"),
    "AUTONOMOUS_MAX_HOURS": os.environ.get("AUTONOMOUS_MAX_HOURS", "72"),
    "GPU_QUERY": os.environ.get("GPU_QUERY", "RTX_3090"),
    "OLLAMA_MODEL": model,
    "MODEL_NAME": model,
    "OLLAMA_API_URL": os.environ.get("OLLAMA_API_URL", "http://127.0.0.1:11434"),
    "LOCAL_LLM_STYLE": os.environ.get("LOCAL_LLM_STYLE", "auto"),
    "OLLAMA_FALLBACK_MODELS": os.environ.get("OLLAMA_FALLBACK_MODELS", ""),
    "OLLAMA_NUM_CTX": os.environ.get("OLLAMA_NUM_CTX", "16384"),
    "OLLAMA_TEMPERATURE": os.environ.get("OLLAMA_TEMPERATURE", "0.1"),
    "OLLAMA_KV_CACHE_TYPE": os.environ.get("OLLAMA_KV_CACHE_TYPE", "q8_0"),
    "OLLAMA_KEEP_ALIVE": os.environ.get("OLLAMA_KEEP_ALIVE", "60m"),
    "OLLAMA_NUM_PARALLEL": os.environ.get("OLLAMA_NUM_PARALLEL", "3"),
    "MAX_LOOP_ITER": os.environ.get("MAX_LOOP_ITER", "12"),
    "GPU_LLM_TIMEOUT_SEC": os.environ.get("GPU_LLM_TIMEOUT_SEC", "180"),
    "GPU_COMMAND_TIMEOUT_SEC": os.environ.get("GPU_COMMAND_TIMEOUT_SEC", "90"),
    "GPU_BUILD_TIMEOUT_SEC": os.environ.get("GPU_BUILD_TIMEOUT_SEC", "240"),
    "GPU_CONTEXT_MAX_CHARS": os.environ.get("GPU_CONTEXT_MAX_CHARS", "48000"),
    "GPU_PREFIX_MAX_CHARS": os.environ.get("GPU_PREFIX_MAX_CHARS", "16000"),
    "GPU_CONDENSER_KEEP_SPRINTS": os.environ.get("GPU_CONDENSER_KEEP_SPRINTS", "6"),
    "GPU_PROTECT_TESTS": os.environ.get("GPU_PROTECT_TESTS", "true"),
    "GPU_ALLOW_NEW_TESTS": os.environ.get("GPU_ALLOW_NEW_TESTS", "true"),
    "GPU_MULTIAGENT_ENABLED": os.environ.get("GPU_MULTIAGENT_ENABLED", "true"),
    "GPU_WORKERS": os.environ.get("GPU_WORKERS", "3"),
    "GPU_LOCAL_PLANNER": os.environ.get("GPU_LOCAL_PLANNER", "true"),
    "GPU_QA_AUDITOR": os.environ.get("GPU_QA_AUDITOR", "true"),
    "GPU_ITERATIVE_EXPANSION": os.environ.get("GPU_ITERATIVE_EXPANSION", "true"),
    "GPU_MIN_REMAINING_SEC": os.environ.get("GPU_MIN_REMAINING_SEC", "180"),
    "GPU_DEADLINE_MARGIN_SEC": os.environ.get("GPU_DEADLINE_MARGIN_SEC", "90"),
    "GPU_MAX_MICRO_SPRINTS": os.environ.get("GPU_MAX_MICRO_SPRINTS", "12"),
    "GPU_WORKER_MAX_ITER": os.environ.get("GPU_WORKER_MAX_ITER", "5"),
    "GPU_QA_FIX_ITER": os.environ.get("GPU_QA_FIX_ITER", "2"),
    "GPU_MAX_FILE_LINES": os.environ.get("GPU_MAX_FILE_LINES", "100"),
    "VAST_AUTO_INSTALL_TOOLS": os.environ.get("VAST_AUTO_INSTALL_TOOLS", "true"),
    "VAST_MIN_FREE_DISK_GB": os.environ.get("VAST_MIN_FREE_DISK_GB", "20"),
    "MOCK_API_PORT": os.environ.get("MOCK_API_PORT", "3999"),
    "CONTINUOUS_IMPROVEMENT_ENABLED": os.environ.get("CONTINUOUS_IMPROVEMENT_ENABLED", "true"),
    "IMPROVEMENT_MIN_DNA_ALIGN": os.environ.get("IMPROVEMENT_MIN_DNA_ALIGN", "5"),
    "PROJECT_LICENSE": os.environ.get("PROJECT_LICENSE", "MIT"),
    "PROJECT_SUBJECT": os.environ.get("PROJECT_SUBJECT", ""),
    "COMPETITOR_REPOS": os.environ.get("COMPETITOR_REPOS", ""),
}
lines = [f"{k}={shlex.quote(str(v))}" for k, v in pairs.items()]
p = Path(out_path)
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
  return 0
}

run_remote() {
  local model="${OLLAMA_MODEL:-qwen2.5-coder:32b}"
  local timeout_gpu="${CYCLE_TIMEOUT_GPU:-26m}"
  local remote_dir="${REMOTE_WORKDIR:-/workspace}"
  local local_remote_env="$FACTORY_DIR/logs/.vast_remote_env"
  log "Execution GPU (mode=$TASK_MODE, timeout=${timeout_gpu}, modele=${model})"

  if [ "$TASK_MODE" = "media" ]; then
    media_pull_loop &
    MEDIA_SYNC_PID=$!
  elif [ "${GPU_CHECKPOINT_INTERVAL_SEC:-1200}" -gt 0 ] 2>/dev/null; then
    checkpoint_pull_loop &
    CKPT_SYNC_PID=$!
  fi

  write_remote_env_file "$local_remote_env" "$remote_dir" "$model" "$timeout_gpu"
  sync_file_push "$local_remote_env" "${remote_dir}/.vast_remote_env"

  if ssh_cmd "cd '${remote_dir}' && bash '${remote_dir}/scripts/run_gpu_task.sh'"; then
    log "Tache GPU terminee normalement"
  else
    warn "Tache GPU terminee en erreur : rapatriement du code avant destruction"
  fi

  if [ -n "${CKPT_SYNC_PID:-}" ]; then
    kill "$CKPT_SYNC_PID" 2>/dev/null || true
    wait "$CKPT_SYNC_PID" 2>/dev/null || true
    CKPT_SYNC_PID=""
  fi

  if [ -n "${MEDIA_SYNC_PID:-}" ]; then
    kill "$MEDIA_SYNC_PID" 2>/dev/null || true
    wait "$MEDIA_SYNC_PID" 2>/dev/null || true
    MEDIA_SYNC_PID=""
    sync_media_once
  fi
  return 0
}

snapshot_pre_pull_tests() {
  local snap_dir="$FACTORY_DIR/logs/.pre_pull_tests"
  local manifest="$FACTORY_DIR/logs/.pre_pull_tests.sha256"
  rm -rf "$snap_dir" "$manifest"
  mkdir -p "$snap_dir"
  if [ -d "$FACTORY_DIR/tests/unit" ]; then
    cp -a "$FACTORY_DIR/tests/unit/." "$snap_dir/" 2>/dev/null || true
    python3 - "$snap_dir" "$manifest" <<'PY'
import hashlib, sys
from pathlib import Path
snap, out = Path(sys.argv[1]), Path(sys.argv[2])
lines = []
for p in sorted(snap.rglob("*")):
    if p.is_file() and p.name != ".gitkeep":
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        lines.append(f"{digest} {p.relative_to(snap)}")
out.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
PY
  fi
  return 0
}

verify_no_test_tamper() {
  if [ "${AUTO_ROLLBACK_ON_TAMPER:-true}" != "true" ]; then
    return 0
  fi
  local snap_dir="$FACTORY_DIR/logs/.pre_pull_tests"
  local manifest="$FACTORY_DIR/logs/.pre_pull_tests.sha256"
  if [ ! -f "$manifest" ]; then
    return 0
  fi
  local restored=0 expected_hash rel cur_file cur_hash
  while IFS=' ' read -r expected_hash rel; do
    if [ -z "$rel" ]; then
      continue
    fi
    cur_file="$FACTORY_DIR/tests/unit/$rel"
    if [ ! -e "$cur_file" ]; then
      warn "Suppression de test preexistant detectee ($rel) : restauration"
      mkdir -p "$(dirname "$cur_file")"
      cp -a "$snap_dir/$rel" "$cur_file"
      restored=1
      continue
    fi
    cur_hash="$(python3 -c 'import hashlib,sys; from pathlib import Path; print(hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest())' "$cur_file")"
    if [ "$cur_hash" != "$expected_hash" ]; then
      warn "Modification non autorisee du test preexistant ($rel) : restauration"
      cp -a "$snap_dir/$rel" "$cur_file"
      restored=1
    fi
  done < "$manifest"
  if [ "$restored" -ne 0 ]; then
    log "Garde-fou tests unitaires : integrite restauree"
  fi
  return 0
}

pull_back() {
  log "Rapatriement cible Vast.ai -> Hote et verification des symlinks"
  local remote_dir="${REMOTE_WORKDIR:-/workspace}"
  snapshot_pre_pull_tests

  local dir
  for dir in frontend backend harvester infra containers bootstrap control-plane templates mcp-server fossbilling database deploy scripts tests; do
    if [[ -d "$FACTORY_DIR/$dir" ]]; then
      sync_dir_pull "${remote_dir}/${dir}" "$FACTORY_DIR/${dir}"
    fi
  done

  if command -v rsync >/dev/null 2>&1; then
    rsync -az -e "$(ssh_rsh_str)" "${SSH_HOST}:${remote_dir}/logs/" "$FACTORY_DIR/logs/" || true
  else
    ssh_cmd "tar -C '${remote_dir}/logs' -cf - ." | tar -C "$FACTORY_DIR/logs" -xf - || true
  fi

  if [[ -d "$FACTORY_DIR/harvester" ]] && [[ -d "$FACTORY_DIR/backend/src/db" ]]; then
    ensure_symlink_or_copy "../backend/src/db" "$FACTORY_DIR/harvester/shared-db" "$FACTORY_DIR/backend/src/db"
  fi

  verify_no_test_tamper
  return 0
}

flush_instance_cost() {
  if [ "$CYCLE_START_EPOCH" -gt 0 ]; then
    local now_ep elapsed
    now_ep="$(date +%s)"
    elapsed=$(( now_ep - CYCLE_START_EPOCH ))
    if [ "$elapsed" -gt 0 ]; then
      record_cycle_cost "$elapsed" "$INSTANCE_DPH"
    fi
    CYCLE_START_EPOCH="$now_ep"
  fi
  return 0
}

destroy_instance() {
  if [ -n "${INSTANCE_ID:-}" ]; then
    log "Destruction immediate de l'instance Vast.ai $INSTANCE_ID"
    vastai destroy instance "$INSTANCE_ID" --force >/dev/null 2>&1 || vastai destroy instance "$INSTANCE_ID" >/dev/null 2>&1 || true
    flush_instance_cost
    CYCLE_START_EPOCH=0
    WARM_CYCLE_USED=0
    INSTANCE_ID=""
    rm -f "$ACTIVE_INST_FILE"
  fi
  return 0
}

rotate_history() {
  local max_hist="${LOG_MAX_HISTORY:-50}"
  local count
  count="$(find "$HISTORY_DIR" -maxdepth 1 -name 'cycle_*.md' 2>/dev/null | wc -l || echo 0)"
  if [ "$count" -gt "$max_hist" ]; then
    python3 - "$HISTORY_DIR" "$max_hist" <<'PY'
import sys
from pathlib import Path
hist_dir, keep = Path(sys.argv[1]), int(sys.argv[2])
files = sorted(hist_dir.glob("cycle_*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
for old in files[keep:]:
    old.unlink(missing_ok=True)
PY
  fi
  return 0
}

update_stagnation() {
  local status="$1"
  local report_path="$2"
  if [ "$status" = "OK" ]; then
    printf '0\n' > "$STAGNATION_FILE"
    rm -f "$LAST_ERR_FILE"
    return 0
  fi
  local err_hash
  err_hash="$(python3 - "$report_path" <<'PY'
import hashlib, re, sys
from pathlib import Path
text = Path(sys.argv[1]).read_text(encoding="utf-8", errors="ignore")
lines = []
for line in text.splitlines():
    if any(k in line for k in ("ECHEC", "ERREUR", "FAIL", "Indisponible", "Resultat global")):
        norm = re.sub(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}Z?", "<TS>", line)
        norm = re.sub(r"\b\d+\s*ms\b", "<MS>", norm)
        lines.append(norm.strip())
payload = "\n".join(lines) or text[-500:]
print(hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16])
PY
)"
  local prev_hash=""
  if [ -f "$LAST_ERR_FILE" ]; then
    prev_hash="$(cat "$LAST_ERR_FILE" || true)"
  fi
  local stag=1
  if [ "$err_hash" = "$prev_hash" ] && [ -f "$STAGNATION_FILE" ]; then
    stag=$(( $(tr -d '[:space:]' < "$STAGNATION_FILE" || echo 0) + 1 ))
  fi
  printf '%s\n' "$err_hash" > "$LAST_ERR_FILE"
  printf '%s\n' "$stag" > "$STAGNATION_FILE"
  log "Detecteur de stagnation : $stag/${STAGNATION_LIMIT:-3} (signature $err_hash)"
  return 0
}

run_integration() {
  local status="OK"
  local stack_started=0
  local cycle_num
  cycle_num="$(current_cycle "$CYCLE_FILE")"
  local report_tmp
  report_tmp="$(mktemp "$FACTORY_DIR/logs/cycle_report.XXXXXX")"

  {
    echo "# Rapport de cycle $(date -u +%Y-%m-%dT%H:%M:%SZ) (cycle $cycle_num)"
    echo
    echo "- Mode : \`$TASK_MODE\` | Modele GPU : \`${OLLAMA_MODEL:-qwen2.5-coder:32b}\` | Budget cumule : \`$(budget_spent) USD\`"
    echo

    if [ -x "$FACTORY_DIR/stop.sh" ]; then
      "$FACTORY_DIR/stop.sh" || true
    elif [ -f "$FACTORY_DIR/compose.yaml" ] && [ -f "$SCRIPT_DIR/compose-lib.sh" ]; then
      # shellcheck source=compose-lib.sh
      source "$SCRIPT_DIR/compose-lib.sh"
      compose_down || true
    fi

    if [ -x "$FACTORY_DIR/start.sh" ]; then
      if "$FACTORY_DIR/start.sh"; then
        stack_started=1
        echo "- Stack locale Podman rootless (./start.sh) : demarree"
      else
        status="ECHEC"
        echo "- Stack locale Podman rootless (./start.sh) : ECHEC du demarrage"
      fi
    elif [ -f "$FACTORY_DIR/compose.yaml" ] && [ -f "$SCRIPT_DIR/compose-lib.sh" ]; then
      # shellcheck source=compose-lib.sh
      source "$SCRIPT_DIR/compose-lib.sh"
      if compose_up; then
        stack_started=1
        echo "- Stack locale Compose : demarree"
      else
        status="ECHEC"
        echo "- Stack locale Compose : ECHEC du demarrage"
      fi
    else
      echo "- Stack locale : aucune configuration compose.yaml/start.sh detectee"
    fi

    if [ -f "$FACTORY_DIR/.env" ]; then
      set -a
      # shellcheck disable=SC1091
      source "$FACTORY_DIR/.env"
      set +a
      echo "- Ports actifs recharges : API=${API_PORT:-3000}, HARVESTER=${HARVESTER_PORT:-3001}, DB=${DB_PORT:-5432}, REDIS=${REDIS_PORT:-6379}, WEB=${PORT:-8081}"
    fi
    echo

    if [ -d "$FACTORY_DIR/tests/integration" ]; then
      local ts_tests=()
      while IFS= read -r tf; do
        if [ -n "$tf" ]; then
          ts_tests+=("$tf")
        fi
      done < <(find "$FACTORY_DIR/tests/integration" -type f \( -name '*.test.ts' -o -name '*.test.mts' -o -name '*.test.mjs' \) | sort)

      if [ "${#ts_tests[@]}" -gt 0 ]; then
        if [ -f "$FACTORY_DIR/package.json" ] && grep -q '"test:integration"' "$FACTORY_DIR/package.json"; then
          if npm run test:integration; then
            echo "- Tests d'integration Node/TS (npm run test:integration) : OK"
          else
            status="ECHEC"
            echo "- Tests d'integration Node/TS (npm run test:integration) : ECHEC"
          fi
        elif command -v npx >/dev/null 2>&1; then
          if npx tsx --test "${ts_tests[@]}"; then
            echo "- Tests d'integration Node/TS (tsx --test) : OK"
          else
            status="ECHEC"
            echo "- Tests d'integration Node/TS (tsx --test) : ECHEC"
          fi
        fi
      fi

      local py_tests=()
      while IFS= read -r pf; do
        if [ -n "$pf" ]; then
          py_tests+=("$pf")
        fi
      done < <(find "$FACTORY_DIR/tests/integration" -maxdepth 2 -name 'test_*.py' | sort)

      if [ "${#py_tests[@]}" -gt 0 ]; then
        if python3 -c 'import pytest' >/dev/null 2>&1; then
          if python3 -m pytest tests/integration -q; then
            echo "- Tests d'integration Python (pytest) : OK"
          else
            status="ECHEC"
            echo "- Tests d'integration Python (pytest) : ECHEC"
          fi
        else
          if python3 -m unittest discover -s tests/integration -p 'test_*.py' -q; then
            echo "- Tests d'integration Python (unittest) : OK"
          else
            status="ECHEC"
            echo "- Tests d'integration Python (unittest) : ECHEC"
          fi
        fi
      fi
    fi

    if [ -f "$SCRIPT_DIR/anonymize_fixtures.py" ]; then
      FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/anonymize_fixtures.py" --workdir "$FACTORY_DIR"
    fi

    if [ "$TASK_MODE" = "code" ] && [ "${BROWSEROS_ENABLED:-auto}" != "false" ] && [ -f "$SCRIPT_DIR/localhost_browseros_qa.sh" ]; then
      if LOCALHOST_URL="http://localhost:${PORT:-8081}" bash "$SCRIPT_DIR/localhost_browseros_qa.sh"; then
        echo "- QA Localhost & BrowserOS : OK (voir docs/VISUAL_DEFECTS_REPORT.md)"
      else
        status="ECHEC"
        echo "- QA Localhost & BrowserOS : ECHEC (voir docs/VISUAL_DEFECTS_REPORT.md)"
      fi
    fi

    if [ "${CONTINUOUS_IMPROVEMENT_ENABLED:-true}" = "true" ] && [ -f "$SCRIPT_DIR/improvement_loop.py" ]; then
      if FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/improvement_loop.py" --workdir "$FACTORY_DIR" --sync; then
        echo "- Boucle d'amelioration constante : synchronisee (docs/IMPROVEMENT_AUDIT.md)"
      else
        echo "- Boucle d'amelioration constante : avertissement"
      fi
    fi

    if [ "${HOST_PLANNER_MODE:-auto}" != "off" ] && [ -f "$SCRIPT_DIR/neo_doc_planner.py" ]; then
      FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/neo_doc_planner.py" --workdir "$FACTORY_DIR" || true
      echo "- Concepteur documentaire Gemini Neon (${NEO_REASONING_EFFORT:-high}) : NEXT_SPRINT.md mis a jour"
    fi

    if [ "$stack_started" -eq 1 ] && [ "${STOP_LOCALHOST_AFTER_QA:-true}" = "true" ]; then
      if [ -x "$FACTORY_DIR/stop.sh" ]; then
        "$FACTORY_DIR/stop.sh" >/dev/null 2>&1 || true
      elif [ -f "$SCRIPT_DIR/compose-lib.sh" ]; then
        # shellcheck source=compose-lib.sh
        source "$SCRIPT_DIR/compose-lib.sh"
        compose_down >/dev/null 2>&1 || true
      fi
      echo "- Stack locale : arretee proprement"
    fi

    echo
    echo "Resultat global : $status"
  } > "$report_tmp" 2>&1

  cp "$report_tmp" "$REPORT_FILE"
  printf -v hist_file '%s/cycle_%04d.md' "$HISTORY_DIR" "$cycle_num"
  mv "$report_tmp" "$hist_file"
  rotate_history
  update_stagnation "$status" "$REPORT_FILE"
  echo "$status"
}

auto_git_checkpoint() {
  if [ "${AUTO_GIT_COMMIT:-true}" != "true" ]; then
    return 0
  fi
  if ! git -C "$FACTORY_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    warn "Aucun depot git dans $FACTORY_DIR : checkpoint ignore"
    return 0
  fi
  local branch="${GIT_WORK_BRANCH:-ai-auto-improve}"
  if [ -n "$branch" ]; then
    git -C "$FACTORY_DIR" checkout -B "$branch" -q || warn "Impossible de basculer sur la branche $branch"
  fi
  if [ -z "$(git -C "$FACTORY_DIR" config user.name || true)" ]; then
    git -C "$FACTORY_DIR" config user.name "ai-hybrid-factory"
    git -C "$FACTORY_DIR" config user.email "factory@localhost"
  fi
  if git -C "$FACTORY_DIR" status --porcelain | grep -q .; then
    git -C "$FACTORY_DIR" add -A
    git -C "$FACTORY_DIR" commit -q -m "cycle $(current_cycle "$CYCLE_FILE"): auto-update (integration + QA)" || warn "git commit en echec"
    if [ "${AUTO_GIT_PUSH:-false}" = "true" ] && [ -n "$branch" ]; then
      if git -C "$FACTORY_DIR" remote get-url origin >/dev/null 2>&1; then
        git -C "$FACTORY_DIR" push -u origin "$branch" -q || warn "git push echoue"
      else
        warn "AUTO_GIT_PUSH=true mais aucun remote origin configure"
      fi
    fi
  fi
  return 0
}

bump_cycle() {
  local next tmp
  next=$(( $(current_cycle "$CYCLE_FILE") + 1 ))
  tmp="$(mktemp "$FACTORY_DIR/.CYCLE_COUNT.XXXXXX")"
  printf '%s\n' "$next" > "$tmp"
  mv "$tmp" "$CYCLE_FILE"
  log "Compteur de cycles : $next/${MAX_CYCLES:-0}"
  return 0
}

ensure_warm_instance() {
  if [ -n "${INSTANCE_ID:-}" ] && [ -n "${SSH_HOST:-}" ] && ssh_cmd "true" >/dev/null 2>&1; then
    log "Reutilisation de l'instance GPU chaude $INSTANCE_ID (cycle chaud $((WARM_CYCLE_USED + 1))/${GPU_MAX_WARM_CYCLES:-4})"
    return 0
  fi
  destroy_instance
  cleanup_orphan_instances
  if ! pick_offer; then
    warn "Aucune offre Vast.ai conforme (VRAM>=${VAST_MIN_VRAM_GB:-24}G, disque>=${VAST_MIN_DISK_GB:-60}G, dph<=${VAST_MAX_DPH:-0.20})"
    return 1
  fi
  if ! create_instance; then
    mark_offer_bad "$OFFER_ID"
    return 1
  fi
  if ! wait_for_ssh; then
    warn "SSH de l'instance $INSTANCE_ID indisponible apres ${SSH_TIMEOUT_SEC:-300}s"
    mark_offer_bad "$OFFER_ID"
    destroy_instance
    return 1
  fi
  log "SSH pret : $SSH_HOST:$SSH_PORT"
  return 0
}

run_single_cycle() {
  local keep_warm="${1:-false}"
  trap cleanup EXIT INT TERM
  check_guards
  ensure_warm_instance || return 1
  push_code
  run_remote
  pull_back
  flush_instance_cost
  WARM_CYCLE_USED=$((WARM_CYCLE_USED + 1))
  if [ "$keep_warm" != "true" ] || [ "$WARM_CYCLE_USED" -ge "${GPU_MAX_WARM_CYCLES:-4}" ]; then
    destroy_instance
  fi
  local result
  result="$(run_integration)"
  bump_cycle
  auto_git_checkpoint
  log "Cycle termine (resultat : $result). Rapport : docs/CYCLE_REPORT.md"
  return 0
}

run_autonomous_loop() {
  local start_ts max_sec infra_failures=0 max_infra="${MAX_CONSECUTIVE_INFRA_ERRORS:-5}"
  local reuse_warm="${GPU_REUSE_WARM_INSTANCE:-true}"
  rm -f "$BAD_OFFERS_FILE"
  start_ts="$(date +%s)"
  max_sec=$(( ${AUTONOMOUS_MAX_HOURS:-72} * 3600 ))
  log "Demarrage en mode autonome continu (plafond=${AUTONOMOUS_MAX_HOURS:-72}h, budget=${MAX_BUDGET_USD:-10} USD, warm_reuse=$reuse_warm)"
  while true; do
    if [ -f "$DONE_FILE" ]; then
      destroy_instance
      log "Marqueur .DONE present : arret autonome propre"
      break
    fi
    local cur
    cur="$(current_cycle "$CYCLE_FILE")"
    if [ "${MAX_CYCLES:-0}" -gt 0 ] && [ "$cur" -ge "$MAX_CYCLES" ]; then
      destroy_instance
      log "MAX_CYCLES=$MAX_CYCLES atteint : arret autonome propre"
      break
    fi
    local now elapsed
    now="$(date +%s)"
    elapsed=$(( now - start_ts ))
    if [ "${AUTONOMOUS_MAX_HOURS:-72}" -gt 0 ] && [ "$elapsed" -ge "$max_sec" ]; then
      destroy_instance
      log "Duree maximale autonome (${AUTONOMOUS_MAX_HOURS}h) atteinte : arret propre"
      notify_webhook "ai-hybrid-factory FIN" "Duree autonome ${AUTONOMOUS_MAX_HOURS}h atteinte"
      break
    fi
    if ! check_guards; then
      destroy_instance
      return 1
    fi
    if run_single_cycle "$reuse_warm"; then
      infra_failures=0
    else
      destroy_instance
      infra_failures=$((infra_failures + 1))
      warn "Echec transitoire du cycle ($infra_failures/$max_infra) : nouvelle tentative apres pause"
      if [ "$infra_failures" -ge "$max_infra" ]; then
        notify_webhook "ai-hybrid-factory ERREUR" "$max_infra echecs d'infrastructure consecutifs"
        die "Arret autonome apres $max_infra echecs d'infrastructure consecutifs"
      fi
    fi
    if [ -f "$DONE_FILE" ]; then
      destroy_instance
      break
    fi
    sleep "${CYCLE_COOLDOWN_SEC:-15}"
  done
  destroy_instance
  return 0
}

main() {
  acquire_lock
  case "${1:-single}" in
    --autonomous) run_autonomous_loop ;;
    *) run_single_cycle ;;
  esac
  return 0
}

if [ "${SUPERVISOR_LIBRARY_ONLY:-0}" != "1" ]; then
  main "$@"
fi
