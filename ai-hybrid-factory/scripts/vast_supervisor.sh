#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]:-${0:-bash}}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ "${SUPERVISOR_LIBRARY_ONLY:-0}" != "1" ] || [ -z "${FACTORY_DIR:-}" ]; then
  FACTORY_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
fi
cd "$FACTORY_DIR"

LOG_PREFIX="supervisor"
# shellcheck source=common.sh
source "$SCRIPT_DIR/common.sh"
load_factory_config "$FACTORY_DIR"
PROJECT_DIR="$(resolve_target_project_dir "$FACTORY_DIR")"
IS_EXTERNAL_PROJECT=0
if [ "$PROJECT_DIR" != "$FACTORY_DIR" ]; then
  IS_EXTERNAL_PROJECT=1
fi

CYCLE_FILE="$FACTORY_DIR/.CYCLE_COUNT"
DONE_FILE="$FACTORY_DIR/.DONE"
BUDGET_FILE="$FACTORY_DIR/.BUDGET_SPENT_USD"
STAGNATION_FILE="$FACTORY_DIR/.STAGNATION_COUNT"
LAST_ERR_FILE="$FACTORY_DIR/.LAST_ERROR_HASH"
ACTIVE_INST_FILE="$FACTORY_DIR/.ACTIVE_INSTANCE_ID"
WARM_META_FILE="$FACTORY_DIR/.WARM_INSTANCE_META"
PINNED_INST_FILE="$FACTORY_DIR/.PINNED_INSTANCE_ID"
KEEP_WARM_ON_EXIT=0
REPORT_FILE="$(resolve_doc_path "$FACTORY_DIR/docs" "CYCLE_REPORT.md")"
HISTORY_DIR="$FACTORY_DIR/logs/history"
BAD_OFFERS_FILE="$FACTORY_DIR/logs/.bad_vast_offers"
LOCK_FILE="/tmp/ai-hybrid-factory.lock"

OFFER_ID=""
INSTANCE_ID=""
INSTANCE_DPH="${VAST_MAX_DPH:-0.20}"
CYCLE_START_EPOCH=0
CYCLE_BUDGET_START_EPOCH=0
WARM_CYCLE_USED=0
GPU_HOST=""
GPU_PORT=""
SSH_HOST=""
SSH_PORT=""
INSTANCE_IMAGE=""
VAST_FAILURE_FILE="$FACTORY_DIR/logs/vast_failure_last.log"
VAST_IMAGE_PREFERENCE_FILE="$FACTORY_DIR/.VAST_IMAGE_PREFERENCE"
ACCOUNT_MONITOR_STOP_FILE="$FACTORY_DIR/.ACCOUNT_BUDGET_STOP"
MEDIA_SYNC_PID=""
CKPT_SYNC_PID=""

if [ -f "$VAST_IMAGE_PREFERENCE_FILE" ]; then
  saved_image_preference="$(tr -d '[:space:]' < "$VAST_IMAGE_PREFERENCE_FILE" 2>/dev/null || true)"
  case "$saved_image_preference" in
    true|false) VAST_PREFER_OLLAMA_IMAGE="$saved_image_preference" ;;
    *) rm -f "$VAST_IMAGE_PREFERENCE_FILE" ;;
  esac
fi

check_account_credit_guard() {
  local minutes="${1:-${CYCLE_DURATION_MIN:-10}}"
  if ! python3 "$SCRIPT_DIR/check_vast_account_floor.py" \
    --min-balance "${VAST_ACCOUNT_MIN_BALANCE_USD:-10}" \
    --reserve "${VAST_TRANSFER_RESERVE_USD:-0.60}" \
    --hourly-rate "${INSTANCE_DPH:-${VAST_MAX_DPH:-0.25}}" \
    --minutes "$minutes" \
    >>"$FACTORY_DIR/logs/account_credit_guard.log" 2>&1; then
    : >"$ACCOUNT_MONITOR_STOP_FILE"
    die "Garde de credit Vast.ai: seuil minimum ou reserve de transfert atteint; aucune nouvelle depense"
  fi
}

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
  if [ "${KEEP_WARM_ON_EXIT:-0}" -ne 1 ] && [ -n "${SSH_HOST:-}" ] && [ -n "${GPU_PORT:-}" ]; then
    ssh -p "$GPU_PORT" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
      -o ControlMaster=auto -o ControlPath=/tmp/vast_ssh_%r@%h:%p -o ConnectTimeout=5 \
      -O exit "$SSH_HOST" >/dev/null 2>&1 || true
  fi
  mkdir -p "$FACTORY_DIR/logs"
  printf '[%s] supervisor cleanup exit=%s cycle=%s instance=%s keep_warm=%s\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$exit_code" "${CYCLE_START_EPOCH:-0}" "${INSTANCE_ID:-}" "${KEEP_WARM_ON_EXIT:-0}" \
    >> "$FACTORY_DIR/logs/supervisor_cycle.log" 2>/dev/null || true
  if [[ -n "${INSTANCE_ID:-}" ]]; then
    if [ "${KEEP_WARM_ON_EXIT:-0}" -eq 1 ] && [ ! -f "$ACCOUNT_MONITOR_STOP_FILE" ]; then
      log "Instance Vast.ai ${INSTANCE_ID} conservee chaude pour le cycle suivant (code du cycle=${exit_code})."
    else
      echo "[INFO] Destruction garantie de l'instance Vast.ai ${INSTANCE_ID}..."
      if ! destroy_instance; then
        warn "Vast.ai n'a pas confirme la destruction de ${INSTANCE_ID}; le marqueur local est conserve"
        exit_code=1
      fi
    fi
  fi
  release_portable_lock
  exit "${exit_code}"
}

if [ "${SUPERVISOR_LIBRARY_ONLY:-0}" != "1" ]; then
  trap cleanup EXIT INT TERM
fi

acquire_lock() {
  if ! acquire_portable_lock "$LOCK_FILE"; then
    log "Un autre cycle est deja actif (verrou flock actif sur $LOCK_FILE) : arret." >&2
    exit 1
  fi
  return 0
}

cleanup_orphan_instances() {
  if [ -f "$ACTIVE_INST_FILE" ]; then
    local orphan
    orphan="$(tr -d '[:space:]' < "$ACTIVE_INST_FILE" || true)"
    if [ -n "$orphan" ]; then
      if [ "${GPU_PIN_INSTANCE:-false}" = "true" ]; then
        warn "Instance epinglee detectee : aucune destruction ni nouvelle location automatique"
        return 1
      fi
      warn "Instance Vast.ai orpheline detectee ($orphan) : destruction de securite"
      INSTANCE_ID="$orphan"
      if ! destroy_instance; then
        warn "Instance orpheline toujours active ou statut Vast.ai inconnu; aucune nouvelle location"
        return 1
      fi
    fi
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

remote_task_wall_timeout() {
  local remaining="${GPU_TASK_WALL_TIMEOUT:-}" cycle_sec elapsed now
  if [ -n "$remaining" ]; then
    printf '%s\n' "$remaining"
    return 0
  fi
  cycle_sec=$(( ${CYCLE_DURATION_MIN:-30} * 60 ))
  if [ "${CYCLE_BUDGET_START_EPOCH:-0}" -gt 0 ] 2>/dev/null; then
    now="$(date +%s)"
    elapsed=$(( now - CYCLE_BUDGET_START_EPOCH ))
    cycle_sec=$(( cycle_sec - elapsed ))
  fi
  [ "$cycle_sec" -gt 0 ] || return 1
  printf '%ss\n' "$cycle_sec"
}

record_instance_billed() {
  local inst_id="${1:-}"
  local secs="${2:-0}"
  [ -n "$inst_id" ] || return 0
  local f="$FACTORY_DIR/.INSTANCE_BILLED_${inst_id}"
  local cur=0
  [ -f "$f" ] && cur="$(tr -d '[:space:]' < "$f" 2>/dev/null || echo 0)"
  cur="${cur:-0}"
  python3 -c 'import sys; print(int(sys.argv[1]) + int(sys.argv[2]))' "$cur" "$secs" > "$f"
}

reconcile_instance_cost() {
  # Compare le temps facture par Vast.ai (start_date) au temps deja comptabilise.
  # Couvre les coupures du superviseur (crash, kill -9) et les periodes chaudes idle.
  [ -n "${INSTANCE_ID:-}" ] || return 0
  local raw parsed start_epoch dph now_ep billed real delta f use_dph
  raw="$(vastai show instance "$INSTANCE_ID" --raw 2>/dev/null || true)"
  [ -n "$raw" ] || return 0
  parsed="$(python3 - "$raw" <<'PY'
import json, sys
try:
    data = json.loads(sys.argv[1])
    if isinstance(data, dict) and isinstance(data.get("instances"), list):
        data = data["instances"][0] if data["instances"] else {}
    print(int(float(data.get("start_date") or 0)), float(data.get("dph_total") or 0))
except Exception:
    print("0 0")
PY
)"
  start_epoch="$(printf '%s' "$parsed" | awk '{print $1}')"
  dph="$(printf '%s' "$parsed" | awk '{print $2}')"
  [ "${start_epoch:-0}" -gt 0 ] 2>/dev/null || return 0
  now_ep="$(date +%s)"
  f="$FACTORY_DIR/.INSTANCE_BILLED_${INSTANCE_ID}"
  billed=0
  [ -f "$f" ] && billed="$(tr -d '[:space:]' < "$f" 2>/dev/null || echo 0)"
  billed="${billed:-0}"
  real=$(( now_ep - start_epoch ))
  delta=$(( real - billed ))
  if [ "$delta" -gt 5 ]; then
    use_dph="$dph"
    if [ -z "$use_dph" ] || [ "$use_dph" = "0" ] || [ "$use_dph" = "0.0" ]; then
      use_dph="$INSTANCE_DPH"
    fi
    record_cycle_cost "$delta" "$use_dph"
    record_instance_billed "$INSTANCE_ID" "$delta"
    log "Reconciliation budget Vast.ai : +$(( delta / 60 )) min (instance ${INSTANCE_ID}, ${use_dph} $/h)"
  fi
  return 0
}

check_budget_guard() {
  local max_b="${MAX_BUDGET_USD:-0}"
  local spent
  spent="$(budget_spent)"
  python3 "$SCRIPT_DIR/check_cycle_budget.py" \
    --spent "$spent" \
    --max-budget "$max_b" \
    --hourly-rate "${VAST_MAX_DPH:-0.25}" \
    --minutes "${CYCLE_DURATION_MIN:-10}" \
    || die "Plafond budgetaire MAX_BUDGET_USD=$max_b atteint (depense=$spent USD)"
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
  if [ "${GPU_PIN_INSTANCE:-false}" = "true" ] && [ -f "$PINNED_INST_FILE" ] \
      && [ ! -f "$ACTIVE_INST_FILE" ]; then
    local pinned_id
    pinned_id="$(tr -d '[:space:]' < "$PINNED_INST_FILE")"
    if [[ ! "$pinned_id" =~ ^[A-Za-z0-9._-]+$ ]]; then
      die "Identifiant d'instance epingle invalide; nouvelle location interdite"
    fi
    INSTANCE_ID="$pinned_id"
    printf '%s\n' "$pinned_id" >"$ACTIVE_INST_FILE"
    chmod 600 "$ACTIVE_INST_FILE"
    log "Marqueur actif restaure depuis l'identifiant epingle; toute bascule reste interdite"
  fi
  check_budget_guard
  check_account_credit_guard "${CYCLE_DURATION_MIN:-10}"
  local stag=0
  if [ -f "$STAGNATION_FILE" ]; then
    stag="$(tr -d '[:space:]' < "$STAGNATION_FILE" || echo 0)"
  fi
  if [ "${STAGNATION_LIMIT:-3}" -gt 0 ] && [ "$stag" -ge "${STAGNATION_LIMIT:-3}" ]; then
    if [ "${GPU_PIN_INSTANCE:-false}" = "true" ]; then
      warn "Stagnation repetee ($stag cycles); reprise continue sur l'instance epinglee"
      printf '0\n' > "$STAGNATION_FILE"
    else
      notify_webhook "ai-hybrid-factory STAGNATION" "Meme echec repete $stag cycles"
      die "STAGNATION_LIMIT=${STAGNATION_LIMIT:-3} atteint : intervention requise"
    fi
  fi
  if [ -n "${VAST_API_KEY:-}" ] && [[ "${VAST_API_KEY}" != mock-* ]]; then
    python3 "$SCRIPT_DIR/write_vast_cli_key.py" || die "Impossible de mettre a jour la cle CLI Vast.ai"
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
    die ".env manquant (copier .env.example ou lancer ./start.sh)"
  fi
  if [ ! -d "$PROJECT_DIR" ]; then
    die "Repertoire projet cible introuvable : $PROJECT_DIR"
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

set_vast_image_preference() {
  local preference="${1:-}" tmp
  case "$preference" in
    true|false) ;;
    *) return 2 ;;
  esac
  tmp="$(mktemp "$FACTORY_DIR/.VAST_IMAGE_PREFERENCE.XXXXXX")"
  printf '%s\n' "$preference" > "$tmp"
  mv "$tmp" "$VAST_IMAGE_PREFERENCE_FILE"
  VAST_PREFER_OLLAMA_IMAGE="$preference"
}

record_vast_failure() {
  local stage="$1" reason="$2" tmp
  tmp="$(mktemp "$FACTORY_DIR/logs/vast_failure.XXXXXX")"
  printf 'timestamp=%s stage=%s offer=%s instance=%s reason=%s\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$stage" "${OFFER_ID:-}" "${INSTANCE_ID:-}" "$reason" >"$tmp"
  mv "$tmp" "$VAST_FAILURE_FILE"
  record_vast_cycle_event "failure_${stage}"
  return 0
}

