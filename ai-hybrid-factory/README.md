# ai-hybrid-factory

> **[POUR TOUT AGENT SUPERVISEUR IA]** : Au lancement, lisez intégralement [`docs/prompts_systeme/01_prompt_superviseur.md`](docs/prompts_systeme/01_prompt_superviseur.md), puis chaque fichier de `docs/` (chapitres `00` à `10`, prompts workers/sous-agents et `openapi.json`). Comparez ces documents au dépôt et à `.env`, exécutez `python3 scripts/env_loader.py --workdir . --preflight`, puis corrigez tout écart documentaire réel avant la planification.

Architecture unifiee de boucle de developpement IA hybride (**Hote Multi-OS Linux/macOS/Windows <-> GPU dedie Vast.ai configurable <-> Git**), compatible avec le monorepo integre **Expo / Hono / Harvester** comme avec tout projet cible externe configure via **`TARGET_PROJECT_DIR`** (ex. `../mon-projet`, `realstackCMS`, `iCMSVPS`).

> Voir le sommaire général dans [../README.md](../README.md), le modele d'environnement dans [.env.example](.env.example), le referentiel UX/UI TDAH-Friendly dans [docs/04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md](docs/04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md), le guide scripts dans [docs/06_GUIDE_FACTORY_ET_SCRIPTS.md](docs/06_GUIDE_FACTORY_ET_SCRIPTS.md) et la reference technique dans [docs/05_ARCHITECTURE.md](docs/05_ARCHITECTURE.md).

## Architecture des Roles IA & Services

- **Hôte Multi-OS (Linux Fedora/Debian, macOS, Windows → secrets, intégration et QA BrowserOS) :** détient les vrais secrets et paramètres dans `.env`, exécute la stack Podman rootless ou Docker Desktop, les tests locaux, l'anonymisation des fixtures et la sonde/QA BrowserOS lorsqu'elle est connectée. `improvement_loop.py` et `neo_doc_planner.py` produisent des objectifs mesurables, bornés et atomiques.
- **Worker GPU Vast.ai (GPU configurable via `GPU_QUERY`) :** reçoit les dossiers non sensibles, les consignes utiles et `.env.mock`; démarre PostgreSQL/PostGIS et Redis, puis garde le modèle configuré résident en VRAM. Sur le profil RealStackCMS observé : Ollama `qwen3-coder:30b`, `OLLAMA_NUM_PARALLEL=1` et `GPU_WORKERS=1`. Le nombre de workers reste piloté par `.env`; le plan n'en active pas davantage que le budget et la mémoire ne le permettent.
  1. `GPU Sprint Planner` (`scripts/gpu_planner.py`) découpe le backlog en micro-sprints atomiques avec fichiers cibles, critères de test et échéance.
  2. `Contract Gate` et `gpu_multiagent.py` exécutent les seuls workers activés par `GPU_WORKERS`, dans des sandboxes isolées, avec contrôles OpenAPI, tests et intégration protégée.
  3. Boucle *Zero Erreur* + `QA & Security Auditor` (`scripts/gpu_runners.py`, `scripts/gpu_planner.py`) : teardown `os.killpg`, capture runtime (`logs/ephemeral_*.log`), `apply_flexible_edit`, `PolicyGuard` etendu, `StuckDetector`, merge transactionnel avec rollback et re-audit QA.
- **Compatibilite `iCMSVPS` :** synchronisation et audit etendus aux dossiers `containers/`, `bootstrap/`, `control-plane/`, `templates/`, `mcp-server/`, `fossbilling/`, `install.sh`, `uninstall.sh` et validation multi-langages (`py_compile`, `pytest`, `bash -n`, `php -l`).

## Configuration Principale (`.env` / `.env.example`)

Copiez [`.env.example`](.env.example) vers `.env` (ou lancez `./start.sh` / `.\start.ps1`) pour tout configurer sans modifier le code :

- **Temps d'un cycle :** toujours lire `CYCLE_DURATION_MIN` dans `.env` (10 minutes observées), ainsi que la marge et les délais; un timeout GPU vide est calculé automatiquement.
- **Temps et budget :** `AUTONOMOUS_MAX_HOURS`, `MAX_CYCLES` et `MAX_BUDGET_USD` proviennent de `.env`; la limite la plus basse entre la configuration et l'autorisation de campagne s'applique. Pour cette campagne, plafond autorisé `3 USD` et plancher de crédit `10 USD`.
- **Carte graphique et LLM :** dernier profil validé `GPU_QUERY="RTX_3090"`, `VAST_STRICT_GPU=true`, `VAST_MIN_VRAM_GB=24`, `VAST_MAX_DPH="0.25"`, `OLLAMA_MODEL="qwen3-coder:30b"`. L'instance a été détruite par la garde financière après le cycle 46; aucune RTX 3090 n'est actuellement active.
- **Mémoire RTX 3090 :** profil observé `OLLAMA_NUM_CTX=8192`, `OLLAMA_KV_CACHE_TYPE="q8_0"`, `OLLAMA_NUM_PARALLEL=1`, `GPU_WORKERS=1`; vérifier le placement GPU et mesurer avant d'augmenter le contexte ou la concurrence.
- **Images / qualité Vast :** `VAST_OLLAMA_IMAGE` est prioritaire, `VAST_IMAGE` sert de repli ; `MIN_RELIABILITY` et `VAST_MIN_INET_DOWN` filtrent les offres.
- **Délais et reprises :** `GPU_TASK_WALL_TIMEOUT`, s'il est défini, couvre la préparation et le worker; sinon la limite est calculée depuis `CYCLE_DURATION_MIN`. Les timeouts Ollama et `SYNC_TRANSFER_RETRIES` bornent les blocages.
- **Cles des services & sujet :** `VAST_API_KEY`, `NEO_API_KEY`, `AUTH_SECRET`, `NOTIFY_WEBHOOK_URL`, `PROJECT_SUBJECT`, `COMPETITOR_REPOS`.

