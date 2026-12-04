# Chapitre 5 — Architecture Vivante (`ai-hybrid-factory`)

> **Chapitre 5 sur 10** · [← Chapitre 4 (UX/UI TDAH-Friendly)](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md) · [Chapitre 6 →](./06_GUIDE_FACTORY_ET_SCRIPTS.md) · [Message Initial IA](./00_MESSAGE_INITIAL_IA.md)

Document de référence vivant maintenu à chaque cycle validé sur **Hôte Multi-OS (Linux Podman 5+ rootless SELinux `:z` / macOS / Windows Docker Desktop)** et orchestré avec les workers GPU Vast.ai (`GPU_QUERY`).  
**Règle d'adaptation :** Si `TARGET_PROJECT_DIR` pointe vers un projet externe ou une nouvelle stack (ou si la structure évolue), contrôler l'architecture réelle via `--preflight` et adapter ce chapitre en conséquence.

---

## Vue d'ensemble des Couches

| Couche | Technologies de référence (ou cible externe) | Exécution sur Poste Hôte Multi-OS | Exécution sur GPU Vast.ai |
| :--- | :--- | :--- | :--- |
| **Frontend** | Expo / React / Web ou stack du projet cible | Conteneur `frontend` ou serveur statique (`scripts/serve-static.mjs`) + QA BrowserOS `data-agent-*` / UX TDAH-Friendly | Vérification `tsc --noEmit` + build frontend selon cible (export nettoyé ensuite) |
| **Backend API** | Hono / Drizzle / Zod (ou API du projet cible) | Conteneur `backend` (./backend ou cible) + `/health` + `/openapi.json` | Lancement natif éphémère (`API_PORT`) avec logs runtime capturés |
| **Harvester / Workers** | Node 22+ / BullMQ / Zod / symlink `shared-db` | Conteneur `harvester` (montages sélectifs + `./backend/src/db:/app/shared-db:ro,z`) | Lancement natif éphémère (`HARVESTER_PORT`) + mock `tests/mocks/external_api_server.mjs` |
| **Base / Queues** | PostgreSQL 16 + PostGIS (+ `pgvector` si requis), Redis 7 | Conteneurs Podman/Docker (attention: garder `USER root` dans tout Dockerfile Postgres bind-mounté en rootless) | Démarrage natif sans systemd (`pg_ctlcluster` + `redis-server --daemonize yes`) + isolation DB/Redis par worker |
| **Supervision IA** | Hôte (`Antigravity` + `env_loader.py --preflight` + `neo_doc_planner.py`) <-> Vast.ai (`OLLAMA_MODEL`) | `scripts/vast_supervisor.sh` (`flock`/`mkdir`), `./stop.sh`, `./start.sh`, intégration, BrowserOS QA | `scripts/run_gpu_task.sh` + orchestrateur multi-agent `scripts/gpu_multiagent.py` (1 modèle résident VRAM + `OLLAMA_NUM_PARALLEL`) |

### Compatibilite Multi-Stacks (Monorepo integre, Projets Externes `TARGET_PROJECT_DIR` & `iCMSVPS`)

En plus de l'architecture unifiee `frontend/`, `backend/`, `harvester/`, `infra/`, les scripts de la factory (`vast_supervisor.sh`, `run_gpu_task.sh`, `gpu_dev_loop.py`, `gpu_multiagent.py`, `improvement_loop.py`, `neo_doc_planner.py`) supportent n'importe quel projet externe via `TARGET_PROJECT_DIR` (ex. `../mon-projet`, avec isolation `.factory-scripts` et `.factory-docs` sur le GPU) et detectent automatiquement les repertoires d'infrastructure multi-langages (`packages/`, `containers/`, `bootstrap/`, `control-plane/`, `templates/`, `mcp-server/`, `fossbilling/`, `config/`, `install.sh`, `uninstall.sh`, `pyproject.toml`), avec validation `py_compile`, `pytest`, `bash -n`, `php -l`, `tsc --noEmit`.

---

## Flux Multi-Agent Autonome sur Session GPU Chaude

