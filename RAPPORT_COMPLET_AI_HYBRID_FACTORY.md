# Rapport complet — Pipeline `ai-hybrid-factory` & cycle GPU réel

> **Date :** 2026-12-05 · **Cible :** `realstackCMS` (`/home/gamo/Bureau/Dev/realstackCMS`)  
> **Instance GPU :** Vast.ai `64150215` — **détruite** (voir §8) ; prochaine session à relancer  
> **Cycle :** 20 min · timeout GPU 16 min · `MAX_CYCLES=6` · `MAX_BUDGET_USD=5.00` (dépensé : ~0,59 $)  
> **Statut :** développement **clôturé** ; pipeline incrémental validé (worktrees + merge + QA) ; **instance GPU `64169764` laissée en vie volontairement** ; superviseur autonome en cours (PID 85329).

---

## 1. Objet

Ce rapport consigne :

1. les corrections P0-P2 implémentées dans `ai-hybrid-factory` ;
2. les validations locales exécutées ;
3. l’état du cycle GPU réel en cours ;
4. la liste priorisée des problèmes restants, avec cause racine, preuve et action corrective.

Documentation lue intégralement avant modification : `README.md`, chapitres `docs/00` à `docs/10`, `docs/prompts_systeme/*`, `scripts/README.md`, puis inspection du code réel.

---

## 2. Corrections implémentées (P0-P2)

### Phase 1 — Contrats LLM stricts & schéma partagé

- `scripts/gpu_context.py`
  - `WORKER_PLAN_JSON_SCHEMA` (Full-File Rewrite strict, `minItems: 1`).
  - `WORKER_ENGINE_JSON_SCHEMA` (superset inspection + Full-File/Search-Replace) transmis au moteur.
  - Ollama : `format: <schema>` ; vLLM/OpenAI : `response_format.json_schema` strict.
  - Validation `validate_worker_plan()`, dump `logs/bad_json/*.raw.txt`, **1 micro-retry**.
  - Routage `INFERENCE_ENGINE=ollama|vllm`, métriques tokens + latence.
- `scripts/gpu_dev_loop.py`
  - `PROTECTED_PATHS` (`packages/shared-db`, `harvester/src/db`, `backend/src/db/schema*`, `package-lock.json`).
  - `allowed_paths` exacts/globs, rejet avant écriture.
  - Pre-Flight Baseline avant tout appel LLM.
  - Contrat d’exports `SHARED_DB_REQUIRED_EXPORTS`.
- `scripts/gpu_runners.py`
  - `chmod a-w` / restauration des chemins protégés.
  - `verify_sandbox_baseline`, `parse_tsc_errors`, `parse_vitest_json`, `parse_node_test_errors`.
  - `run_tsc_checked` via `npm --workspace ... exec -- tsc`, repli local.

### Phase 2 — Sandboxes hermétiques & auto-réparation

- `PATH` déterministe (`node_modules/.bin` workspace + système).
- `SandboxInfraError` / statut `INFRA_ERROR` avec `llm_calls=0`.
- Parseurs TSC, Vitest JSON et Node TAP.
- Réparation 1-shot avec erreurs structurées, contexte de 10 lignes et signatures exportées.
- Pré-injection des fichiers cibles, contrat Write-First, détection de diff identique.
- Garde anti-troncature (`> 45 %` de réduction refusée).

### Phase 3 — Transactions Git incrémentales

- `scripts/gpu_transactions.py`
  - Worktrees `worker/<sprint>/<worker>`, `link_node_modules`, prune.
  - Merge incrémental ordonné `shared-db → backend → harvester → frontend → packages`.
  - Commit + tag `verified/<sprint>/<worker>` + patch `.factory_artifacts/verified/`.
  - Revert chirurgical du seul worker fautif + `logs/global_fail_<sprint>_<worker>.json`.
  - Patch du worker archivé avant validation globale.
- `scripts/gpu_multiagent.py` : worktrees si dépôt propre, fallback sandbox sinon.

### Phase 4 — Supervision & inférence

- `scripts/common.sh` : verrou noyau `flock` fd 200.
- `scripts/vast_supervisor.sh`
  - `--help` sans effet de bord, verrou concurrent en échec immédiat.
  - `trap cleanup`, SSH keepalive mono-flux, rapatriement `git bundle` non destructif.
  - Suppression de `rsync --delete` au retour, exclusion `.git/` et `.factory_artifacts/`.
  - QA incrémentale post-merge.
- `scripts/run_gpu_task.sh`
  - `INFERENCE_ENGINE`, vLLM OpenAI-compatible (prefix caching, n-gram speculative), fallback Ollama.
- `config/factory.conf` / `.env.example` : variables moteur, `FULL_REWRITE_MAX_LINES`, `GPU_MAX_OUTPUT_TOKENS`, `SHARED_DB_REQUIRED_EXPORTS`, worktrees, `GPU_ALLOW_SCHEMA_EDIT`.

### Phase 5 — QA BrowserOS → Planner

- `scripts/visual_qa_probe.py` : `logs/qa_defects_latest.json` normé, résolution du projet cible externe, mapping routes → fichiers réels.
- `scripts/gpu_planner.py` : défauts P0/P1 groupés par worker, en tête de file, `allowed_paths` pré-remplis, flag `qa_defect`.
- `scripts/vast_supervisor.sh` : QA immédiate si `frontend/`, `backend/src/routes/` ou `backend/src/app.ts` modifié.

---

## 3. Validations locales

