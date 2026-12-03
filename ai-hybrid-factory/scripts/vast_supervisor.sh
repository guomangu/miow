#!/usr/bin/env bash
set -euo pipefail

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
LOCK_FILE="$FACTORY_DIR/logs/.supervisor.lock"

INSTANCE_ID=""
INSTANCE_DPH="${MAX_PRICE_PER_HOUR:-0.16}"
CYCLE_START_EPOCH=0
SSH_HOST=""
SSH_PORT=""
PULL_PID=""

mkdir -p "$FACTORY_DIR/logs" "$HISTORY_DIR"

cleanup() {
  if [ -n "$PULL_PID" ]; then
    kill "$PULL_PID" 2>/dev/null || true
  fi
  if [ -n "$INSTANCE_ID" ]; then
    log "Destruction de l'instance Vast.ai $INSTANCE_ID"
    vastai destroy instance "$INSTANCE_ID" --force >/dev/null 2>&1 || true
    INSTANCE_ID=""
    rm -f "$ACTIVE_INST_FILE"
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

acquire_lock() {
  if command -v flock >/dev/null 2>&1; then
    exec 9>"$LOCK_FILE"
    flock -n 9 || die "Une autre instance de vast_supervisor.sh est deja active ($LOCK_FILE)"
  fi
}

cleanup_orphan_instances() {
  if [ -f "$ACTIVE_INST_FILE" ]; then
    local orphan
    orphan="$(tr -d '[:space:]' < "$ACTIVE_INST_FILE" || true)"
    if [ -n "$orphan" ]; then
      warn "Instance Vast.ai orpheline detectee ($orphan) : destruction de securite"
      vastai destroy instance "$orphan" --force >/dev/null 2>&1 || true
    fi
    rm -f "$ACTIVE_INST_FILE"
  fi
}

budget_spent() {
  if [ -f "$BUDGET_FILE" ]; then tr -d '[:space:]' < "$BUDGET_FILE"; else echo "0.00"; fi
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
  python3 - "$spent" "$max_b" "${MAX_PRICE_PER_HOUR:-0.16}" "${CYCLE_DURATION_MIN:-30}" <<'PY' || die "Plafond budgetaire MAX_BUDGET_USD=$max_b atteint (depense=$spent USD)"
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
    die "Fichier .DONE present : orchestration arretee"
  fi
  local c
  c="$(current_cycle "$CYCLE_FILE")"
  if [ "${MAX_CYCLES:-0}" -gt 0 ] && [ "$c" -ge "$MAX_CYCLES" ]; then
    notify_webhook "ai-hybrid-factory ARRET" "MAX_CYCLES=$MAX_CYCLES atteint"
    die "MAX_CYCLES=$MAX_CYCLES atteint"
  fi
  local stag=0
  [ -f "$STAGNATION_FILE" ] && stag="$(tr -d '[:space:]' < "$STAGNATION_FILE" || echo 0)"
  if [ "${STAGNATION_LIMIT:-3}" -gt 0 ] && [ "$stag" -ge "${STAGNATION_LIMIT:-3}" ]; then
    notify_webhook "ai-hybrid-factory STAGNATION" "Meme echec repete $stag cycles"
    die "STAGNATION_LIMIT=${STAGNATION_LIMIT:-3} atteint : intervention requise"
  fi
  check_budget_guard
  if [ -n "${VAST_API_KEY:-}" ] && [[ "${VAST_API_KEY}" != mock-* ]]; then
    vastai set api-key "$VAST_API_KEY" >/dev/null 2>&1 || true
  elif [ ! -f "$HOME/.vast_api_key" ] && [ ! -f "$HOME/.config/vastai/vast_api_key" ]; then
    die "Cle Vast.ai manquante : renseigner VAST_API_KEY dans .env ou configurer vastai set api-key"
  fi
  command -v vastai >/dev/null 2>&1 || die "vastai CLI introuvable (pip install vastai)"
  command -v rsync >/dev/null 2>&1 || die "rsync introuvable"
  command -v ssh >/dev/null 2>&1 || die "ssh introuvable"
  command -v python3 >/dev/null 2>&1 || die "python3 introuvable"
  [ -f "$FACTORY_DIR/.env.mock" ] || die ".env.mock manquant"
  [ -f "$FACTORY_DIR/.env" ] || die ".env manquant (copier .env.mock puis renseigner les vraies cles)"
}

pick_offer() {
  local raw parsed
  raw="$(vastai search offers --raw "verified=true reliability > $MIN_RELIABILITY inet_down > $MIN_INET_DOWN_MBPS dph < $MAX_PRICE_PER_HOUR num_gpus >= 1" 2>/dev/null || true)"
  [ -n "$raw" ] || return 1
  parsed="$(GPU_QUERY="$GPU_QUERY" MAX_PRICE="$MAX_PRICE_PER_HOUR" python3 - "$raw" <<'PY'
import json, os, sys
try:
    offers = json.loads(sys.argv[1])
except Exception:
    sys.exit(1)
allowed = set(os.environ.get("GPU_QUERY", "RTX_3090 RTX_4090").split())
maxp = float(os.environ.get("MAX_PRICE", "0.16"))
cands = [o for o in offers
         if str(o.get("gpu_name", "")) in allowed
         and float(o.get("dph_total", 1e9)) < maxp
         and int(o.get("num_gpus", 0)) >= 1]
cands.sort(key=lambda o: o["dph_total"])
if cands:
    print(f"{cands[0]['id']} {cands[0]['dph_total']}")
PY
)"
  OFFER_ID="$(printf '%s' "$parsed" | awk '{print $1}')"
  INSTANCE_DPH="$(printf '%s' "$parsed" | awk '{print $2}')"
  [ -n "${OFFER_ID:-}" ] || return 1
  INSTANCE_DPH="${INSTANCE_DPH:-$MAX_PRICE_PER_HOUR}"
  log "Offre retenue : $OFFER_ID ($INSTANCE_DPH $/h)"
}

