# Message Initial pour l'Intelligence Artificielle — Initialisation & Passation d'Expertise (`ai-hybrid-factory`)

> **[DIRECTIVE PRIORITAIRE POUR TOUTE IA SUPERVISEUR]**  
> Si vous démarrez une session pour superviser, contrôler, reprendre ou réinitialiser le développement sur cette infrastructure, **LISEZ CE DOCUMENT D'INITIALISATION EN ENTIER AVANT TOUTE ACTION**, puis parcourez la documentation ordonnée du **Chapitre 1 (`01_WHITE_PAPER.md`)** au **Chapitre 9 (`09_VISUAL_DEFECTS_REPORT.md`)** dans ce dossier [`docs/`](./).

---

## 1. Résumé Exécutif de l'État Actuel (Déjà Configuré vs À Vérifier)

Ce dépôt (`/home/gamo/Bureau/Dev`) sépare strictement **la structure d'usine IA autonome (`ai-hybrid-factory/`)** du **projet applicatif cible** (`TARGET_PROJECT_DIR`). Lors de la phase initiale de mise en place et de contrôle, l'environnement complet a été préparé, audité et validé de bout en bout.

| Élément | État sur ce poste | Où vérifier / modifier (sans jamais exposer de secret dans Git) |
| :--- | :--- | :--- |
| **Projet cible à développer** | **Configuré :** `../realstackCMS` (dépôt Git indépendant, ignoré par `/home/gamo/Bureau/Dev/.gitignore`) | Variable `TARGET_PROJECT_DIR="../realstackCMS"` dans [`ai-hybrid-factory/.env`](../.env) (gitignoré) |
| **Clé API Vast.ai** | **Configurée localement & vérifiée** (crédit `$25.00`, dépense `$0.00`, compte `gyomang@gmail.com`, clé SSH publique `ed25519` enregistrée sur Vast) | `VAST_API_KEY` dans [`ai-hybrid-factory/.env`](../.env) (`chmod 600`) et `~/.config/vastai/vast_api_key` (CLI `vastai 1.13.0`) |
| **Secret d'authentification app (`AUTH_SECRET`)** | **Généré localement** (64 caractères hex aléatoires) | Variable `AUTH_SECRET` dans [`ai-hybrid-factory/.env`](../.env) et dans [`realstackCMS/.env`](../../realstackCMS/.env) |
| **Budget temps & cycles** | **Configuré pour 2 h totales par cycles de 20 min** | `AUTONOMOUS_MAX_HOURS=2`, `CYCLE_DURATION_MIN=20`, `CYCLE_GPU_MARGIN_MIN=4`, `CYCLE_TIMEOUT_GPU=""` (`16m` effectifs), `MAX_CYCLES=6`, `MAX_BUDGET_USD=5.00` |
| **Session GPU chaude & Checkpoints** | **Activés** (évite de re-télécharger `qwen2.5-coder:32b` à chaque cycle de 20 min) | `GPU_REUSE_WARM_INSTANCE="true"`, `GPU_MAX_WARM_CYCLES=6`, `GPU_CHECKPOINT_INTERVAL_SEC=300` |
| **GPU sélectionnée & image CUDA** | **Configurée : `RTX_5090` en mode strict** | `GPU_QUERY="RTX_5090"`, `VAST_STRICT_GPU="true"`, `VAST_MAX_DPH="0.75"`, `VAST_MIN_VRAM_GB=24`, `VAST_IMAGE="docker.io/nvidia/cuda:12.8.2-runtime-ubuntu24.04"` |
| **Environnement hôte** | **Validé** sur Linux Fedora/Ultramarine (Podman 5+ rootless + SELinux `:z`, Node 22+, Python 3.14) | Script idempotent [`../../install.sh`](../../install.sh) + socket `podman.socket` actif |
| **Instances GPU en cours** | **Aucune instance active (`[]`)** — phase d'initialisation uniquement | Vérifier avant/après via `vastai show instances --raw` |

> **Règle de sécurité absolue (Zero-Secret in Git & Zero-Secret on GPU) :**  
> Aucune clé API (`VAST_API_KEY`, `NEO_API_KEY`, `AUTH_SECRET`, tokens Git) ne doit jamais être inscrite dans un fichier suivi par Git ou synchronisée sur le GPU Vast.ai. Sur le GPU, `vast_supervisor.sh` ne pousse que `.env.mock` (ou `.vast_remote_app.env` sans secret).

---

## 2. Pourquoi la `RTX_5090` a été choisie (Analyse Marché Vast.ai)

