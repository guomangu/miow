# AI Hybrid Factory — Usine Logicielle IA Multi-Plateforme & Autonome

> **[MESSAGE POUR TOUTE INTELLIGENCE ARTIFICIELLE SUPERVISEUR]**  
> Avant toute installation, planification ou exécution de code :
> 1. **Au lancement du développement par un agent de supervision IA, lisez intégralement [`ai-hybrid-factory/docs/prompts_systeme/01_prompt_superviseur.md`](./ai-hybrid-factory/docs/prompts_systeme/01_prompt_superviseur.md)** et prenez ses 100 règles comme guide d'intégration rapide à la structure de développement, à son initialisation et à son utilisation.
> 2. **Lisez [`ai-hybrid-factory/docs/00_MESSAGE_INITIAL_IA.md`](./ai-hybrid-factory/docs/00_MESSAGE_INITIAL_IA.md)** puis parcourez les chapitres **1 à 10** ci-dessous.
> 3. **Ne présumez jamais que la doc correspond au projet ou au poste actuel :** exécutez `python3 ai-hybrid-factory/scripts/env_loader.py --workdir ai-hybrid-factory --preflight`. S'il manque des clés (`VAST_API_KEY`, clé SSH, crédit), demandez-les à l'humain ; si le projet cible ou son stade d'avancement a changé, **adaptez la documentation (`01`..`10`) et `.env`** avec bon sens avant de continuer.