create_instance() {
  log "Creation de l'instance (image $VAST_IMAGE)"
  local create_raw
  create_raw="$(vastai create instance "$OFFER_ID" \
    --image "$VAST_IMAGE" \
    --disk "$VAST_DISK_GB" \
    --ssh \
    --raw \
    --env "TASK_MODE=$TASK_MODE" 2>/dev/null || true)"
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
  [ -n "$INSTANCE_ID" ] || die "Impossible de determiner l'ID d'instance"
  printf '%s\n' "$INSTANCE_ID" > "$ACTIVE_INST_FILE"
  CYCLE_START_EPOCH="$(date +%s)"
  log "Instance : $INSTANCE_ID"
}

wait_for_ssh() {
  local waited=0
  while [ "$waited" -lt "$SSH_TIMEOUT_SEC" ]; do
    local url parsed
    url="$(vastai ssh-url "$INSTANCE_ID" 2>/dev/null || true)"
    if [ -n "$url" ]; then
      parsed="$(python3 - "$url" <<'PY'
import re, sys
raw = sys.argv[1].strip()
m_uri = re.search(r"ssh://([^@\s]+@[^:\s]+):(\d+)", raw)
if m_uri:
    print(f"{m_uri.group(1)} {m_uri.group(2)}")
    sys.exit(0)
m_host = re.search(r"([A-Za-z0-9._-]+@[A-Za-z0-9._-]+)", raw)
m_port = re.search(r"(?:-p\s*|:)(\d+)", raw)
if m_host and m_port:
    print(f"{m_host.group(1)} {m_port.group(1)}")
PY
)"
      SSH_HOST="$(printf '%s' "$parsed" | awk '{print $1}')"
      SSH_PORT="$(printf '%s' "$parsed" | awk '{print $2}')"
      if [ -n "$SSH_HOST" ] && [ -n "$SSH_PORT" ] && ssh_cmd "true" >/dev/null 2>&1; then
        return 0
      fi
    fi
    sleep 5
    waited=$((waited + 5))
  done
  return 1
}

ssh_rsh_str() {
  printf 'ssh -p %s -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=15' "$SSH_PORT"
}

ssh_cmd() {
  ssh -p "$SSH_PORT" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=15 "$SSH_HOST" "$@"
}

