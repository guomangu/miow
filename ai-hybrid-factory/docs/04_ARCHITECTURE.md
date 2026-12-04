# Chapitre 4 — Architecture Vivante (`ai-hybrid-factory`)

> **Chapitre 4 sur 9** · [← Chapitre 3](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md) · [Chapitre 5 →](./05_GUIDE_FACTORY_ET_SCRIPTS.md) · [Message Initial IA](./00_MESSAGE_INITIAL_IA.md)

Document de reference maintenu automatiquement a chaque cycle valide en conditions reelles sur **Fedora 44 (Podman 5+ rootless, SELinux `:z`)** et orchestre avec les workers GPU ephemeres **Vast.ai (RTX 3090/4090)**.

---

## Vue d'ensemble des Couches

| Couche | Technologies | Execution sur Fedora 44 | Execution sur GPU Vast.ai |
| :--- | :--- | :--- | :--- |
| **Frontend** | Expo `~57`, React `19.2`, RN `0.86`, Expo Router `~57` | Conteneur `frontend` (`scripts/serve-static.mjs` + `RS_API_BASE_URL`) + QA BrowserOS `data-agent-*` / `CustomEvent` | Verification `tsc --noEmit` + `npm run build -w frontend` (export nettoye ensuite) |
| **Backend API** | Hono `^4.13`, `@hono/node-server`, Zod `^4.6`, Drizzle `^0.45` | Conteneur `backend` (`./backend:/app:z` + `backend_node_modules`) + `/openapi.json` | Lancement natif ephemere (`:3000`) avec logs runtime captures |
| **Harvester** | Node `22+`, BullMQ `^5.81`, Zod `^4.6`, symlink `shared-db -> ../backend/src/db` | Conteneur `harvester` (montages selectifs + `./backend/src/db:/app/shared-db:ro,z`) | Lancement natif ephemere (`:3001`) + mock `tests/mocks/external_api_server.mjs` (`:3999`) |
| **Base / Queues** | PostgreSQL `16` + PostGIS `3.4`, Redis `7-alpine` | Conteneurs Podman `docker.io/postgis/postgis:16-3.4` & `docker.io/library/redis:7-alpine` | Demarrage **natif sans systemd** (`pg_ctlcluster` + `redis-server --daemonize yes`) + isolation DB/Redis par worker |
| **Supervision IA** | Fedora (Antigravity + Gemini Neon High en cadrage/escalade) <-> Vast.ai (`qwen2.5-coder:32b`) | `scripts/vast_supervisor.sh` (`flock`), `./stop.sh`, `./start.sh`, `tests/integration/`, BrowserOS QA | `scripts/run_gpu_task.sh` + orchestrateur multi-agent `scripts/gpu_multiagent.py` (modele unique resident + `OLLAMA_NUM_PARALLEL=3`) |

### Compatibilite Multi-Stacks (Expo/Hono/Harvester & `iCMSVPS` / `cms-host-platform`)

En plus de l'architecture unifiee `frontend/`, `backend/`, `harvester/`, `infra/`, les scripts de la factory (`vast_supervisor.sh`, `run_gpu_task.sh`, `gpu_dev_loop.py`, `gpu_multiagent.py`, `improvement_loop.py`, `neo_doc_planner.py`) detectent et synchronisent automatiquement les repertoires d'infrastructure et Control Plane de la stack **`iCMSVPS` / `cms-host-platform`** lorsqu'ils sont presents (`containers/`, `bootstrap/`, `control-plane/`, `templates/`, `mcp-server/`, `fossbilling/`, `config/`, `install.sh`, `uninstall.sh`, `pyproject.toml`), tout en preservant la validation multi-langages (`py_compile`, `pytest`, `bash -n`, `php -l`, `tsc --noEmit`).

---

## Flux Multi-Agent Autonome sur Session GPU Chaude

