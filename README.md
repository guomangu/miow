# AI Hybrid Factory — Stack IA Autonome Optimal (Qualité / Prix / Temps)

Une usine logicielle hybride **Local-First & Multi-Agent** combinant la sécurité d'un poste hôte **Fedora 44 (Podman 5+ rootless)** et la puissance de calcul jetable de GPU **Vast.ai (RTX 3090 / 4090)** pour produire du code full-stack vérifié à haute vitesse pendant plusieurs heures en autonomie totale.

> **Objectif d'ingénierie :** Maximiser le ratio **Code vérifié / Coût USD / Temps écoulé** tout en garantissant une cohérence architecturale absolue sans appels incessants à des modèles cloud coûteux.

---

## 1. L'Équation Qualité / Prix / Temps

La majorité des pipelines agentiques échouent sur l'un des trois axes :
- **Modèles trop petits (`7B`)** : peu chers mais sujets aux hallucinations, aux régressions et aux boucles d'erreurs infinies.
- **Orchestrateurs cloud continus** : coûteux en API et lents par les allers-retours réseau à chaque micro-étape.
- **Cycles GPU trop courts (`26m` puis destruction)** : gaspillage financier et temporel répété (provisioning, `apt-get`, `npm ci`, pull de ~20 Go de poids LLM).

**Notre architecture résout ces trois problèmes simultanément :**

| Axe | Choix Technique | Impact Mesurable |
| :--- | :--- | :--- |
| **Qualité (Fiabilité)** | Modèle codeur `32B` (`qwen2.5-coder:32b`) + séparation **Phase 1 Déduction → Phase 2 Action** + contrat `schema.ts` / `openapi.json` + **QA & Security Auditor** adversarial + tests protégés par SHA-256 | Zéro divergence entre couches (`backend` / `harvester` / `frontend`), suppression des régressions silencieuses |
| **Prix (`$/h` optimal)** | Location GPU **Vast.ai RTX 3090** (≥ 24 Go VRAM, ~`0.10–0.20 USD/h`), **session chaude continue** avec checkpoints incrémentaux vers Fedora, **0 appel Gemini Neon** pendant la boucle de production | Amortissement maximal du cold-start GPU ; coût d'inférence marginal quasi nul comparé aux APIs frontier |
| **Temps (Débit)** | **1 seul modèle `32B` résident en VRAM** (`OLLAMA_NUM_PARALLEL=3` ou vLLM avec *Prefix Caching*) + **3 workers parallèles** en sandboxes disjointes + **tests isolés par scope** sans rebuild Expo complet à chaque essai | Zéro *VRAM swapping* sur 24 Go, débit multiplié par parallélisme réel sur les 3 domaines |

---

## 2. Architecture Hybride Sécurisée (« Zero-Secret on GPU »)

