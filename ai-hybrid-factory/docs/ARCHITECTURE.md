# Architecture vivante — `ai-hybrid-factory` (Monorepo Expo / Hono / Harvester & iCMSVPS)

Document de reference maintenu automatiquement a chaque cycle valide en conditions reelles sur **Fedora 44 (Podman 5+ rootless, SELinux `:z`)** et orchestre avec les workers GPU ephemeres **Vast.ai (RTX 3090/4090)**.

---

## Vue d'ensemble des Couches

| Couche | Technologies | Execution sur Fedora 44 | Execution sur GPU Vast.ai |
| :--- | :--- | :--- | :--- |
| **Frontend** | Expo `~57`, React `19.2`, RN `0.86`, Expo Router `~57` | Conteneur `frontend` (`scripts/serve-static.mjs` + `RS_API_BASE_URL`) | Verification `tsc --noEmit` + `npm run build -w frontend` (export nettoye ensuite) |
| **Backend API** | Hono `^4.13`, `@hono/node-server`, Zod `^4.6`, Drizzle `^0.45` | Conteneur `backend` (`./backend:/app:z` + `backend_node_modules`) | Lancement natif ephemere (`:3000`) contre Postgres/Redis natifs |
| **Harvester** | Node `22+`, BullMQ `^5.81`, Zod `^4.6`, symlink `shared-db -> ../backend/src/db` | Conteneur `harvester` (montages selectifs + `./backend/src/db:/app/shared-db:ro,z`) | Lancement natif ephemere (`:3001`) + mock `tests/mocks/external_api_server.mjs` (`:3999`) |
| **Base / Queues** | PostgreSQL `16` + PostGIS `3.4`, Redis `7-alpine` | Conteneurs Podman `docker.io/postgis/postgis:16-3.4` & `docker.io/library/redis:7-alpine` | Demarrage **natif sans systemd** (`pg_ctlcluster` + `redis-server --daemonize yes`) |
| **Supervision IA** | Fedora (Antigravity + Gemini Neon High) <-> Vast.ai (`qwen2.5-coder:32b`) | `scripts/vast_supervisor.sh` (`flock`), `./stop.sh`, `./start.sh`, `tests/integration/`, BrowserOS QA | `scripts/run_gpu_task.sh` (`timeout 26m`) + `scripts/gpu_dev_loop.py` |

### Compatibilite Multi-Stacks (Expo/Hono/Harvester & `iCMSVPS` / `cms-host-platform`)

En plus de l'architecture unifiee `frontend/`, `backend/`, `harvester/`, `infra/`, les scripts de la factory (`vast_supervisor.sh`, `run_gpu_task.sh`, `gpu_dev_loop.py`, `improvement_loop.py`, `neo_doc_planner.py`) detectent et synchronisent automatiquement les repertoires d'infrastructure et Control Plane de la stack **`iCMSVPS` / `cms-host-platform`** lorsqu'ils sont presents (`containers/`, `bootstrap/`, `control-plane/`, `templates/`, `mcp-server/`, `fossbilling/`, `config/`, `install.sh`, `uninstall.sh`, `pyproject.toml`), tout en preservant la validation multi-langages (`py_compile`, `pytest`, `bash -n`, `php -l`, `tsc --noEmit`).

---

## Flux d'un Cycle Hybride (30 Minutes)

