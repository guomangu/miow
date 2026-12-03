# ai-hybrid-factory

Architecture unifiee de boucle de developpement IA hybride (**Fedora 44 Podman 5+ rootless <-> GPU Vast.ai RTX 3090/4090 <-> Git**), integree nativement au monorepo **Expo / Hono / Harvester** et compatible avec la stack VPS **`iCMSVPS` / `cms-host-platform`**.

> Voir le manifeste complet du stack optimal (Qualite / Prix / Temps) dans [../README.md](../README.md) et la reference technique vivante dans [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Architecture des Roles IA & Services

- **Hote Multi-OS (Fedora 44 / Debian / macOS / Windows -> Secrets, Integration & QA BrowserOS) :** detient exclusivement les vrais secrets dans `.env`, execute la stack conteneurisee Podman rootless ou Docker Compose (`compose.yaml`, `./start.sh` / `.\start.ps1`, `./stop.sh` / `.\stop.ps1`), realloue les ports libres (`scripts/select-ports.sh`), execute `tests/integration/`, anonymise `fixtures/`, pilote la QA **BrowserOS neo** sur `localhost` (`data-agent-*` + `CustomEvent`) et orchestre le cadrage/amelioration (`scripts/improvement_loop.py`, `scripts/neo_doc_planner.py`).
- **Worker GPU Vast.ai (RTX 3090 / 4090 — Multi-Agent Autonome) :** recoit uniquement les dossiers non sensibles et `.env.mock` (renomme `.env`), demarre **PostgreSQL 16 + PostGIS** et **Redis 7** nativement sans `systemd` (`scripts/run_gpu_task.sh`), et garde **un modele 32B unique resident en VRAM** (`OLLAMA_NUM_PARALLEL=3` ou vLLM prefix caching) pour executer :
  1. `GPU Sprint Planner` (`scripts/gpu_planner.py`) : enchaine plusieurs micro-sprints autonomes depuis `docs/WHITE_PAPER.md` + `logs/gpu_memory.json` (avec Memory Condenser + suivi tokens) sans appeler Gemini Neon.
  2. `Contract Lead` + Workers paralleles (`scripts/gpu_multiagent.py`) : verrouille `backend/src/db/schema.ts` + `docs/openapi.json`, puis code `backend/`, `harvester/` et `frontend/` en sandboxes disjointes avec Repo Map (`scripts/repo_map.py`) et DB/Redis isoles par worker.
  3. Boucle *Zero Erreur* + `QA & Security Auditor` (`scripts/gpu_runners.py`, `scripts/gpu_planner.py`) : timeouts stricts, capture des stack traces runtime (`logs/ephemeral_*.log`), editions flexibles sans ambiguite (`apply_flexible_edit`), `PolicyGuard` temps reel, `StuckDetector` anti-oscillation, et audit du diff avant cloture.
- **Compatibilite `iCMSVPS` :** synchronisation et audit etendus aux dossiers `containers/`, `bootstrap/`, `control-plane/`, `templates/`, `mcp-server/`, `fossbilling/`, `install.sh`, `uninstall.sh` et validation multi-langages (`py_compile`, `pytest`, `bash -n`, `php -l`).

## Structure du Monorepo

```text
ai-hybrid-factory/
├── .env                          # [LOCAL FEDORA UNIQUEMENT] Vrais secrets & ports dynamiques
├── .env.mock                     # [SYNCHRONISE GPU] Variables simulees completes
├── .vscode/                      # Configuration IDE reproductible (organizeImports, extensions)
├── compose.yaml                  # Stack Podman 5+ rootless (docker.io/..., service_started, restart: always, :z)
├── start.sh / stop.sh            # Bootstrap & arret autonomes ($# -eq 0 strict)
├── package.json                  # Workspaces Node (frontend, backend, harvester)
├── config/factory.conf           # Parametres usine (Multi-Agent GPU, parallelisme, timeouts, budget, QA)
├── docs/                         # WHITE_PAPER.md, ARCHITECTURE.md, NEXT_SPRINT.md, openapi.json, rapports
├── fixtures/example/             # sample_response.json anonymise
├── frontend/                     # Expo ~57, Theme, AtomicActionCard, agentProps/CustomEvent, offline-queue
├── backend/                      # Hono ^4.13, Zod ^4.6, Drizzle ^0.45, GeoHash-6 TTL 24h, /openapi.json
├── harvester/                    # BullMQ ^5.81, spatial-buffer, executeBatch, symlink shared-db
├── infra/                        # Dockerfiles qualifies (docker.io/node:22-alpine)
├── scripts/                      # Supervision, Multi-Agent GPU (context/runners/planner), QA BrowserOS, reset
└── tests/
    ├── mocks/external_api_server.mjs  # Serveur HTTP Node natif (:3999)
    ├── unit/                          # Tests unitaires Python & TS/Node (proteges SHA-256)
    └── integration/                   # Tests d'integration Fedora (.env reel, ports dynamiques)
```

## Demarrage & Utilisation

```bash
# 1. Installation des dependances systeme (depuis la racine du depot parent)
./install.sh

# 2. Demarrage / arret de la stack locale Podman rootless sur Fedora 44
cd ai-hybrid-factory
./start.sh
./stop.sh

# 3. Generer le contrat OpenAPI & verifier les tests sans dependances externes
node scripts/generate_openapi.mjs
python3 -m unittest discover -s tests/unit -p 'test_*.py' -v
node --experimental-strip-types --test tests/unit/contracts.test.ts

# 4. Boucle hybride Fedora <-> Vast.ai (single ou multi-heures autonome)
scripts/vast_supervisor.sh
scripts/vast_supervisor.sh --autonomous
scripts/antigravity_hook.sh --qa          # QA localhost + BrowserOS + audit Copier et Faire Mieux
node scripts/reset_project.mjs --dry-run  # Previsualiser la reinitialisation d'etat runtime
```

## Garanties Critiques (Voir `docs/ARCHITECTURE.md`)

- **Zero-Secret on GPU :** jamais de `.env` local, de `data/` ou de secrets dans `EXPO_PUBLIC_*`.
- **Symlink `harvester/shared-db` :** preserve par `rsync -az` (sans `-L`), verifie apres rapatriement et monte en lecture seule (`./backend/src/db:/app/shared-db:ro,z`) dans `compose.yaml`.
- **Modularite & Garde-fous :** fichiers applicatifs `<= 100` lignes, `README.md` par module, timeouts par outil, neutralisation des proxys loopback et protection SHA-256 de `tests/unit/`.
- **Pieges Bash #30 et #31 :** `set -euo pipefail` + `trap ERR`, aucun `| head` et aucune expression `A && B` en fin de fonction.
