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

install_fedora() {
  log "Distribution detectee : Fedora"
  sudo dnf install -y git python3 python3-pip rsync openssh-clients podman podman-compose nodejs npm
  pip_install vastai
  return 0
}

install_debian() {
  log "Distribution detectee : Debian/Ubuntu"
  sudo apt-get update
  sudo apt-get install -y git python3 python3-pip python3-venv rsync openssh-client podman nodejs npm
  pip_install podman-compose
  pip_install vastai
  return 0
}

install_macos() {
  log "Systeme detecte : macOS"
  if ! command -v brew >/dev/null 2>&1; then
    log "Installation non interactive de Homebrew"
    NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  fi
  brew install git python3 rsync podman podman-compose node
  pip_install vastai
  return 0
}

install_windows() {
  log "Systeme detecte : Windows (Git Bash / MSYS)"
  if command -v winget >/dev/null 2>&1; then
    winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements --silent || warn "winget : git non installe"
    winget install --id Python.Python.3.12 --exact --accept-source-agreements --accept-package-agreements --silent || warn "winget : python non installe"
    winget install --id Microsoft.OpenSSH --accept-source-agreements --accept-package-agreements --silent || true
  elif command -v choco >/dev/null 2>&1; then
    choco install -y git python3 openssh rsync
  elif command -v scoop >/dev/null 2>&1; then
    scoop install git python openssh rsync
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
  if [ -d "$FACTORY_DIR/harvester" ] && [ -d "$FACTORY_DIR/backend/src/db" ] && [ ! -L "$FACTORY_DIR/harvester/shared-db" ]; then
    rm -rf "$FACTORY_DIR/harvester/shared-db"
    ln -sfn ../backend/src/db "$FACTORY_DIR/harvester/shared-db"
  fi
  if [ ! -f "$FACTORY_DIR/.env" ] && [ -f "$FACTORY_DIR/.env.mock" ]; then
    cp "$FACTORY_DIR/.env.mock" "$FACTORY_DIR/.env"
    log ".env initialise depuis .env.mock (remplacer les secrets uniquement dans .env local)"
  fi
  chmod +x "$FACTORY_DIR"/start.sh "$FACTORY_DIR"/stop.sh "$FACTORY_DIR"/scripts/*.sh "$FACTORY_DIR"/scripts/*.py "$ROOT_DIR/install.sh" 2>/dev/null || true

  local f
  for f in "$FACTORY_DIR"/start.sh "$FACTORY_DIR"/stop.sh "$FACTORY_DIR"/scripts/*.sh "$ROOT_DIR/install.sh"; do
    if [ -e "$f" ]; then
      bash -n "$f"
    fi
  done
  for f in "$FACTORY_DIR"/scripts/*.py; do
    if [ -e "$f" ]; then
      python3 -m py_compile "$f"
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