1. **Gardes & Verrou (`vast_supervisor.sh`) :** Verrou exclusif `/tmp/ai-hybrid-factory.lock` (`flock -n`), verification `.DONE` (sortie `0`), `.CYCLE_COUNT` (`MAX_CYCLES=6`), budget et nettoyage des instances orphelines.
2. **Provisionnement GPU (`Vast.ai`) :** Offre filtree (`verified=true reliability>0.99 gpu_ram>=24 disk_space>=60 inet_down>=800 dph<=0.20`), image `docker.io/pytorch/pytorch:2.4.0-cuda12.1-cudnn9-runtime`.
3. **Synchronisation Aller (`Fedora -> Vast.ai`) :** `rsync -az --delete` dossier par dossier (`frontend/`, `backend/`, `harvester/`, `infra/`, `scripts/`, `tests/`, `fixtures/`, `config/`, et dossiers `iCMSVPS` si presents) sans dereferencer les symlinks (`harvester/shared-db`), en excluant `node_modules/`, `dist/`, `.env`, `data/`, `.logs/`. Injection de `.env.mock` vers `/workspace/.env`.
4. **Execution GPU Native (`scripts/run_gpu_task.sh` + `scripts/gpu_dev_loop.py`) :**
   - **Zero Podman-in-Docker** sur Vast.ai : PostgreSQL 16 + PostGIS + Redis 7 demarres nativement sans `systemd` (`pg_ctlcluster` + `redis-server --daemonize yes`).
   - Boucle IA (`qwen2.5-coder:32b`) bornee a `CYCLE_TIMEOUT_GPU="26m"` avec pipeline en 5 etapes : `tsc --noEmit` -> sync SQL/Drizzle -> mock `:3999` + Hono `:3000` + Harvester `:3001` -> `tests/unit/` -> build Expo Web (`frontend/dist` supprime ensuite).
   - En mode `TASK_MODE=media`, aspiration parallele des artefacts `/workspace/output/` vers `outputs_ia/` toutes les 15s.
5. **Rapatriement & Destruction (`Vast.ai -> Fedora`) :** `rsync` cible des repertoires de code, verification/reparation du lien symbolique `harvester/shared-db -> ../backend/src/db`, controle anti-alteration SHA-256 de `tests/unit/`, puis destruction immediate de l'instance GPU avant la Phase C.
6. **Phase C — Validation Reelle sur Fedora 44 :**
   - `./stop.sh` puis `./start.sh` (avant `git commit`, afin que `scripts/git-update.sh` ignore proprement le `git pull` sans bloquer le demarrage).
   - Rechargement de `.env` (`source .env`) pour recuperer les ports dynamiques alloues par `scripts/select-ports.sh`.
   - Execution de `tests/integration/`, anonymisation des captures vers `fixtures/<source>/sample_response.json`, QA visuelle BrowserOS neo (`scripts/localhost_browseros_qa.sh`), boucle *Copier et Faire Mieux* (`scripts/improvement_loop.py`) et planification (`scripts/neo_doc_planner.py`), consignes dans `docs/CYCLE_REPORT.md`.
7. **Phase D — Checkpoint Git :** Commit et push optionnel sur `GIT_WORK_BRANCH` (`ai-auto-improve`) apres validation reelle uniquement.

---

## Règles Impératives pour l'Agent IA (GPU & Fedora)

1. **Souveraineté & Local-First :** Zéro donnée centrale créée localement (uniquement assemblage/normalisation `(source, external_id)` ; création locale limitée aux comptes, discussions, messages, préférences et paniers).
2. **Asynchrone Hono :** Aucun appel HTTP externe synchrone dans une route `backend/`. L'API sert PostgreSQL local ou pousse un job Redis/BullMQ et répond `202 Accepted`.
3. **Idempotence Harvester :** Toute écriture passe par une transaction `INSERT ... ON CONFLICT DO UPDATE` avec stockage du cache brut et géométrie WGS 84 (`EPSG:4326`).
4. **Podman 5+ rootless & SELinux (`compose.yaml`) :**
   - Préfixer toutes les images par `docker.io/...` (piège #26).
   - Utiliser `depends_on: service_started` avec `restart: always`, jamais `service_healthy` (piège #27).
   - Conserver `:z` / `:ro,z` sur tous les bind mounts et ne jamais monter `./harvester:/app:z` (conserver le montage sélectif + `./backend/src/db:/app/shared-db:ro,z`).
   - Ne jamais mettre de secret dans `EXPO_PUBLIC_*` ; préserver la compatibilité avec `RS_API_BASE_URL` injecté par `scripts/serve-static.mjs` (piège #29).
5. **Scripts Bash (`start.sh`, `stop.sh`, `scripts/*.sh`) :**
   - `./start.sh` et `./stop.sh` refusent tout argument (`$# -eq 0`).
   - Sous `set -euo pipefail`, interdiction absolue de `| head` (piège #30) et de `A && B` en dernière ligne d'une fonction (piège #31).