is_infrastructure_failure() {
  local stage=""
  if [ -s "$VAST_FAILURE_FILE" ]; then
    stage="$(sed -n 's/.* stage=\([^ ]*\).*/\1/p' "$VAST_FAILURE_FILE" | head -n 1)"
  fi
  case "$stage" in
    account_budget|create|destroy|offer_selection|preflight|provisioning|pull_back|ssh|sync|warm_preflight)
      return 0
      ;;
    *)
      return 1
      ;;
  esac
}

record_vast_cycle_event() {
  local event="${1:-event}" cycle_num event_log
  cycle_num="$(current_cycle "$CYCLE_FILE")"
  printf -v event_log '%s/cycle_%04d.vast.log' "$HISTORY_DIR" "$cycle_num"
  printf 'timestamp=%s event=%s offer=%s instance=%s host=%s port=%s rate=%s image=%s\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$event" "${OFFER_ID:-}" "${INSTANCE_ID:-}" \
    "${SSH_HOST:-}" "${SSH_PORT:-}" "${INSTANCE_DPH:-}" "${INSTANCE_IMAGE:-}" >>"$event_log"
}

format_vast_cycle_summary() {
  python3 - "${1:-}" <<'PY'
import sys
from pathlib import Path
path = Path(sys.argv[1])
events = []
if path.is_file():
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        event = {}
        for field in line.split():
            if "=" in field:
                key, value = field.split("=", 1)
                event[key] = value
        if event:
            events.append(event)
offers = list(dict.fromkeys(e.get("offer", "") for e in events if e.get("offer")))
instances = list(dict.fromkeys(e.get("instance", "") for e in events if e.get("instance")))
images = list(dict.fromkeys(e.get("image", "") for e in events if e.get("image")))
if any(e.get("event") == "destroy_confirmed" for e in events):
    destroy = "confirmee"
elif any(e.get("event") == "destroy_unconfirmed" for e in events):
    destroy = "non_confirmee"
elif any(e.get("event") == "warm_instance_retained" for e in events):
    destroy = "conservee_pour_reutilisation"
else:
    destroy = "non_demandee"
print(f"offres={','.join(offers) or 'aucune'} instance={instances[-1] if instances else 'aucune'} image={images[-1] if images else 'inconnue'} destruction={destroy}")
PY
}

preflight_remote_instance() {
  local remote_model log_file rc
  log_file="$FACTORY_DIR/logs/vast_preflight_last.log"
  printf -v remote_model '%q' "${OLLAMA_MODEL:-qwen3-coder:30b}"
  log "Preflight distant (SSH, runtime et registre du modele) sur ${SSH_HOST}"
  printf '\n=== timestamp=%s offer=%s instance=%s host=%s port=%s ===\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "${OFFER_ID:-}" "${INSTANCE_ID:-}" "${SSH_HOST:-}" "${SSH_PORT:-}" >>"$log_file"
  if ssh_cmd "bash -s -- $remote_model" <"$SCRIPT_DIR/vast_remote_preflight.sh" >>"$log_file" 2>&1; then
    cat "$log_file"
    return 0
  else
    rc=$?
  fi
  cat "$log_file" >&2
  return "$rc"
}

ensure_vast_ssh_key() {
  if [ -z "${VAST_API_KEY:-}" ] || [[ "${VAST_API_KEY}" == mock-* ]]; then
    return 0
  fi
  local existing
  existing="$(vastai show ssh-keys --raw 2>/dev/null || true)"
  if python3 - "$existing" <<'PY' >/dev/null 2>&1
import json, sys
try:
    keys = json.loads(sys.argv[1])
except Exception:
    sys.exit(1)
ok = isinstance(keys, list) and any(str(k.get("public_key", "")).strip().startswith("ssh-") for k in keys if isinstance(k, dict))
sys.exit(0 if ok else 1)
PY
  then
    return 0
  fi
  local pub_file=""
  for cand in "$HOME/.ssh/id_ed25519.pub" "$HOME/.ssh/id_rsa.pub"; do
    if [ -f "$cand" ]; then
      pub_file="$cand"
      break
    fi
  done
  if [ -z "$pub_file" ] && command -v ssh-keygen >/dev/null 2>&1; then
    mkdir -p "$HOME/.ssh"
    chmod 700 "$HOME/.ssh"
    ssh-keygen -t ed25519 -N "" -f "$HOME/.ssh/id_ed25519" >/dev/null 2>&1 || true
    if [ -f "$HOME/.ssh/id_ed25519.pub" ]; then
      pub_file="$HOME/.ssh/id_ed25519.pub"
    fi
  fi
  if [ -n "$pub_file" ]; then
    local pub_val
    pub_val="$(cat "$pub_file")"
    vastai create ssh-key "$pub_val" >/dev/null 2>&1 || true
    log "Cle SSH enregistree sur Vast.ai ($pub_file)"
  fi
  return 0
}

pick_offer() {
  local raw parsed query gpu_filter selected_reliability selected_down
  gpu_filter="$(python3 - "${GPU_QUERY:-}" <<'PY'
import re, sys
tokens = [re.sub(r"[\s-]+", "_", t.strip()) for t in re.split(r"[\s,]+", sys.argv[1]) if t.strip()]
if len(tokens) == 1:
    print(f"gpu_name={tokens[0]}")
elif len(tokens) > 1:
    print("gpu_name in [" + ",".join(tokens) + "]")
PY
)"
  query="verified=true reliability>${MIN_RELIABILITY:-0.99} num_gpus=1 rentable=true direct_port_count>=1 gpu_ram>=${VAST_MIN_VRAM_GB:-24} disk_space>=${VAST_MIN_DISK_GB:-60} inet_down>=${VAST_MIN_INET_DOWN:-800} dph<=${VAST_MAX_DPH:-0.20}"
  if [ -n "$gpu_filter" ]; then
    query="${query} ${gpu_filter}"
  fi
  raw="$(vastai search offers "$query" -o 'dph+' --raw 2>/dev/null || true)"
  if [ -z "$raw" ]; then
    return 1
  fi
  parsed="$(GPU_QUERY="${GPU_QUERY:-}" VAST_STRICT_GPU="${VAST_STRICT_GPU:-false}" MAX_PRICE="${VAST_MAX_DPH:-0.20}" MIN_RELIABILITY="${MIN_RELIABILITY:-0.99}" VAST_MIN_INET_DOWN="${VAST_MIN_INET_DOWN:-800}" BAD_OFFERS_FILE="$BAD_OFFERS_FILE" python3 - "$raw" <<'PY'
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
allowed_list = [norm(g) for g in re.split(r"[\s,]+", os.environ.get("GPU_QUERY", "")) if g.strip()]
allowed = set(allowed_list)
pref_rank = {g: i for i, g in enumerate(allowed_list)}
maxp = float(os.environ.get("MAX_PRICE", "0.20"))
min_rel = float(os.environ.get("MIN_RELIABILITY", "0.99"))
min_down = float(os.environ.get("VAST_MIN_INET_DOWN", "800"))
strict_gpu = os.environ.get("VAST_STRICT_GPU", "false").strip().lower() == "true"
excluded_fallback = ("CMP", "P40", "P100", "K80", "M40", "M60")
def metric(offer, *keys, default=0.0):
    for key in keys:
        value = offer.get(key)
        if value is not None:
            try:
                return float(value)
            except (TypeError, ValueError):
                continue
    return default
def verified(offer):
    value = offer.get("verified", offer.get("verification", True))
    return str(value).strip().lower() in ("true", "1", "yes", "verified")
cands = [
    o for o in offers
    if str(o.get("id", "")) not in bad_ids
    and float(o.get("dph_total", 1e9)) <= maxp
    and int(o.get("num_gpus", 1)) >= 1
    and verified(o)
    and metric(o, "reliability2", "reliability", default=min_rel) >= min_rel
    and metric(o, "inet_down", default=min_down) >= min_down
    and int(o.get("direct_port_count", 1) or 0) >= 1
    and "CN" not in str(o.get("geolocation", "")).upper()
    and "CHINA" not in str(o.get("geolocation", "")).upper()
    and (not allowed or norm(o.get("gpu_name", "")) in allowed)
]
if not cands and not strict_gpu:
    cands = [
        o for o in offers
        if str(o.get("id", "")) not in bad_ids
        and float(o.get("dph_total", 1e9)) <= maxp
        and verified(o)
        and metric(o, "reliability2", "reliability", default=min_rel) >= min_rel
        and metric(o, "inet_down", default=min_down) >= min_down
        and int(o.get("direct_port_count", 1) or 0) >= 1
        and not any(bad_kw in norm(o.get("gpu_name", "")) for bad_kw in excluded_fallback)
    ]
cands.sort(key=lambda o: (
    pref_rank.get(norm(o.get("gpu_name", "")), 99),
    -metric(o, "reliability2", "reliability", default=min_rel),
    -metric(o, "inet_down", default=min_down),
    -metric(o, "dlperf_per_dphtotal", default=0.0),
    float(o.get("dph_total", 1e9)),
))
if cands:
    best = cands[0]
    rel = metric(best, "reliability2", "reliability", default=min_rel)
    down = metric(best, "inet_down", default=min_down)
    print(f"{best['id']} {best.get('dph_total', maxp)} {rel:.5f} {down:.0f}")
PY
)"
  OFFER_ID="$(printf '%s' "$parsed" | awk '{print $1}')"
  INSTANCE_DPH="$(printf '%s' "$parsed" | awk '{print $2}')"
  if [ -z "${OFFER_ID:-}" ]; then
    return 1
  fi
  INSTANCE_DPH="${INSTANCE_DPH:-${VAST_MAX_DPH:-0.20}}"
  selected_reliability="$(printf '%s' "$parsed" | awk '{print $3}')"
  selected_down="$(printf '%s' "$parsed" | awk '{print $4}')"
  log "Offre Vast.ai retenue : $OFFER_ID ($INSTANCE_DPH \$/h, fiabilite=${selected_reliability:-n/a}, debit_descendant=${selected_down:-n/a} Mbps)"
  record_vast_cycle_event offer_selected
  return 0
}

create_instance() {
  ensure_vast_ssh_key
  local image_fallback="${VAST_IMAGE:-docker.io/vastai/base-image:cuda-12.8.1-auto}"
  local image_ollama="${VAST_OLLAMA_IMAGE:-docker.io/ollama/ollama:latest}"
  local image="$image_fallback"
  if [ "${VAST_PREFER_OLLAMA_IMAGE:-true}" = "true" ]; then
    image="$image_ollama"
  fi
  local disk_gb="${VAST_MIN_DISK_GB:-60}"
  log "Creation de l'instance Vast.ai (image $image, disque ${disk_gb} Go)"
  local create_raw create_err_log="$FACTORY_DIR/logs/vast_create_last.log" created_id
  create_raw="$(vastai create instance "$OFFER_ID" \
    --image "$image" \
    --disk "$disk_gb" \
    --ssh \
    --direct \
    --cancel-unavail \
    --label "ai-hybrid-factory" \
    --raw 2>"$create_err_log" || vastai create instance "$OFFER_ID" \
    --image "$image" \
    --disk "$disk_gb" \
    --ssh \
    --direct \
    --raw 2>>"$create_err_log" || true)"
  created_id="$(python3 - "$create_raw" <<'PY'
import json, sys
try:
    data = json.loads(sys.argv[1])
    cid = data.get("new_contract") or data.get("id") or ""
    print(str(cid) if cid else "")
except Exception:
    print("")
PY
)"
  if [ -z "$created_id" ] && [ "$image" != "$image_fallback" ]; then
    warn "Creation avec l'image Ollama impossible; tentative avec l'image generique sur cette offre"
    set_vast_image_preference false
    image="$image_fallback"
    create_raw="$(vastai create instance "$OFFER_ID" \
      --image "$image" \
      --disk "$disk_gb" \
      --ssh \
      --direct \
      --cancel-unavail \
      --label "ai-hybrid-factory" \
      --raw 2>>"$create_err_log" || vastai create instance "$OFFER_ID" \
      --image "$image" \
      --disk "$disk_gb" \
      --ssh \
      --direct \
      --label "ai-hybrid-factory" \
      --raw 2>>"$create_err_log" || true)"
    created_id="$(python3 - "$create_raw" <<'PY'
import json, sys
try:
    data = json.loads(sys.argv[1])
    cid = data.get("new_contract") or data.get("id") or ""
    print(str(cid) if cid else "")
except Exception:
    print("")
PY
)"
  fi
  INSTANCE_ID="$created_id"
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
    warn "Echec creation instance Vast.ai pour offre $OFFER_ID (raw=${create_raw:-vide}, log=$create_err_log)"
    if [ -s "$create_err_log" ]; then
      tail -n 5 "$create_err_log" >&2 || true
    fi
    return 1
  fi
  INSTANCE_IMAGE="$image"
  local marker_tmp
  marker_tmp="$(mktemp "$FACTORY_DIR/.ACTIVE_INSTANCE_ID.XXXXXX")"
  printf '%s\n' "$INSTANCE_ID" >"$marker_tmp"
  chmod 600 "$marker_tmp"
  mv "$marker_tmp" "$ACTIVE_INST_FILE"
  if [ "${GPU_PIN_INSTANCE:-false}" = "true" ]; then
    marker_tmp="$(mktemp "$FACTORY_DIR/.PINNED_INSTANCE_ID.XXXXXX")"
    printf '%s\n' "$INSTANCE_ID" >"$marker_tmp"
    chmod 600 "$marker_tmp"
    mv "$marker_tmp" "$PINNED_INST_FILE"
  fi
  refresh_instance_rate || warn "Tarif de facturation Vast.ai non disponible; conservation du tarif de l'offre ($INSTANCE_DPH \$/h)"
  CYCLE_START_EPOCH="$(date +%s)"
  CYCLE_BUDGET_START_EPOCH="$CYCLE_START_EPOCH"
  printf 'creation reussie: image=%s offre=%s instance=%s\n' "$image" "$OFFER_ID" "$INSTANCE_ID" >"$create_err_log"
  record_vast_cycle_event instance_created
  log "Instance Vast.ai creee : $INSTANCE_ID"
  return 0
}

