#!/usr/bin/env bash
set -uo pipefail

model="${1:-qwen3-coder:30b}"
host="$(hostname -f 2>/dev/null || hostname 2>/dev/null || printf unknown)"
overall=0
printf 'PASS stage=ssh_authenticated timestamp=%s duration_sec=0 host=%s exit=0\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$host"

probe() {
  local stage="$1" url="$2" expected="$3" started="$SECONDS" code="000" rc=0
  if ! command -v curl >/dev/null 2>&1; then
    rc=127
  else
    code="$(curl --silent --show-error --head --location --connect-timeout 5 --max-time 12 \
      --output /dev/null --write-out '%{http_code}' "$url" 2>/dev/null)" || rc=$?
  fi
  if [ "$rc" -eq 0 ] && [[ "$expected" == *"$code"* ]]; then
    printf 'PASS stage=%s duration_sec=%s host=%s http=%s exit=0 url=%s\n' "$stage" "$((SECONDS - started))" "$host" "$code" "$url"
    return 0
  fi
  printf 'FAIL stage=%s duration_sec=%s host=%s http=%s exit=%s url=%s\n' "$stage" "$((SECONDS - started))" "$host" "${code:-000}" "${rc:-1}" "$url"
  return 1
}

if command -v ollama >/dev/null 2>&1; then
  started="$SECONDS"
  if ollama --version >/dev/null 2>&1; then
    printf 'PASS stage=ollama_binary duration_sec=%s host=%s exit=0\n' "$((SECONDS - started))" "$host"
  else
    printf 'FAIL stage=ollama_binary duration_sec=%s host=%s exit=1\n' "$((SECONDS - started))" "$host"
    overall=1
  fi
else
  probe ollama_installer https://ollama.com/install.sh '200' || overall=1
  arch="$(uname -m 2>/dev/null || printf unknown)"
  case "$arch" in x86_64) arch=amd64 ;; aarch64|arm64) arch=arm64 ;; *) arch=unsupported ;; esac
  if [ "$arch" = unsupported ]; then
    printf 'FAIL stage=ollama_asset duration_sec=0 host=%s http=000 exit=1 arch=%s\n' "$host" "$arch"
    overall=1
  else
    base="https://ollama.com/download/ollama-linux-${arch}"
    zst_ok=0
    tgz_ok=0
    if probe ollama_asset_zst "${base}.tar.zst" '200'; then
      zst_ok=1
    else
      # The installer checks tgz only when the preferred zstd asset is absent.
      probe ollama_asset_tgz "${base}.tgz" '200' && tgz_ok=1 || true
    fi
    if [ "$zst_ok" -eq 0 ] && [ "$tgz_ok" -eq 0 ]; then
      overall=1
    fi
  fi
fi

name="${model%%:*}"
tag="${model#*:}"
[ "$tag" != "$model" ] || tag=latest
case "$name" in */*) ;; *) name="library/$name" ;; esac
probe model_manifest "https://registry.ollama.ai/v2/${name}/manifests/${tag}" '200 401' || overall=1
if [ "$overall" -eq 0 ]; then
  printf 'PASS stage=preflight_complete timestamp=%s host=%s exit=0\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$host"
else
  printf 'FAIL stage=preflight_complete timestamp=%s host=%s exit=1\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$host"
fi
exit "$overall"
