#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

if ! declare -F log >/dev/null 2>&1; then
  log() { printf '[select-ports] %s\n' "$*"; }
fi

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

select_ports() {
  local env_file="$PROJECT_DIR/.env"
  if [ ! -f "$env_file" ]; then
    return 0
  fi
  if ! command -v python3 >/dev/null 2>&1; then
    return 0
  fi

  local updates
  updates="$(python3 - "$env_file" <<'PY'
import os, re, socket, sys
from pathlib import Path

env_path = Path(sys.argv[1])
lines = env_path.read_text(encoding="utf-8").splitlines()
kv = {}
for line in lines:
    s = line.strip()
    if not s or s.startswith("#") or "=" not in s:
        continue
    k, v = s.split("=", 1)
    kv[k.strip()] = v.strip().strip('"').strip("'")

defaults = [
    ("DB_PORT", 5432),
    ("REDIS_PORT", 6379),
    ("API_PORT", 3000),
    ("HARVESTER_PORT", 3001),
    ("PORT", 8081),
]

def unpriv_min_port() -> int:
    if os.geteuid() == 0:
        return 1
    p = Path("/proc/sys/net/ipv4/ip_unprivileged_port_start")
    try:
        if p.exists():
            return max(1, int(p.read_text(encoding="utf-8").strip()))
    except Exception:
        pass
    return 1024


def is_free(port: int) -> bool:
    if port < unpriv_min_port():
        return False
    for host in ("127.0.0.1", "0.0.0.0"):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind((host, port))
        except OSError:
            return False
        finally:
            s.close()
    return True

reserved = set()
resolved = {}
for key, default in defaults:
    raw = kv.get(key, "")
    base = int(raw) if raw.isdigit() and 1 <= int(raw) <= 65535 else default
    port = base
    while port in reserved or not is_free(port):
        port += 1
        if port > 65535:
            port = 1024
    reserved.add(port)
    resolved[key] = str(port)

out = []
seen = set()
for line in lines:
    m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
    if m and m.group(1) in resolved:
        k = m.group(1)
        out.append(f"{k}={resolved[k]}")
        seen.add(k)
    else:
        out.append(line)
for key, _ in defaults:
    if key not in seen:
        out.append(f"{key}={resolved[key]}")

env_path.write_text("\n".join(out) + "\n", encoding="utf-8")
for key, _ in defaults:
    print(f"{key}={resolved[key]}")
PY
)"
  local pair
  while IFS= read -r pair; do
    if [ -n "$pair" ]; then
      export "$pair"
    fi
  done <<< "$updates"

  log "Ports alloues : API=${API_PORT:-3000} HARVESTER=${HARVESTER_PORT:-3001} DB=${DB_PORT:-5432} REDIS=${REDIS_PORT:-6379} WEB=${PORT:-8081}"
  return 0
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  select_ports
fi
