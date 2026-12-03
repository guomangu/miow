# ai-hybrid-factory

Architecture unifiee de boucle de developpement IA hybride (**Fedora 44 Podman 5+ rootless <-> GPU Vast.ai RTX 3090/4090 <-> Git**), integree nativement au monorepo **Expo / Hono / Harvester** et compatible avec la stack VPS **`iCMSVPS` / `cms-host-platform`**.

## Architecture des Roles IA & Services

- **Hote Fedora 44 (Antigravity + Gemini Neon High) :** detient exclusivement les vrais secrets dans `.env`, execute la stack conteneurisee Podman 5+ rootless (`compose.yaml`, `./start.sh`, `./stop.sh`) avec labels SELinux `:z`, realloue les ports libres (`scripts/select-ports.sh`), execute `tests/integration/`, anonymise `fixtures/`, pilote la QA **BrowserOS neo** sur `localhost` et orchestre les ameliorations (`scripts/improvement_loop.py`, `scripts/neo_doc_planner.py`).
- **Worker GPU Vast.ai (RTX 3090 / 4090) :** recoit uniquement les dossiers non sensibles et `.env.mock` (renomme `.env`), demarre **PostgreSQL 16 + PostGIS** et **Redis 7** nativement sans `systemd` ni Podman-in-Docker (`scripts/run_gpu_task.sh`), puis execute `qwen2.5-coder:32b` (`scripts/gpu_dev_loop.py`) borne a `26m` avec pipeline de validation en 5 etapes (`tsc --noEmit`, sync SQL/Drizzle, serveur mock `:3999` + Hono `:3000` + Harvester `:3001`, `tests/unit/`, build Expo Web).
- **Compatibilite `iCMSVPS` :** synchronisation et audit etendus aux dossiers `containers/`, `bootstrap/`, `control-plane/`, `templates/`, `mcp-server/`, `fossbilling/`, `install.sh`, `uninstall.sh` et validation multi-langages (`py_compile`, `pytest`, `bash -n`, `php -l`).

## Structure du Monorepo

```text
ai-hybrid-factory/
├── .env                          # [LOCAL FEDORA UNIQUEMENT] Vrais secrets & ports dynamiques
├── .env.mock                     # [SYNCHRONISE GPU] Variables simulees completes
├── .gitignore                    # Exclusions App + Factory (.env, frontend/.env, data, .logs, dist, .CYCLE_COUNT, .DONE)
├── compose.yaml                  # Stack Podman 5+ rootless (docker.io/..., service_started, restart: always, :z)
├── start.sh / stop.sh            # Bootstrap & arret autonomes ($# -eq 0 strict)
├── package.json                  # Workspaces Node (frontend, backend, harvester)
├── config/factory.conf           # Parametres usine (TASK_MODE, MAX_CYCLES=6, CYCLE_TIMEOUT_GPU=26m, VAST_MAX_DPH=0.20, OLLAMA_MODEL)
├── docs/                         # ARCHITECTURE.md, NEXT_SPRINT.md, CYCLE_REPORT.md, VISUAL_DEFECTS_REPORT.md, IMPROVEMENT_AUDIT.md
├── fixtures/example/             # sample_response.json anonymise
├── frontend/                     # Expo ~57, React 19.2, RN 0.86, Expo Router ~57 (RS_API_BASE_URL)
├── backend/                      # Hono ^4.13, Zod ^4.6, Drizzle ^0.45 (backend/src/db/)
├── harvester/                    # BullMQ ^5.81, Zod ^4.6, symlink shared-db -> ../backend/src/db
├── infra/                        # Dockerfiles qualifies (docker.io/node:22-alpine)
├── scripts/                      # Scripts App (git-update, select-ports, sync-urls, serve-static...) + Scripts Factory
└── tests/
    ├── mocks/external_api_server.mjs  # Serveur HTTP Node natif (:3999) lisant fixtures/<source>/sample_response.json
    ├── unit/                          # Tests unitaires (.py et .test.ts)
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

# 3. Serveur de mock externe hors-ligne (port 3999)
node tests/mocks/external_api_server.mjs

# 4. Boucle hybride Fedora <-> Vast.ai
scripts/vast_supervisor.sh                # 1 cycle complet
scripts/vast_supervisor.sh --autonomous   # boucle autonome bornee par MAX_CYCLES et budget
scripts/antigravity_hook.sh               # declencheur Git (respecte .DONE, MAX_CYCLES et [skip-factory])
scripts/antigravity_hook.sh --qa          # QA localhost + BrowserOS + audit Copier et Faire Mieux
```

## Garantes Critiques (Voir `docs/ARCHITECTURE.md`)

- **Zero-Secret on GPU :** jamais de `.env` local, de `data/` ou de secrets dans `EXPO_PUBLIC_*`.
- **Symlink `harvester/shared-db` :** preserve par `rsync -az` (sans `-L`), verifie apres rapatriement et monte en lecture seule (`./backend/src/db:/app/shared-db:ro,z`) dans `compose.yaml`.
- **Pieges Bash #30 et #31 :** `set -euo pipefail` + `trap ERR`, aucun `| head` et aucune expression `A && B` en fin de fonction.