refresh_instance_rate() {
  # Le tarif dph_total de l'instance peut différer légèrement du résultat de recherche.
  [ -n "${INSTANCE_ID:-}" ] || return 1
  local raw actual_dph
  raw="$(vastai show instance "$INSTANCE_ID" --raw 2>/dev/null || true)"
  actual_dph="$(python3 - "$raw" <<'PY'
import json, sys
try:
    data = json.loads(sys.argv[1])
    if isinstance(data, list):
        data = data[0] if data else {}
    if isinstance(data, dict) and isinstance(data.get("instances"), list):
        data = data["instances"][0] if data["instances"] else {}
    value = float(data.get("dph_total") or 0)
    print(value if value > 0 else "")
except Exception:
    print("")
PY
)"
  [[ "$actual_dph" =~ ^[0-9]+([.][0-9]+)?$ ]] || return 1
  INSTANCE_DPH="$actual_dph"
  log "Tarif horaire reel Vast.ai : $INSTANCE_DPH \$/h (instance $INSTANCE_ID)"
  return 0
}

SSH_BASE_OPTS=(
  -o BatchMode=yes
  -o ConnectTimeout=10
  -o ServerAliveInterval=15
  -o ServerAliveCountMax=3
  -o ControlMaster=auto
  -o ControlPersist=120
  -o ControlPath=/tmp/vast_ssh_%r@%h:%p
  -o StrictHostKeyChecking=no
  -o UserKnownHostsFile=/dev/null
)

ssh_rsh_str() {
  printf 'ssh -p %s' "$GPU_PORT"
  printf ' %s' "${SSH_BASE_OPTS[@]}"
}

ssh_cmd() {
  ssh -p "$GPU_PORT" "${SSH_BASE_OPTS[@]}" "$SSH_HOST" "$@"
}

wait_for_ssh() {
  local now_ts end_ts
  local timeout_sec="${SSH_TIMEOUT_SEC:-180}"
  now_ts="$(date +%s)"
  end_ts=$(( now_ts + timeout_sec ))
  while [ "$(date +%s)" -lt "$end_ts" ]; do
    local inst_raw parsed="" direct_host="" direct_port=""
    inst_raw="$(vastai show instance "$INSTANCE_ID" --raw 2>/dev/null || true)"
    if [ -n "$inst_raw" ]; then
      parsed="$(python3 - "$inst_raw" <<'PY'
import json, sys
try:
    d = json.loads(sys.argv[1])
    if isinstance(d, list) and d:
        d = d[0]
    st = str(d.get("actual_status") or "").lower()
    if st in {"exited", "offline", "unknown"}:
        print(f"__DEAD__ {st}")
        sys.exit(0)
    if st == "running" and d.get("ssh_host") and d.get("ssh_port"):
        direct_ip = str(d.get("public_ipaddr") or "")
        ports = d.get("ports") or {}
        direct = ports.get("22/tcp") or []
        direct_port = str(direct[0].get("HostPort") or "") if direct else ""
        print(f"{d['ssh_host']} {d['ssh_port']} {direct_ip} {direct_port}")
except Exception:
    pass
PY
)"
      if [[ "$parsed" == __DEAD__* ]]; then
        warn "Instance $INSTANCE_ID en etat terminal (${parsed#__DEAD__ })"
        return 1
      fi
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
      direct_host="$(printf '%s' "$parsed" | awk '{print $3}')"
      direct_port="$(printf '%s' "$parsed" | awk '{print $4}')"
      SSH_HOST="root@${GPU_HOST}"
      SSH_PORT="$GPU_PORT"
      if [ -n "$GPU_HOST" ] && [ -n "$GPU_PORT" ] && ssh_cmd "true" >/dev/null 2>&1; then
        record_vast_cycle_event ssh_ready
        return 0
      fi
      if [ -n "$direct_host" ] && [ -n "$direct_port" ]; then
        GPU_HOST="$direct_host"
        GPU_PORT="$direct_port"
        SSH_HOST="root@${direct_host}"
        SSH_PORT="$direct_port"
        if ssh_cmd "true" >/dev/null 2>&1; then
          log "Connexion SSH directe activee apres indisponibilite du proxy Vast.ai"
          record_vast_cycle_event ssh_ready_direct
          return 0
        fi
      fi
    fi
    sleep 5
  done
  return 1
}

sync_dir_push() {
  local src="$1" dst="$2"
  local rsh max_attempts attempt
  rsh="$(ssh_rsh_str)"
  max_attempts="${SYNC_TRANSFER_RETRIES:-3}"
  [[ "$max_attempts" =~ ^[1-9][0-9]*$ ]] || max_attempts=3
  attempt=1
  while [ "$attempt" -le "$max_attempts" ]; do
    if command -v rsync >/dev/null 2>&1 && rsync -az --delete -e "$rsh" \
      --exclude='node_modules/' --exclude='dist/' --exclude='.env' \
      --exclude='data/' --exclude='.logs/' --exclude='logs/' \
      --exclude='.expo/' --exclude='.venv/' --exclude='__pycache__/' \
      --exclude='.pytest_cache/' --exclude='.factory_artifacts/' --exclude='.git/' \
      "$src/" "${SSH_HOST}:${dst}/"; then
      return 0
    fi

    warn "Transfert rsync echoue (${dst}, tentative ${attempt}/${max_attempts}); essai tar/SSH"
    if ssh_cmd "mkdir -p '${dst}'" && tar -C "$src" \
      --exclude='node_modules' --exclude='dist' --exclude='.env' --exclude='data' \
      --exclude='.logs' --exclude='logs' --exclude='.expo' --exclude='.venv' \
      --exclude='__pycache__' --exclude='.pytest_cache' -cf - . \
      | ssh_cmd "tar -C '${dst}' -xf -"; then
      return 0
    fi

    if [ "$attempt" -lt "$max_attempts" ]; then
      warn "Canal SSH interrompu; verification et reprise du transfert (${dst})"
      if ! ssh_cmd "true" >/dev/null 2>&1; then
        if ! SSH_TIMEOUT_SEC="${SYNC_RECONNECT_TIMEOUT_SEC:-45}" wait_for_ssh; then
          warn "Instance Vast.ai indisponible pendant la reprise de ${dst}"
          return 1
        fi
        rsh="$(ssh_rsh_str)"
      fi
      sleep "${SYNC_RETRY_DELAY_SEC:-3}"
    fi
    attempt=$((attempt + 1))
  done
  warn "Echec du transfert de ${src} vers ${dst} apres ${max_attempts} tentatives"
  return 1
}

sync_file_push() {
  local src="$1" dst="$2"
  if command -v rsync >/dev/null 2>&1; then
    if rsync -az -e "$(ssh_rsh_str)" "$src" "${SSH_HOST}:${dst}"; then
      return 0
    fi
    warn "Rsync fichier echoue (${dst}); reprise par SCP"
  fi
  scp -P "$GPU_PORT" "${SSH_BASE_OPTS[@]}" -q "$src" "${SSH_HOST}:${dst}"
}

sync_dir_pull() {
  local remote_src="$1" local_dst="$2"
  local max_attempts="${SYNC_TRANSFER_RETRIES:-3}" attempt rsh
  [[ "$max_attempts" =~ ^[1-9][0-9]*$ ]] || max_attempts=3
  mkdir -p "$local_dst" || return 1
  if command -v rsync >/dev/null 2>&1; then
    # JAMAIS --delete au retour : un lot local valide ne doit jamais etre efface.
    rsh="$(ssh_rsh_str)"
    for ((attempt = 1; attempt <= max_attempts; attempt++)); do
      if rsync -az -e "$rsh" \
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
        --exclude='.factory_artifacts/' \
        --exclude='.git/' \
        "${SSH_HOST}:${remote_src}/" "$local_dst/"; then
        return 0
      fi
      warn "Rsync de rapatriement echoue (${remote_src}, tentative ${attempt}/${max_attempts})"
      if [ "$attempt" -lt "$max_attempts" ]; then
        if ! ssh_cmd "true" >/dev/null 2>&1; then
          if ! SSH_TIMEOUT_SEC="${SYNC_RECONNECT_TIMEOUT_SEC:-45}" wait_for_ssh; then
            warn "Instance indisponible pendant le rapatriement de ${remote_src}"
            return 1
          fi
          rsh="$(ssh_rsh_str)"
        fi
        sleep "${SYNC_RETRY_DELAY_SEC:-3}"
      fi
    done
    warn "Rsync de rapatriement epuise; essai du repli tar/SSH (${remote_src})"
  fi
  for ((attempt = 1; attempt <= max_attempts; attempt++)); do
    if ssh_cmd "tar -C '${remote_src}' --exclude='node_modules' --exclude='dist' --exclude='.env' --exclude='data' --exclude='.logs' --exclude='logs' --exclude='.expo' --exclude='.venv' --exclude='__pycache__' --exclude='.pytest_cache' --exclude='.factory_artifacts' --exclude='.git' -cf - ." \
      | tar -C "$local_dst" -xf -; then
      return 0
    fi
    warn "Transfert tar/SSH de rapatriement echoue (${remote_src}, tentative ${attempt}/${max_attempts})"
    if [ "$attempt" -lt "$max_attempts" ]; then
      if ! ssh_cmd "true" >/dev/null 2>&1; then
        if ! SSH_TIMEOUT_SEC="${SYNC_RECONNECT_TIMEOUT_SEC:-45}" wait_for_ssh; then
          warn "Instance indisponible pendant le repli tar/SSH de ${remote_src}"
          return 1
        fi
      fi
      sleep "${SYNC_RETRY_DELAY_SEC:-3}"
    fi
  done
  warn "Rapatriement distant incomplet pour ${remote_src}"
  return 1
}

push_code() {
  log "Synchronisation aller Hote -> Vast.ai (projet=${PROJECT_DIR}, symlinks preserves)"
  local remote_dir="${REMOTE_WORKDIR:-/workspace}"
  local docs_dst="${remote_dir}/docs"
  if [ "$IS_EXTERNAL_PROJECT" -eq 1 ]; then
    docs_dst="${remote_dir}/.factory-docs"
    ssh_cmd "mkdir -p '$remote_dir' '$remote_dir/docs' '$remote_dir/.factory-scripts' '$remote_dir/.factory-docs'"
  else
    ssh_cmd "mkdir -p '$remote_dir' '$remote_dir/docs'"
  fi

  local dir
  for dir in frontend backend harvester packages infra database e2e examples containers bootstrap control-plane templates mcp-server fossbilling deploy docs scripts tests fixtures config; do
    if [ "$IS_EXTERNAL_PROJECT" -eq 1 ] && [ "$dir" = "scripts" ]; then
      if [[ -d "$PROJECT_DIR/scripts" ]]; then
      sync_dir_push "$PROJECT_DIR/scripts" "${remote_dir}/scripts" || return 1
      fi
      continue
    fi
    if [[ -d "$PROJECT_DIR/$dir" ]]; then
      sync_dir_push "$PROJECT_DIR/${dir}" "${remote_dir}/${dir}" || return 1
    fi
  done

  if [ "$IS_EXTERNAL_PROJECT" -eq 1 ]; then
    sync_dir_push "$FACTORY_DIR/scripts" "${remote_dir}/.factory-scripts" || return 1
  fi

  local file
  for file in compose.yaml compose.prod.yaml compose.test.yaml package.json package-lock.json tsconfig.json pyproject.toml .env.example README.md CONTRIBUTING.md SECURITY.md LICENSE; do
    if [[ -f "$PROJECT_DIR/$file" ]]; then
      sync_file_push "$PROJECT_DIR/$file" "${remote_dir}/${file}" || return 1
    fi
  done

  # Mono-flux : un seul rsync pour tout docs/ (evite des dizaines de handshakes SSH).
  if [[ -d "$FACTORY_DIR/docs" ]]; then
    sync_dir_push "$FACTORY_DIR/docs" "$docs_dst" || return 1
  fi

  if [[ ! -f "$FACTORY_DIR/docs/03_CULTURE_COPIER_ET_FAIRE_MIEUX.md" ]] && [[ ! -f "$FACTORY_DIR/docs/CULTURE_COPIER_ET_FAIRE_MIEUX.md" ]]; then
    if [[ -f "$FACTORY_DIR/../culture_et_protocole_copier_et_faire_mieux.md" ]]; then
      sync_file_push "$FACTORY_DIR/../culture_et_protocole_copier_et_faire_mieux.md" "${docs_dst}/03_CULTURE_COPIER_ET_FAIRE_MIEUX.md" || return 1
    elif [[ -f "$FACTORY_DIR/culture_et_protocole_copier_et_faire_mieux.md" ]]; then
      sync_file_push "$FACTORY_DIR/culture_et_protocole_copier_et_faire_mieux.md" "${docs_dst}/03_CULTURE_COPIER_ET_FAIRE_MIEUX.md" || return 1
    fi
  fi

  if [[ -f "$FACTORY_DIR/logs/gpu_memory.json" ]]; then
    ssh_cmd "mkdir -p '${remote_dir}/logs'" || true
    sync_file_push "$FACTORY_DIR/logs/gpu_memory.json" "${remote_dir}/logs/gpu_memory.json" || true
  fi
  for feedback_file in qa_defects_latest.json qa_feedback.md localhost_qa.json; do
    if [[ -f "$FACTORY_DIR/logs/$feedback_file" ]]; then
      ssh_cmd "mkdir -p '${remote_dir}/logs'" || true
      sync_file_push "$FACTORY_DIR/logs/$feedback_file" "${remote_dir}/logs/$feedback_file" || true
    fi
  done

  if [ "$IS_EXTERNAL_PROJECT" -eq 1 ]; then
    local merged_mock="$FACTORY_DIR/logs/.vast_remote_app.env"
    python3 - "$FACTORY_DIR/.env.mock" "$merged_mock" "$remote_dir" <<'PY'
import sys
from pathlib import Path
base = Path(sys.argv[1]).read_text(encoding="utf-8") if Path(sys.argv[1]).exists() else ""
remote_dir = sys.argv[3]
extra = (
    f"\nCMS_MEDIA_DIR={remote_dir}/data/media\n"
    "CMS_STORAGE_DRIVER=local\n"
    "EMBEDDING_PROVIDER=mock\n"
    "ENABLED_PLUGINS=forms\n"
    "CMS_BOOTSTRAP_ADMIN_TOKEN=rsk_ai_mock_gpu_bootstrap_token\n"
)
Path(sys.argv[2]).write_text(base.rstrip() + extra, encoding="utf-8")
PY
    sync_file_push "$merged_mock" "${remote_dir}/.env"
  else
    sync_file_push "$FACTORY_DIR/.env.mock" "${remote_dir}/.env"
  fi

  # Snapshot Git distant (sans secrets) : rend possibles worktrees sprint/verified et
  # le rapatriement par `git bundle`. Aucun historique local ni secret n'est envoye.
  ssh_cmd "cd '${remote_dir}' && if command -v git >/dev/null 2>&1; then git init -q 2>/dev/null || true; git config user.name ai-hybrid-factory; git config user.email factory@localhost; printf '\n__pycache__/\n*.pyc\nnode_modules/\nlogs/\noutput/\n.factory_artifacts/\nappendonlydir/\ndump.rdb\n.env\n.vast_remote_env\n.vast_remote_app.env\n' >> .gitignore; git rm -r --cached --ignore-unmatch '*__pycache__*' '*.pyc' 'appendonlydir' 'dump.rdb' >/dev/null 2>&1 || true; git -c advice.addIgnoredFile=false add -A; git commit -q -m 'factory sync snapshot' || true; fi" >/dev/null 2>&1 || true
  return 0
}

