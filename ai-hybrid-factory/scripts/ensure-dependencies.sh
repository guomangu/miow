#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

if ! declare -F log >/dev/null 2>&1; then
  log() { printf '[deps] %s\n' "$*"; }
fi
if ! declare -F die >/dev/null 2>&1; then
  die() { printf '[deps] ERREUR: %s\n' "$*" >&2; exit 1; }
fi

run_root() {
  if [ "$(id -u)" -eq 0 ]; then
    "$@"
  elif command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
    sudo -n "$@"
  elif command -v sudo >/dev/null 2>&1 && [ -t 0 ]; then
    if sudo "$@"; then
      return 0
    fi
    if command -v pkexec >/dev/null 2>&1 && { [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; }; then
      pkexec "$@"
    else
      return 1
    fi
  elif command -v pkexec >/dev/null 2>&1 && { [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; }; then
    pkexec "$@"
  elif command -v doas >/dev/null 2>&1; then
    doas "$@"
  else
    die "Droits administrateur indisponibles pour installer les paquets requis."
  fi
}

node_ok() {
  if ! command -v node >/dev/null 2>&1; then
    return 1
  fi
  local major
  major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
  if [ "${major:-0}" -ge 20 ] 2>/dev/null; then
    return 0
  fi
  return 1
}

compose_ok() {
  if command -v podman >/dev/null 2>&1; then
    if command -v podman-compose >/dev/null 2>&1 && podman-compose version >/dev/null 2>&1; then
      return 0
    fi
    if podman compose version >/dev/null 2>&1; then
      return 0
    fi
  fi
  if command -v docker >/dev/null 2>&1; then
    if docker compose version >/dev/null 2>&1; then
      return 0
    fi
    if command -v docker-compose >/dev/null 2>&1 && docker-compose version >/dev/null 2>&1; then
      return 0
    fi
  fi
  return 1
}

install_packages() {
  local pkgs=("$@")
  if command -v dnf >/dev/null 2>&1; then
    run_root dnf install -y "${pkgs[@]}"
  elif command -v apt-get >/dev/null 2>&1; then
    run_root env DEBIAN_FRONTEND=noninteractive apt-get update -y
    run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y "${pkgs[@]}"
  elif command -v pacman >/dev/null 2>&1; then
    run_root pacman -S --needed --noconfirm "${pkgs[@]}"
  elif command -v zypper >/dev/null 2>&1; then
    run_root zypper --non-interactive install -y "${pkgs[@]}"
  else
    die "Gestionnaire de paquets non reconnu. Installez : ${pkgs[*]}"
  fi
}

install_node() {
  if command -v dnf >/dev/null 2>&1; then
    if run_root dnf install -y nodejs npm >/dev/null 2>&1; then
      return 0
    fi
    if run_root dnf install -y nodejs22 nodejs22-npm >/dev/null 2>&1; then
      return 0
    fi
    run_root dnf install -y nodejs20 nodejs20-npm
  else
    install_packages nodejs npm
  fi
}

ensure_podman_socket() {
  if ! command -v podman >/dev/null 2>&1; then
    return 0
  fi
  if [ -n "${XDG_RUNTIME_DIR:-}" ] && command -v systemctl >/dev/null 2>&1; then
    systemctl --user enable --now podman.socket >/dev/null 2>&1 || true
    if [ -S "$XDG_RUNTIME_DIR/podman/podman.sock" ] && [ -z "${DOCKER_HOST:-}" ]; then
      export DOCKER_HOST="unix://$XDG_RUNTIME_DIR/podman/podman.sock"
    fi
  fi
  return 0
}

ensure_dependencies() {
  local missing=() pkgs=()
  local -A seen=()
  local item need_node=0

  if ! command -v curl >/dev/null 2>&1; then
    missing+=(curl)
  fi
  if ! compose_ok; then
    if ! command -v podman >/dev/null 2>&1; then
      missing+=(podman)
    fi
    missing+=(podman-compose)
  fi
  if ! node_ok; then
    need_node=1
  fi
  if ! command -v npm >/dev/null 2>&1 || ! command -v npx >/dev/null 2>&1; then
    need_node=1
  fi

  if [ "${#missing[@]}" -eq 0 ] && [ "$need_node" -eq 0 ]; then
    ensure_podman_socket
    log "Dependances systeme presentes (Compose, Node 20+, npm, curl)."
    return 0
  fi

  log "Installation automatique des dependances manquantes..."
  if [ "$need_node" -eq 1 ]; then
    install_node || die "Echec installation Node.js 20+."
  fi
  for item in "${missing[@]}"; do
    if [ -z "${seen[$item]:-}" ]; then
      seen[$item]=1
      pkgs+=("$item")
    fi
  done
  if [ "${#pkgs[@]}" -gt 0 ]; then
    install_packages "${pkgs[@]}" || die "Installez manuellement : ${pkgs[*]}"
  fi
  hash -r
  compose_ok || die "Aucun moteur Compose operationnel."
  node_ok || die "Node.js 20+ requis."
  if ! command -v npm >/dev/null 2>&1 || ! command -v npx >/dev/null 2>&1; then
    die "npm/npx introuvable apres installation."
  fi
  if ! command -v curl >/dev/null 2>&1; then
    die "curl introuvable apres installation."
  fi
  ensure_podman_socket
  log "Dependances systeme verifiees."
  return 0
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  ensure_dependencies
fi