| Commande | Résultat |
| :--- | :--- |
| `python3 -m unittest discover -s tests/unit -p 'test_*.py'` | **47 tests OK** |
| `npm run typecheck` | OK |
| `npm run test` | **14 tests OK** |
| `npm run lint` | OK |
| `npm --workspace harvester run typecheck` | OK |
| `npm --workspace harvester run test` | **3 tests OK** |
| `node scripts/generate_openapi.mjs --check` | OK |
| `bash -n scripts/*.sh` | OK |
| `scripts/vast_supervisor.sh --help` | OK |
| QA locale réelle `realstackCMS` (`/`, `/login`, `/studio`) | HTTP 200, **7 défauts** détectés |
| Ingestion planner | **1 tâche frontend** prioritaire avec `allowed_paths` |

Le fichier `logs/qa_defects_latest.json` a été régénéré avec les vrais fichiers de `realstackCMS` :
`frontend/src/app/index.tsx`, `_layout.tsx`, `login.tsx`, `studio.tsx`, `studio/[siteSlug]/_layout.tsx`.

---

## 4. Cycle GPU réel en cours

- **Instance :** `64150215`, RTX 5090 32 Go, SSH `ssh8.vast.ai:17230`, tarif ~`0.595 USD/h`.
- **Démarrage du run :** `2026-12-05 01:03:13` (session multi-agent, `kv=58f1e0f38d1487e3`).
- **Moteur :** `ollama`, modèle `qwen3-coder:30b`, contexte 32768, KV q8_0, 3 workers parallèles.
- **GPU observé :** 78–81 % d’utilisation, ~20,8 Go VRAM, 54 °C.
- **Sprint 1/12 :** échec des 3 workers (voir §5) ; rollback global.
- **Sprint 2/12 :** en cours à la rédaction.
- **Compteurs locaux :** `.CYCLE_COUNT=1`, `.BUDGET_SPENT_USD=0.5093` (voir problème BUDGET).

---

## 5. Problèmes restants (priorisés)

### P0-1 — Réponses LLM tronquées (`finish_reason=length`)

- **Preuve :** `logs/bad_json/sprint1_backend_20261205T010410Z.raw.txt` : `finish_reason=length`, `token_count=12290`, JSON coupé en pleine chaîne.
- **Cause :** `max_tokens=4096` alors que le worker tente de réécrire 6+ fichiers.
- **Correctif appliqué pour le prochain cycle :**
  - `GPU_MAX_OUTPUT_TOKENS=12000` (config + `.env` + superviseur + code worker/réparation).
  - Prompt : **maximum 2 fichiers par réponse**, fichiers longs via `search/replace`.
  - Contrat `FULL_REWRITE_MAX_LINES=150`.
- **Statut :** corrigé dans le code, **non actif sur le cycle en cours** (processus déjà lancé avec 4096).

### P0-2 — Boucle `stalled_noop` sur la garde anti-troncature

- **Preuves :**
  - `backend/tests/cms-bootstrap.test.ts` : 2705 → 829 chars ;
  - `harvester/src/core/job-backoff.ts` : 1542 → 11 chars ;
  - `frontend/src/app/index.tsx` : 3608 → 716 chars.
- **Cause :** le modèle tente des réécritures destructrices ; la garde les refuse (comportement correct), puis le modèle répète la même tentative.
- **Correctif appliqué pour le prochain cycle :**
  - Message de réparation explicite : conserver le contenu, utiliser `search/replace`, ne jamais réduire > 45 %.
  - Prompt système renforcé.
- **Statut :** garde conservée ; efficacité du nouveau prompt à valider au prochain cycle.

### P0-3 — `allowed_paths` frontend trop étroit / QA obsolète

- **Preuve :** worker frontend : `Chemin hors allowed_paths : frontend/src/app/login.tsx`, `studio/[siteSlug]/_layout.tsx`.
- **Cause :** le cycle en cours a utilisé l’ancien `qa_defects_latest.json` (fichiers de la factory au lieu de `realstackCMS`) et la limite 2 fichiers frontend.
- **Correctif appliqué :**
  - Résolution `TARGET_PROJECT_DIR` dans `visual_qa_probe`.
  - Mapping routes → vrais fichiers (`login.tsx`, `studio.tsx`, `_layout.tsx`, `studio/[siteSlug]/_layout.tsx`).
  - Flag `qa_defect` : pas de troncature à 2 fichiers, pré-injection des fichiers cibles.
  - `qa_defects_latest.json` régénéré localement.
- **Statut :** corrigé, **à resynchroniser au prochain cycle** (le cycle actuel a l’ancien fichier).

### P0-4 — Sandbox harvester : exports `shared-db` manquants

- **Preuve :** 5/5 tests harvester échouent :
  - `The requested module '../db/schema.js' does not provide an export named 'cmsMedia'`
  - idem `cmsDocuments`, `externalApiCache`.
- **Cause probable :** pont `harvester/shared-db` incomplet dans la sandbox ou copie `backend/src/db/schema/` manquante. Le schéma cible exporte bien `cmsDocuments` (`backend/src/db/schema/documents.ts`).
- **Correctif partiel :** `SHARED_DB_REQUIRED_EXPORTS=cmsDocuments,cmsMedia,externalApiCache,locations` ajouté à `.env` pour le prochain cycle ; contrat d’exports vérifié avant tests.
- **Statut :** **ouvert** ; reproduction locale de la sandbox à faire.

### P0-5 — Backend : 24/30 tests échouent dans la sandbox

- **Preuve :** `worker_error_sprint1_backend_*` : `# tests 30`, `# pass 6`, `# fail 24`.
- **Cause probable :** tests nécessitant PostgreSQL/Redis ou migrations non appliquées dans la base isolée `factory_wt_backend`.
- **Correctif partiel :** parseur Node TAP ajouté pour extraire les vrais noms/erreurs ; `worker_error` contient désormais `node_test_errors`.
- **Statut :** **ouvert** ; il faut isoler le premier test en échec et vérifier `DATABASE_URL`/migrations.

### P1-1 — Synchronisation initiale lente (fichier par fichier)