push_code() {
  log "Push du code non sensible (arborescence relative preservee)"
  local items=(src tests fixtures config scripts/run_gpu_task.sh scripts/gpu_dev_loop.py)
  [ -f "$FACTORY_DIR/docs/NEXT_SPRINT.md" ] && items+=(docs/NEXT_SPRINT.md)
  [ -f "$FACTORY_DIR/docs/VISUAL_DEFECTS_REPORT.md" ] && items+=(docs/VISUAL_DEFECTS_REPORT.md)
  ssh_cmd "mkdir -p '$REMOTE_WORKDIR'"
  rsync -az --delete --relative -e "$(ssh_rsh_str)" \
    --exclude '.git' --exclude '.env' --exclude 'outputs_ia' --exclude 'logs' \
    --exclude '.CYCLE_COUNT' --exclude '.DONE' \
    "${items[@]}" "$SSH_HOST:$REMOTE_WORKDIR/"
  rsync -az -e "$(ssh_rsh_str)" "$FACTORY_DIR/.env.mock" "$SSH_HOST:$REMOTE_WORKDIR/.env"
}

media_pull_loop() {
  log "Aspiration periodique des artefacts media vers outputs_ia/"
  while true; do
    rsync -az --remove-source-files -e "$(ssh_rsh_str)" "$SSH_HOST:$REMOTE_WORKDIR/output/" "$FACTORY_DIR/outputs_ia/" || true
    sleep "$PULL_INTERVAL_SEC"
  done
}

run_remote() {
  log "Lancement GPU (mode=$TASK_MODE, duree=${CYCLE_DURATION_MIN}m, modele=${MODEL_NAME})"
  if [ "$TASK_MODE" = "media" ]; then
    media_pull_loop &
    PULL_PID=$!
  fi
  local remote_env
  remote_env=$(cat <<EOF
TASK_MODE='$TASK_MODE'
CYCLE_DURATION_MIN='$CYCLE_DURATION_MIN'
MODEL_NAME='$MODEL_NAME'
OLLAMA_API_URL='${OLLAMA_API_URL:-http://127.0.0.1:11434}'
OLLAMA_NUM_CTX='${OLLAMA_NUM_CTX:-16384}'
OLLAMA_TEMPERATURE='${OLLAMA_TEMPERATURE:-0.1}'
OLLAMA_KV_CACHE_TYPE='${OLLAMA_KV_CACHE_TYPE:-q8_0}'
OLLAMA_KEEP_ALIVE='${OLLAMA_KEEP_ALIVE:-30m}'
MAX_LOOP_ITER='${MAX_LOOP_ITER:-10}'
GPU_LLM_TIMEOUT_SEC='${GPU_LLM_TIMEOUT_SEC:-180}'
GPU_CONTEXT_MAX_CHARS='${GPU_CONTEXT_MAX_CHARS:-48000}'
GPU_PROTECT_TESTS='${GPU_PROTECT_TESTS:-true}'
GPU_ALLOW_NEW_TESTS='${GPU_ALLOW_NEW_TESTS:-true}'
VAST_AUTO_INSTALL_TOOLS='${VAST_AUTO_INSTALL_TOOLS:-true}'
EOF
)
  if ssh_cmd "cd '$REMOTE_WORKDIR' && env $(echo "$remote_env" | tr '\n' ' ') bash scripts/run_gpu_task.sh"; then
    log "Tache GPU terminee normalement"
  else
    log "Tache GPU terminee en erreur (code non nul) : rapatriement du code quand meme"
  fi
  if [ -n "$PULL_PID" ]; then
    kill "$PULL_PID" 2>/dev/null || true
    wait "$PULL_PID" 2>/dev/null || true
    PULL_PID=""
    rsync -az --remove-source-files -e "$(ssh_rsh_str)" "$SSH_HOST:$REMOTE_WORKDIR/output/" "$FACTORY_DIR/outputs_ia/" || true
  fi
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
}

verify_no_test_tamper() {
  [ "${AUTO_ROLLBACK_ON_TAMPER:-true}" = "true" ] || return 0
  local snap_dir="$FACTORY_DIR/logs/.pre_pull_tests"
  local manifest="$FACTORY_DIR/logs/.pre_pull_tests.sha256"
  [ -f "$manifest" ] || return 0
  local restored=0 expected_hash rel cur_file cur_hash
  while IFS=' ' read -r expected_hash rel; do
    [ -n "$rel" ] || continue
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
  [ "$restored" -eq 0 ] || log "Garde-fou tests unitaires : integrite restauree"
}

