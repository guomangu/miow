#!/usr/bin/env bash
set -euo pipefail
trap 'echo "[ERR] ${BASH_SOURCE[0]}:${LINENO} : ${BASH_COMMAND}" >&2' ERR

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FACTORY_DIR="$ROOT_DIR/ai-hybrid-factory"
PYTHON_BIN="python3"

case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) export PATH="$HOME/.local/bin:$PATH" ;;
esac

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
    die "Droits administrateur indisponibles pour installer les paquets requis : $*"
  fi
  return 0
}

pip_install() {
  local pkg="$1"
  if [ "$pkg" = "vastai" ] && command -v vastai >/dev/null 2>&1 && vastai --version >/dev/null 2>&1; then
    log "CLI vastai deja installe : $(vastai --version 2>/dev/null || echo ok)"
    return 0
  fi
  if command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    if "$PYTHON_BIN" -m pip install --user "$pkg" >/dev/null 2>&1; then
      log "Paquet Python installe (user) : $pkg"
    elif "$PYTHON_BIN" -m pip install --user --break-system-packages "$pkg" >/dev/null 2>&1; then
      log "Paquet Python installe (user --break-system-packages) : $pkg"
    elif "$PYTHON_BIN" -m pip install "$pkg" >/dev/null 2>&1; then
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
    if docker compose version >/dev/null 2>&1 || command -v docker-compose >/dev/null 2>&1; then
      return 0
    fi
  fi
  return 1
}

ensure_podman_socket() {
  if ! command -v podman >/dev/null 2>&1; then
    return 0
  fi
  if [ -n "${XDG_RUNTIME_DIR:-}" ] && command -v systemctl >/dev/null 2>&1; then
    systemctl --user enable --now podman.socket >/dev/null 2>&1 || true
  fi
  return 0
}

install_fedora() {
  log "Distribution detectee : Fedora"
  local missing=()
  command -v git >/dev/null 2>&1 || missing+=(git)
  command -v python3 >/dev/null 2>&1 || missing+=(python3)
  if command -v python3 >/dev/null 2>&1; then
    python3 -m pip --version >/dev/null 2>&1 || missing+=(python3-pip)
  else
    missing+=(python3-pip)
  fi
  command -v rsync >/dev/null 2>&1 || missing+=(rsync)
  command -v ssh >/dev/null 2>&1 || missing+=(openssh-clients)
  command -v curl >/dev/null 2>&1 || missing+=(curl)
  if ! compose_ok; then
    command -v podman >/dev/null 2>&1 || missing+=(podman)
    missing+=(podman-compose)
  fi
  if ! node_major_ok || ! command -v npm >/dev/null 2>&1 || ! command -v npx >/dev/null 2>&1; then
    missing+=(nodejs npm)
  fi

  if [ "${#missing[@]}" -gt 0 ]; then
    log "Installation des paquets Fedora manquants : ${missing[*]}"
    run_root dnf install -y "${missing[@]}"
  else
    log "Tous les paquets systeme Fedora requis sont deja installes."
  fi
  ensure_podman_socket
  pip_install vastai
  return 0
}

