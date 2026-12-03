#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FACTORY_DIR="$ROOT_DIR/ai-hybrid-factory"
PYTHON_BIN="python3"

log() { printf '[install] %s\n' "$*"; }
warn() { printf '[install] AVERTISSEMENT: %s\n' "$*" >&2; }
die() { printf '[install] ERREUR: %s\n' "$*" >&2; exit 1; }

detect_os() {
  case "$(uname -s)" in
    Linux*)
      if [ -r /etc/fedora-release ] || command -v dnf >/dev/null 2>&1; then
        echo "fedora"
      elif [ -r /etc/debian_version ] || command -v apt-get >/dev/null 2>&1; then
        echo "debian"
      else
        echo "linux-other"
      fi
      ;;
    Darwin*) echo "macos" ;;
    MINGW*|MSYS*|CYGWIN*) echo "windows" ;;
    *) echo "unknown" ;;
  esac
}

pip_install() {
  local pkg="$1"
  if command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    if "$PYTHON_BIN" -m pip install --user "$pkg" 2>/dev/null; then
      log "Paquet Python installe (user) : $pkg"
    elif "$PYTHON_BIN" -m pip install --user --break-system-packages "$pkg" 2>/dev/null; then
      log "Paquet Python installe (user --break-system-packages) : $pkg"
    elif "$PYTHON_BIN" -m pip install "$pkg" 2>/dev/null; then
      log "Paquet Python installe (systeme) : $pkg"
    else
      warn "Installation du paquet Python '$pkg' impossible"
    fi
  else
    warn "$PYTHON_BIN introuvable : paquet '$pkg' ignore"
  fi
  return 0
}

node_major_ok() {
  if ! command -v node >/dev/null 2>&1; then
    return 1
  fi
  local maj
  maj="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
  [ "${maj:-0}" -ge 20 ] 2>/dev/null
}

install_fedora() {
  log "Distribution detectee : Fedora"
  sudo dnf install -y git python3 python3-pip rsync openssh-clients podman podman-compose nodejs npm
  pip_install vastai
  return 0
}

install_debian() {
  log "Distribution detectee : Debian/Ubuntu"
  sudo apt-get update
  sudo apt-get install -y ca-certificates curl gnupg git python3 python3-pip python3-venv rsync openssh-client
  if ! apt-cache show podman-compose >/dev/null 2>&1; then
    sudo apt-get install -y docker.io docker-compose-v2 2>/dev/null || sudo apt-get install -y docker.io docker-compose || true
  else
    sudo apt-get install -y podman podman-compose || sudo apt-get install -y docker.io docker-compose-v2 || true
  fi
  if ! node_major_ok; then
    log "Installation Node.js 22.x (NodeSource) sur Debian/Ubuntu..."
    curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
    sudo apt-get install -y nodejs
  fi
  pip_install vastai
  return 0
}

install_macos() {
  log "Systeme detecte : macOS"
  if ! command -v brew >/dev/null 2>&1; then
    if [ -x /opt/homebrew/bin/brew ]; then
      eval "$(/opt/homebrew/bin/brew shellenv)"
    elif [ -x /usr/local/bin/brew ]; then
      eval "$(/usr/local/bin/brew shellenv)"
    else
      log "Installation non interactive de Homebrew"
      NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
      [ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)" || true
    fi
  fi
  brew install git python3 rsync podman podman-compose node
  if ! docker info >/dev/null 2>&1; then
    if [ -z "$(podman machine list --quiet 2>/dev/null || true)" ]; then
      podman machine init || true
    fi
    podman machine start || true
  fi
  pip_install vastai
  return 0
}