```text
┌───────────────────────────────────────────────────────────────────────────────┐
│ HÔTE FEDORA 44 (Souveraineté, Secrets, Validation Réelle & Git)               │
│ • Détient exclusivement `.env` (clés API, secrets), clés SSH, Git remotes     │
│ • Cadrage initial : `docs/WHITE_PAPER.md` + `docs/ARCHITECTURE.md`            │
│ • Orchestration : `scripts/vast_supervisor.sh` (flock, budget, stagnation)   │
│ • Validation réelle : `./stop.sh && ./start.sh` (Podman 5+ rootless, `:z`)    │
│ • QA Visuelle & Interactive : BrowserOS neo (`data-agent-*` + `CustomEvent`)  │
│ • Amélioration continue : `improvement_loop.py` (Score S = I×A/E) + Git push  │
└───────────────────────────────┬───────────────────────────▲───────────────────┘
                                │ rsync code + .env.mock    │ checkpoints + pull
                                │ (Zéro secret, zéro .git)  │ + SHA-256 check
┌───────────────────────────────▼───────────────────────────┴───────────────────┐
│ WORKER GPU VAST.AI (RTX 3090/4090 — Jetable, Amnésique & Sans Systemd)        │
│ • PostgreSQL 16 + PostGIS + Redis 7 natifs + Mock API `:3999` (fixtures)      │
│ • 1 Modèle 32B résident en VRAM (`OLLAMA_NUM_PARALLEL=3`, KV-cache `q8_0`)    │
│                                                                               │
│  [1. GPU Sprint Planner] ──► Lit WHITE_PAPER.md + openapi.json + gpu_memory   │
│           │                  Planifie un DAG de micro-sprints autonomes       │
│           ▼                                                                   │
│  [2. Contract Lead]      ──► Met à jour `schema.ts` + `docs/openapi.json`     │
│           │                  Valide `tsc` + `drizzle-kit push` avant split    │
│           ▼                                                                   │
│  [3. Workers Parallèles] ──► Sandboxes disjointes (ThreadPoolExecutor)        │
│    ├── Worker Backend    (`backend/` + DB/Redis isolés)                       │
│    ├── Worker Harvester  (`harvester/` + DB/Redis isolés)                     │
│    └── Worker Frontend   (`frontend/` + checks ciblés rapides)                │
│           │                                                                   │
│           ▼                                                                   │
│  [4. Merge & Boucle Zéro Erreur]                                              │
│    • Merge déterministe sans conflit -> Pipeline complet 5 étapes             │
│    • Capture stack traces runtime (`logs/ephemeral_*.log`, fin du DEVNULL)    │
│    • [QA & Security Auditor] audite le diff unifié -> `logs/qa_feedback.md`  │
└───────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Les 5 Piliers de Fiabilité & Cohérence du Stack

### A. Autonomie Multi-Heures sans Dépendance Cloud
- **`docs/WHITE_PAPER.md` :** Référentiel produit immuable empêchant toute dérive fonctionnelle lors des sessions longues.
- **`scripts/gpu_planner.py` (`GPU Sprint Planner`) :** Découpe localement les objectifs en micro-sprints séquentiels/parallèles sur GPU ; Gemini Neon (`scripts/neo_doc_planner.py`) n'est requis qu'au cadrage initial ou en escalade.
- **`logs/gpu_memory.json` :** Mémoire inter-sprints conservant décisions d'architecture, sprints validés et tentatives déjà échouées pour éviter toute oscillation.
- **Checkpoints non bloquants (`checkpoint_pull_loop`) :** Sauvegarde périodique vers `logs/checkpoint_mirror/` sur Fedora pendant les sessions longues sans détruire l'instance GPU chaude.

### B. Multi-Agent « Contract-First » Sans Conflits
- **Contrats verrouillés avant parallélisme :** Le schéma Drizzle (`backend/src/db/schema.ts`, partagé via symlink `harvester/shared-db`) et le contrat OpenAPI 3.1 (`docs/openapi.json` généré depuis `backend/src/lib/openapi.ts` / `GET /openapi.json`) sont mis à jour et typés *en premier*.
- **Sandboxes disjointes & isolation PostgreSQL/Redis :** Chaque worker travaille dans sa propre copie isolée avec son schéma/base cloné (`TEMPLATE`) et son index Redis dédié (`/1`, `/2`, `/3`), exécutant `tsc` et ses tests en parallèle sans collision.
- **Contexte chirurgical & préfixe partagé :** Les prompts commencent par un préfixe fixe (`API_CHEATSHEETS` type Context7 + `WHITE_PAPER.md` + `ARCHITECTURE.md` + `openapi.json` + `schema.ts`) pour exploiter le KV-cache préfixé, suivi uniquement des `README.md` locaux, des fichiers cités dans la stacktrace et du scope du worker.

### C. Boucle « Zéro Erreur », Garde-fous & Améliorations Issues du Benchmark Concurrentiel
Inspirés des meilleurs frameworks open source d'agents (`Aider` Apache-2.0, `OpenHands` MIT, `SWE-agent` MIT, `Goose` Apache-2.0, `MetaGPT` MIT, `Cline` Apache-2.0, `vLLM` Apache-2.0, `SkyPilot` Apache-2.0, `Playwright` Apache-2.0) et réécrits en stdlib sans surcoût de dépendances :
- **Repo Map par graphe d'imports & PageRank (`scripts/repo_map.py`) :** Carte de symboles (Python, TS/TSX, Drizzle `pgTable`, routes Hono, fonctions Bash) classée par centralité réelle d'imports et inspection à la demande (`read_files` / `grep`) sans surcoût `Tree-sitter`.
- **Préfixe KV-Cache strict & retries LLM (`scripts/gpu_context.py`, `scripts/gpu_multiagent.py`) :** Prompt immuable (`SHARED_SYSTEM_PREFIX` + contrats) placé strictement en tête avant les tâches variables des workers pour maximiser les *KV-cache hits* sous `OLLAMA_NUM_PARALLEL=3`, avec retries exponentiels et contexte classé par graphe d'imports.
- **Staging transactionnel, Contract Gate & Rollback (`scripts/gpu_transactions.py`, `scripts/gpu_multiagent.py`) :** Rejet des workers en échec, détection des collisions inter-workers, blocage aval si le contrat échoue et restauration exacte du snapshot pré-sprint sur régression.
- **Éditions flexibles sans ambiguïté (`apply_flexible_edit`) & `StuckDetector` (`scripts/gpu_runners.py`) :** Rejet d'un `search` ambigu (> 1 occurrence) avec numéros de lignes, indices `difflib`, détection triple signature (`noop`, même erreur, ping-pong) et arrêt par groupe de processus (`os.killpg`) sur timeout.
- **`PolicyGuard` multi-couches & parité OpenAPI (`scripts/gpu_runners.py`, `scripts/generate_openapi.mjs --check`) :** Bloque secrets (`sk-`, `AKIA`, `ghp_`, `xox`), HTTP synchrone dans tout `backend/src/`, `sql.raw`/`eval`, `sed -i` et pièges Bash `#30`/`#31`, tout en vérifiant la parité `routes/*.ts <-> openapi.ts <-> docs/openapi.json`.
- **Isolation PostgreSQL TCP sans `su` & logs runtime (`scripts/gpu_runners.py`) :** Bases isolées `factory_wt_*` via TCP/`PGPASSWORD` + `cleanup_isolated_worker_env`, échec immédiat sur crash de service éphémère (`logs/ephemeral_*.log`).
- **Auditeur QA non contournable & re-audit post-fix (`scripts/gpu_planner.py`) :** Bloque automatiquement sur défauts statiques `high`/`critical` même hors ligne LLM, ré-audite après correctifs et propage `logs/qa_feedback.md` au planificateur.
- **Session GPU chaude réutilisable & liste noire d'offres (`scripts/vast_supervisor.sh`, `scripts/run_gpu_task.sh`) :** Mode `GPU_REUSE_WARM_INSTANCE=true` en boucle autonome (pré-vol disque/CUDA, cache `npm ci`, exclusion `.bad_vast_offers`, env `.vast_remote_env` via `shlex`, suivi budget temps réel et `trap cleanup` garanti).
- **QA Interactive BrowserOS & Sonde Headless (`scripts/browseros_visual_probe.js`, `scripts/visual_qa_probe.py`) :** Capture console/pageerror/HTTP≥500, contraste, clic actif `[data-agent-action]` + `CustomEvent`, ingestion `--ingest-browseros` dans `improvement_loop.py` et audit de tests par graphe d'imports complet.