Mesure en conditions réelles effectuée via `vastai search offers` (`verified=true`, `rentable=true`, `reliability>0.99`, `num_gpus=1`, `disk_space>=60`, `inet_down>=800`, `direct_port_count>=1`) :

| GPU | Offres disponibles | Prix min (`/h`) | Prix médian (`/h`) | `dlperf` max | Meilleur ratio `dlperf / $` | VRAM exploitable | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `RTX_3090` | 23 | `$0.1660` | `$0.2832` | `45.4` | `267.2` | `24.0 Go` | Trop juste en VRAM pour `32B` + contexte `16k` + `OLLAMA_NUM_PARALLEL=3` |
| `RTX_4090` | 45 | `$0.3651` | `$0.5344` | `125.7` | `256.6` | `24.0 Go` | ~2× plus chère que la 3090 pour la même limite à 24 Go |
| **`RTX_5090`** | **43** | **`$0.5081`** | **`$0.8401`** | **`199.6`** | **`391.5`** | **`31.8–32.0 Go`** | **Meilleur ratio performance/prix et marge VRAM large (coût ~\$1.00–\$1.50 pour 2 h)** |

- **Piège `VAST_MIN_VRAM_GB` à connaître :** Vast.ai rapporte `gpu_ram` en MiB arrondis légèrement en dessous de 32 Go exacts (ex. `31.8 Go`). Conserver `VAST_MIN_VRAM_GB=24` avec `GPU_QUERY="RTX_5090"` et `VAST_STRICT_GPU="true"` sélectionne uniquement des RTX 5090 réelles sans les éliminer sur un écart d'arrondi.

---

## 3. Expertise Acquise & Pièges Critiques Résolus (À Ne Pas Réapprendre)

Les futures IA gagnent un temps considérable en appliquant d'emblée ces enseignements vérifiés sur le terrain :

### A. Pièges CLI `vastai` (`1.13.0`) et supervision SSH
1. **Clé SSH (`vastai create ssh-key`) :** passer directement un chemin de fichier stocke littéralement la chaîne du chemin côté Vast. Toujours lire le contenu via `"$(cat "$pub_file")"` (géré dans `ensure_vast_ssh_key()` de [`vast_supervisor.sh`](../scripts/vast_supervisor.sh)).
2. **Destruction d'instance :** `vastai destroy instance <ID>` rejette `--force` et attend `-y` (déjà corrigé dans `vast_supervisor.sh`).
3. **Filtrage GPU côté serveur :** sans `gpu_name=...` dans la requête Vast, l'API ne renvoie que les ~47 offres les moins chères (souvent `P40` ou `CMP`), ce qui déclenchait des fallbacks vers le mauvais matériel. Toujours conserver `gpu_name` côté serveur et `VAST_STRICT_GPU="true"`.
4. **Ne jamais `source` `vast_supervisor.sh` imprudemment :** pour appeler des fonctions utilitaires en lecture seule sans lancer `main()`, utiliser `SUPERVISOR_LIBRARY_ONLY=1` (en plus du garde `BASH_SOURCE[0]` ajouté en bas de script).
5. **Traps Bash sous `set -u` (`bash -c`) :** tout `trap ERR` dans les scripts Bash doit utiliser `${BASH_SOURCE[0]:-${0:-bash}}` pour éviter une erreur de variable non liée lors d'appels via `bash -c`.