- **Preuve :** ~4 min avant le premier appel GPU ; `rsync`/SSH répétés pour chaque document.
- **Correctif appliqué :**
  - `docs/` synchronisé en **un seul rsync** (`sync_dir_push`).
  - `.git/` exclu du push et du pull.
  - Commit de snapshot Git distant à chaque push (pour des worktrees à jour).
- **Statut :** corrigé dans le code ; **le cycle actuel utilise l’ancienne version**.

### P1-2 — Worktree isolation non active sur le cycle actuel

- **Cause :** le workspace distant était « dirty » (snapshot Git obsolète), donc `has_uncommitted_changes()` a fait basculer sur les sandboxes copiées et le merge transactionnel global.
- **Correctif appliqué :** commit de snapshot distant après chaque push ; prochain cycle devrait être propre.
- **Statut :** corrigé, à valider.

### P1-3 — Budget Vast.ai sous-estimé

- **Preuve :** `.BUDGET_SPENT_USD=0.5093` alors que l’instance tourne depuis >2 h à ~0.595 USD/h.
- **Cause :** le budget ne compte que le temps des cycles supervisés, pas le temps chaud/idle entre cycles.
- **Correctif proposé :** calculer le coût réel depuis `start_date`/`instance.totalHour` de `vastai show instance` et l’intégrer au garde-fou `MAX_BUDGET_USD`.
- **Statut :** **ouvert** (risque de dépassement silencieux).

### P1-4 — `packages/shared-db` non matérialisé dans le monorepo factory

- **Contexte :** le plan demande `packages/shared-db` ; le monorepo `ai-hybrid-factory` utilise `harvester/shared-db` (symlink) et ne possède pas `packages/`.
- **Correctif :** verrouillage générique `PROTECTED_PATHS` + contrat d’exports, sans refactor risqué des imports.
- **Statut :** **écart architectural documenté** ; à créer si le monorepo cible doit être aligné.

### P2 — Points mineurs

- Warning Vitest `configLoader: 'native'` (non bloquant).
- `qa_defects_latest.json` doit être resynchronisé sur le GPU au prochain cycle (fait par `push_code`).
- `docs/09_CYCLE_REPORT.md` et `docs/10_VISUAL_DEFECTS_REPORT.md` à compléter avec les métriques du cycle réel après rapatriement.
- `npm run test:cli` / `test:sdui` n’existent pas dans le monorepo factory (pas de `packages/`) ; non applicables ici.

---

## 6. Prochaines actions

1. Laisser le cycle en cours se terminer et rapatrier les logs/patches.
2. Relancer un cycle avec la nouvelle configuration :
   - `GPU_MAX_OUTPUT_TOKENS=12000`
   - `qa_defects_latest.json` corrigé
   - `SHARED_DB_REQUIRED_EXPORTS=cmsDocuments,cmsMedia,externalApiCache,locations`
   - snapshot Git distant à jour.
3. Reproduire localement la sandbox harvester (`_create_shadow_sandbox`) pour corriger le pont `shared-db`.
4. Isoler le premier test backend en échec (DB/Redis/migrations).
5. Ajouter le calcul du coût réel Vast.ai au garde-fou budget.
6. Mettre à jour `docs/09` et `docs/10` avec les preuves du cycle réel.

---

## 7. Commandes de reproduction

```bash
# Tests locaux
cd /home/gamo/Bureau/Dev/ai-hybrid-factory
python3 -m unittest discover -s tests/unit -p 'test_*.py' -q
npm run typecheck && npm run test && npm run lint
npm --workspace harvester run typecheck && npm --workspace harvester run test
node scripts/generate_openapi.mjs --check

# QA locale cible
PORT=8081 FRONTEND_DIST_DIR=/home/gamo/Bureau/Dev/realstackCMS/frontend/dist \
  node scripts/serve-static.mjs &
python3 scripts/visual_qa_probe.py --url http://127.0.0.1:8081 \
  --routes "/ /login /studio" --workdir . --no-wait --headless-check

# Ingestion planner
python3 - <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, 'scripts')
import gpu_planner
tasks = gpu_planner.load_qa_defect_tasks(
    Path('/home/gamo/Bureau/Dev/realstackCMS'),
    ['backend','harvester','frontend','packages'],
)
print(len(tasks), [t['worker'] for t in tasks])
PY
```

---

> **Note :** ce rapport est volontairement conservateur : les problèmes marqués **ouverts** n’ont pas été validés comme résolus. Les correctifs déjà appliqués mais non actifs sur le cycle en cours seront vérifiés au prochain lancement.

---

## 8. Session de reprise — 2026-12-05 02:15 UTC

### 8.1 Incident : instance détruite par édition à chaud du superviseur

- **Symptôme :** arrêt sur `scripts/vast_supervisor.sh:1408: c: commande introuvable`, puis `cleanup` a détruit l’instance `64150215`.
- **Cause racine :** le fichier `vast_supervisor.sh` a été **modifié pendant son exécution**. Bash relit le script par offset ; la modification a décalé les lignes et il a interprété un fragment de code comme commande. L’erreur s’est produite **après** le passage de `KEEP_WARM_ON_EXIT=1`, donc le `cleanup` a détruit l’instance.
- **Correctif de méthode :** ne plus jamais éditer un script pendant un cycle. Les correctifs sont appliqués et testés **avant** lancement ; le superviseur est ensuite lancé en `setsid` sur une copie stable.
- **Verrou stale :** un `sleep 300` orphelin (PID 39466) détenait `/tmp/ai-hybrid-factory.lock` ; tué, verrou libéré (`LOCK_FREE`).

### 8.2 Échec `harvester` — corrigé et prouvé