### D. Stack Applicatif « AI-Native, Local-First & Agent-First »
- **Backend (`Hono ^4.13`, `Zod ^4.6`, `Drizzle ^0.45`, `PostgreSQL 16 + PostGIS`) :**
  - API 100 % asynchrone (`202 Accepted` sur `/api/harvest/:adapter` et `/api/harvest/:adapter/batch`, zéro HTTP externe synchrone) + parité vérifiée avec `docs/openapi.json` (`--check`).
  - Cache spatial déterministe par cellule **GeoHash-6** (`TTL 24h`) dans `backend/src/lib/geohash.ts` & `backend/src/db/spatial-cache.ts`, purge paresseuse intégrée, endpoints `/api/cache/stats` & `/api/cache/purge`, et échappement `ILIKE`.
  - Sécurité & observabilité (`backend/src/lib/security.ts`) : `X-Request-Id` sur chaque réponse, rate-limiter glissant sur mutations et authentification Bearer `AUTH_SECRET` en mode strict (`AUTH_REQUIRED=true` / production).
- **Harvester (`Node 22+`, `BullMQ ^5.81`) :**
  - Workers à rate-limit strict, transactions idempotentes (`INSERT ... ON CONFLICT DO UPDATE`), géométrie `EPSG:4326`, hydratation par lots (`executeBatch`), invalidation ciblée des cellules GeoHash-6 impactées (`harvester/src/db/cache-invalidation.ts`) et médiation géodésique (`harvester/src/core/spatial-buffer.ts`).
- **Frontend (`Expo ~57`, `Expo Router`, `React 19.2`) :**
  - Composants atomiques (`<= 100` lignes) et design tokens (`frontend/src/constants/theme.ts`).
  - Sémantique DOM **Agent-First** (`data-agent-action`, `data-agent-context`, `aria-busy`) et émission de `CustomEvent` (`factory:action-status`) vérifiés par `scripts/browseros_visual_probe.js`.
  - File locale de mutations **Offline-First** (`frontend/src/lib/offline-queue.ts`) avec *dead-letter queue* anti « poison pill » sur erreurs `4xx` permanentes ou retries épuisés.