install_debian() {
  log "Distribution detectee : Debian/Ubuntu"
  local missing=()
  command -v curl >/dev/null 2>&1 || missing+=(ca-certificates curl gnupg)
  command -v git >/dev/null 2>&1 || missing+=(git)
  command -v python3 >/dev/null 2>&1 || missing+=(python3)
  if command -v python3 >/dev/null 2>&1; then
    python3 -m pip --version >/dev/null 2>&1 || missing+=(python3-pip python3-venv)
  else
    missing+=(python3-pip python3-venv)
  fi
  command -v rsync >/dev/null 2>&1 || missing+=(rsync)
  command -v ssh >/dev/null 2>&1 || missing+=(openssh-client)

  local need_compose=0
  compose_ok || need_compose=1
  local need_node=0
  node_major_ok || need_node=1
  if ! command -v npm >/dev/null 2>&1 || ! command -v npx >/dev/null 2>&1; then
    need_node=1
  fi

  if [ "${#missing[@]}" -gt 0 ] || [ "$need_compose" -eq 1 ]; then
    run_root apt-get update
    if [ "${#missing[@]}" -gt 0 ]; then
      run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y "${missing[@]}"
    fi
    if [ "$need_compose" -eq 1 ]; then
      if ! apt-cache show podman-compose >/dev/null 2>&1; then
        run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io docker-compose-v2 2>/dev/null \
          || run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io docker-compose || true
      else
        run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y podman podman-compose \
          || run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io docker-compose-v2 || true
      fi
    fi
  fi

  if [ "$need_node" -eq 1 ]; then
    log "Installation Node.js 22.x (NodeSource) sur Debian/Ubuntu..."
    curl -fsSL https://deb.nodesource.com/setup_22.x | run_root bash -
    run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y nodejs
  fi
  ensure_podman_socket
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
      if [ -x /opt/homebrew/bin/brew ]; then
        eval "$(/opt/homebrew/bin/brew shellenv)"
      fi
    fi
  fi
  local missing=()
  command -v git >/dev/null 2>&1 || missing+=(git)
  command -v python3 >/dev/null 2>&1 || missing+=(python3)
  command -v rsync >/dev/null 2>&1 || missing+=(rsync)
  compose_ok || missing+=(podman podman-compose)
  node_major_ok || missing+=(node)
  if [ "${#missing[@]}" -gt 0 ]; then
    brew install "${missing[@]}"
  fi
  if command -v podman >/dev/null 2>&1 && ! docker info >/dev/null 2>&1; then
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

install_node_deps_if_needed() {
  local target="$1"
  if [ ! -f "$target/package.json" ] || ! command -v npm >/dev/null 2>&1; then
    return 0
  fi
  if [ -d "$target/node_modules" ] && { [ -x "$target/node_modules/.bin/tsx" ] || [ -x "$target/backend/node_modules/.bin/tsx" ]; }; then
    return 0
  fi
  log "Installation des dependances Node dans $target..."
  if [ -f "$target/package-lock.json" ]; then
    (cd "$target" && npm ci --no-audit --no-fund) || (cd "$target" && npm install --no-audit --no-fund) || warn "npm ci/install echoue dans $target"
  else
    (cd "$target" && npm install --no-audit --no-fund) || warn "npm install echoue dans $target"
  fi
  return 0
}

scaffold_factory() {
  log "Initialisation de $FACTORY_DIR (monorepo unifie)"
  mkdir -p "$FACTORY_DIR"/{config,docs,fixtures/example,frontend,backend/src/db,harvester,infra,scripts,tests/mocks,tests/unit,tests/integration,outputs_ia,logs/history,.logs}

  # shellcheck source=ai-hybrid-factory/scripts/common.sh
  source "$FACTORY_DIR/scripts/common.sh"

  if [ -d "$FACTORY_DIR/harvester" ] && [ -d "$FACTORY_DIR/backend/src/db" ]; then
    ensure_symlink_or_copy "../backend/src/db" "$FACTORY_DIR/harvester/shared-db" "$FACTORY_DIR/backend/src/db"
  fi

  if [ ! -f "$FACTORY_DIR/.env" ]; then
    if [ -f "$FACTORY_DIR/.env.example" ]; then
      cp "$FACTORY_DIR/.env.example" "$FACTORY_DIR/.env"
      chmod 600 "$FACTORY_DIR/.env" 2>/dev/null || true
      log ".env initialise depuis .env.example (renseigner vos cles localement dans .env)"
    elif [ -f "$FACTORY_DIR/.env.mock" ]; then
      cp "$FACTORY_DIR/.env.mock" "$FACTORY_DIR/.env"
      chmod 600 "$FACTORY_DIR/.env" 2>/dev/null || true
      warn ".env initialise depuis .env.mock (.env.example absent)"
    fi
  else
    chmod 600 "$FACTORY_DIR/.env" 2>/dev/null || true
  fi

  load_factory_config "$FACTORY_DIR"
  local target_dir
  target_dir="$(resolve_target_project_dir "$FACTORY_DIR")"

  if [ "$target_dir" != "$FACTORY_DIR" ] && [ -d "$target_dir" ]; then
    log "Projet cible externe detecte : $target_dir"
    if [ -d "$target_dir/harvester" ] && [ -d "$target_dir/backend/src/db" ]; then
      ensure_symlink_or_copy "../backend/src/db" "$target_dir/harvester/shared-db" "$target_dir/backend/src/db"
    fi
    chmod +x "$target_dir"/start.sh "$target_dir"/stop.sh "$target_dir"/scripts/*.sh 2>/dev/null || true
    for f in "$target_dir"/start.sh "$target_dir"/stop.sh "$target_dir"/scripts/*.sh; do
      if [ -e "$f" ]; then
        bash -n "$f"
      fi
    done
    install_node_deps_if_needed "$target_dir"
  fi

  install_node_deps_if_needed "$FACTORY_DIR"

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
  if command -v node >/dev/null 2>&1; then
    for f in "$FACTORY_DIR"/scripts/*.mjs; do
      if [ -e "$f" ]; then
        node --check "$f"
      fi
    done
  fi
  if [ -f "$FACTORY_DIR/scripts/env_loader.py" ]; then
    "$PYTHON_BIN" "$FACTORY_DIR/scripts/env_loader.py" --workdir "$FACTORY_DIR" --validate
  fi
  log "Verification syntaxique et validation de configuration : OK"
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
    log "vastai CLI disponible : $(vastai --version 2>/dev/null || echo version inconnue)"
    if [ -n "${VAST_API_KEY:-}" ] && [[ "${VAST_API_KEY}" != mock-* ]]; then
      vastai set api-key "$VAST_API_KEY" >/dev/null 2>&1 || true
    fi
  else
    warn "vastai CLI non detecte dans le PATH (verifier ~/.local/bin)"
  fi
  log "Installation terminee. Point d'entree : ai-hybrid-factory/scripts/vast_supervisor.sh"
  return 0
}

main "$@"