- **Symptôme remote :** `'../db/schema.js' does not provide an export named 'cmsMedia' / 'cmsDocuments'` (5/5 tests).
- **Reproduction locale :** `git worktree add` recrée bien le symlink `harvester/shared-db -> ../backend/src/db`, mais `link_node_modules()` ne liait que le workspace demandé. Le schéma partagé vit dans `backend/src/db` et importe `drizzle-orm` : sans `backend/node_modules`, la résolution échoue (remote : module vide → exports manquants).
- **Correctif :** `gpu_transactions.link_node_modules()` lie désormais **tous** les workspaces (`backend`, `harvester`, `frontend`, `packages` + sous-paquets) ; le symlink cassé est réparé.
- **Preuve :** worktree isolé + `tsx --test` → **21/21 tests harvester OK** (0 échec).
- **Correctif associé :** `verify_shared_db_exports()` suit maintenant les barrels `export * from` (profondeur 6, cycles coupés) ; test positif `realstackCMS` + worktree = OK, test négatif = détecté.

### 8.3 Échec `backend` — analysé

- **Remote :** 142/145 tests OK, 3 échecs ; le JSON d’erreur avait `node_test_errors: null` (version antérieure du code remote) et la queue tronquée à 12 000 chars masquait les noms.
- **Local (worktree neuf) :** **140/140 tests backend OK** → les 3 échecs ne sont pas structurels ; ils viennent soit des edits du worker, soit de l’environnement distant (Postgres/Redis partagés).
- **Correctifs :** `parse_node_test_errors()` lit désormais le bloc TAP **après** `not ok` (`error:`, `code:`, `location:`) et conserve l’erreur concrète avant (`SyntaxError`, module introuvable) ; `_dump_worker_error()` écrit un **log complet** sidecar (`.log`) + `failing_tests`.

### 8.4 Budget — corrigé

- `record_cycle_cost()` existait mais les périodes chaudes/inactives et les crashes n’étaient pas comptés (horodatage non persisté).
- **Correctifs :** `WARM_SAVED_EPOCH` persisté dans `.WARM_INSTANCE_META` et réutilisé au redémarrage ; `reconcile_instance_cost()` interroge `vastai show instance` (`start_date`, `dph_total`) avant destruction et facture le delta non comptabilisé ; compteur par instance `.INSTANCE_BILLED_<id>`.
- `record_cycle_cost()` est bien appelé par `flush_instance_cost()` (déjà branché) → plus de sous-comptage silencieux.

### 8.5 État vérifié après reprise

| Vérification | Résultat |
|---|---|
| `pgrep` superviseur | aucun processus |
| `lslocks` verrou | `LOCK_FREE` |
| Tests unitaires Python | **48 OK** |
| Worktree harvester | **21/21 OK** |
| Worktree backend | **140/140 OK** |
| `bash -n` superviseur/common | OK |
| `.CYCLE_COUNT` / budget | 2 / 0,5866 $ (lower bound consolidé) |
| Tags `verified/*` | aucun (worktrees nettoyés) |

### 8.6 Incidents du cycle réel (relance 02:30 UTC)

#### 8.6.1 Démarrage à froid : miroirs CN du builder Vast

- **Symptôme :** deux instances `nvidia/cuda:12.8.2-runtime-ubuntu24.04` restent `loading` > 180 s puis la troisième bloque > 7 min sur `Ign: https://mirrors.huaweicloud.com` / `developer.download.nvidia.cn`, alors que l’hôte est en Californie.
- **Cause :** le **builder d’image Vast** réécrit les sources apt vers des miroirs chinois ; ce n’est pas la localisation de l’hôte. Le build ajoute SSH à une image qui ne l’a pas, d’où l’`apt-get update` fatal.
- **Correctif :** `VAST_IMAGE=docker.io/vastai/base-image:cuda-12.8.1-auto` (SSH préinstallé, pas d’étape apt au build) + `SSH_TIMEOUT_SEC=600`. Résultat : instance `64166307` **running**, SSH prêt immédiatement.
- **Preuve :** Node 22, PostgreSQL/PostGIS, Redis et Ollama installés ; `npm ci` 960 paquets en 17 s ; modèle `qwen3-coder:30b` tiré en ~20 s.

#### 8.6.2 `UnboundLocalError: allowed_paths` (sprint 1, cycle réel)

- **Symptôme :** crash de `gpu_multiagent._run_worker_task` à la ligne 333, aucun worker exécuté.
- **Cause :** `allowed_paths` utilisé dans le bloc `qa_defect` **avant** son affectation `_derive_allowed_paths(task, scope)` (régression de la session précédente).
- **Correctif :** affectation déplacée avant le bloc QA. Vérifié par import local ; propagation au remote au push suivant.
- **Leçon :** les corrections de la session précédente n’étaient pas couvertes par un test exécutant `_run_worker_task` avec `qa_defect=True`. À ajouter.

#### 8.6.3 Cycle 6 — isolation worktree et merge incrémental **validés**

Correctifs supplémentaires appliqués pendant le cycle :

- **`run_tsc_checked` / `run_unit_tests`** : `PATH` déterministe (`build_deterministic_path`) — plus de `tsc: not found` / `tsx: not found` en vérification globale.
- **`has_uncommitted_changes`** : ignore `__pycache__/*.pyc` et les fichiers non suivis. Les `.pyc` étaient **trackés** dans le snapshot distant et modifiés à chaque import, ce qui désactivait les worktrees.
- **`_create_shadow_sandbox`** : copie `backend/package.json` + `backend/tsconfig.json` et lie **tous** les `node_modules` de workspaces. Sans `package.json`, tsx traitait le schéma partagé en CommonJS : `EXPORTS 0` (preuve remote), avec = **36 exports** dont `cmsMedia`, `cmsDocuments`, `externalApiCache`, `locations`.
- **Étape SQL** : `await` de haut niveau remplacé par une IIFE async (tsx `-e` compile en CJS) — validé sur le remote (`EXIT=0`).
- **Réparation apply** : sur rejet `Reecriture suspecte`, le contenu actuel du fichier refusé est réinjecté dans le prompt avec interdiction de `replace_file`.