pull_back() {
  log "Rapatriement securise du code et des logs"
  snapshot_pre_pull_tests
  rsync -az -e "$(ssh_rsh_str)" "$SSH_HOST:$REMOTE_WORKDIR/src/" "$FACTORY_DIR/src/" || true
  rsync -az -e "$(ssh_rsh_str)" "$SSH_HOST:$REMOTE_WORKDIR/tests/" "$FACTORY_DIR/tests/" || true
  rsync -az -e "$(ssh_rsh_str)" "$SSH_HOST:$REMOTE_WORKDIR/logs/" "$FACTORY_DIR/logs/" || true
  verify_no_test_tamper
}

destroy_instance() {
  if [ -n "$INSTANCE_ID" ]; then
    log "Destruction de l'instance $INSTANCE_ID"
    vastai destroy instance "$INSTANCE_ID" --force >/dev/null 2>&1 || true
    if [ "$CYCLE_START_EPOCH" -gt 0 ]; then
      local elapsed=$(( $(date +%s) - CYCLE_START_EPOCH ))
      record_cycle_cost "$elapsed" "$INSTANCE_DPH"
    fi
    INSTANCE_ID=""
    rm -f "$ACTIVE_INST_FILE"
  fi
}

rotate_history() {
  local max_hist="${LOG_MAX_HISTORY:-50}"
  local count
  count="$(ls -1 "$HISTORY_DIR"/cycle_*.md 2>/dev/null | wc -l || echo 0)"
  if [ "$count" -gt "$max_hist" ]; then
    ls -1t "$HISTORY_DIR"/cycle_*.md | tail -n +"$((max_hist + 1))" | xargs -r rm -f
  fi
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
  [ -f "$LAST_ERR_FILE" ] && prev_hash="$(cat "$LAST_ERR_FILE" || true)"
  local stag=1
  if [ "$err_hash" = "$prev_hash" ] && [ -f "$STAGNATION_FILE" ]; then
    stag=$(( $(tr -d '[:space:]' < "$STAGNATION_FILE" || echo 0) + 1 ))
  fi
  printf '%s\n' "$err_hash" > "$LAST_ERR_FILE"
  printf '%s\n' "$stag" > "$STAGNATION_FILE"
  log "Detecteur de stagnation : $stag/${STAGNATION_LIMIT:-3} (signature $err_hash)"
}