install_windows() {
  log "Systeme detecte : Windows (Git Bash / MSYS)"
  if command -v winget >/dev/null 2>&1; then
    winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent || warn "winget : git non installe"
    winget install --id Python.Python.3.12 --exact --accept-source-agreements --accept-package-agreements --silent || warn "winget : python non installe"
    winget install --id OpenJS.NodeJS.LTS --exact --accept-source-agreements --accept-package-agreements --silent || warn "winget : nodejs non installe"
    winget install --id Microsoft.OpenSSH --accept-source-agreements --accept-package-agreements --silent || true
    winget install --id Docker.DockerDesktop --exact --accept-source-agreements --accept-package-agreements --silent \
      || winget install --id RedHat.Podman-Desktop --exact --accept-source-agreements --accept-package-agreements --silent \
      || true
  elif command -v choco >/dev/null 2>&1; then
    choco install -y git python3 nodejs-lts openssh rsync docker-desktop || true
  elif command -v scoop >/dev/null 2>&1; then
    scoop install git python nodejs-lts openssh rsync || true
  else
    die "Aucun gestionnaire de paquets detecte (winget, choco ou scoop requis)"
  fi
  if command -v py >/dev/null 2>&1; then
    PYTHON_BIN="py"
  elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="python"
  fi
  pip_install vastai
  pip_install podman-compose || true
  return 0
}

scaffold_factory() {
  log "Initialisation de $FACTORY_DIR (monorepo unifie)"
  mkdir -p "$FACTORY_DIR"/{config,docs,fixtures/example,frontend,backend/src/db,harvester,infra,scripts,tests/mocks,tests/unit,tests/integration,outputs_ia,logs/history,.logs}
  if [ -d "$FACTORY_DIR/harvester" ] && [ -d "$FACTORY_DIR/backend/src/db" ]; then
    # shellcheck source=ai-hybrid-factory/scripts/common.sh
    source "$FACTORY_DIR/scripts/common.sh"
    ensure_symlink_or_copy "../backend/src/db" "$FACTORY_DIR/harvester/shared-db" "$FACTORY_DIR/backend/src/db"
  fi
  if [ ! -f "$FACTORY_DIR/.env" ] && [ -f "$FACTORY_DIR/.env.mock" ]; then
    cp "$FACTORY_DIR/.env.mock" "$FACTORY_DIR/.env"
    log ".env initialise depuis .env.mock (remplacer les secrets uniquement dans .env local)"
  fi
  chmod +x "$FACTORY_DIR"/start.sh "$FACTORY_DIR"/stop.sh "$FACTORY_DIR"/scripts/*.sh "$FACTORY_DIR"/scripts/*.py "$FACTORY_DIR"/scripts/*.mjs "$ROOT_DIR/install.sh" 2>/dev/null || true

  local f
  for f in "$FACTORY_DIR"/start.sh "$FACTORY_DIR"/stop.sh "$FACTORY_DIR"/scripts/*.sh "$ROOT_DIR/install.sh"; do
    if [ -e "$f" ]; then
      bash -n "$f"
    fi
  done
  for f in "$FACTORY_DIR"/scripts/*.py; do
    if [ -e "$f" ]; then
      "$PYTHON_BIN" -m py_compile "$f"
    fi
  done
  log "Verification syntaxique des scripts : OK"
  return 0
}

main() {
  local os
  os="$(detect_os)"
  log "OS detecte : $os"
  case "$os" in
    fedora) install_fedora ;;
    debian) install_debian ;;
    macos) install_macos ;;
    windows) install_windows ;;
    linux-other)
      if command -v apt-get >/dev/null 2>&1; then
        install_debian
      else
        install_fedora
      fi
      ;;
    *) die "OS non supporte : $os" ;;
  esac
  scaffold_factory
  if command -v vastai >/dev/null 2>&1; then
    log "vastai CLI disponible : $(vastai version 2>/dev/null || echo version inconnue)"
  else
    warn "vastai CLI non detecte dans le PATH (verifier ~/.local/bin)"
  fi
  log "Installation terminee. Point d'entree : ai-hybrid-factory/scripts/vast_supervisor.sh"
  return 0
}

main "$@"