### B. Pièges Podman 5+ Rootless & SELinux (`:z`) sur Fedora
1. **Ports privilégiés `< 1024` :** sous rootless Podman, `net.ipv4.ip_unprivileged_port_start` vaut `1024`. Caddy (`80/443`) échoue en `EACCES` sans remappage. [`select-ports.sh`](../scripts/select-ports.sh) et son équivalent dans `realstackCMS` détectent ce plancher et remappent `80 -> 8080`, `443 -> 8443` automatiquement.
2. **`initdb` PostgreSQL en crash `Operation not permitted` :** si un `Dockerfile` Postgres se termine par `USER postgres`, un bind mount hôte `./data/postgres:/var/lib/postgresql/data:z` appartient à UID `0` (mappé à l'utilisateur hôte) dans le namespace utilisateur rootless, empêchant l'UID `999` (`postgres`) d'exécuter `chmod`/`initdb`. **Règle impérative :** laisser le `Dockerfile` Postgres sur `USER root` (comme amont `postgres:16-bookworm`) afin que l'entrypoint officiel applique `chown` puis bascule via `gosu postgres`.
3. **Socket Podman & SELinux :** conserver `:z` / `:ro,z` sur tous les volumes et s'assurer que `systemctl --user enable --now podman.socket` est actif (vérifié automatiquement par [`../../install.sh`](../../install.sh)).

### C. Pièges Démarrage à Froid `tsx watch` & Monorepo `npm workspaces`
1. **Blocage silencieux de `tsx watch` sur DB froide :** lors d'un premier démarrage, PostgreSQL met 5 à 15 s (`initdb` + `CREATE EXTENSION postgis/vector`). Sans backoff dans `backend/src/index.ts`, `runMigrations()` échoue avec `ECONNREFUSED` et `tsx watch` reste vivant en attente de modification de fichier — empêchant `restart: always` de relancer le conteneur. `runMigrationsWithRetry()` est désormais présent dans [`backend/src/index.ts`](../backend/src/index.ts) et dans `realstackCMS/backend/src/index.ts`.
2. **Ne jamais lancer `cd frontend && npm ci` dans un monorepo à workspaces racine (`realstackCMS`) :** npm 10+ détecte le `package.json` racine et supprime `backend/node_modules/.bin/tsx` et `node_modules/.bin` ! Toujours exécuter `npm ci` depuis la racine du projet et contrôler `$PROJECT_DIR/node_modules/.package-lock.json` (`realstackCMS/scripts/prepare-environment.sh` et `install.sh` corrigés en ce sens).
3. **Symlink `harvester/shared-db` & TypeScript (`tsc --noEmit`) :** dans `ai-hybrid-factory`, `harvester/tsconfig.json` doit conserver `"include": ["src/**/*.ts"]` pour ne pas compiler `shared-db/locations-repo.ts` hors contexte backend (`../lib/geohash.js`).
4. **Collision `SCRIPT_DIR` & flux SSE en tests :** ne pas nommer `SCRIPT_DIR` une variable globale dans des scripts sourcés en chaîne (`start.sh` utilise `FACTORY_ROOT`), et toujours annuler les flux SSE (`body?.cancel()`) + `.unref()` les timers heartbeat pour éviter 60 s d'attente en fin de test Node.

### D. Séparation Projet Externe (`TARGET_PROJECT_DIR`) sur GPU
- Quand `TARGET_PROJECT_DIR="../realstackCMS"` est défini :
  - L'hôte synchronise le code cible vers `/workspace/` sur le GPU, **mais isole les scripts de la factory dans `/workspace/.factory-scripts/` et les documents de pilotage dans `/workspace/.factory-docs/`** (`FACTORY_DOCS_DIR`) afin de ne jamais écraser `realstackCMS/scripts/` ni `realstackCMS/docs/`.
  - Les résolveurs partagés [`resolve_doc_file`](../scripts/env_loader.py) (Python) et [`resolve_doc_path`](../scripts/common.sh) (Bash) gèrent de manière transparente les noms chapitrés (`01_WHITE_PAPER.md`, ..., `09_VISUAL_DEFECTS_REPORT.md`) et les noms historiques dans les tests unitaires isolés.

---

## 4. Ordre de Lecture Obligatoire des Chapitres (`01` à `09`)

1. **Chapitre 1 — [`01_WHITE_PAPER.md`](./01_WHITE_PAPER.md)** : Vision produit, principes non négociables et garde-fous d'identité.
2. **Chapitre 2 — [`02_CAHIER_DES_CHARGES_BOUCLE_IA.md`](./02_CAHIER_DES_CHARGES_BOUCLE_IA.md)** : Cahier des charges d'origine et principes Host ↔ GPU.
3. **Chapitre 3 — [`03_CULTURE_COPIER_ET_FAIRE_MIEUX.md`](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md)** : Protocole stratégique « Copier et Faire Mieux » ($S = \frac{I \times A}{E}$, filtre $A \ge 5$, licences compatibles).
4. **Chapitre 4 — [`04_ARCHITECTURE.md`](./04_ARCHITECTURE.md)** : Architecture technique vivante (Multi-Agent Akira, Contract Gate, KV-cache préfixé, Sandbox PostgreSQL/Redis, QA & Security Auditor).
5. **Chapitre 5 — [`05_GUIDE_FACTORY_ET_SCRIPTS.md`](./05_GUIDE_FACTORY_ET_SCRIPTS.md)** : Guide opérationnel multi-OS, variables `.env`, commandes et inventaire des scripts.
6. **Chapitre 6 — [`06_IMPROVEMENT_AUDIT.md`](./06_IMPROVEMENT_AUDIT.md)** : Audit concurrentiel et backlog priorisé automatiquement par score $S$.
7. **Chapitre 7 — [`07_NEXT_SPRINT.md`](./07_NEXT_SPRINT.md)** : Cahier des charges exécutable du prochain cycle GPU.
8. **Chapitre 8 — [`08_CYCLE_REPORT.md`](./08_CYCLE_REPORT.md)** : Rapport des cycles GPU exécutés et validation d'intégration locale.
9. **Chapitre 9 — [`09_VISUAL_DEFECTS_REPORT.md`](./09_VISUAL_DEFECTS_REPORT.md)** : Défauts visuels et résultats QA BrowserOS neo sur `localhost`.

---

## 5. Playbooks Immédiats pour l'IA Superviseur

### Scénario A — Contrôler ou lancer le développement de `realstackCMS` (déjà configuré)

```bash
# 1. Vérifier l'installation, les dépendances, les clés Vast et la config (.env)
cd /home/gamo/Bureau/Dev
bash ./install.sh
export PATH="$HOME/.local/bin:$PATH"
vastai show instances --raw
vastai show user --raw

# 2. Vérifier la santé des tests des deux dépôts avant départ GPU
cd /home/gamo/Bureau/Dev/ai-hybrid-factory
npm run typecheck && npm run test:unit && python3 -m unittest discover -s tests/unit -p 'test_*.py' -v

cd /home/gamo/Bureau/Dev/realstackCMS
bash scripts/ci-local.sh

# 3. Actualiser l'audit et le plan de sprint pour realstackCMS (sans louer de GPU)
cd /home/gamo/Bureau/Dev/ai-hybrid-factory
bash scripts/antigravity_hook.sh --improve
bash scripts/antigravity_hook.sh --plan

# 4. UNIQUEMENT lorsque l'utilisateur ordonne de démarrer la production réelle (2h / 20 min) :
bash scripts/vast_supervisor.sh --autonomous
```

### Scénario B — Redémarrer la structure de dev sur un NOUVEAU projet (ou nouvelle machine)

1. **Vérifier les accès sur la machine :** contrôler la présence de `ai-hybrid-factory/.env` (copié depuis [`.env.example`](../.env.example)), de `VAST_API_KEY` (`~/.config/vastai/vast_api_key`), de la clé SSH (`vastai show ssh-keys --raw`) et de `AUTH_SECRET`. Si absents, lancer `./install.sh` puis renseigner `VAST_API_KEY` localement dans `.env` et via `vastai set api-key`.
2. **Isoler le nouveau dossier cible :** placer le projet cible à côté dans `/home/gamo/Bureau/Dev/<nouveau_projet>` et ajouter `/<nouveau_projet>/` dans `/home/gamo/Bureau/Dev/.gitignore` (ne jamais mélanger le dépôt Git de la factory avec le dépôt Git du projet développé).
3. **Configurer [`ai-hybrid-factory/.env`](../.env) :**
   - `TARGET_PROJECT_DIR="../<nouveau_projet>"` (ou laisser vide pour développer directement le monorepo intégré dans `ai-hybrid-factory/`).
   - Mettre à jour `PROJECT_SUBJECT`, `COMPETITOR_REPOS`, `LOCALHOST_ROUTES`, `AUTONOMOUS_MAX_HOURS`, `CYCLE_DURATION_MIN`, `MAX_CYCLES`, `MAX_BUDGET_USD`, `GPU_QUERY`, `VAST_STRICT_GPU`, `VAST_MAX_DPH`.
4. **Réinitialiser l'état runtime si c'est un nouveau projet :**
   ```bash
   cd /home/gamo/Bureau/Dev/ai-hybrid-factory
   node scripts/reset_project.mjs --dry-run   # Vérifier d'abord
   node scripts/reset_project.mjs --yes       # Nettoyer compteurs/mémoire/rapports si nouveau projet
   ```
5. **Contrôler localement avant toute location GPU :**
   - Exécuter `bash /home/gamo/Bureau/Dev/install.sh`.
   - Vérifier `./start.sh` -> `/health` -> `./stop.sh` et les tests du projet cible (et vérifier sous rootless Podman les règles de la section 3 : ports >= 1024, `USER root` dans tout Dockerfile Postgres avec bind mount, backoff DB dans `index.ts`).
   - Générer l'audit et le premier sprint (`antigravity_hook.sh --improve --plan`), puis attendre l'autorisation explicite avant `vast_supervisor.sh --autonomous`.