1. **Gardes & Verrou (`vast_supervisor.sh`) :** Verrou portable (`flock` / `mkdir`), verification `.DONE`, `.CYCLE_COUNT`, budget `MAX_BUDGET_USD`, nettoyage des instances orphelines, liste noire `.bad_vast_offers` et reutilisation chaude `GPU_REUSE_WARM_INSTANCE` en boucle autonome.
2. **Provisionnement & Sync (`Hôte -> Vast.ai`) :** Offre filtree selon `.env` (`verified=true reliability>MIN_RELIABILITY gpu_ram>=VAST_MIN_VRAM_GB disk_space>=VAST_MIN_DISK_GB inet_down>=VAST_MIN_INET_DOWN dph<=VAST_MAX_DPH` + `VAST_STRICT_GPU`), SSH avec `BatchMode=yes` et keepalive, transport env sur `.vast_remote_env`. `rsync` (ou `tar+ssh`) pousse code + `docs/` + `logs/gpu_memory.json` + `.env.mock` (Zero-Secret).
3. **Orchestration Multi-Agent sur GPU (`run_gpu_task.sh` + `gpu_multiagent.py`) :**
   - **Pre-vol & Moteur LLM en VRAM :** `preflight_gpu_host` (disque + CUDA), `OLLAMA_MODEL` avec `OLLAMA_NUM_PARALLEL` (ou vLLM), cache `npm ci`, auto-detection `/api/tags` + failover, zero proxy sur loopback.
   - **Phase 1 — GPU Sprint Planner (`gpu_planner.py`) :** Enchaine des micro-sprints autonomes depuis `01_WHITE_PAPER.md` + `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` + `gpu_memory.json` + `qa_feedback.md` sans rappeler Gemini Neon.
   - **Phase 2 — Contract-First & Contract Gate :** Verrouillage des contrats (`backend/src/db/schema.ts` + `docs/openapi.json` + parite `--check`) avant parallelisme ; tout echec bloque les workers aval.
   - **Phase 3 — Workers Parallèles (`ThreadPoolExecutor`) :** Sandboxes disjoints avec **prefixe KV-cache immuable** (`SHARED_SYSTEM_PREFIX`), contexte classe par graphe d'imports, **Repo Map PageRank** (`scripts/repo_map.py`), inspection a la demande (`read_files`/`grep`), isolation DB PostgreSQL TCP (sans `su`) + cleanup, `PolicyGuard` etendu, `apply_flexible_edit`, `StuckDetector` et `run_cmd` isole par `os.killpg`.
   - **Phase 4 — Transactions, Boucle Zéro Erreur & Re-Audit QA :** Merge transactionnel sans collision ni worker en echec (`scripts/gpu_transactions.py`) + rollback snapshot sur regression -> pipeline 5 etapes (`logs/ephemeral_*.log`) -> audit QA non contournable + re-audit post-fix (`logs/qa_feedback.md`).
4. **Checkpoints & Rapatriement (`Vast.ai -> Hote`) :** Checkpoints periodiques (`GPU_CHECKPOINT_INTERVAL_SEC`) en tâche de fond vers `logs/checkpoint_mirror/`, rapatriement final (`rsync` ou `tar+ssh`), verification/reparation `harvester/shared-db`, controle SHA-256 de `tests/unit/`, et destruction garantie (`trap cleanup`).
5. **Phase C — Validation Reelle sur Hote :** `./stop.sh && ./start.sh`, `tests/integration/`, anonymisation vers `fixtures/`, QA interactive **BrowserOS neo** (console/reseau/contraste/clic + `--ingest-browseros` / fallback headless), audit par graphe d'imports (`improvement_loop.py`) et checkpoint Git sur `ai-auto-improve`.

---

## Règles Impératives pour les Agents IA (GPU & Poste Hôte)

1. **Souveraineté & Local-First :** Zéro donnée centrale créée localement (uniquement assemblage/normalisation `(source, external_id)`).
2. **Asynchrone Hono & OpenAPI :** Aucun appel HTTP externe synchrone dans `backend/` ; `GET /openapi.json` et `docs/openapi.json` maintenus à jour ; cache spatial GeoHash-6 (TTL 24h) + purge des entrées expirées.
3. **Idempotence Harvester & Batching :** Transaction `INSERT ... ON CONFLICT DO UPDATE`, géométrie `EPSG:4326`, support `executeBatch()` et médiation de zones tampons.
4. **Frontend Agent-First, TDAH-Friendly & Cohérence Anti-Akira :** Composants atomiques (`<= 100` lignes), `agentProps()` / `emitAgentEvent()`, file hors-ligne locale, zéro secret dans `EXPO_PUBLIC_*`, respect strict du [Chapitre 4 (`04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md`)](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md) (groupement fractal `<= 3–5` contrôles/carte, 3 strates de divulgation progressive, nav chronologique `<= 5` entrées icône+texte, boutons *Verbe + Objet*, 5 états complets, cibles $\ge 44\text{ px}$, WCAG AA) et réconciliation des fonctionnalités opposées ([Chapitre 3 §4](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md)).
5. **Modularité & Documentation :** Fichiers applicatifs `<= 100` lignes (SRP), `README.md` par module, `diagnosis` (Déduction) obligatoire avant édition, timeouts stricts sur toute sous-commande.
6. **Podman 5+ rootless, SELinux & Bash :** Images `docker.io/...`, `depends_on: service_started` + `restart: always`, labels `:z`/`:ro,z`, jamais de `./harvester:/app:z`, `./start.sh`/`./stop.sh` sans argument (`$# -eq 0`), et sous `set -euo pipefail` interdiction absolue de `| head` (#30) et de `A && B` en fin de fonction (#31).