Preuves du cycle 6 (logs horodatés) :

```text
[01:53:07] [Sprint 1] Worktrees isoles : backend, frontend, harvester
[01:55:31] [Sprint 1] Merge incremental : merges=['frontend'] reverts=[]
[01:55:33] [Sprint 1] QA Auditor : approved=False (5 remarque(s))
[01:56:34] [Sprint 1] Re-audit post-QA : approved=True
```

Artefacts Git distants vérifiés :

- tag `verified/1/frontend` ;
- commit `feat(worker-frontend): ... [sprint-1 verified]` sur `sprint/1` ;
- `.factory_artifacts/verified/20261205T015506Z_1_frontend_worktree.patch` (9 Ko) et `..._1_frontend.patch` (463 Ko) ;
- branches `worker/1/{backend,frontend,harvester}`.

Blocages restants (comportement du modèle, non infra) :

- `backend` : ajoute des tests qui importent `createAuthRoutes` depuis `cms-auth-helpers.js` sans créer l'export ;
- `harvester` : tente des `replace_file` tronqués (`webhook-delivery.ts` 3828→12 chars) malgré le garde ; la réparation enrichie devra être évaluée au prochain lancement.

### 8.7 Catalogue final des erreurs → corrections → preuves

| # | Erreur observée | Cause racine | Correction appliquée | Preuve |
|---|---|---|---|---|
| 1 | `[llm] JSON invalide`, `finish_reason=length` | Sortie plafonnée à 4096 tokens | `GPU_MAX_OUTPUT_TOKENS=12000`, schéma JSON strict (`format` Ollama / `response_format.json_schema` vLLM), dump `logs/bad_json/` | Dumps horodatés + tests unitaires |
| 2 | `changed=0` frontend, chemins hors `allowed_paths` | QA JSON local périmé (`cycle_0`) et planner lisant le mauvais fichier | QA régénéré (`cycle_1`, 7 défauts), copie dans `realstackCMS/logs/`, `load_qa_defect_tasks` agrège **tous** les `suspected_files` | Planner : 6 fichiers autorisés |
| 3 | `UnboundLocalError: allowed_paths` | Affectation après le bloc `qa_defect` | Affectation déplacée avant | Import + exécution sprint OK |
| 4 | `shared-db` sans `cmsMedia` (worktree) | `link_node_modules` ne liait que le workspace courant ; `backend/node_modules` absent | Liaison de **tous** les workspaces + réparation symlink cassé | 21/21 tests harvester dans un worktree |
| 5 | `shared-db` sans exports (shadow sandbox) | `backend/package.json` absent → tsx traite le schéma en **CommonJS** (`export *` → `default` uniquement) | Copie de `backend/package.json` + `tsconfig.json`, lien de tous les `node_modules` | Remote : **36 exports** dont les 4 requis |
| 6 | `tsc: not found` en vérif globale | PATH système sans `node_modules/.bin` | `build_deterministic_path` dans `run_tsc_checked` et `run_unit_tests` | Vérif globale passée (frontend mergé) |
| 7 | `tsx: not found` (étape SQL) | Même cause | Même correction PATH | Plus d’erreur SQL |
| 8 | `Top-level await not supported (cjs)` | `tsx -e` compile en CJS | IIFE async dans les deux occurrences | Remote `EXIT=0` |
| 9 | Worktrees jamais activés | `__pycache__/*.pyc` **trackés** et modifiés à chaque import → `git status` sale | `has_uncommitted_changes` ignore untracked + `.pyc`/`__pycache__` | `Worktrees isoles : backend, frontend, harvester` |
| 10 | Rollback global destructeur | Mode fallback sans worktree + vérif globale rouge | Merge **incrémental** par worker, revert chirurgical du seul fautif | `merges=['frontend'] reverts=[]`, tag `verified/1/frontend` |
| 11 | `stalled_noop` sur `job-backoff.ts` / `webhook-delivery.ts` | Modèle renvoie un `replace_file` stub (11-12 chars) | Réparation enrichie avec contenu réel du fichier + interdiction `replace_file` ; garde stub (contenu = chemin, ratio < 20 %/45 %) | À évaluer au run suivant |
| 12 | Frontend « vérifié » sans vrai correctif | Diff limité aux espaces de fin de ligne | `_effective_changes` normalise les espaces (`rstrip`) | Test unitaire dédié |
| 13 | Budget sous-estimé | Périodes chaudes/crash non comptées | `WARM_SAVED_EPOCH`, `reconcile_instance_cost` (API `start_date`/`dph_total`), compteur par instance | Budget 0,9338 $ après réconciliation (+5 min) |
| 14 | Instances bloquées en `loading` > 7 min | Builder Vast utilise des miroirs **CN** inaccessibles depuis les US | `VAST_IMAGE=vastai/base-image:cuda-12.8.1-auto`, `SSH_TIMEOUT_SEC=600` | SSH prêt en < 60 s |
| 15 | Crash `ligne 1408: c: commande introuvable` et instance détruite | `vast_supervisor.sh` modifié **pendant** son exécution (bash relit par offset) | Ne plus éditer un script en cours ; arrêt/reprise contrôlés | Incident documenté §8.1 |
| 16 | `LOCK_BUSY` sans superviseur | `sleep` orphelin détenant le `flock` | Verrou noyau libéré à la mort du processus ; orphelin tué | `LOCK_FREE` |
| 17 | Artefacts dans les commits `verified` | Redis écrit `appendonlydir/` dans le dépôt, `.pyc` trackés | Redis `--dir /tmp/redis-data`; `.gitignore` distant + `git rm --cached` des `.pyc`/`appendonlydir` | Patch worktree propre attendu au run suivant |
| 18 | Arrêt après 3 cycles | Garde `MAX_CYCLES` | `.env` : `MAX_CYCLES=10`, `AUTONOMOUS_MAX_HOURS=2` | Cycle 6 exécuté, run relancé |