1. **Gardes & Verrou (`vast_supervisor.sh`) :** Verrou portable (`flock` / `mkdir`), verification `.DONE`, `.CYCLE_COUNT`, budget `MAX_BUDGET_USD`, nettoyage des instances orphelines, liste noire `.bad_vast_offers` et reutilisation chaude `GPU_REUSE_WARM_INSTANCE` en boucle autonome.
2. **Provisionnement & Sync (`Fedora -> Vast.ai`) :** Offre filtree (`verified=true reliability>0.99 gpu_ram>=24 disk_space>=60 inet_down>=800 dph<=0.20`), SSH avec `BatchMode=yes` et keepalive, transport env sur `.vast_remote_env`. `rsync` pousse code + `docs/` + `logs/gpu_memory.json` + `.env.mock` (Zero-Secret).
3. **Orchestration Multi-Agent sur GPU (`run_gpu_task.sh` + `gpu_multiagent.py`) :**
   - **Pre-vol & Moteur LLM en VRAM :** `preflight_gpu_host` (disque + CUDA), `qwen2.5-coder:32b` avec `OLLAMA_NUM_PARALLEL=3` (ou vLLM), cache `npm ci`, auto-detection `/api/tags` + failover, zero proxy sur loopback.
   - **Phase 1 — GPU Sprint Planner (`gpu_planner.py`) :** Enchaine des micro-sprints autonomes depuis `WHITE_PAPER.md` + `gpu_memory.json` + `qa_feedback.md` sans rappeler Gemini Neon.
   - **Phase 2 — Contract-First & Contract Gate :** Verrouillage des contrats (`backend/src/db/schema.ts` + `docs/openapi.json` + parite `--check`) avant parallelisme ; tout echec bloque les workers aval.
   - **Phase 3 — Workers Parallèles (`ThreadPoolExecutor`) :** Sandboxes disjoints avec **prefixe KV-cache immuable** (`SHARED_SYSTEM_PREFIX`), contexte classe par graphe d'imports, **Repo Map PageRank** (`scripts/repo_map.py`), inspection a la demande (`read_files`/`grep`), isolation DB PostgreSQL TCP (sans `su`) + cleanup, `PolicyGuard` etendu, `apply_flexible_edit`, `StuckDetector` et `run_cmd` isole par `os.killpg`.
   - **Phase 4 — Transactions, Boucle Zéro Erreur & Re-Audit QA :** Merge transactionnel sans collision ni worker en echec (`scripts/gpu_transactions.py`) + rollback snapshot sur regression -> pipeline 5 etapes (`logs/ephemeral_*.log`) -> audit QA non contournable + re-audit post-fix (`logs/qa_feedback.md`).
4. **Checkpoints & Rapatriement (`Vast.ai -> Hote`) :** Checkpoints periodiques (`GPU_CHECKPOINT_INTERVAL_SEC`) en tâche de fond vers `logs/checkpoint_mirror/`, rapatriement final (`rsync` ou `tar+ssh`), verification/reparation `harvester/shared-db`, controle SHA-256 de `tests/unit/`, et destruction garantie (`trap cleanup`).
5. **Phase C — Validation Reelle sur Hote :** `./stop.sh && ./start.sh`, `tests/integration/`, anonymisation vers `fixtures/`, QA interactive **BrowserOS neo** (console/reseau/contraste/clic + `--ingest-browseros` / fallback headless), audit par graphe d'imports (`improvement_loop.py`) et checkpoint Git sur `ai-auto-improve`.

---

## Règles Impératives pour les Agents IA (GPU & Fedora)

1. **Souveraineté & Local-First :** Zéro donnée centrale créée localement (uniquement assemblage/normalisation `(source, external_id)`).
2. **Asynchrone Hono & OpenAPI :** Aucun appel HTTP externe synchrone dans `backend/` ; `GET /openapi.json` et `docs/openapi.json` maintenus à jour ; cache spatial GeoHash-6 (TTL 24h) + purge des entrées expirées.
3. **Idempotence Harvester & Batching :** Transaction `INSERT ... ON CONFLICT DO UPDATE`, géométrie `EPSG:4326`, support `executeBatch()` et médiation de zones tampons.
4. **Frontend Agent-First & Offline-First :** Composants atomiques (`<= 100` lignes), `agentProps()` (`data-agent-action`, `data-agent-context`, `aria-busy`), `emitAgentEvent()` (`factory:action-status`), file hors-ligne locale, zéro secret dans `EXPO_PUBLIC_*`.
5. **Modularité & Documentation :** Fichiers applicatifs `<= 100` lignes (SRP), `README.md` par module, `diagnosis` (Déduction) obligatoire avant édition, timeouts stricts sur toute sous-commande.
6. **Podman 5+ rootless, SELinux & Bash :** Images `docker.io/...`, `depends_on: service_started` + `restart: always`, labels `:z`/`:ro,z`, jamais de `./harvester:/app:z`, `./start.sh`/`./stop.sh` sans argument (`$# -eq 0`), et sous `set -euo pipefail` interdiction absolue de `| head` (#30) et de `A && B` en fin de fonction (#31).
