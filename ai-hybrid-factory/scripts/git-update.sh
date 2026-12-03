#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

log() { printf '[git-update] %s\n' "$*"; }
warn() { printf '[git-update] AVERTISSEMENT: %s\n' "$*" >&2; }

git_update() {
  if ! command -v git >/dev/null 2>&1; then
    return 0
  fi
  if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    return 0
  fi
  if ! git remote get-url origin >/dev/null 2>&1; then
    log "Aucun remote origin configure : mise a jour Git ignoree."
    return 0
  fi
  if [ -n "$(git status --porcelain 2>/dev/null || true)" ]; then
    warn "Modifications locales non commitees detectees : git pull --ff-only ignore sans bloquer le demarrage."
    return 0
  fi
  local branch
  branch="$(git symbolic-ref --short HEAD 2>/dev/null || true)"
  if [ -z "$branch" ]; then
    warn "HEAD detachee : git pull ignore."
    return 0
  fi
  if ! git pull --ff-only origin "$branch"; then
    warn "git pull --ff-only impossible sur $branch : poursuite avec l'etat local."
  fi
  return 0
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  git_update
fi