## Structure du Monorepo

```text
ai-hybrid-factory/
├── .env                          # [LOCAL UNIQUEMENT] Temps, GPU, cles services & ports dynamiques
├── .env.example                  # Modele complet documente de toutes les variables configurables
├── .env.mock                     # [SYNCHRONISE GPU] Variables simulees sans secrets
├── .vscode/                      # Configuration IDE reproductible (organizeImports, extensions)
├── compose.yaml                  # Stack Podman / Docker multi-OS (docker.io/..., :z)
├── start.sh / stop.sh            # Bootstrap & arret Linux/macOS/Git Bash ($# -eq 0 strict)
├── start.ps1 / stop.ps1          # Wrappers natifs Windows PowerShell
├── package.json                  # Workspaces Node (frontend, backend, harvester)
├── config/factory.conf           # Valeurs par defaut surchargeables par .env
├── docs/                         # 00_MESSAGE_INITIAL_IA.md, Chapitres 01..10 & openapi.json
├── fixtures/example/             # sample_response.json anonymise
├── frontend/                     # Expo ~57, Theme, AtomicActionCard, agentProps/CustomEvent, offline-queue DLQ
├── backend/                      # Hono ^4.13, Zod ^4.6, Drizzle ^0.45, GeoHash-6, security/rate-limit, /openapi.json
├── harvester/                    # BullMQ ^5.81, spatial-buffer, cache-invalidation, executeBatch, shared-db
├── infra/                        # Dockerfiles qualifies (docker.io/node:22-alpine)
├── scripts/                      # Supervision, rapprochement budget, Multi-Agent GPU, transactions, QA, reset
└── tests/
    ├── mocks/external_api_server.mjs  # Serveur HTTP Node natif (MOCK_API_PORT)
    ├── unit/                          # Tests unitaires Python & TS/Node (proteges SHA-256)
    └── integration/                   # Tests d'integration hote (.env reel, ports dynamiques)
```

## Demarrage & Utilisation

```bash
# 1. Installation des dependances systeme multi-OS (Windows PowerShell: .\install.ps1)
./install.sh

# 2. Demarrage / arret de la stack locale (Windows PowerShell: .\start.ps1 / .\stop.ps1)
cd ai-hybrid-factory
./start.sh
./stop.sh

# 3. Generer/verifier le contrat OpenAPI, le lint et les tests unitaires
npm run typecheck
npm run test
npm run lint
python3 -m unittest discover -s tests/unit -p 'test_*.py' -v
node scripts/generate_openapi.mjs --check

# 4. Boucle hybride Multi-OS <-> Vast.ai (1 cycle ou mode autonome multi-heures)
scripts/vast_supervisor.sh
scripts/vast_supervisor.sh --autonomous
scripts/antigravity_hook.sh --qa          # QA localhost + BrowserOS + audit Copier et Faire Mieux
node scripts/reset_project.mjs --dry-run  # Previsualiser la reinitialisation d'etat runtime
```

## Garanties Critiques (Voir `docs/05_ARCHITECTURE.md`, `docs/04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` et `docs/00_MESSAGE_INITIAL_IA.md`)

- **Zero-Secret on GPU :** jamais de `.env` local, de `data/` ou de secrets dans `EXPO_PUBLIC_*`.
- **Symlink `harvester/shared-db` :** preserve par `rsync -az` (sans `-L`), verifie apres rapatriement et monte en lecture seule (`./backend/src/db:/app/shared-db:ro,z`) dans `compose.yaml`.
- **Modularite & Garde-fous :** fichiers applicatifs `<= 100` lignes, `README.md` par module, timeouts par outil, neutralisation des proxys loopback et protection SHA-256 de `tests/unit/`.
- **Pieges Bash #30 et #31 :** `set -euo pipefail` + `trap ERR`, aucun `| head` et aucune expression `A && B` en fin de fonction.
- **Structured Outputs stricts :** schema moteur (Ollama `format` / vLLM `response_format.json_schema`), validation `WORKER_PLAN_JSON_SCHEMA` en mode edition, dump `logs/bad_json/` et 1 micro-retry.
- **Sandboxes hermétiques :** `PATH` déterministe, `tsc --pretty false`, `vitest --reporter=json`, Pre-Flight Baseline avant tout token GPU.
- **Transactions Git :** worktrees `worker/<sprint>/<worker>`, tags `verified/*`, patches `.factory_artifacts/verified/` et merge incrémental sans rollback global.
- **Supervision résiliente :** verrou noyau `flock`, SSH keepalive mono-flux, rapatriement `git bundle` non destructif, `scripts/vast_supervisor.sh --help`.
- **Hôtes Vast hétérogènes :** classement par fiabilité/réseau/performance, image Ollama prioritaire, repli générique, reprise rsync et liste noire par session. Le score ne remplace pas le test réel SSH et téléchargement.
- **Diagnostic GPU conservé :** `logs/gpu_task_session.log` et `docs/09_CYCLE_REPORT.md` distinguent timeout worker (124), enveloppe complète (143/137), SSH (255) et préparation.
- **QA fermée :** `logs/qa_defects_latest.json` (P0/P1) réinjecté en tête du planner avec `allowed_paths`.
