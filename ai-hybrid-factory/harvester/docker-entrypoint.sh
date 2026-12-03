#!/bin/sh
set -eu

marker="node_modules/.deps-hash"
app_hash="$( (cat package.json; [ -f package-lock.json ] && cat package-lock.json || true) | sha256sum | awk '{print $1}' )"

if [ ! -x node_modules/.bin/tsx ] || [ "$(cat "$marker" 2>/dev/null || true)" != "$app_hash" ]; then
  echo "[harvester] Installation des dependances..."
  if [ -f package-lock.json ]; then
    npm ci --no-audit --no-fund
  else
    npm install --no-audit --no-fund
  fi
  printf '%s\n' "$app_hash" > "$marker"
fi

exec "$@"