### E. Protocole « Copier et Faire Mieux » & Anti-Bloat
Formalisé dans [culture_et_protocole_copier_et_faire_mieux.md](./culture_et_protocole_copier_et_faire_mieux.md) et automatisé dans [improvement_loop.py](./ai-hybrid-factory/scripts/improvement_loop.py) via le score $S = \frac{I \times A}{E}$ (rejet automatique si alignement ADN $A < 5$, vérification des licences open source).  
*Choix assumés (« No Bloat ») :* zéro CrewAI/LangChain sur GPU (0 surcharge token, 0 fragilité Python 3.14), zéro script monolithique `build_project.sh`, et pas de chargement multi-modèles concurrent sur 24 Go VRAM.

---

## 4. Compatibilité Multi-OS (Fedora, Debian/Ubuntu, macOS, Windows)

Chaque OS dispose d'alternatives automatiques sans dépendance bloquante :

| OS Cible | Installateur | Moteur Conteneur | Symlink `shared-db` & Verrou | Sync GPU (`Vast.ai`) |
| :--- | :--- | :--- | :--- | :--- |
| **Fedora 44** | `./install.sh` (`dnf`) | `podman` + `podman-compose` rootless (`:z` + `podman.socket`) | Symlink natif + `flock` | `rsync -az` + `ssh` |
| **Debian / Ubuntu** | `./install.sh` (`apt-get` + NodeSource `22.x` si Node < 20) | `podman`/`podman-compose` ou fallback `docker.io` / `docker-compose-v2` | Symlink natif + `flock` | `rsync -az` + `ssh` |
| **macOS** | `./install.sh` (`Homebrew`) | `podman machine` auto-démarré ou fallback **Docker Desktop** / OrbStack | Symlink natif + verrou atomique `mkdir` (sans `flock`) + rewriting `.env` sans BSD `sed -i` | `rsync -az` + `ssh` |
| **Windows** | `.\install.ps1` / `./install.sh` (`winget` / `choco` / `scoop`) + `.\start.ps1` / `.\stop.ps1` | **Docker Desktop** (ou Podman Desktop) avec `MSYS_NO_PATHCONV=1` | Symlink si autorisé, sinon copie auto-synchronisée + verrou `mkdir` + `taskkill` | `rsync` ou fallback natif **`tar` sur `ssh` / `scp`** |

---

## 5. Arborescence du Dépôt

```text
Dev/
├── README.md                                          # Concept complet du stack IA (Qualité / Prix / Temps)
├── install.sh / install.ps1                           # Bootstrap multi-OS (Fedora, Debian, macOS, Windows)
├── architecture_cahier_des_charges_boucle_ia_hybride.md
├── culture_et_protocole_copier_et_faire_mieux.md      # Protocole stratégique S = (I × A) / E
└── ai-hybrid-factory/                                 # Monorepo portable & usine autonome
    ├── README.md                                      # Guide opérationnel de la factory
    ├── compose.yaml                                   # Stack Podman / Docker (SELinux :z)
    ├── start.sh / stop.sh / start.ps1 / stop.ps1      # Démarrage / arrêt stricts ($# -eq 0)
    ├── config/factory.conf                            # Paramètres GPU, multi-agent, budget & QA
    ├── docs/                                          # WHITE_PAPER.md, ARCHITECTURE.md, openapi.json, rapports
    ├── backend/                                       # API Hono, Drizzle/PostGIS, GeoHash-6, OpenAPI
    ├── harvester/                                     # Workers BullMQ, batching, spatial-buffer, shared-db
    ├── frontend/                                      # Expo Router, Atomic UI, Agent-First & Offline-First
    ├── scripts/                                       # Superviseur, GPU Multi-Agent, Repo Map, QA & OpenAPI
    └── tests/                                         # Tests unitaires protégés (SHA-256), mocks & intégration
```

---

## 6. Démarrage Rapide

```bash
# 1. Installer les dépendances système (Linux / macOS / Windows Git Bash ; sous PowerShell: .\install.ps1)
./install.sh

# 2. Démarrer / arrêter la stack locale (sous PowerShell: .\start.ps1 et .\stop.ps1)
cd ai-hybrid-factory
./start.sh
./stop.sh

# 3. Lancer la boucle autonome GPU (1 cycle ou boucle multi-heures)
scripts/vast_supervisor.sh
scripts/vast_supervisor.sh --autonomous

# 4. Lancer les vérifications unitaires & contrats
python3 -m unittest discover -s tests/unit -p 'test_*.py' -v
node --experimental-strip-types --test tests/unit/contracts.test.ts
node scripts/generate_openapi.mjs
```