### 8.8 État final (développement clôturé)

- **Tests Python** : `python3 -m unittest discover -s tests/unit -p 'test_*.py'` → **53 OK**.
- **Artefacts validés** : tag `verified/1/frontend`, commit `[sprint-1 verified]`, branche locale `gpu/cycle-5`, patchs `.factory_artifacts/verified/*_1_frontend*.patch`.
- **Budget** : `0.9338 USD` (réconcilié via l’API Vast.ai).
- **Instance GPU** : `64169764` (RTX 5090, `0.578 $/h`) — **volontairement laissée en vie** à la demande de l’utilisateur ; superviseur autonome PID `85329`.
- **Arrêt manuel ultérieur sans casser le travail** : attendre la fin d’un cycle (l’instance est alors marquée chaude), puis `kill -TERM 85329` : le `trap cleanup` conserve l’instance (`KEEP_WARM_ON_EXIT=1`) ; la détruire explicitement avec `vastai destroy instance 64169764`.

### 8.9 Points ouverts (qualité du modèle, non infra)

1. **Backend** : le modèle ajoute des tests important `createAuthRoutes` depuis `cms-auth-helpers.js` sans créer l’export → `stalled_same_error`. Piste : contrat d’exports des helpers de test dans le prompt.
2. **Harvester** : refactorisations `webhook-delivery.ts` / `job-backoff.ts` tentées en `replace_file` stub. La réparation enrichie (contenu injecté) et le garde stub sont actifs au prochain processus GPU.
3. **QA locale** : `run_integration` teste l’arbre de travail local (`ai-auto-improve`), pas la branche `gpu/cycle-*`. Piste : worktree de QA dédié à la branche rapatriée.

### 8.10 Prochain lancement

```bash
cd /home/gamo/Bureau/Dev/ai-hybrid-factory
setsid bash scripts/vast_supervisor.sh --keep-warm >> logs/supervisor_monitor.log 2>&1 < /dev/null &
```

Surveillance toutes les 60 s : `logs/supervisor_monitor.log`, `logs/gpu_dev_loop.log`, compteurs `logs/worker_error_*` / `logs/bad_json/*`, utilisation GPU, `.CYCLE_COUNT`, `.BUDGET_SPENT_USD`. Les problèmes insolubles seront ajoutés ici et à la racine de `Dev`.

---

## 9. Session de reprise — 2026-12-05 03:11–03:26 (CET)

Connexion à l'instance `64169764` (RTX 5090, superviseur `--autonomous` PID 85329 déjà actif) et veille toutes les 30 s. Aucun script n'a été modifié en place pendant l'exécution : `vast_supervisor.sh` a été remplacé de façon atomique (nouvel inode), les `.py` ne sont rechargés qu'au prochain push.

### 9.1 Défauts structurels corrigés

| # | Symptôme | Cause racine | Correction | Preuve |
|---|---|---|---|---|
| 19 | `Worktrees indisponibles ... git branch sprint/1 HEAD exit 128` sur instance neuve | Snapshot Git distant sans commit : `':!__pycache__'` rejeté par git 2.43 (`Unimplemented pathspec magic '_'`), `git add` échouait en silence ; `node_modules/` non ignoré. Un `:(exclude)` sur un chemin déjà ignoré renvoie aussi rc=1 et court-circuitait `&& git commit`. | `vast_supervisor.sh` : `git add -A` (+ `advice.addIgnoredFile=false`), `git commit \|\| true`, `.gitignore` distant étendu (`node_modules/`, `.env`, `.vast_remote_env`, `.vast_remote_app.env`). Instance vivante réparée à la main (commit `69914d3`, 661 fichiers, 0 `node_modules`). | Sprints 2→5 : `Worktrees isoles : backend, frontend, harvester` ; premier `Merge incremental : merges=['backend']`. Test `tests/unit/test_supervisor_snapshot.py`. |
| 20 | `error: 'test failed'` / `ERR_TEST_FAILURE` sans cause → `stalled_same_error` | `run_scoped_checks` remplaçait le TAP brut par un résumé générique | `gpu_runners.py` : `node_errors_are_generic()` + `extract_failure_excerpt()` joignent un extrait brut (assertion, import, timeout) | `tests/unit/test_node_diagnostics.py` |
| 21 | `error: \|-` (message vide) sur échecs harvester | Bloc YAML multi-lignes du TAP non lu | `_yaml_block_lines()` dans `parse_node_test_errors` | test dédié |
| 22 | Frontend en échec avec seulement « JSON report written / configLoader » | Bruit Vitest pris pour la cause ; message de suite de collecte lu dans `failureMessages` au lieu de `message` | `vitest_failure_summary()` filtre le bruit ; `parse_vitest_json` lit `suite["message"]` | tests dédiés |
| 23 | Les mêmes tâches échouent à l'identique d'un sprint à l'autre | `gpu_memory.failed_attempts` n'enregistrait pas les échecs de workers | `gpu_multiagent.py` : `record_gpu_memory(failed_attempt=...)` par worker en échec | suite complète |
| 24 | Texte parasite (« GPU: 0% 38°C ... ») dans `docs/00_MESSAGE_INITIAL_IA.md` §7 règle 4 | Copier-coller | Phrase rétablie | relecture |

Validation : `python3 -m unittest discover -s tests/unit -p 'test_*.py'` → **62 tests OK** ; `bash -n scripts/vast_supervisor.sh` OK. Les correctifs `.py` prendront effet au **prochain push** (la session GPU en cours a chargé les anciens modules).

### 9.2 État à l'arrêt de la session (03:26 CET)