checkpoint_pull_loop() {
  local interval="${GPU_CHECKPOINT_INTERVAL_SEC:-60}"
  if [ "$interval" -le 0 ] 2>/dev/null; then
    return 0
  fi
  local remote_dir="${REMOTE_WORKDIR:-/workspace}"
  local ckpt_dir="$FACTORY_DIR/logs/checkpoint_mirror"
  local local_ollama_dir="$FACTORY_DIR/logs/ollama"
  mkdir -p "$ckpt_dir"
  mkdir -p "$local_ollama_dir"
  while true; do
    sleep "$interval"
    if ! python3 "$SCRIPT_DIR/check_vast_account_floor.py" \
        --min-balance "${VAST_ACCOUNT_MIN_BALANCE_USD:-10}" \
        --reserve "${VAST_TRANSFER_RESERVE_USD:-0.60}" \
        --hourly-rate "${VAST_MAX_DPH:-0.25}" \
        --minutes "${VAST_ACCOUNT_MONITOR_MINUTES:-2}" \
        >>"$FACTORY_DIR/logs/account_credit_guard.log" 2>&1; then
      printf '[%s] credit guard stopped cycle; requesting instance destruction\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >>"$FACTORY_DIR/logs/account_credit_guard.log"
      : > "$ACCOUNT_MONITOR_STOP_FILE"
      vastai destroy instance "${INSTANCE_ID:-}" -y >/dev/null 2>&1 || true
      return 1
    fi
    if command -v rsync >/dev/null 2>&1; then
      local rsh
      rsh="$(ssh_rsh_str)"
      rsync -az -e "$rsh" "${SSH_HOST}:${remote_dir}/logs/gpu_memory.json" "${SSH_HOST}:${remote_dir}/logs/qa_feedback.md" "${SSH_HOST}:${remote_dir}/logs/gpu_dev_loop.log" "$ckpt_dir/" >/dev/null 2>&1 || true
      rsync -az -e "$rsh" "${SSH_HOST}:${remote_dir}/docs/openapi.json" "$ckpt_dir/" >/dev/null 2>&1 || true
    else
      scp -P "$GPU_PORT" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -q "${SSH_HOST}:${remote_dir}/logs/gpu_memory.json" "$ckpt_dir/" >/dev/null 2>&1 || true
      scp -P "$GPU_PORT" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -q "${SSH_HOST}:${remote_dir}/docs/openapi.json" "$ckpt_dir/" >/dev/null 2>&1 || true
    fi
    local remote_dir_quoted
    printf -v remote_dir_quoted '%q' "$remote_dir"
    ssh_cmd "diag_dir=${remote_dir_quoted}/logs/ollama; mkdir -p \"\$diag_dir\"; for name in ollama.log ollama-watchdog.log ollama_probe.log ollama_install.log; do if [ -f \"/tmp/\$name\" ]; then tail -n 200 \"/tmp/\$name\" > \"\$diag_dir/\.\$name.tmp\" && mv \"\$diag_dir/\.\$name.tmp\" \"\$diag_dir/\$name\" && chmod 600 \"\$diag_dir/\$name\"; fi; done" >/dev/null 2>&1 || true
    if command -v rsync >/dev/null 2>&1; then
      rsync -az -e "$(ssh_rsh_str)" "${SSH_HOST}:${remote_dir}/logs/ollama/" "$local_ollama_dir/" >/dev/null 2>&1 || true
    else
      scp -P "$GPU_PORT" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -r -q "${SSH_HOST}:${remote_dir}/logs/ollama/." "$local_ollama_dir/" >/dev/null 2>&1 || true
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
  local docs_dir="${remote_dir}/docs"
  if [ "${IS_EXTERNAL_PROJECT:-0}" -eq 1 ]; then
    docs_dir="${remote_dir}/.factory-docs"
  fi
  python3 - "$out_file" "$remote_dir" "$model" "$timeout_gpu" "$docs_dir" <<'PY'
import os, shlex, sys
from pathlib import Path

out_path, remote_dir, model, timeout_gpu, docs_dir = sys.argv[1:6]
pairs = {
    "WORKDIR": remote_dir,
    "FACTORY_DOCS_DIR": docs_dir,
    "TASK_MODE": os.environ.get("TASK_MODE", "code"),
    "CYCLE_TIMEOUT_GPU": timeout_gpu,
    "CYCLE_DURATION_MIN": os.environ.get("CYCLE_DURATION_MIN", "30"),
    "CYCLE_GPU_MARGIN_MIN": os.environ.get("CYCLE_GPU_MARGIN_MIN", "4"),
    "AUTONOMOUS_MAX_HOURS": os.environ.get("AUTONOMOUS_MAX_HOURS", "72"),
    "GPU_QUERY": os.environ.get("GPU_QUERY", "RTX_3090"),
    "INFERENCE_ENGINE": os.environ.get("INFERENCE_ENGINE", "ollama"),
    "INFERENCE_ENGINE_FALLBACK": os.environ.get("INFERENCE_ENGINE_FALLBACK", "true"),
    "OLLAMA_MODEL": model,
    "MODEL_NAME": model,
    "OLLAMA_API_URL": os.environ.get("OLLAMA_API_URL", "http://127.0.0.1:11434"),
    "LOCAL_LLM_STYLE": os.environ.get("LOCAL_LLM_STYLE", "auto"),
    "VLLM_MODEL": os.environ.get("VLLM_MODEL", "Qwen/Qwen3-Coder-30B-A3B-Instruct-FP8"),
    "VLLM_API_URL": os.environ.get("VLLM_API_URL", "http://127.0.0.1:8000"),
    "VLLM_MAX_MODEL_LEN": os.environ.get("VLLM_MAX_MODEL_LEN", "32768"),
    "VLLM_MAX_NUM_SEQS": os.environ.get("VLLM_MAX_NUM_SEQS", "4"),
    "VLLM_ENABLE_NGRAM_SPEC": os.environ.get("VLLM_ENABLE_NGRAM_SPEC", "true"),
    "VLLM_NGRAM_PROMPT_LOOKUP_MAX": os.environ.get("VLLM_NGRAM_PROMPT_LOOKUP_MAX", "4"),
    "VLLM_NGRAM_NUM_SPECULATIVE_TOKENS": os.environ.get("VLLM_NGRAM_NUM_SPECULATIVE_TOKENS", "5"),
    "OLLAMA_FLASH_ATTENTION": os.environ.get("OLLAMA_FLASH_ATTENTION", "1"),
    "FULL_REWRITE_MAX_LINES": os.environ.get("FULL_REWRITE_MAX_LINES", "150"),
    "SHARED_DB_REQUIRED_EXPORTS": os.environ.get("SHARED_DB_REQUIRED_EXPORTS", ""),
    "GPU_GIT_WORKTREES": os.environ.get("GPU_GIT_WORKTREES", "auto"),
    "GPU_GIT_WORKTREE_ISOLATION": os.environ.get("GPU_GIT_WORKTREE_ISOLATION", "auto"),
    "OLLAMA_FALLBACK_MODELS": os.environ.get("OLLAMA_FALLBACK_MODELS", ""),
    "OLLAMA_NUM_CTX": os.environ.get("OLLAMA_NUM_CTX", "16384"),
    "OLLAMA_TEMPERATURE": os.environ.get("OLLAMA_TEMPERATURE", "0.1"),
    "OLLAMA_KV_CACHE_TYPE": os.environ.get("OLLAMA_KV_CACHE_TYPE", "q8_0"),
    "OLLAMA_KEEP_ALIVE": os.environ.get("OLLAMA_KEEP_ALIVE", "60m"),
    "OLLAMA_NUM_PARALLEL": os.environ.get("OLLAMA_NUM_PARALLEL", "1"),
    "MAX_LOOP_ITER": os.environ.get("MAX_LOOP_ITER", "12"),
    "GPU_LLM_TIMEOUT_SEC": os.environ.get("GPU_LLM_TIMEOUT_SEC", "180"),
    "GPU_API_RECOVERY_TIMEOUT_SEC": os.environ.get("GPU_API_RECOVERY_TIMEOUT_SEC", "30"),
    "GPU_COMMAND_TIMEOUT_SEC": os.environ.get("GPU_COMMAND_TIMEOUT_SEC", "90"),
    "GPU_BUILD_TIMEOUT_SEC": os.environ.get("GPU_BUILD_TIMEOUT_SEC", "240"),
    "GPU_CONTEXT_MAX_CHARS": os.environ.get("GPU_CONTEXT_MAX_CHARS", "48000"),
    "GPU_MAX_OUTPUT_TOKENS": os.environ.get("GPU_MAX_OUTPUT_TOKENS", "12000"),
    "GPU_PREFIX_MAX_CHARS": os.environ.get("GPU_PREFIX_MAX_CHARS", "16000"),
    "GPU_CONDENSER_KEEP_SPRINTS": os.environ.get("GPU_CONDENSER_KEEP_SPRINTS", "6"),
    "GPU_PROTECT_TESTS": os.environ.get("GPU_PROTECT_TESTS", "true"),
    "GPU_ALLOW_NEW_TESTS": os.environ.get("GPU_ALLOW_NEW_TESTS", "true"),
    "GPU_ALLOW_SCHEMA_EDIT": os.environ.get("GPU_ALLOW_SCHEMA_EDIT", "false"),
    "GPU_MULTIAGENT_ENABLED": os.environ.get("GPU_MULTIAGENT_ENABLED", "true"),
    "GPU_WORKERS": os.environ.get("GPU_WORKERS", "1"),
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
    "OLLAMA_INSTALL_TIMEOUT_SEC": os.environ.get("OLLAMA_INSTALL_TIMEOUT_SEC", "600"),
    "OLLAMA_PULL_TIMEOUT_SEC": os.environ.get("OLLAMA_PULL_TIMEOUT_SEC", "720"),
    "APT_UPDATE_TIMEOUT_SEC": os.environ.get("APT_UPDATE_TIMEOUT_SEC", "240"),
    "APT_INSTALL_TIMEOUT_SEC": os.environ.get("APT_INSTALL_TIMEOUT_SEC", "600"),
    "NODE_SETUP_TIMEOUT_SEC": os.environ.get("NODE_SETUP_TIMEOUT_SEC", "180"),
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
  local model="${OLLAMA_MODEL:-qwen3-coder:30b}"
  local timeout_gpu="${CYCLE_TIMEOUT_GPU:-26m}"
  local wall_timeout="${GPU_TASK_WALL_TIMEOUT:-35m}"
  local remote_dir="${REMOTE_WORKDIR:-/workspace}"
  local local_remote_env="$FACTORY_DIR/logs/.vast_remote_env"
  local task_log="$FACTORY_DIR/logs/gpu_task_session.log"
  local remote_status=0
  local wall_deadline_epoch wall_timeout_sec
  : > "$task_log"
  if [ -z "${GPU_TASK_WALL_TIMEOUT:-}" ]; then
    if ! wall_timeout="$(remote_task_wall_timeout)"; then
      warn "Budget de cycle epuise avant le demarrage des workers GPU"
      printf '[supervisor] ERREUR: budget de cycle epuise avant les workers\n' >>"$task_log"
      return 143
    fi
  fi
  wall_timeout_sec="$(python3 - "$wall_timeout" <<'PY'
import re, sys
match = re.fullmatch(r"(\d+)([smh]?)", sys.argv[1].strip().lower())
if not match:
    raise SystemExit(2)
value = int(match.group(1))
factor = {"": 1, "s": 1, "m": 60, "h": 3600}[match.group(2)]
print(value * factor)
PY
  )" || {
    warn "Duree murale illisible pour borner les workers GPU: $wall_timeout"
    return 1
  }
  wall_deadline_epoch=$(( $(date +%s) + wall_timeout_sec ))
  log "Execution GPU (mode=$TASK_MODE, workers=${timeout_gpu}, preparation incluse=${wall_timeout}, modele=${model})"

  if [ "$TASK_MODE" = "media" ]; then
    media_pull_loop &
    MEDIA_SYNC_PID=$!
  elif [ "${GPU_CHECKPOINT_INTERVAL_SEC:-60}" -gt 0 ] 2>/dev/null; then
    checkpoint_pull_loop &
    CKPT_SYNC_PID=$!
  fi

  write_remote_env_file "$local_remote_env" "$remote_dir" "$model" "$timeout_gpu"
  sync_file_push "$local_remote_env" "${remote_dir}/.vast_remote_env"

  local remote_runner="${remote_dir}/scripts/run_gpu_task.sh"
  if [ "${IS_EXTERNAL_PROJECT:-0}" -eq 1 ]; then
    remote_runner="${remote_dir}/.factory-scripts/run_gpu_task.sh"
  fi

  # Le delai externe couvre la preparation froide; timeout_gpu reste reserve aux workers.
  # Un runtime absent ne doit pas consommer le budget entier avant le premier sprint.
  if ssh_cmd "cd '${remote_dir}' && GPU_TASK_WALL_DEADLINE_EPOCH='${wall_deadline_epoch}' timeout --preserve-status --kill-after=30s '${wall_timeout}' bash '${remote_runner}'" 2>&1 | tee -a "$task_log"; then
    log "Tache GPU terminee normalement"
  else
    remote_status=$?
    case "$remote_status" in
      124) warn "Delai des workers depasse (${timeout_gpu}); rapatriement des resultats partiels" ;;
      143|137)
        if grep -Eqi 'API LLM indisponible|Connection refused|Arret anticipe' "$task_log"; then
          warn "API Ollama indisponible pendant le cycle; rapatriement des resultats partiels"
        else
          warn "Enveloppe totale de preparation et execution depassee (${wall_timeout}); rapatriement des resultats partiels"
        fi
        ;;
      255)
        if grep -Eqi 'API LLM indisponible|Connection refused|Arret anticipe' "$task_log"; then
          warn "API Ollama devenue indisponible; SSH interrompu pendant le rapatriement des resultats partiels"
        else
          warn "Connexion SSH interrompue pendant la tache GPU; rapatriement des resultats partiels"
        fi
        ;;
      1)
        if grep -Eqi 'Marge temporelle atteinte|Fenetre worker insuffisante' "$task_log"; then
          warn "Budget GPU atteint proprement avant l'enveloppe globale; rapatriement des sprints verifies"
        elif grep -Eqi 'ERREUR: installation Ollama|Reparation Ollama echouee|Telechargement de l.installateur Ollama echoue|telechargement/runtime bloque|ERREUR.*(asset Ollama|ollama.com/download)|curl.*timed out' "$task_log"; then
          warn "Runtime Ollama impossible a installer depuis cet hote (acces de telechargement bloque); l'offre sera ecartee"
        else
          warn "Preparation GPU en echec (code 1); consulter $task_log pour le diagnostic detaille"
        fi
        ;;
      *) warn "Tache GPU terminee avec le code ${remote_status}; rapatriement des resultats partiels" ;;
    esac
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
  return "$remote_status"
}

