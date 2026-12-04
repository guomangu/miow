#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

if ! declare -F log >/dev/null 2>&1; then
  log() { printf '[deps] %s\n' "$*"; }
fi
if ! declare -F die >/dev/null 2>&1; then
  die() { printf '[deps] ERREUR: %s\n' "$*" >&2; exit 1; }
fi

_ENSURE_DEPS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=common.sh
source "$_ENSURE_DEPS_DIR/common.sh"

run_root() {
  if [ "$(id -u 2>/dev/null || echo 1)" -eq 0 ]; then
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
  if command -v docker >/dev/null 2>&1; then
    if docker compose version >/dev/null 2>&1 || command -v docker-compose >/dev/null 2>&1; then
      return 0
    fi
  fi
  if command -v podman >/dev/null 2>&1; then
    if command -v podman-compose >/dev/null 2>&1 && podman-compose version >/dev/null 2>&1; then
      return 0
    fi
    if podman compose version >/dev/null 2>&1; then
      return 0
    fi
  fi
  return 1
}

install_packages() {
  local pkgs=("$@")
  local os
  os="$(detect_os_family)"
  case "$os" in
    fedora)
      run_root dnf install -y "${pkgs[@]}"
      ;;
    debian)
      run_root env DEBIAN_FRONTEND=noninteractive apt-get update -y
      run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y "${pkgs[@]}"
      ;;
    macos)
      command -v brew >/dev/null 2>&1 || die "Homebrew requis sur macOS (https://brew.sh)."
      brew install "${pkgs[@]}"
      ;;
    linux-other)
      if command -v pacman >/dev/null 2>&1; then
        run_root pacman -S --needed --noconfirm "${pkgs[@]}"
      elif command -v zypper >/dev/null 2>&1; then
        run_root zypper --non-interactive install -y "${pkgs[@]}"
      else
        die "Gestionnaire de paquets non reconnu. Installez : ${pkgs[*]}"
      fi
      ;;
    *)
      die "Installation auto non prise en charge sur $os pour : ${pkgs[*]}"
      ;;
  esac
}

install_node() {
  local os
  os="$(detect_os_family)"
  case "$os" in
    fedora)
      if run_root dnf install -y nodejs npm >/dev/null 2>&1 && node_ok; then
        return 0
      fi
      if run_root dnf install -y nodejs22 nodejs22-npm >/dev/null 2>&1; then
        return 0
      fi
      run_root dnf install -y nodejs20 nodejs20-npm
      ;;
    debian)
      run_root env DEBIAN_FRONTEND=noninteractive apt-get update -y
      run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y ca-certificates curl gnupg || true
      if ! node_ok; then
        log "Mise a niveau Node.js 22.x (NodeSource) pour Debian/Ubuntu..."
        curl -fsSL https://deb.nodesource.com/setup_22.x | run_root bash -
        run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y nodejs
      fi
      ;;
    macos)
      brew install node
      ;;
    windows)
      if command -v winget >/dev/null 2>&1; then
        winget install --id OpenJS.NodeJS.LTS --exact --accept-source-agreements --accept-package-agreements --silent
      elif command -v choco >/dev/null 2>&1; then
        choco install -y nodejs-lts
      elif command -v scoop >/dev/null 2>&1; then
        scoop install nodejs-lts
      else
        die "Installer Node.js 20+ manuellement (winget/choco/scoop introuvable)."
      fi
      ;;
    *)
      install_packages nodejs npm
      ;;
  esac
}

install_compose_engine() {
  local os
  os="$(detect_os_family)"
  case "$os" in
    fedora)
      install_packages podman podman-compose
      ;;
    debian)
      run_root env DEBIAN_FRONTEND=noninteractive apt-get update -y
      if ! run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y podman podman-compose 2>/dev/null; then
        log "podman-compose absent des depots APT : utilisation de l'alternative Docker Compose..."
        run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io docker-compose-v2 2>/dev/null \
          || run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io docker-compose
      fi
      ;;
    macos)
      brew install podman podman-compose
      if [ -z "$(podman machine list --quiet 2>/dev/null || true)" ]; then
        podman machine init || true
      fi
      podman machine start || true
      ;;
    windows)
      if command -v winget >/dev/null 2>&1; then
        winget install --id Docker.DockerDesktop --exact --accept-source-agreements --accept-package-agreements --silent \
          || winget install --id RedHat.Podman-Desktop --exact --accept-source-agreements --accept-package-agreements --silent
      elif command -v choco >/dev/null 2>&1; then
        choco install -y docker-desktop || choco install -y podman-desktop
      else
        die "Installer Docker Desktop ou Podman Desktop sur Windows."
      fi
      ;;
    *)
      install_packages podman podman-compose
      ;;
  esac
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
  local need_curl=0 need_compose=0 need_node=0

  command -v curl >/dev/null 2>&1 || need_curl=1
  compose_ok || need_compose=1
  node_ok || need_node=1
  if ! command -v npm >/dev/null 2>&1 || ! command -v npx >/dev/null 2>&1; then
    need_node=1
  fi

  if [ "$need_curl" -eq 0 ] && [ "$need_compose" -eq 0 ] && [ "$need_node" -eq 0 ]; then
    ensure_podman_socket
    log "Dependances systeme presentes (Compose, Node 20+, npm, curl)."
    return 0
  fi

  log "Installation automatique des dependances manquantes ($(detect_os_family))..."
  if [ "$need_curl" -eq 1 ] && [ "$(detect_os_family)" != "windows" ]; then
    install_packages curl || die "Echec installation curl."
  fi
  if [ "$need_node" -eq 1 ]; then
    install_node || die "Echec installation Node.js 20+."
  fi
  if [ "$need_compose" -eq 1 ]; then
    install_compose_engine || die "Echec installation Podman/Docker Compose."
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