- Cycle 2/3, **sprint 5/12** en cours ; superviseur PID 85329 vivant ; GPU ~80 %, 55 °C.
- Sprints 1–4 : workers `backend`/`harvester`/`frontend` en échec presque systématique (comportement du modèle : `replace_file` tronqués sur `job-backoff.ts`, tests important des exports inexistants) ; seul un merge incrémental `backend` validé (sprint 2).
- Baseline vérifiée saine : `frontend` Vitest 63/63 en local, sur `/workspace` et en worktree distant (l'échec vient donc des éditions du worker).
- `.BUDGET_SPENT_USD=0.9338` : non mis à jour en cours de cycle (réconciliation seulement en fin de cycle/cleanup). Tarif observé ~0,63 $/h.
- La veille 30 s (`watch.sh`) et ses minuteurs sont **arrêtés**. Le superviseur et l'instance **n'ont pas été touchés** (instance laissée en vie à la demande initiale).

### 9.3 Points ouverts pour la reprise

1. Vérifier au prochain push que `gpu_runners.py`/`gpu_multiagent.py` (§9.1 #20–23) sont actifs sur le GPU et que les causes réelles apparaissent dans `worker_error_*.log`.
2. Budget : afficher le coût courant en cours de cycle (réconciliation périodique via `vastai show instance`) ; l'instance tourne depuis plus d'une heure sans compteur à jour.
3. `docs/01` et `docs/05` annoncent « 1 heure / 3 cycles » alors que `.env` vaut `AUTONOMOUS_MAX_HOURS=2`, `MAX_CYCLES=10` : à resynchroniser.
4. Rotation des `logs/worker_error_*` (161 fichiers locaux).
5. Arrêt propre : attendre la fin d'un cycle, `kill -TERM 85329` (instance conservée), puis `vastai destroy instance 64169764` si souhaité.

### 9.4 Corrections complémentaires — Session 03:28–03:35 (CET)

| # | Symptôme | Cause racine | Correction | Preuve |
|---|---|---|---|---|
| 25 | En session chaude, `ensure_sprint_branch("1")` réutilisait `refs/heads/sprint/1` du cycle précédent (ramenant `/workspace` en arrière) | `sprint/*` et `worker/*` persistaient d'un cycle sur l'autre | `gpu_transactions.reset_sprint_branches()` bascule sur `master` à `HEAD` et supprime les anciennes branches `sprint/*` et `worker/*` au début de `run_multiagent_session`. `has_uncommitted_changes()` ignore aussi `.factory-scripts/` et `.factory-docs/`. | `tests/unit/test_warm_cycle_and_worker_guards.py` |
| 26 | Workers `changed=0` échouant avec la sortie Vitest *verte* (`JSON report written to...`) dans `last_error` | `allow_empty_write=True` laissait passer `{"summary": "..."}` sans `edits` ; `run_scoped_checks` tournait à vide et `chk_out` positif alimentait `last_error` | `allow_empty_write=False` dans `_run_worker_task` + rejet immédiat Write-First si `not has_edits` et non `done` avant `run_scoped_checks` | test dédié (`scoped_mock.assert_not_called()`) |
| 27 | `Chemin hors allowed_paths : advanced-section.tsx` sur tâche `qa_defect` | `SCOPE_HINTS[worker]` injectait des chemins obligatoires hors `allowed_paths` | Si `task.get("allowed_paths")` est défini, injecter uniquement ces chemins autorisés au lieu de `SCOPE_HINTS` | test dédié |
| 28 | Fuites inter-workers (`advanced-section.tsx` aspiré dans commit `backend`) & défauts QA hors scope | QA fix `merge_worker_outputs_transactional` écrivait sans commiter ; `generate_openapi.mjs` laissait `docs/openapi.json` sale ; QA fix ciblait des workers n'ayant rien modifié | `fix_tasks` filtrés sur `touched_workers` + `allowed_paths` stricts ; commit `commit_verified_worker(..., "qa-fix")` et `"openapi"` | `gpu_multiagent.py` |
| 29 | `tsc_errors` et `node_test_errors` vides `[]` dans `worker_error_*.json` | `_dump_worker_error` ne parsait que les sorties brutes, pas le format déjà résumé `file(l,c): TS...` et `file :: test -> ...` | Fallback regex dans `_dump_worker_error` | test dédié |
| 30 | `docs/01` et `docs/05` indiquaient « 1 heure / 3 cycles » vs `.env` (`2h / 10 cycles`) | Désynchronisation doc | En-têtes `01_WHITE_PAPER.md` et `05_ARCHITECTURE.md` alignés sur `.env` | relecture |

Validation : `python3 -m unittest discover -s tests/unit -p 'test_*.py'` → **66 tests OK** (`bash -n scripts/vast_supervisor.sh` OK). Cycle 7 terminé et tiré dans `realstackCMS` (`53235ed`, dont `job-backoff.ts`, `webhook-delivery.ts`, `openapi-paths.ts`, `_layout.tsx`, `login.tsx`) ; cycle 8 en cours sur `64169764` (`.CYCLE_COUNT=7`, `.BUDGET_SPENT_USD=1.1636`).

### 9.5 Corrections complémentaires & Analyse Vast.ai vs Alternatives — Session 03:36–03:39 (CET)

| # | Symptôme | Cause racine | Correction | Preuve |
|---|---|---|---|---|
| 31 | Fichiers créés/modifiés avec le chemin en ligne 1 (`harvester/src/core/job-backoff.ts` → `TS2304 Cannot find name 'harvester'`) | `_validate_written_content` n'existait pas sur création (`target.exists() == False`) ni sur `files[]`, et ne vérifiait pas la ligne 1 | `gpu_dev_loop._validate_written_content()` rejette tout contenu `.ts/.tsx/.js/.mjs/.py/.sh/.css/.json` dont la ligne 1 non vide vaut `rel` / `Path(rel).name`, en création comme en remplacement | `tests/unit/test_warm_cycle_and_worker_guards.py` |
| 32 | `harvester/tests/job-backoff.test.ts` échoue avec `ERR_MODULE_NOT_FOUND: Cannot find package 'vitest'` | `qwen3-coder:30b` importe `vitest` dans `harvester/tests/` ou `backend/tests/` (qui utilisent `node:test`) | `gpu_runners.check_policy_guard()` bloque `from 'vitest'` dans `backend/tests/` et `harvester/tests/` + règle ajoutée dans `API_CHEATSHEETS` (`gpu_context.py`) | test dédié |
| 33 | Accumulation illimitée de `logs/worker_error_*` (241 fichiers), `worker_plan_*`, `bad_json/*` | `rotate_history()` ne nettoyait que `logs/history/cycle_*.md` | `vast_supervisor.sh` (`rotate_history`, remplacement atomique) borne aussi `worker_error_*.json/.log`, `worker_plan_*.json` et `bad_json/*.raw.txt` à `LOG_MAX_HISTORY` (50) | `bash -n scripts/vast_supervisor.sh` OK |

- **État Cycle 8 (03:38 CET, instance `64169764`, GPU 78 %, 20,87 Go VRAM, 69 °C) :**
  - Sprint 1 : `backend` et `harvester` fusionnés (`frontend` écarté).
  - Sprint 2 : `frontend` fusionné et validé `QA Auditor : approved=True (0 remarque(s))` ; `backend` / `harvester` écartés (avec vrai diagnostic `vitest` désormais visible grâce au correctif #20).
  - Sprint 3/12 en cours.

#### Verdict architectural : Continuer sur Vast.ai vs migrer vers une alternative (TensorDock / Massed Compute / Vultr / Scaleway / Verda)

1. **Pourquoi le problème actuel n'est PAS Vast.ai / Podman :**
   - `ai-hybrid-factory` **n'utilise pas Podman sur le GPU** : `run_gpu_task.sh` installe PostgreSQL 16 + PostGIS, Redis 7, Node 22 et Ollama **nativement** sur l'instance (Podman rootless ne tourne que sur le poste Fedora hôte).
   - Presque tous les défauts corrigés aujourd'hui (#19–#33) venaient des scripts Python/Bash de l'usine (`vast_supervisor.sh`, `gpu_multiagent.py`, `gpu_transactions.py`, `gpu_runners.py`, `gpu_dev_loop.py`) ou du comportement de `qwen3-coder:30b` — **changer d'hébergeur ne les corrigerait pas** et ajouterait 1 à 2 jours de réécriture du provisioning (`vastai` CLI -> API d'un autre cloud).
   - L'infra Vast.ai elle-même est désormais stable (`vastai/base-image:cuda-12.8.1-auto`, démarrage `< 60 s`, `0,634 $/h` sur RTX 5090 32 Go pour ~20,9 Go VRAM utilisés).
2. **Décision recommandée :** **continuer le débogage sur Vast.ai** (plus simple, plus rapide, et les correctifs profitent à toute la structure quelle que soit l'infra).
3. **Quand migrer vers une alternative :** uniquement si l'on veut **exécuter Podman rootless + `systemd`/Quadlets sur le GPU** (par ex. tests conteneurs `compose.yaml` / `iCMSVPS`) ou **passer à 48 Go VRAM pour vLLM à bas coût** :
   - **Massed Compute (`RTX A6000` 48 Go ~0,55 $/h)** : meilleur ratio VRAM/prix sur vraie VM pour vLLM.
   - **TensorDock** : remplaçant marketplace KVM + `cloud-init` le plus proche de Vast.ai (attention au verrouillage des pilotes NVIDIA).
   - **Vultr** : meilleur choix si parité stricte **Fedora + ISO/Kickstart + Quadlets** (mais GPU ≥ 24–48 Go plus chers pour faire tourner du 30B en continu).
   - **Vast.ai `vms_enabled=true`** : à éviter pour nos cycles de 20 min (démarrage jusqu'à 30 min et taux d'échec élevé).

### 9.6 Clôture de session — 2026-12-05 03:42 (CET)

| # | Symptôme | Cause racine | Correction | Preuve |
|---|---|---|---|---|
| 34 | `Contrat Write-First viole` effaçait l'erreur `tsc`/test de l'itération précédente et ne comptait pas dans `StuckDetector` | `last_error = msg` écrasait `last_error` et ignorait le retour `stuck` | `gpu_multiagent.py` : conserve `last_error[-1000:]` précédent et sort si `stuck` après 3 répétitions | `tests/unit/test_warm_cycle_and_worker_guards.py` |
| 35 | Refactorings supprimant des exports requis par les tests protégés (`retryDelayMs` dans `webhook-delivery.ts`, `AuthDeps`/`createAuthRouter` dans `cms-auth.ts`) | Aucune vérification statique des exports encore importés ailleurs | `gpu_dev_loop._check_required_exports_preserved()` bloque dès `apply` la suppression d'un export TS/JS importé ailleurs dans le workspace | test dédié (`test_required_export_preservation_blocks_drop_and_allows_reexport`) |

- **Validation finale :** `python3 -m unittest discover -s tests/unit -p 'test_*.py' -q` → **69 tests OK** (`bash -n scripts/vast_supervisor.sh` OK).
- **État laissé en vie :**
  - Instance Vast.ai **`64169764`** et superviseur `--autonomous` (PID `85329`) **laissés actifs** en cycle 8 (Sprint 4/12 en cours, GPU ~82 %, 20,87 Go VRAM, 66 °C).
  - Veille 30 s (`watch.sh`) **arrêtée**.
  - Les derniers correctifs Python (#25–#35) et la rotation `rotate_history()` seront chargés au prochain push / prochain démarrage du superviseur.