snapshot_pre_pull_tests() {
  local target_root="${PROJECT_DIR:-$FACTORY_DIR}"
  local snap_dir="$FACTORY_DIR/logs/.pre_pull_tests"
  local manifest="$FACTORY_DIR/logs/.pre_pull_tests.sha256"
  rm -rf "$snap_dir" "$manifest"
  mkdir -p "$snap_dir"
  python3 - "$target_root" "$snap_dir" "$manifest" <<'PY'
import hashlib, shutil, sys
from pathlib import Path

root, snap, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
test_roots = [
    root / "tests" / "unit",
    root / "backend" / "tests",
    root / "harvester" / "tests",
    root / "frontend" / "tests",
]
pkgs = root / "packages"
if pkgs.is_dir():
    for pkg in sorted(pkgs.iterdir()):
        if (pkg / "tests").is_dir():
            test_roots.append(pkg / "tests")

lines = []
for tdir in test_roots:
    if not tdir.is_dir():
        continue
    for p in sorted(tdir.rglob("*")):
        if p.is_file() and p.name != ".gitkeep":
            rel = p.relative_to(root)
            dst = snap / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            lines.append(f"{digest} {rel.as_posix()}")
out.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
PY
  return 0
}

verify_no_test_tamper() {
  if [ "${AUTO_ROLLBACK_ON_TAMPER:-true}" != "true" ]; then
    return 0
  fi
  local target_root="${PROJECT_DIR:-$FACTORY_DIR}"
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
    cur_file="$target_root/$rel"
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

pull_back_bundle() {
  local remote_dir="${REMOTE_WORKDIR:-/workspace}"
  if ! git -C "$PROJECT_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    return 0
  fi
  if ! ssh_cmd "cd '$remote_dir' && git rev-parse --is-inside-work-tree >/dev/null 2>&1"; then
    return 0
  fi
  local cycle_num bundle_remote bundle_local
  cycle_num="$(current_cycle "$CYCLE_FILE")"
  bundle_remote="/tmp/cycle_out_${cycle_num}.bundle"
  bundle_local="$FACTORY_DIR/logs/cycle_out_${cycle_num}.bundle"
  if ! ssh_cmd "cd '$remote_dir' && git for-each-ref --format='%(refname)' refs/heads/sprint refs/tags/verified | grep -q ."; then
    log "Aucun commit sprint/verified a rapatrier (cycle $cycle_num)"
    return 0
  fi
  if ! ssh_cmd "cd '$remote_dir' && git bundle create '$bundle_remote' --branches='sprint/*' --tags='verified/*'"; then
    warn "Aucune branche sprint/verified a rapatrier via bundle (cycle $cycle_num)"
    return 0
  fi
  if ! scp -P "$GPU_PORT" "${SSH_BASE_OPTS[@]}" -q "${SSH_HOST}:${bundle_remote}" "$bundle_local"; then
    warn "Rapatriement du bundle Git echoue (cycle $cycle_num)"
    return 0
  fi
  git -C "$PROJECT_DIR" fetch "$bundle_local" "refs/heads/sprint/*:refs/remotes/gpu/sprint/*" --tags >/dev/null 2>&1 || true
  local first_ref
  first_ref="$(git -C "$PROJECT_DIR" for-each-ref --format='%(refname)' 'refs/remotes/gpu/sprint/*' | sort | tail -n 1 || true)"
  if [ -n "$first_ref" ]; then
    git -C "$PROJECT_DIR" branch -f "gpu/cycle-${cycle_num}" "$first_ref" >/dev/null 2>&1 || true
    log "Rapatriement Git bundle OK : branche locale gpu/cycle-${cycle_num} (aucun ecrasement de travail)"
  fi
  return 0
}

pull_back_logs() {
  local remote_dir="${REMOTE_WORKDIR:-/workspace}"
  if command -v rsync >/dev/null 2>&1; then
    rsync -az -e "$(ssh_rsh_str)" "${SSH_HOST}:${remote_dir}/logs/" "$FACTORY_DIR/logs/" || true
  else
    ssh_cmd "tar -C '${remote_dir}/logs' -cf - ." | tar -C "$FACTORY_DIR/logs" -xf - || true
  fi
  return 0
}

pull_back() {
  log "Rapatriement cible Vast.ai -> Hote (${PROJECT_DIR}) et verification des symlinks"
  local remote_dir="${REMOTE_WORKDIR:-/workspace}"
  snapshot_pre_pull_tests
  pull_back_bundle

  local dirs=(frontend backend harvester packages infra database e2e examples docs containers bootstrap control-plane templates mcp-server fossbilling deploy tests)
  if [ "${IS_EXTERNAL_PROJECT:-0}" -eq 0 ] || [ "${GPU_ALLOW_SCRIPTS_EDIT:-false}" = "true" ]; then
    dirs+=(scripts)
  fi

  local dir
  for dir in "${dirs[@]}"; do
    if [[ -d "$PROJECT_DIR/$dir" ]]; then
      if ! sync_dir_pull "${remote_dir}/${dir}" "$PROJECT_DIR/${dir}"; then
        record_vast_failure "pull_back" "rapatriement distant incomplet: ${dir}"
        warn "Cycle invalide : le dossier ${dir} n'a pas ete rapatrie; QA et checkpoint bloques"
        return 1
      fi
    fi
  done

  pull_back_logs

  if [[ -d "$PROJECT_DIR/harvester" ]] && [[ -d "$PROJECT_DIR/backend/src/db" ]]; then
    ensure_symlink_or_copy "../backend/src/db" "$PROJECT_DIR/harvester/shared-db" "$PROJECT_DIR/backend/src/db"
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
      record_instance_billed "${INSTANCE_ID:-}" "$elapsed"
    fi
    CYCLE_START_EPOCH="$now_ep"
  fi
  return 0
}

instance_is_active() {
  local instance_id="${1:-}" raw
  [ -n "$instance_id" ] || return 2
  raw="$(vastai show instances --raw 2>/dev/null || true)"
  [ -n "$raw" ] || return 2
  python3 - "$raw" "$instance_id" <<'PY'
import json, sys
try:
    data = json.loads(sys.argv[1])
except Exception:
    sys.exit(2)
if isinstance(data, dict):
    if isinstance(data.get("instances"), list):
        items = data["instances"]
    elif "id" in data:
        items = [data]
    else:
        items = list(data.values())
elif isinstance(data, list):
    items = data
else:
    sys.exit(2)
for item in items:
    if not isinstance(item, dict) or str(item.get("id", "")) != sys.argv[2]:
        continue
    status = str(item.get("actual_status") or item.get("cur_state") or item.get("status") or "").lower()
    if status in {"exited", "offline", "stopped", "terminated", "destroyed", "failed", "cancelled", "canceled"}:
        sys.exit(1)
    sys.exit(0)
sys.exit(1)
PY
}

destroy_instance() {
  local instance_id="${INSTANCE_ID:-}" attempt state confirmed=0
  local verify_attempts="${VAST_DESTROY_VERIFY_ATTEMPTS:-3}"
  local verify_interval="${VAST_DESTROY_VERIFY_INTERVAL_SEC:-2}"
  [ -n "$instance_id" ] || return 0
  [[ "$verify_attempts" =~ ^[1-9][0-9]*$ ]] || verify_attempts=3
  [[ "$verify_interval" =~ ^[0-9]+([.][0-9]+)?$ ]] || verify_interval=2
  flush_instance_cost
  reconcile_instance_cost
  record_vast_cycle_event destroy_requested
  log "Destruction immediate de l'instance Vast.ai $instance_id"
  for ((attempt = 1; attempt <= verify_attempts; attempt++)); do
    vastai destroy instance "$instance_id" -y >/dev/null 2>&1 \
      || vastai destroy instance "$instance_id" --force >/dev/null 2>&1 \
      || vastai destroy instance "$instance_id" </dev/null >/dev/null 2>&1 \
      || true
    state=0
    instance_is_active "$instance_id" || state=$?
    if [ "$state" -eq 1 ]; then
      confirmed=1
      break
    fi
    record_vast_cycle_event destroy_unconfirmed
    if [ "$attempt" -lt "$verify_attempts" ]; then
      sleep "$verify_interval"
    fi
  done
  if [ "$confirmed" -ne 1 ]; then
    record_vast_failure destroy "instance=$instance_id toujours active ou statut Vast.ai inconnu apres $verify_attempts controles"
    warn "Vast.ai n'a pas confirme la destruction de $instance_id; identifiant conserve et aucune nouvelle location autorisee"
    return 1
  fi
  flush_instance_cost
  record_vast_cycle_event destroy_confirmed
  CYCLE_START_EPOCH=0
  CYCLE_BUDGET_START_EPOCH=0
  WARM_CYCLE_USED=0
  if [ "${GPU_PIN_INSTANCE:-false}" = "true" ] && [ -s "$PINNED_INST_FILE" ] \
      && [ "$(tr -d '[:space:]' < "$PINNED_INST_FILE")" = "$instance_id" ]; then
    rm -f "$PINNED_INST_FILE"
  fi
  INSTANCE_ID=""
  INSTANCE_IMAGE=""
  rm -f "$ACTIVE_INST_FILE" "$WARM_META_FILE"
  return 0
}

rotate_history() {
  local max_hist="${LOG_MAX_HISTORY:-50}"
  python3 - "$HISTORY_DIR" "$FACTORY_DIR/logs" "$max_hist" <<'PY'
import sys
from pathlib import Path
hist_dir, logs_dir, keep = Path(sys.argv[1]), Path(sys.argv[2]), max(1, int(sys.argv[3]))
targets = [
    (hist_dir, "cycle_*.md", keep),
    (hist_dir, "cycle_*.integration.log", keep),
    (hist_dir, "cycle_*.vast.log", keep),
    (hist_dir, "cycle_*.gpu.log", keep),
    (hist_dir, "cycle_*.preflight.log", keep),
    (hist_dir, "cycle_*.failure.log", keep),
    (logs_dir, "worker_error_*.json", keep),
    (logs_dir, "worker_error_*.log", keep),
    (logs_dir, "worker_plan_*.json", keep),
    (logs_dir / "bad_json", "*.raw.txt", keep),
]
for base, pattern, limit in targets:
    if not base.is_dir():
        continue
    files = sorted(base.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in files[limit:]:
        old.unlink(missing_ok=True)
ollama_dirs = sorted(hist_dir.glob("cycle_*.ollama"), key=lambda p: p.stat().st_mtime, reverse=True)
for old in ollama_dirs[keep:]:
    import shutil
    shutil.rmtree(old, ignore_errors=True)
PY
  return 0
}

archive_vast_cycle_logs() {
  local cycle_num prefix
  cycle_num="$(current_cycle "$CYCLE_FILE")"
  printf -v prefix '%s/cycle_%04d' "$HISTORY_DIR" "$cycle_num"
  [ ! -f "$FACTORY_DIR/logs/gpu_task_session.log" ] || cp "$FACTORY_DIR/logs/gpu_task_session.log" "${prefix}.gpu.log" || warn "Journal GPU non archive pour le cycle $cycle_num"
  [ ! -f "$FACTORY_DIR/logs/vast_preflight_last.log" ] || cp "$FACTORY_DIR/logs/vast_preflight_last.log" "${prefix}.preflight.log" || warn "Journal de preflight non archive pour le cycle $cycle_num"
  [ ! -f "$VAST_FAILURE_FILE" ] || cp "$VAST_FAILURE_FILE" "${prefix}.failure.log" || warn "Cause Vast.ai non archivee pour le cycle $cycle_num"
  if [ -d "$FACTORY_DIR/logs/ollama" ]; then
    rm -rf "${prefix}.ollama"
    cp -a "$FACTORY_DIR/logs/ollama" "${prefix}.ollama" || warn "Diagnostics Ollama non archives pour le cycle $cycle_num"
  fi
}

classify_gpu_failure() {
  local gpu_status="${1:-0}"
  local task_log="${2:-$FACTORY_DIR/logs/gpu_task_session.log}"
  local preflight_log="$FACTORY_DIR/logs/vast_preflight_last.log"
  case "$gpu_status" in
    124) printf '%s' "budget des workers depasse; consulter les erreurs de worker et le journal du GPU" ;;
    143|137)
      if grep -Eqi 'API LLM indisponible|Connection refused|Arret anticipe' "$task_log" 2>/dev/null; then
        printf '%s' "API Ollama devenue indisponible pendant le cycle; l'enveloppe totale a ensuite arrete les workers"
      else
        printf '%s' "enveloppe totale de preparation et execution depassee"
      fi
      ;;
    255)
      if grep -Eqi 'API LLM indisponible|Connection refused|Arret anticipe' "$task_log" 2>/dev/null; then
        printf '%s' "API Ollama devenue indisponible avant interruption SSH; consulter les diagnostics Ollama checkpointes"
      else
        printf '%s' "connexion SSH interrompue; resultats distants potentiellement incomplets"
      fi
      ;;
    1)
      if grep -Eqi 'Marge temporelle atteinte|Fenetre worker insuffisante' "$task_log" 2>/dev/null; then
        printf '%s' "fenetre workers arretee proprement avant l'echeance globale; resultats verifies conserves"
      elif grep -Eqi 'ERREUR: installation Ollama|Reparation Ollama echouee|Telechargement de l.installateur Ollama echoue|ERREUR: telechargement du modele|telechargement/runtime bloque|FAIL stage=ollama_|FAIL stage=model_manifest' "$task_log" "$preflight_log" 2>/dev/null; then
        printf '%s' "acces aux assets GitHub/ollama.com ou au registre du modele impossible depuis cette offre; image Ollama preinstallee a privilegier"
      elif grep -Eqi 'ERREUR: installation des outils natifs|apt-get update a echoue|Unable to locate package|Failed to fetch .*\[IP:' "$task_log" 2>/dev/null; then
        printf '%s' "preparation APT impossible; verifier les depots de l'hote et choisir une autre offre"
      elif grep -Eqi 'github\.com.{0,200}(could not|unable|failed|failure|refused|timed out|timeout|resolve|reset|error)' "$task_log" 2>/dev/null; then
        printf '%s' "acces reseau GitHub impossible depuis cette offre; l'offre doit etre ecartee"
      elif [ -s "$VAST_FAILURE_FILE" ]; then
        sed -n '1p' "$VAST_FAILURE_FILE"
      else
        printf '%s' "echec de preparation; consulter logs/gpu_task_session.log"
      fi
      ;;
    *) printf '%s' "echec GPU non classe (code $gpu_status)" ;;
  esac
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
  local gpu_status="${1:-0}"
  local status="OK"
  local stack_started=0
  local cycle_num
  cycle_num="$(current_cycle "$CYCLE_FILE")"
  local integration_log
  printf -v integration_log '%s/cycle_%04d.integration.log' "$HISTORY_DIR" "$cycle_num"
  : > "$integration_log"
  local vast_cycle_log
  printf -v vast_cycle_log '%s/cycle_%04d.vast.log' "$HISTORY_DIR" "$cycle_num"
  local cycle_gpu_log cycle_preflight_log cycle_failure_log cycle_ollama_dir
  local gpu_failure_log="$FACTORY_DIR/logs/gpu_task_session.log"
  printf -v cycle_gpu_log '%s/cycle_%04d.gpu.log' "$HISTORY_DIR" "$cycle_num"
  printf -v cycle_preflight_log '%s/cycle_%04d.preflight.log' "$HISTORY_DIR" "$cycle_num"
  printf -v cycle_failure_log '%s/cycle_%04d.failure.log' "$HISTORY_DIR" "$cycle_num"
  printf -v cycle_ollama_dir '%s/cycle_%04d.ollama' "$HISTORY_DIR" "$cycle_num"
  [ ! -s "$cycle_gpu_log" ] || gpu_failure_log="$cycle_gpu_log"
  local vast_cycle_summary=""
  [ ! -s "$vast_cycle_log" ] || vast_cycle_summary="$(format_vast_cycle_summary "$vast_cycle_log")"
  local report_tmp
  report_tmp="$(mktemp "$FACTORY_DIR/logs/cycle_report.XXXXXX")"

  {
    echo "# Rapport de cycle $(date -u +%Y-%m-%dT%H:%M:%SZ) (cycle $cycle_num)"
    echo
    echo "- Projet cible : \`$PROJECT_DIR\` | Mode : \`$TASK_MODE\` | Modele GPU : \`${OLLAMA_MODEL:-qwen3-coder:30b}\` | Budget cumule : \`$(budget_spent) USD\`"
    echo "- Moteur inference : \`${INFERENCE_ENGINE:-ollama}\` | structured_output=json_schema | ngram_spec=${VLLM_ENABLE_NGRAM_SPEC:-false} | full_rewrite_max_lines=${FULL_REWRITE_MAX_LINES:-150}"
    echo "- Journal des commandes locales : logs/history/$(basename "$integration_log")"
    if [ -n "$vast_cycle_summary" ]; then
      echo "- Contexte Vast.ai : $vast_cycle_summary"
      echo "- Trace Vast.ai : logs/history/$(basename "$vast_cycle_log")"
    fi
    [ ! -s "$cycle_gpu_log" ] || echo "- Journal GPU : logs/history/$(basename "$cycle_gpu_log")"
    [ ! -s "$cycle_preflight_log" ] || echo "- Journal de préflight : logs/history/$(basename "$cycle_preflight_log")"
    [ ! -s "$cycle_failure_log" ] || echo "- Journal d'échec Vast.ai : logs/history/$(basename "$cycle_failure_log")"
    [ ! -d "$cycle_ollama_dir" ] || echo "- Diagnostics Ollama : logs/history/$(basename "$cycle_ollama_dir")/"
    if [ -s "$ACTIVE_INST_FILE" ] && [ "${KEEP_WARM_ON_EXIT:-0}" -ne 1 ]; then
      status="ECHEC"
      echo "- Instance Vast.ai toujours active ou statut de destruction inconnu : $(tr -d '[:space:]' < "$ACTIVE_INST_FILE"); identifiant conserve, aucune location suivante autorisee"
    fi
    if [ "$gpu_status" -ne 0 ]; then
      status="ECHEC"
      local gpu_failure_reason
      gpu_failure_reason="$(classify_gpu_failure "$gpu_status" "$gpu_failure_log")"
      echo "- Execution GPU distante : ECHEC (code ${gpu_status}; ${gpu_failure_reason}); toute modification worker non terminee reste non validee"
    else
      echo "- Execution GPU distante : OK"
    fi
    if [ -f "$FACTORY_DIR/logs/checkpoint_mirror/gpu_memory.json" ]; then
      python3 - "$FACTORY_DIR/logs/checkpoint_mirror/gpu_memory.json" <<'PY' || true
import json, sys
from pathlib import Path
try:
    m = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    t = m.get("token_usage") or {}
    print(f"- Debit/usage LLM : calls={t.get('calls', 0)} prompt_tokens={t.get('prompt_tokens', 0)} completion_tokens={t.get('completion_tokens', 0)} latency_ms={t.get('latency_ms', 0)}")
except Exception:
    pass
PY
    fi
    echo

    if [ -x "$PROJECT_DIR/stop.sh" ]; then
      (cd "$PROJECT_DIR" && ./stop.sh) >>"$integration_log" 2>&1 || true
    elif [ -f "$PROJECT_DIR/compose.yaml" ] && [ -f "$SCRIPT_DIR/compose-lib.sh" ]; then
      # shellcheck source=compose-lib.sh
      source "$SCRIPT_DIR/compose-lib.sh"
      COMPOSE_FILE="$PROJECT_DIR/compose.yaml" compose_down >>"$integration_log" 2>&1 || true
    fi

    if [ -x "$PROJECT_DIR/start.sh" ]; then
      if (cd "$PROJECT_DIR" && ./start.sh) >>"$integration_log" 2>&1; then
        stack_started=1
        echo "- Stack locale Podman rootless (./start.sh) : demarree"
      else
        status="ECHEC"
        echo "- Stack locale Podman rootless (./start.sh) : ECHEC du demarrage"
      fi
    elif [ -f "$PROJECT_DIR/compose.yaml" ] && [ -f "$SCRIPT_DIR/compose-lib.sh" ]; then
      # shellcheck source=compose-lib.sh
      source "$SCRIPT_DIR/compose-lib.sh"
      if COMPOSE_FILE="$PROJECT_DIR/compose.yaml" compose_up >>"$integration_log" 2>&1; then
        stack_started=1
        echo "- Stack locale Compose : demarree"
      else
        status="ECHEC"
        echo "- Stack locale Compose : ECHEC du demarrage"
      fi
    else
      echo "- Stack locale : aucune configuration compose.yaml/start.sh detectee"
    fi

    if [ -f "$PROJECT_DIR/.env" ]; then
      set -a
      # shellcheck disable=SC1091
      source "$PROJECT_DIR/.env"
      set +a
      echo "- Ports actifs recharges : API=${API_PORT:-3000}, HARVESTER=${HARVESTER_PORT:-3001}, DB=${DB_PORT:-5432}, REDIS=${REDIS_PORT:-6379}, WEB=${PORT:-8081}"
    fi
    echo

    if [ -f "$PROJECT_DIR/scripts/ci-local.sh" ]; then
      if (cd "$PROJECT_DIR" && env -u DATABASE_URL -u REDIS_URL bash scripts/ci-local.sh) >>"$integration_log" 2>&1; then
        echo "- Suite locale ci-local.sh : OK"
      else
        status="ECHEC"
        echo "- Suite locale ci-local.sh : ECHEC"
      fi
    fi

    if [ -f "$PROJECT_DIR/package.json" ] && grep -q '"test:integration"' "$PROJECT_DIR/package.json"; then
      local pg_user="${POSTGRES_USER:-postgres}"
      local pg_pass="${POSTGRES_PASSWORD:-postgres_password}"
      local pg_db="${POSTGRES_DB:-universal_db}"
      local host_db_url="postgres://${pg_user}:${pg_pass}@127.0.0.1:${DB_PORT:-5432}/${pg_db}"
      local host_redis_url="redis://127.0.0.1:${REDIS_PORT:-6379}"
      if (cd "$PROJECT_DIR" && DATABASE_URL="$host_db_url" REDIS_URL="$host_redis_url" npm run test:integration) >>"$integration_log" 2>&1; then
        echo "- Tests d'integration Node/TS (npm run test:integration) : OK"
      else
        status="ECHEC"
        echo "- Tests d'integration Node/TS (npm run test:integration) : ECHEC"
      fi
    elif [ -d "$PROJECT_DIR/tests/integration" ]; then
      local ts_tests=()
      while IFS= read -r tf; do
        if [ -n "$tf" ]; then
          ts_tests+=("$tf")
        fi
      done < <(find "$PROJECT_DIR/tests/integration" -type f \( -name '*.test.ts' -o -name '*.test.mts' -o -name '*.test.mjs' \) | sort)

      if [ "${#ts_tests[@]}" -gt 0 ] && command -v npx >/dev/null 2>&1; then
        if (cd "$PROJECT_DIR" && npx tsx --test "${ts_tests[@]}") >>"$integration_log" 2>&1; then
          echo "- Tests d'integration Node/TS (tsx --test) : OK"
        else
          status="ECHEC"
          echo "- Tests d'integration Node/TS (tsx --test) : ECHEC"
        fi
      fi
    fi

    if [ -d "$PROJECT_DIR/tests/integration" ]; then
      local py_tests=()
      while IFS= read -r pf; do
        if [ -n "$pf" ]; then
          py_tests+=("$pf")
        fi
      done < <(find "$PROJECT_DIR/tests/integration" -maxdepth 2 -name 'test_*.py' | sort)

      if [ "${#py_tests[@]}" -gt 0 ]; then
        if python3 -c 'import pytest' >/dev/null 2>&1; then
          if (cd "$PROJECT_DIR" && python3 -m pytest tests/integration -q) >>"$integration_log" 2>&1; then
            echo "- Tests d'integration Python (pytest) : OK"
          else
            status="ECHEC"
            echo "- Tests d'integration Python (pytest) : ECHEC"
          fi
        else
          if (cd "$PROJECT_DIR" && python3 -m unittest discover -s tests/integration -p 'test_*.py' -q) >>"$integration_log" 2>&1; then
            echo "- Tests d'integration Python (unittest) : OK"
          else
            status="ECHEC"
            echo "- Tests d'integration Python (unittest) : ECHEC"
          fi
        fi
      fi
    fi

    if [ -f "$SCRIPT_DIR/anonymize_fixtures.py" ]; then
      FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/anonymize_fixtures.py" --workdir "$PROJECT_DIR" >>"$integration_log" 2>&1
    fi

    if [ "${SKIP_QA_IN_INTEGRATION:-0}" != "1" ] && [ "$TASK_MODE" = "code" ] && [ "${BROWSEROS_ENABLED:-auto}" != "false" ] && [ -f "$SCRIPT_DIR/localhost_browseros_qa.sh" ]; then
      local vis_doc
      vis_doc="$(basename "$(resolve_doc_path "$FACTORY_DIR/docs" "VISUAL_DEFECTS_REPORT.md")")"
      if TARGET_PROJECT_DIR="$PROJECT_DIR" LOCALHOST_URL="http://localhost:${PORT:-8081}" bash "$SCRIPT_DIR/localhost_browseros_qa.sh" >>"$integration_log" 2>&1; then
        echo "- QA Localhost & BrowserOS : OK (voir docs/$vis_doc)"
      else
        status="ECHEC"
        echo "- QA Localhost & BrowserOS : ECHEC (voir docs/$vis_doc)"
      fi
    fi

    if [ "${CONTINUOUS_IMPROVEMENT_ENABLED:-true}" = "true" ] && [ -f "$SCRIPT_DIR/improvement_loop.py" ]; then
      local audit_doc
      audit_doc="$(basename "$(resolve_doc_path "$FACTORY_DIR/docs" "IMPROVEMENT_AUDIT.md")")"
      if FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/improvement_loop.py" --workdir "$PROJECT_DIR" --factory-dir "$FACTORY_DIR" --sync >>"$integration_log" 2>&1; then
        echo "- Boucle d'amelioration constante : synchronisee (docs/$audit_doc)"
      else
        echo "- Boucle d'amelioration constante : avertissement"
      fi
    fi

    if [ "${HOST_PLANNER_MODE:-auto}" != "off" ] && [ -f "$SCRIPT_DIR/neo_doc_planner.py" ]; then
      local sprint_doc
      sprint_doc="$(basename "$(resolve_doc_path "$FACTORY_DIR/docs" "NEXT_SPRINT.md")")"
      FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/neo_doc_planner.py" --workdir "$PROJECT_DIR" --factory-dir "$FACTORY_DIR" >>"$integration_log" 2>&1 || true
      echo "- Concepteur documentaire Gemini Neon (${NEO_REASONING_EFFORT:-high}) : $sprint_doc mis a jour"
    fi

    if [ "$stack_started" -eq 1 ] && [ "${STOP_LOCALHOST_AFTER_QA:-true}" = "true" ]; then
      if [ -x "$PROJECT_DIR/stop.sh" ]; then
        (cd "$PROJECT_DIR" && ./stop.sh) >/dev/null 2>&1 || true
      elif [ -f "$SCRIPT_DIR/compose-lib.sh" ]; then
        # shellcheck source=compose-lib.sh
        source "$SCRIPT_DIR/compose-lib.sh"
        COMPOSE_FILE="$PROJECT_DIR/compose.yaml" compose_down >/dev/null 2>&1 || true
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

detect_ui_changes() {
  if ! git -C "$PROJECT_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    return 1
  fi
  git -C "$PROJECT_DIR" status --porcelain 2>/dev/null | awk '{print $2}' | grep -Eq '^(frontend/|backend/src/routes/|backend/src/app\.ts)'
}

run_incremental_qa() {
  if [ "$TASK_MODE" != "code" ] || [ "${BROWSEROS_ENABLED:-auto}" = "false" ] || [ ! -f "$SCRIPT_DIR/localhost_browseros_qa.sh" ]; then
    return 0
  fi
  if ! detect_ui_changes; then
    return 0
  fi
  local cycle_num
  cycle_num="$(current_cycle "$CYCLE_FILE")"
  log "Increment UI/API detecte : QA BrowserOS immediate (cycle $cycle_num)"
  if TARGET_PROJECT_DIR="$PROJECT_DIR" LOCALHOST_URL="http://localhost:${PORT:-8081}" \
      bash "$SCRIPT_DIR/localhost_browseros_qa.sh"; then
    cp "$FACTORY_DIR/logs/localhost_qa.json" "$FACTORY_DIR/logs/qa_report_${cycle_num}.json" 2>/dev/null || true
    SKIP_QA_IN_INTEGRATION=1
    return 0
  fi
  warn "QA incremental en echec (voir logs/localhost_qa.json)"
  return 1
}

cycle_passed_validation() {
  [ "${1:-1}" -eq 0 ] && [ "${2:-}" = "OK" ]
}

auto_git_checkpoint() {
  if [ "${AUTO_GIT_COMMIT:-true}" != "true" ]; then
    return 0
  fi
  if ! git -C "$PROJECT_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    warn "Aucun depot git dans $PROJECT_DIR : checkpoint ignore"
    return 0
  fi
  local branch="${GIT_WORK_BRANCH:-ai-auto-improve}"
  if [ -n "$branch" ]; then
    git -C "$PROJECT_DIR" checkout -B "$branch" -q || warn "Impossible de basculer sur la branche $branch"
  fi
  if [ -z "$(git -C "$PROJECT_DIR" config user.name || true)" ]; then
    git -C "$PROJECT_DIR" config user.name "ai-hybrid-factory"
    git -C "$PROJECT_DIR" config user.email "factory@localhost"
  fi
  if git -C "$PROJECT_DIR" status --porcelain | grep -q .; then
    git -C "$PROJECT_DIR" add -A
    git -C "$PROJECT_DIR" commit -q -m "cycle $(current_cycle "$CYCLE_FILE"): auto-update (integration + QA)" || warn "git commit en echec"
    if [ "${AUTO_GIT_PUSH:-false}" = "true" ] && [ -n "$branch" ]; then
      if git -C "$PROJECT_DIR" remote get-url origin >/dev/null 2>&1; then
        git -C "$PROJECT_DIR" push -u origin "$branch" -q || warn "git push echoue"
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
  if [ "${GPU_PIN_INSTANCE:-false}" = "true" ]; then
    local pinned_id=""
    if [ -s "$PINNED_INST_FILE" ]; then
      pinned_id="$(tr -d '[:space:]' < "$PINNED_INST_FILE")"
    elif [ -s "$ACTIVE_INST_FILE" ]; then
      pinned_id="$(tr -d '[:space:]' < "$ACTIVE_INST_FILE")"
      if [ -n "$pinned_id" ]; then
        printf '%s\n' "$pinned_id" >"$PINNED_INST_FILE"
        chmod 600 "$PINNED_INST_FILE"
        log "Instance deja active epinglee pour interdire tout remplacement"
      fi
    fi
    if [ -n "$pinned_id" ]; then
      if [[ ! "$pinned_id" =~ ^[A-Za-z0-9._-]+$ ]]; then
        record_vast_failure "provisioning" "identifiant d'instance epingle invalide"
        warn "Identifiant epingle invalide; nouvelle location interdite"
        return 1
      fi
      INSTANCE_ID="$pinned_id"
      if [ -f "$WARM_META_FILE" ]; then
        # shellcheck disable=SC1090
        source "$WARM_META_FILE" || true
        INSTANCE_ID="$pinned_id"
        GPU_PORT="${SSH_PORT:-$GPU_PORT}"
      fi
      local active_id=""
      [ ! -s "$ACTIVE_INST_FILE" ] || active_id="$(tr -d '[:space:]' < "$ACTIVE_INST_FILE")"
      if [ -n "$active_id" ] && [ "$active_id" != "$pinned_id" ]; then
        record_vast_failure "provisioning" "marqueur actif different de l'instance epinglee"
        warn "Marqueurs d'instance incoherents; aucune instance ne sera remplacee"
        return 1
      fi
      if [ "$active_id" != "$pinned_id" ]; then
        printf '%s\n' "$pinned_id" >"$ACTIVE_INST_FILE"
        chmod 600 "$ACTIVE_INST_FILE"
      fi
      local active_status=0
      instance_is_active "$pinned_id" || active_status=$?
      if [ "$active_status" -ne 0 ]; then
        record_vast_failure "warm_preflight" "statut Vast.ai absent ou terminal pour l'instance epinglee"
        warn "Instance epinglee inaccessible ou terminee (etat=$active_status); attente/reprise sur cette meme instance"
        return 1
      fi
      if [ -z "${SSH_HOST:-}" ] || [ -z "${SSH_PORT:-}" ] || ! ssh_cmd "true" >/dev/null 2>&1; then
        if ! wait_for_ssh; then
          record_vast_failure "ssh" "SSH indisponible pour l'instance epinglee"
          warn "SSH indisponible; l'instance epinglee reste conservee sans bascule vers une autre"
          return 1
        fi
      fi
      refresh_instance_rate || warn "Tarif de l'instance epinglee indisponible; tarif connu conserve ($INSTANCE_DPH \$/h)"
      local resumed_epoch="${WARM_SAVED_EPOCH:-0}"
      local now_ep
      now_ep="$(date +%s)"
      if [ "${resumed_epoch:-0}" -gt 0 ] 2>/dev/null && [ "$resumed_epoch" -le "$now_ep" ]; then
        local idle=$(( now_ep - resumed_epoch ))
        local max_idle=$(( ${MAX_WARM_IDLE_SEC:-21600} ))
        [ "$idle" -gt "$max_idle" ] && idle="$max_idle"
        CYCLE_START_EPOCH=$(( now_ep - idle ))
      else
        CYCLE_START_EPOCH="$now_ep"
      fi
      CYCLE_BUDGET_START_EPOCH="$now_ep"
      if preflight_remote_instance; then
        record_vast_cycle_event warm_preflight_passed
        log "Reutilisation de la meme instance GPU epinglee $INSTANCE_ID (cycle chaud $((WARM_CYCLE_USED + 1)))"
        return 0
      fi
      record_vast_cycle_event warm_preflight_failed
      record_vast_failure "warm_preflight" "preflight distant en echec sur l'instance epinglee; aucune destruction ni bascule"
      warn "Preflight distant en echec; conservation de l'instance et de son cache modele"
      return 1
    fi
  fi
  if [ -z "${INSTANCE_ID:-}" ] && [ -f "$WARM_META_FILE" ]; then
    # shellcheck disable=SC1090
    source "$WARM_META_FILE" || true
    GPU_PORT="${SSH_PORT:-$GPU_PORT}"
  fi
  if [ -n "${INSTANCE_ID:-}" ] && [ -n "${SSH_HOST:-}" ] && ssh_cmd "true" >/dev/null 2>&1; then
    refresh_instance_rate || warn "Tarif de facturation Vast.ai non disponible pour l’instance chaude; conservation du tarif enregistre ($INSTANCE_DPH \$/h)"
    # Reprend l'horodatage sauvegarde : la periode chaude/inactive est facturee.
    local resumed_epoch="${WARM_SAVED_EPOCH:-0}"
    local now_ep
    now_ep="$(date +%s)"
    if [ "${resumed_epoch:-0}" -gt 0 ] 2>/dev/null && [ "$resumed_epoch" -le "$now_ep" ]; then
      local idle=$(( now_ep - resumed_epoch ))
      local max_idle=$(( ${MAX_WARM_IDLE_SEC:-21600} ))
      [ "$idle" -gt "$max_idle" ] && idle="$max_idle"
      CYCLE_START_EPOCH=$(( now_ep - idle ))
    else
      CYCLE_START_EPOCH="$now_ep"
    fi
    CYCLE_BUDGET_START_EPOCH="$now_ep"
    if preflight_remote_instance; then
      record_vast_cycle_event warm_preflight_passed
      log "Reutilisation de l'instance GPU chaude $INSTANCE_ID (cycle chaud $((WARM_CYCLE_USED + 1))/${GPU_MAX_WARM_CYCLES:-4})"
      return 0
    fi
    record_vast_cycle_event warm_preflight_failed
    record_vast_failure "warm_preflight" "preflight distant en echec; instance ecartee"
    mark_offer_bad "$OFFER_ID"
    destroy_instance || return 1
  fi
  rm -f "$WARM_META_FILE"
  destroy_instance || return 1
  cleanup_orphan_instances || return 1
  local attempt=0
  while [ "$attempt" -lt 3 ]; do
    attempt=$((attempt + 1))
    if ! pick_offer; then
      warn "Aucune offre Vast.ai conforme (VRAM>=${VAST_MIN_VRAM_GB:-24}G, disque>=${VAST_MIN_DISK_GB:-60}G, dph<=${VAST_MAX_DPH:-0.20})"
      record_vast_failure "offer_selection" "aucune offre conforme aux filtres actifs"
      return 1
    fi
    if ! create_instance; then
      record_vast_failure "create" "creation refusee pour cette offre"
      if [ "${GPU_PIN_INSTANCE:-false}" = "true" ]; then
        warn "Creation ambigue/refusee; aucune seconde offre ne sera tentee dans ce cycle"
        return 1
      fi
      mark_offer_bad "$OFFER_ID"
      continue
    fi
    if ! wait_for_ssh; then
      record_vast_cycle_event ssh_failed
      warn "SSH de l'instance $INSTANCE_ID indisponible apres ${SSH_TIMEOUT_SEC:-300}s"
      record_vast_failure "ssh" "connexion SSH non prete apres ${SSH_TIMEOUT_SEC:-300}s host=${SSH_HOST:-unknown} port=${SSH_PORT:-unknown}"
      if [ "${GPU_PIN_INSTANCE:-false}" = "true" ]; then
        warn "Instance initiale epinglee conservee; attente/reprise sur cette meme machine, sans nouvelle offre"
        return 1
      fi
      if [ "${VAST_PREFER_OLLAMA_IMAGE:-true}" = "true" ]; then
        set_vast_image_preference false
        warn "Image Ollama incompatible avec le lancement SSH; prochain essai sur une image generique"
      fi
      mark_offer_bad "$OFFER_ID"
      destroy_instance || return 1
      continue
    fi
    log "SSH pret : $SSH_HOST:$SSH_PORT"
    if preflight_remote_instance; then
      record_vast_cycle_event preflight_passed
      return 0
    fi
    record_vast_cycle_event preflight_failed
    record_vast_failure "preflight" "preflight distant en echec; offre ecartee"
    if [ "${GPU_PIN_INSTANCE:-false}" = "true" ]; then
      warn "Preflight initial en echec; instance epinglee conservee sans bascule vers une autre offre"
      return 1
    fi
    mark_offer_bad "$OFFER_ID"
    if grep -Eq 'FAIL stage=ollama_(installer|asset)' "$FACTORY_DIR/logs/vast_preflight_last.log"; then
      set_vast_image_preference true
      log "Acces aux assets Ollama indisponible : la prochaine offre preferera l'image Ollama preinstallee"
    elif [ "${VAST_PREFER_OLLAMA_IMAGE:-true}" = "true" ]; then
      set_vast_image_preference false
      log "Preflight de l'image Ollama echoue : prochaine offre avec l'image generique"
    fi
    destroy_instance || return 1
  done
  [ -s "$VAST_FAILURE_FILE" ] || record_vast_failure "provisioning" "trois offres ont echoue avant les workers"
  return 1
}

record_remote_gpu_failure() {
  local remote_status="${1:-0}"
  local task_log="${2:-$FACTORY_DIR/logs/gpu_task_session.log}"
  [ "$remote_status" -ne 0 ] || return 0
  record_vast_cycle_event "remote_failed_code_${remote_status}"
  if grep -Eqi 'Marge temporelle atteinte|Fenetre worker insuffisante' "$task_log" 2>/dev/null; then
    log "Budget workers termine avant l'enveloppe globale : offre et preference d'image conservees"
    return 0
  fi
  mark_offer_bad "$OFFER_ID"
  if grep -Eqi 'ERREUR: installation Ollama|Reparation Ollama echouee|Telechargement de l.installateur Ollama echoue|telechargement/runtime bloque|ERREUR.*(asset Ollama|ollama.com/download)|curl.*timed out' "$task_log" 2>/dev/null; then
    if [ "${VAST_PREFER_OLLAMA_IMAGE:-true}" = "false" ]; then
      set_vast_image_preference true
      log "Echec des assets Ollama sur l'image generique : prochaine offre avec l'image Ollama preinstallee"
    else
      set_vast_image_preference false
      log "Echec des assets Ollama sur l'image preinstallee : prochaine offre avec l'image generique"
    fi
  elif grep -Eqi 'API LLM indisponible|Modele Ollama non operationnel|llama-server binary not found' "$task_log" 2>/dev/null; then
    log "Panne runtime Ollama apres preflight : offre ecartee, preference d'image conservee (cause runtime non attribuable a l'image)"
  fi
  return 0
}

run_single_cycle() {
  local keep_warm="${1:-false}"
  local remote_status=0
  local code_pushed=0
  local warm_cycle_ready=0
  KEEP_WARM_ON_EXIT=0
  rm -f "$ACCOUNT_MONITOR_STOP_FILE"
  trap cleanup EXIT INT TERM
  rm -f "$VAST_FAILURE_FILE"
  rm -f "$FACTORY_DIR/logs/vast_preflight_last.log"
  check_guards
  rm -rf "$FACTORY_DIR/logs/ollama"
  install -d -m 700 "$FACTORY_DIR/logs/ollama"
  if ensure_warm_instance; then
    if push_code; then
      code_pushed=1
      run_remote || remote_status=$?
      if [ -f "$ACCOUNT_MONITOR_STOP_FILE" ]; then
        remote_status=1
        record_vast_failure "account_budget" "credit guard requested shutdown during GPU work"
      fi
      record_remote_gpu_failure "$remote_status"
      if [ "$remote_status" -eq 0 ]; then
        if pull_back; then
          run_incremental_qa || remote_status=1
        else
          remote_status=1
        fi
      else
        log "Cycle GPU non valide : code et sources distantes gardes dans la branche d'audit, sans integration dans le projet"
        pull_back_bundle || true
        pull_back_logs || true
      fi
    else
      remote_status=1
      record_vast_failure "sync" "synchronisation hote vers Vast.ai incomplete"
      printf '[supervisor] ERREUR: synchronisation Hote -> Vast.ai incomplete\n' >>"$FACTORY_DIR/logs/gpu_task_session.log"
      warn "Cycle interrompu : synchronisation Hote -> Vast.ai incomplete"
    fi
  else
    remote_status=1
    : >"$FACTORY_DIR/logs/gpu_task_session.log"
    printf '[supervisor] ERREUR: provisionnement Vast.ai incomplet\n' >>"$FACTORY_DIR/logs/gpu_task_session.log"
  fi
  flush_instance_cost
  if [ "$code_pushed" -eq 1 ]; then
    WARM_CYCLE_USED=$((WARM_CYCLE_USED + 1))
  fi
  local next_cycle
  next_cycle=$(( $(current_cycle "$CYCLE_FILE") + 1 ))
  if [ "$keep_warm" = "true" ] && [ "$code_pushed" -eq 1 ] \
      && grep -Eq '\[gpu-task\] Demarrage natif|Session multi-agent GPU demarree' "$FACTORY_DIR/logs/gpu_task_session.log" \
      && [ "${WARM_CYCLE_USED:-0}" -lt "${GPU_MAX_WARM_CYCLES:-6}" ] \
      && { [ "${MAX_CYCLES:-0}" -le 0 ] || [ "$next_cycle" -lt "${MAX_CYCLES:-0}" ]; } \
      && instance_is_active "$INSTANCE_ID" && ssh_cmd "true" >/dev/null 2>&1; then
    warm_cycle_ready=1
  fi
  if [ "${GPU_PIN_INSTANCE:-false}" = "true" ] && [ -s "$PINNED_INST_FILE" ] \
      && [ "${INSTANCE_ID:-}" = "$(tr -d '[:space:]' < "$PINNED_INST_FILE")" ] \
      && [ ! -f "$ACCOUNT_MONITOR_STOP_FILE" ]; then
    warm_cycle_ready=1
  fi
  if [ "$warm_cycle_ready" -eq 1 ]; then
    KEEP_WARM_ON_EXIT=1
    record_vast_cycle_event warm_instance_retained
    printf 'INSTANCE_ID=%q\nOFFER_ID=%q\nSSH_HOST=%q\nSSH_PORT=%q\nGPU_PORT=%q\nINSTANCE_DPH=%q\nWARM_CYCLE_USED=%q\nWARM_SAVED_EPOCH=%q\n' \
      "$INSTANCE_ID" "$OFFER_ID" "$SSH_HOST" "$SSH_PORT" "$GPU_PORT" "$INSTANCE_DPH" "$WARM_CYCLE_USED" "$(date +%s)" > "$WARM_META_FILE"
    log "Instance chaude ${INSTANCE_ID} conservee apres validation SSH/Vast pour reutiliser Ollama et le modele au prochain cycle."
  else
    KEEP_WARM_ON_EXIT=0
    rm -f "$WARM_META_FILE"
    if ! destroy_instance; then
      remote_status=1
    fi
  fi
  archive_vast_cycle_logs
  local result
  result="$(run_integration "$remote_status")"
  if cycle_passed_validation "$remote_status" "$result"; then
    auto_git_checkpoint
  else
    log "Checkpoint Git ignore : GPU ou integration non valides (cycle $(current_cycle "$CYCLE_FILE"))"
  fi
  bump_cycle
  if [ "$remote_status" -ne 0 ]; then
    warn "Cycle termine avec echec GPU (code ${remote_status}). Rapport : docs/$(basename "$REPORT_FILE")"
    return 1
  fi
  if [ "$result" != "OK" ]; then
    warn "Cycle termine avec echec d'integration. Rapport : docs/$(basename "$REPORT_FILE")"
    return 1
  fi
  log "Cycle termine (resultat : $result). Rapport : docs/$(basename "$REPORT_FILE")"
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
    local pinned_infra_retry=0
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
      if [ "${KEEP_WARM_ON_EXIT:-0}" -eq 1 ] && [ -s "$WARM_META_FILE" ] \
          && [ -n "${INSTANCE_ID:-}" ] && instance_is_active "$INSTANCE_ID"; then
        log "Cycle invalide : instance chaude conservee pour reprendre le cache modele et retenter au cycle suivant"
      elif [ "${GPU_PIN_INSTANCE:-false}" = "true" ] && [ -s "$PINNED_INST_FILE" ] \
          && [ "${INSTANCE_ID:-}" = "$(tr -d '[:space:]' < "$PINNED_INST_FILE")" ] \
          && [ ! -f "$ACCOUNT_MONITOR_STOP_FILE" ]; then
        KEEP_WARM_ON_EXIT=1
        log "Echec de cycle : meme instance epinglee conservee, aucune nouvelle location autorisee"
      else
        destroy_instance
      fi
      if is_infrastructure_failure; then
        infra_failures=$((infra_failures + 1))
        [ "${GPU_PIN_INSTANCE:-false}" != "true" ] || pinned_infra_retry=1
        warn "Echec d'infrastructure consecutif ($infra_failures/$max_infra) : nouvelle tentative apres pause"
      else
        infra_failures=0
        log "Echec worker/QA : reprise bornee par STAGNATION_LIMIT=${STAGNATION_LIMIT:-3}"
      fi
      if [ "$infra_failures" -ge "$max_infra" ]; then
        if [ "${GPU_PIN_INSTANCE:-false}" = "true" ] && [ -s "$PINNED_INST_FILE" ]; then
          warn "Limite d'echecs infra atteinte; reprise maintenue sur la meme instance epinglee"
          infra_failures=0
        else
          notify_webhook "ai-hybrid-factory ERREUR" "$max_infra echecs d'infrastructure consecutifs"
          destroy_instance
          die "Arret autonome apres $max_infra echecs d'infrastructure consecutifs"
        fi
      fi
    fi
    if [ -f "$DONE_FILE" ]; then
      destroy_instance
      break
    fi
    if [ "$pinned_infra_retry" -eq 1 ]; then
      sleep "${GPU_PIN_RETRY_DELAY_SEC:-60}"
    else
      sleep "${CYCLE_COOLDOWN_SEC:-15}"
    fi
  done
  destroy_instance
  return 0
}

usage() {
  cat <<'EOF'
Usage: scripts/vast_supervisor.sh [--autonomous|--keep-warm|--dry-run|--help]

  (defaut)       Execute un seul cycle GPU puis rapatrie le code.
  --autonomous   Execute l'enveloppe AUTONOMOUS_MAX_HOURS.
  --keep-warm    Conserve l'instance GPU chaude pour le cycle suivant.
  --dry-run      Affiche les commandes et garde-fous sans appel Vast.ai ni location.
  --help         Affiche cette aide (aucun appel reseau, aucun GPU).

Le superviseur utilise un verrou noyau flock (aucun fichier PID a nettoyer),
un transport SSH mono-flux et un rapatriement Git bundle non destructif.
EOF
  return 0
}

dry_run() {
  local wall_timeout image_order
  wall_timeout="$(remote_task_wall_timeout)"
  if [ "${VAST_PREFER_OLLAMA_IMAGE:-true}" = "true" ]; then
    image_order="${VAST_OLLAMA_IMAGE:-docker.io/ollama/ollama:latest} puis ${VAST_IMAGE:-docker.io/vastai/base-image:cuda-12.8.1-auto}"
  else
    image_order="${VAST_IMAGE:-docker.io/vastai/base-image:cuda-12.8.1-auto} puis ${VAST_OLLAMA_IMAGE:-docker.io/ollama/ollama:latest}"
  fi
  printf 'Mode dry-run : aucun appel API Vast.ai, SSH ou creation d’instance.\n'
  printf 'Cycle : duree=%s min, budget_max=%s USD, essais_offre=3, timeout_worker=%s\n' \
    "${CYCLE_DURATION_MIN:-30}" "${MAX_BUDGET_USD:-10}" "$wall_timeout"
  printf 'Recherche : GPU_QUERY=%s, prix_max=%s USD/h, fiabilite_min=%s, debit_min=%s Mbps\n' \
    "${GPU_QUERY:-auto}" "${VAST_MAX_DPH:-0.20}" "${MIN_RELIABILITY:-0.99}" "${VAST_MIN_INET_DOWN:-800}"
  printf 'Images candidates : %s\n' "$image_order"
  printf 'Commandes : vastai search offers <filtres> --raw ; vastai create instance <offer> --image <image> --disk <Go> --ssh --direct --cancel-unavail --label ai-hybrid-factory --raw\n'
  printf 'Preflight : SSH authentifie, Ollama/runtime, manifeste modele, puis transfert code et worker borne.\n'
  printf 'Echec : ecarter l’offre, memoriser le choix d’image dans %s, produire le rapport et detruire l’instance.\n' \
    "$VAST_IMAGE_PREFERENCE_FILE"
}

main() {
  case "${1:-single}" in
    --help|-h)
      usage
      return 0
      ;;
    --dry-run)
      dry_run
      return 0
      ;;
  esac
  acquire_lock
  case "${1:-single}" in
    --autonomous) run_autonomous_loop ;;
    --keep-warm) rm -f "$BAD_OFFERS_FILE"; run_single_cycle "true" ;;
    *) rm -f "$BAD_OFFERS_FILE"; run_single_cycle "false" ;;
  esac
}

if [ "${SUPERVISOR_LIBRARY_ONLY:-0}" != "1" ] && [ "${BASH_SOURCE[0]:-}" = "${0:-}" ]; then
  main "$@"
fi