Une usine logicielle hybride **Multi-OS (Linux, macOS, Windows), Local-First & Multi-Agent** combinant la sécurité de votre poste hôte (**Podman rootless** ou **Docker Desktop**) et la puissance de calcul jetable de **GPU dédiés Vast.ai configurables** (ex. RTX 5090 / 4090 / 3090, ≥ 24 Go VRAM) pour développer et vérifier du code full-stack de manière itérative (« comme Akira », tout en préservant l'harmonie UX/UI grâce à la doctrine Anti-Akira & TDAH-Friendly) pendant plusieurs heures en autonomie totale.

> **Objectif d'ingénierie :** Maximiser le ratio **Code vérifié / Coût USD / Temps écoulé** en occupant pleinement chaque cycle GPU avec des chantiers massifs guidés par la culture [Chapitre 3 — Copier et Faire Mieux](./ai-hybrid-factory/docs/03_CULTURE_COPIER_ET_FAIRE_MIEUX.md) et l'ergonomie [Chapitre 4 — UX/UI TDAH-Friendly](./ai-hybrid-factory/docs/04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md).

## Index Ordonné de la Documentation

| Chapitre | Document | Rôle |
| :---: | :--- | :--- |
| **Prompt superviseur** | [`ai-hybrid-factory/docs/prompts_systeme/01_prompt_superviseur.md`](./ai-hybrid-factory/docs/prompts_systeme/01_prompt_superviseur.md) | **À LIRE INTÉGRALEMENT AU LANCEMENT** — onboarding rapide, 100 règles d'orchestration et retour d'expérience opérationnel |
| **00** | [`ai-hybrid-factory/docs/00_MESSAGE_INITIAL_IA.md`](./ai-hybrid-factory/docs/00_MESSAGE_INITIAL_IA.md) | **À LIRE EN PREMIER PAR L'IA** — Phase 0 `--preflight`, gestion clés manquantes, adaptation multi-projets/stades & pièges résolus |
| **01** | [`ai-hybrid-factory/docs/01_WHITE_PAPER.md`](./ai-hybrid-factory/docs/01_WHITE_PAPER.md) | Vision produit, principes non négociables & ADN |
| **02** | [`ai-hybrid-factory/docs/02_CAHIER_DES_CHARGES_BOUCLE_IA.md`](./ai-hybrid-factory/docs/02_CAHIER_DES_CHARGES_BOUCLE_IA.md) | Cahier des charges de la boucle hybride Host ↔ GPU |
| **03** | [`ai-hybrid-factory/docs/03_CULTURE_COPIER_ET_FAIRE_MIEUX.md`](./ai-hybrid-factory/docs/03_CULTURE_COPIER_ET_FAIRE_MIEUX.md) | Protocole stratégique « Copier et Faire Mieux » ($S = \frac{I \times A}{E}$) & doctrine Anti-Akira |
| **04** | [`ai-hybrid-factory/docs/04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md`](./ai-hybrid-factory/docs/04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md) | Guide technique UX/UI TDAH-Friendly & zéro friction (lois cognitives, 3 strates, 10 tests) |
| **05** | [`ai-hybrid-factory/docs/05_ARCHITECTURE.md`](./ai-hybrid-factory/docs/05_ARCHITECTURE.md) | Architecture technique vivante (Multi-Agent, Contract Gate, QA) |
| **06** | [`ai-hybrid-factory/docs/06_GUIDE_FACTORY_ET_SCRIPTS.md`](./ai-hybrid-factory/docs/06_GUIDE_FACTORY_ET_SCRIPTS.md) | Guide opérationnel multi-OS, `.env` & inventaire des scripts |
| **07** | [`ai-hybrid-factory/docs/07_IMPROVEMENT_AUDIT.md`](./ai-hybrid-factory/docs/07_IMPROVEMENT_AUDIT.md) | Audit concurrentiel & backlog priorisé par score $S$ |
| **08** | [`ai-hybrid-factory/docs/08_NEXT_SPRINT.md`](./ai-hybrid-factory/docs/08_NEXT_SPRINT.md) | Cahier des charges du prochain cycle GPU |
| **09** | [`ai-hybrid-factory/docs/09_CYCLE_REPORT.md`](./ai-hybrid-factory/docs/09_CYCLE_REPORT.md) | Journal des cycles GPU & tests d'intégration réels |
| **10** | [`ai-hybrid-factory/docs/10_VISUAL_DEFECTS_REPORT.md`](./ai-hybrid-factory/docs/10_VISUAL_DEFECTS_REPORT.md) | Rapport QA visuelle BrowserOS neo, 10 tests UX & localhost |

---

## 1. L'Équation Qualité / Prix / Temps

La majorité des pipelines agentiques échouent sur l'un des trois axes :
- **Modèles trop petits (`7B`)** : peu chers mais sujets aux hallucinations, aux régressions et aux boucles d'erreurs infinies.
- **Orchestrateurs cloud continus** : coûteux en API et lents par les allers-retours réseau à chaque micro-étape.
- **Cycles GPU courts ou sous-utilisés** : gaspillage financier et temporel répété (provisioning, dépendances, tirage de ~20 Go de poids LLM) si les objectifs ne remplissent pas la durée allouée.

**Notre architecture résout ces trois problèmes simultanément :**

| Axe | Choix Technique | Impact Mesurable |
| :--- | :--- | :--- |
| **Qualité (Fiabilité)** | Modèle codeur `32B` (`OLLAMA_MODEL`) + séparation **Phase 1 Déduction → Phase 2 Action** + contrat `schema.ts` / `openapi.json` + **QA & Security Auditor** non contournable + tests protégés par SHA-256 | Zéro divergence entre couches (`backend` / `harvester` / `frontend`), suppression des régressions silencieuses |
| **Prix (`$/h` optimal)** | Location GPU dédiée configurable (`GPU_QUERY`, `VAST_MAX_DPH`), **session chaude réutilisable** (`GPU_REUSE_WARM_INSTANCE=true`) avec checkpoints incrémentaux vers l'hôte, **0 appel Gemini Neon** pendant la boucle de production | Amortissement maximal du cold-start GPU ; coût d'inférence marginal quasi nul comparé aux APIs frontier |
| **Temps & Croissance Itérative (« Akira »)** | **1 seul modèle `32B` résident en VRAM** (`OLLAMA_NUM_PARALLEL=3` ou vLLM *Prefix Caching*) + **workers parallèles** + cahiers des charges massifs d'Antigravity Neon & **expansion itérative** (`GPU_ITERATIVE_EXPANSION=true`) sur toute la durée `CYCLE_DURATION_MIN` / `AUTONOMOUS_MAX_HOURS` | Zéro *VRAM swapping*, saturation productive de chaque cycle GPU avec enrichissement continu inspiré des meilleurs concurrents du même sujet |

---

## 2. Architecture Hybride Sécurisée (« Zero-Secret on GPU »)

```text
┌───────────────────────────────────────────────────────────────────────────────┐
│ POSTE HÔTE MULTI-OS (Linux Fedora/Debian, macOS, Windows — Secrets & Git)     │
│ • Détient exclusivement `.env` (temps, GPU, clés API, secrets), SSH & Git     │
│ • Cadrage massif : `neo_doc_planner.py` (WHITE_PAPER + CULTURE + sujet)       │
│ • Orchestration : `scripts/vast_supervisor.sh` (verrou portable, budget, QA)  │
│ • Validation réelle : `./start.sh` / `.\start.ps1` (Podman rootless / Docker) │
│ • QA Visuelle & Interactive : BrowserOS neo (`data-agent-*` + `CustomEvent`)  │
│ • Amélioration continue : `improvement_loop.py` (Score S = I×A/E) + Git push  │
└───────────────────────────────┬───────────────────────────▲───────────────────┘
                                │ rsync/tar code + .env.mock│ checkpoints + pull
                                │ + CULTURE_COPIER_...      │ + SHA-256 check
┌───────────────────────────────▼───────────────────────────┴───────────────────┐
│ WORKER GPU VAST.AI (GPU dédiée configurable `GPU_QUERY` — Jetable)            │
│ • PostgreSQL 16 + PostGIS + Redis 7 natifs + Mock API configurable            │
│ • 1 Modèle résident en VRAM (`OLLAMA_NUM_PARALLEL=3`, KV-cache `q8_0`)        │
│                                                                               │
│  [1. GPU Sprint Planner] ──► Lit WHITE_PAPER + CULTURE + openapi + gpu_memory │
│           │                  Planifie des micro-sprints massifs et itératifs  │
│           ▼                                                                   │
│  [2. Contract Gate]      ──► Met à jour `schema.ts` + `docs/openapi.json`     │
│           │                  Valide `tsc` + `drizzle-kit` + parité `--check`  │
│           ▼                                                                   │
│  [3. Workers Parallèles] ──► Sandboxes disjointes (ThreadPoolExecutor)        │
│    ├── Worker Backend    (`backend/` + DB/Redis TCP isolés)                   │
│    ├── Worker Harvester  (`harvester/` + DB/Redis TCP isolés)                 │
│    └── Worker Frontend   (`frontend/` + checks ciblés rapides)                │
│           │                                                                   │
│           ▼                                                                   │
│  [4. Merge Transactionnel, Re-Audit QA & Expansion Akira]                     │
│    • Merge sans collision + rollback snapshot sur échec (`gpu_transactions.py`)│
│    • [QA & Security Auditor] audite + ré-audite après fix -> `qa_feedback.md` │
│    • S'il reste du budget temps cycle, enchaîne la priorité suivante S=I×A/E  │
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

### E. Protocole « Copier et Faire Mieux » & Évolution Itérative (« Akira »)
Formalisé dans [`ai-hybrid-factory/docs/03_CULTURE_COPIER_ET_FAIRE_MIEUX.md`](./ai-hybrid-factory/docs/03_CULTURE_COPIER_ET_FAIRE_MIEUX.md) et automatisé dans [improvement_loop.py](./ai-hybrid-factory/scripts/improvement_loop.py) via le score $S = \frac{I \times A}{E}$ (rejet automatique si alignement ADN $A < 5$, cohérence stricte avec `PROJECT_SUBJECT` / `docs/01_WHITE_PAPER.md`, vérification des licences open source).
- **Ordres massifs d'Antigravity Neon (`neo_doc_planner.py`) :** génère des plans multi-chantiers calibrés sur `CYCLE_DURATION_MIN` et `AUTONOMOUS_MAX_HOURS`.
- **Expansion itérative sur GPU (`GPU_ITERATIVE_EXPANSION=true`) :** tant qu'il reste du budget temps dans le cycle GPU, l'orchestrateur ré-audite le dépôt, puise dans les améliorations concurrentes du même sujet et étend le système de manière organique et testée.
*Choix assumés (« No Bloat ») :* zéro CrewAI/LangChain sur GPU (0 surcharge token, 0 fragilité Python 3.14), zéro script monolithique `build_project.sh`, et pas de chargement multi-modèles concurrent sur 24 Go VRAM.

### F. Cycle de l'Orchestrateur (`CYCLE_DURATION_MIN`, boucle sous garde-fous)

L'agent superviseur **ne code pas** : il orchestre, contrôle et arbitre. Chaque cycle suit quatre étapes :

1. **Plan (`T0`)** — après lecture intégrale du [prompt superviseur](./ai-hybrid-factory/docs/prompts_systeme/01_prompt_superviseur.md), analyser le préflight, le rapport de cycle, les défauts visuels et le budget, puis rédiger dans `08_NEXT_SPRINT.md` un plan mesurable dont le noyau tient dans les 3 500 premiers caractères lus par le planner GPU.
2. **Développement GPU** — lancer un seul superviseur dans le mode configuré (`--autonomous` ou `--keep-warm`). La durée suit `CYCLE_DURATION_MIN`; le nombre de workers suit `GPU_WORKERS` (un worker était configuré sur la RTX 3090 observée). Au démarrage à froid, prévoir le préflight, les dépendances et le téléchargement du modèle; les cycles suivants réutilisent l'instance chaude et son cache.
3. **Rapatriement, analyse & tests** — à chaque fin de cycle configurée, récupérer code et journaux sans écraser le dépôt, vérifier les tests protégés et exécuter les vérifications disponibles pour le projet. Consigner les résultats réels dans `09_CYCLE_REPORT.md` et `10_VISUAL_DEFECTS_REPORT.md`; une proposition rejetée ou sans diff n'est pas intégrée.
4. **Amélioration & nouveau plan** — analyser les diffs et erreurs, mettre à jour `07_IMPROVEMENT_AUDIT.md`, corriger ou rollback les régressions, puis rédiger un plan fondé sur les preuves pour le cycle suivant.

> **Règle d'or :** aucun plan n'est recyclé tel quel. À chaque cycle de `CYCLE_DURATION_MIN`, de nouveaux objectifs mesurables sont produits à partir des preuves du cycle précédent, jusqu'à la perfection du projet ou l'atteinte des garde-fous (`.DONE`, `MAX_CYCLES`, `AUTONOMOUS_MAX_HOURS`, `MAX_BUDGET_USD` et seuil minimal de solde).

---

## 4. Configuration Centralisée par Environnement (`.env`) & Compatibilité Multi-OS

**Zéro valeur figée critique :** toute la durée, le matériel GPU, les ports, les seuils de cache/rate-limit et les clés de services sont configurables depuis [`ai-hybrid-factory/.env.example`](./ai-hybrid-factory/.env.example) (copié vers `.env` local au premier lancement).

| Catégorie `.env` | Variables Clés | Rôle |
| :--- | :--- | :--- |
| **Temps de cycle** | `CYCLE_DURATION_MIN`, `CYCLE_GPU_MARGIN_MIN`, `CYCLE_TIMEOUT_GPU` | Durée d'un cycle complet ; `CYCLE_TIMEOUT_GPU` est calculé automatiquement (`durée - marge`) s'il reste vide |
| **Temps complet & budget** | `AUTONOMOUS_MAX_HOURS` (`TOTAL_DEV_HOURS`), `MAX_CYCLES`, `MAX_BUDGET_USD` | Enveloppe totale de développement autonome (`MAX_CYCLES=0` = continu dans la limite d'heures et de budget) |
| **GPU dédiée & LLM** | `GPU_QUERY` (`DEDICATED_GPU`), `VAST_MIN_VRAM_GB`, `VAST_MAX_DPH`, `OLLAMA_MODEL`, `GPU_WORKERS` | Sélection exacte du GPU Vast.ai, du modèle local résident et du parallélisme |
| **Clés des services** | `VAST_API_KEY`, `NEO_API_KEY`, `AUTH_SECRET`, `NOTIFY_WEBHOOK_URL`, `COMPETITOR_REPOS`, `PROJECT_SUBJECT` | Identifiants locaux exclusivement sur l'hôte (jamais copiés sur le GPU) et cibles concurrentes |

Chaque OS dispose d'alternatives automatiques sans dépendance bloquante :

| OS Cible | Installateur | Moteur Conteneur | Symlink `shared-db` & Verrou | Sync GPU (`Vast.ai`) |
| :--- | :--- | :--- | :--- | :--- |
| **Linux (Fedora)** | `./install.sh` (`dnf`) | `podman` + `podman-compose` rootless (`:z` + `podman.socket`) | Symlink natif + `flock` | `rsync -az` + `ssh` |
| **Linux (Debian / Ubuntu)** | `./install.sh` (`apt-get` + NodeSource `22.x` si Node < 20) | `podman`/`podman-compose` ou fallback `docker.io` / `docker-compose-v2` | Symlink natif + `flock` | `rsync -az` + `ssh` |
| **macOS** | `./install.sh` (`Homebrew`) | `podman machine` auto-démarré ou fallback **Docker Desktop** / OrbStack | Symlink natif + verrou atomique `mkdir` + rewriting `.env` portable | `rsync -az` + `ssh` |
| **Windows** | `.\install.ps1` / `./install.sh` (`winget` / `choco` / `scoop`) + `.\start.ps1` / `.\stop.ps1` | **Docker Desktop** (ou Podman Desktop) avec `MSYS_NO_PATHCONV=1` | Symlink si autorisé, sinon copie auto-synchronisée + verrou `mkdir` + `taskkill` | `rsync` ou fallback natif **`tar` sur `ssh` / `scp`** |

---

## 5. Arborescence du Dépôt

```text
Dev/
├── README.md                                          # Point d'entrée & sommaire général
├── install.sh / install.ps1                           # Bootstrap multi-OS (Fedora, Debian, macOS, Windows)
├── ai-hybrid-factory/                                 # Usine autonome & monorepo de secours
│   ├── README.md                                      # Guide opérationnel de la factory
│   ├── compose.yaml                                   # Stack Podman / Docker (SELinux :z)
│   ├── start.sh / stop.sh / start.ps1 / stop.ps1      # Démarrage / arrêt stricts ($# -eq 0)
│   ├── config/factory.conf                            # Paramètres GPU, multi-agent, budget & QA
│   ├── docs/                                          # 00_MESSAGE_INITIAL_IA.md, Chapitres 01..10 & openapi.json
│   ├── backend/                                       # API Hono, Drizzle/PostGIS, GeoHash-6, OpenAPI
│   ├── harvester/                                     # Workers BullMQ, batching, spatial-buffer, shared-db
│   ├── frontend/                                      # Expo Router, Atomic UI, Agent-First & Offline-First
│   ├── scripts/                                       # Superviseur, GPU Multi-Agent, Repo Map, QA & OpenAPI
│   └── tests/                                         # Tests unitaires protégés (SHA-256), mocks & intégration
└── <projet-cible-externe>/                            # Projet externe optionnel (ex. realstackCMS, gitignoré dans Dev/, TARGET_PROJECT_DIR="../...")
```

---

## 6. Démarrage Rapide

```bash
# 0. Vérifier les clés, la cible, le stade d'avancement et la cohérence documentaire
python3 ai-hybrid-factory/scripts/env_loader.py --workdir ai-hybrid-factory --preflight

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
npm run typecheck
npm run test:unit
python3 -m unittest discover -s tests/unit -p 'test_*.py' -v
node scripts/generate_openapi.mjs --check
```