run_integration() {
  local status="OK"
  local compose_started=0
  local cycle_num
  cycle_num="$(current_cycle "$CYCLE_FILE")"
  local report_tmp
  report_tmp="$(mktemp "$FACTORY_DIR/logs/cycle_report.XXXXXX")"

  {
    echo "# Rapport de cycle $(date -u +%Y-%m-%dT%H:%M:%SZ) (cycle $cycle_num)"
    echo
    echo "- Mode : \`$TASK_MODE\` | Modele GPU : \`$MODEL_NAME\` | Budget cumule : \`$(budget_spent) USD\`"
    echo
    if [ -f "$FACTORY_DIR/src/Dockerfile" ] && command -v podman-compose >/dev/null 2>&1; then
      if podman-compose --env-file .env up -d --build; then
        compose_started=1
        echo "- Stack locale (vrai .env) : demarree"
      else
        status="ECHEC"
        echo "- Stack locale (vrai .env) : ECHEC du demarrage"
      fi
    else
      echo "- Stack locale podman-compose : non requise (pas de src/Dockerfile)"
    fi
    echo
    if [ -d tests/integration ]; then
      if python3 -c 'import pytest' >/dev/null 2>&1; then
        if python3 -m pytest tests/integration -q; then
          echo "- Tests d'integration : OK"
        else
          status="ECHEC"
          echo "- Tests d'integration : ECHEC"
        fi
      else
        local py_int
        py_int="$(find tests/integration -maxdepth 1 -name 'test_*.py' | head -n 1 || true)"
        if [ -n "$py_int" ]; then
          if python3 -m unittest discover -s tests/integration -p 'test_*.py' -q; then
            echo "- Tests d'integration (unittest) : OK"
          else
            status="ECHEC"
            echo "- Tests d'integration (unittest) : ECHEC"
          fi
        fi
        for t in tests/integration/*; do
          [ -e "$t" ] || continue
          if [ -x "$t" ] && [[ "$t" != *.py ]]; then
            if "$t"; then :; else status="ECHEC"; echo "- $t : ECHEC"; fi
          fi
        done
      fi
    fi
    if [ -f "$SCRIPT_DIR/anonymize_fixtures.py" ]; then
      FACTORY_DIR="$FACTORY_DIR" python3 "$SCRIPT_DIR/anonymize_fixtures.py" --workdir "$FACTORY_DIR"
    fi
    if [ "$TASK_MODE" = "code" ] && [ "${BROWSEROS_ENABLED:-auto}" != "false" ] && [ -f "$SCRIPT_DIR/localhost_browseros_qa.sh" ]; then
      if bash "$SCRIPT_DIR/localhost_browseros_qa.sh"; then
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
    if [ "$compose_started" -eq 1 ] && [ "${STOP_LOCALHOST_AFTER_QA:-true}" = "true" ]; then
      podman-compose --env-file .env down >/dev/null 2>&1 || true
      echo "- Stack locale podman-compose : arretee proprement"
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
  [ "${AUTO_GIT_COMMIT:-true}" = "true" ] || return 0
  [ -d "$FACTORY_DIR/.git" ] || { warn "Aucun depot git dedie dans $FACTORY_DIR : checkpoint ignore"; return 0; }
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
}

bump_cycle() {
  local next tmp
  next=$(( $(current_cycle "$CYCLE_FILE") + 1 ))
  tmp="$(mktemp "$FACTORY_DIR/.CYCLE_COUNT.XXXXXX")"
  printf '%s\n' "$next" > "$tmp"
  mv "$tmp" "$CYCLE_FILE"
  log "Compteur de cycles : $next/${MAX_CYCLES:-0}"
}

run_single_cycle() {
  trap cleanup EXIT
  check_guards
  cleanup_orphan_instances
  pick_offer || die "Aucune offre Vast.ai ne correspond aux criteres (prix < $MAX_PRICE_PER_HOUR \$/h, GPU : $GPU_QUERY)"
  create_instance
  wait_for_ssh || die "SSH de l'instance $INSTANCE_ID indisponible apres ${SSH_TIMEOUT_SEC}s"
  log "SSH pret : $SSH_HOST:$SSH_PORT"
  push_code
  run_remote
  pull_back
  destroy_instance
  local result
  result="$(run_integration)"
  bump_cycle
  auto_git_checkpoint
  log "Cycle termine (resultat : $result). Rapport : docs/CYCLE_REPORT.md"
}

run_autonomous_loop() {
  local start_ts max_sec infra_failures=0 max_infra="${MAX_CONSECUTIVE_INFRA_ERRORS:-5}"
  start_ts="$(date +%s)"
  max_sec=$(( ${AUTONOMOUS_MAX_HOURS:-72} * 3600 ))
  log "Demarrage en mode autonome continu (plafond=${AUTONOMOUS_MAX_HOURS:-72}h, budget=${MAX_BUDGET_USD:-10} USD)"
  while true; do
    local now elapsed
    now="$(date +%s)"
    elapsed=$(( now - start_ts ))
    if [ "${AUTONOMOUS_MAX_HOURS:-72}" -gt 0 ] && [ "$elapsed" -ge "$max_sec" ]; then
      log "Duree maximale autonome (${AUTONOMOUS_MAX_HOURS}h) atteinte : arret propre"
      notify_webhook "ai-hybrid-factory FIN" "Duree autonome ${AUTONOMOUS_MAX_HOURS}h atteinte"
      break
    fi
    check_guards
    if ( run_single_cycle ); then
      infra_failures=0
    else
      infra_failures=$((infra_failures + 1))
      cleanup
      warn "Echec transitoire du cycle ($infra_failures/$max_infra) : nouvelle tentative apres pause"
      if [ "$infra_failures" -ge "$max_infra" ]; then
        notify_webhook "ai-hybrid-factory ERREUR" "$max_infra echecs d'infrastructure consecutifs"
        die "Arret autonome apres $max_infra echecs d'infrastructure consecutifs"
      fi
    fi
    if [ -f "$DONE_FILE" ]; then
      log "Objectif atteint (.DONE cree) : arret autonome propre"
      notify_webhook "ai-hybrid-factory SUCCES" "Cycle termine avec .DONE"
      break
    fi
    sleep "${CYCLE_COOLDOWN_SEC:-15}"
  done
}

main() {
  acquire_lock
  case "${1:-single}" in
    --autonomous) run_autonomous_loop ;;
    *) run_single_cycle ;;
  esac
}

if [ "${SUPERVISOR_LIBRARY_ONLY:-0}" != "1" ]; then
  main "$@"
fi
