# Plan Directeur d'Amélioration du Pipeline — `ai-hybrid-factory` (RealStackCMS)

> **Destinataire :** Agent Superviseur / Agent de Développement Autonome  
> **Périmètre :** Pipeline d'exécution autonome (`ai-hybrid-factory/scripts/`, `config/`, `packages/`, `tests/unit/`, `docs/`)  
> **Objectif :** Résoudre définitivement les 9 blocages persistants (P0-1 à P2-2) en transformant la boucle de développement d'un mode « probabiliste tout-ou-rien » en une **chaîne déterministe, incrémentale et auto-réparatrice** adaptée au monorepo TypeScript (`backend` / `frontend` / `harvester`) et au nœud GPU Vast.ai (RTX 5090 32 Go, `Qwen3-Coder-30B-A3B`).

---

## 0. Directives Impératives pour l'Agent Autonome

Avant toute modification, l'agent doit respecter ces **6 invariants absolus** :

1. **Exécution strictement séquentielle par Phase (Phase 1 -> Phase 5) :** Ne jamais démarrer la phase $N+1$ tant que les tests unitaires Python (`tests/unit/test_*.py`) et TypeScript (`npm run typecheck && npm run test`) de la phase $N$ ne sont pas 100 % verts.
2. **Zéro régression métier :** Les suites existantes (backend, harvester, frontend) doivent rester vertes après chaque commit.
3. **Principe du double verrou :** Chaque problème est traité par la **combinaison** de deux mécanismes complémentaires (un verrou structurel/système + un verrou applicatif/logique). Ne jamais implémenter une seule des deux moitiés.
4. **Journalisation exploitable par machine :** Toute erreur de LLM, de compilation ou de test doit produire un artefact JSON structuré dans `logs/` contenant la cause racine exacte (jamais uniquement un résumé `npm error`).
5. **Immutabilité des lots validés :** Tout travail d'un worker ayant passé ses tests ciblés doit être immédiatement commité/archivé avant toute opération globale susceptible de déclencher un rollback.
6. **Alignement documentaire strict :** Aucune fonctionnalité (ex. vLLM, décodage spéculatif n-gram) ne doit être marquée active dans `docs/` si elle n'est pas réellement activée dans `config/factory.conf` et vérifiée en exécution.

---

## 1. Architecture Cible du Pipeline

```text
[Hote Local / Superviseur]
  |-- Verrou noyau `flock` + `trap cleanup` (P2-1 B)
  |-- Transport mono-flux `git bundle` / `tar --zstd | ssh` + KeepAlive (P2-1 A, P1-2 B)
  v
[Instance GPU Vast.ai - RTX 5090 32 Go]
  |-- Moteur adaptatif `INFERENCE_ENGINE=vllm|ollama` (P1-3 A+B)
  |-- Pre-Flight Sandbox Baseline Gate avant tout appel LLM (P1-1 A+B)
  |
  +---> Worker 1 (backend)   -> git worktree isole + allowed_paths + RO shared-db
  +---> Worker 2 (harvester) -> git worktree isole + allowed_paths + RO shared-db
  +---> Worker 3 (frontend)  -> git worktree isole + scope 1 fichier pre-injecte
          |
          |-- Inference contrainte par JSON Schema strict (P0-1 A)
          |-- Validation Schema + Full-File Rewrite <= 150 lignes + dump bad_json (P0-1 B)
          |-- Contrat d'exports `shared-db` + `tsc --noEmit` + `vitest --reporter=json` (P0-2, P0-3 A)
          |-- Si echec : 1 tour d'auto-reparation avec triplet (fichier, ligne, erreur + type attendu)
          |-- Si succes : commit atomique `verified/<sprint>/<worker>` + export `.patch` (P1-2 A)
          v
  [Merge Incremental sur branche `sprint/<id>`] (P0-4 A)
          |-- Pour chaque worker valide : cherry-pick / merge -> suite globale
          |-- Si suite globale rouge : dump `logs/global_fail_<sprint>.json` + `git reset --hard HEAD~1`
          |   uniquement sur le worker fautif (P0-4 B)
          v
[Rapatriement Git vers branche locale `gpu/cycle-<n>`] (P1-2 B)
          |-- Si commit touche `frontend/` ou `backend/src/routes/` :
          |   Hook QA incremental -> `start.sh` -> `wait-up.sh` -> Smoke Headless -> BrowserOS UX TDAH (P2-2 A+B)
          |-- Injection automatique des defauts UX JSON dans `gpu_planner.py` pour le sprint suivant
```

---

## 2. Spécifications Techniques Détaillées par Phase

---

### PHASE 1 — Contrats LLM Stricts & Protection du Schéma Partagé (`P0-1`, `P0-2`)

#### Objectif
Éliminer 100 % des erreurs `[llm] JSON invalide` et rendre physiquement et logiquement impossible la corruption du schéma Drizzle partagé entre `backend` et `harvester`.

#### Fichiers à modifier / créer
- **Modifier :** `ai-hybrid-factory/scripts/gpu_context.py`
- **Modifier :** `ai-hybrid-factory/scripts/gpu_dev_loop.py`
- **Créer / Refactorer :** `packages/shared-db/` (package workspace partagé) et mettre à jour les imports dans `backend/` et `harvester/`
- **Créer :** `ai-hybrid-factory/tests/unit/test_schema_exports.test.ts` (ou équivalent dans la suite Vitest)
- **Mettre à jour :** `ai-hybrid-factory/tests/unit/test_autonomous_factory.py`

#### Implémentation requise

##### 1.1. Structured Outputs par JSON Schema (`P0-1 A`)
Dans `gpu_context.py`, définir une constante globale `WORKER_PLAN_JSON_SCHEMA` et la transmettre directement au moteur d'inférence :
- **Pour Ollama (`/api/chat` ou `/api/generate`) :** passer `"format": WORKER_PLAN_JSON_SCHEMA` (au lieu de `"format": "json"`).
- **Pour vLLM / SGLang (API OpenAI-compatible `/v1/chat/completions`) :** passer `"response_format": {"type": "json_schema", "json_schema": {"name": "worker_plan", "strict": True, "schema": WORKER_PLAN_JSON_SCHEMA}}` (ou `extra_body={"guided_json": WORKER_PLAN_JSON_SCHEMA}`).

Schéma contractuel obligatoire :

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["summary", "edits", "deletes"],
  "properties": {
    "summary": {
      "type": "string",
      "minLength": 5
    },
    "edits": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["path", "mode", "content"],
        "properties": {
          "path": { "type": "string", "minLength": 1 },
          "mode": { "type": "string", "enum": ["replace_file", "create_file"] },
          "content": { "type": "string", "minLength": 1 }
        }
      }
    },
    "deletes": {
      "type": "array",
      "items": { "type": "string" }
    }
  }
}
```

> **Note :** `minItems: 1` est activé par défaut en phase d'édition (`write_required=True`) pour empêcher les réponses vides `changed=0`. Le schéma supporte exclusivement le mode **Full-File Rewrite** (`replace_file` / `create_file`) pour éliminer les erreurs de patch partiel sur les fichiers modulaires (`<= 150` lignes).

##### 1.2. Validation stricte, dump brut et micro-retry (`P0-1 B`)
Dans `gpu_context.py` :
1. Conserver `normalize_plan()` uniquement comme couche défensive secondaire, mais valider **strictement** le JSON résultant contre `WORKER_PLAN_JSON_SCHEMA` (via `validate_worker_plan(plan)`).
2. En cas d'échec de parsing ou de validation :
   - Écrire la réponse brute complète dans `logs/bad_json/<sprint>_<worker>_<timestamp>.raw.txt` avec les métadonnées (`model`, `finish_reason`, `token_count`, `validation_error`).
   - Exécuter **au maximum 1 micro-retry** en injectant uniquement le message d'erreur de validation exact (ex. `"Erreur schema: edits[0] manque la cle 'content'"`) sans ré-injecter tout l'historique conversationnel.

##### 1.3. Package `packages/shared-db` + Protection OS lecture seule (`P0-2 A`)
1. Créer ou consolider `packages/shared-db` dans les workspaces npm (`"name": "@realstack/shared-db"`), contenant les définitions Drizzle (dont `cmsDocuments`) et un barrel `index.ts` proprement typé.
2. Faire consommer `@realstack/shared-db` par `backend` et `harvester`. Si un fichier pont `harvester/src/db/schema.ts` subsiste pour compatibilité, le limiter à une unique ligne : `export * from '@realstack/shared-db';`.
3. Dans `gpu_dev_loop.py` (lors de la préparation de la sandbox de chaque worker), appliquer un verrou système en lecture seule sur tous les chemins protégés lorsque le worker n'a pas l'autorisation explicite de migration de schéma :
   - `chmod -R a-w <sandbox>/packages/shared-db <sandbox>/harvester/src/db <sandbox>/backend/src/db/schema*`
   - Restaurer les droits `u+w` uniquement dans le `finally` de nettoyage du worktree.

##### 1.4. Whitelist de fichiers `allowed_paths` + Test de contrat d'exports (`P0-2 B`)
1. Dans `gpu_dev_loop.py` (`_is_safe_target` et `apply_plan_with_rollback`), chaque tâche de sprint doit fournir une liste explicite `allowed_paths` (supportant les chemins exacts et globs restreints, ex. `harvester/src/core/job-backoff*.ts`).
2. Rejeter **avant toute écriture disque** tout `edit.path` ou `delete` hors `allowed_paths` ou dans `PROTECTED_PATHS` (`packages/shared-db`, `harvester/src/db`, `harvester/shared-db`, `package-lock.json`), avec une erreur explicite renvoyée au worker.
3. Ajouter un test rapide exécuté avant la suite Vitest du harvester vérifiant dynamiquement que le module schéma exporte bien `cmsDocuments` et les tables attendues (échec immédiat si un export disparaît).

#### Critères d'acceptation Phase 1
- Un test unitaire Python valide que les payloads malformés (`edit` singulier, `edits` en dictionnaire, clés `file` manquantes) sont détectés, dumpés dans `logs/bad_json/` et rejetés si non conformes.
- Un test unitaire Python confirme qu'une tentative d'édition de `harvester/src/db/schema.ts` échoue à la fois par `allowed_paths` et par permission OS (`PermissionError`).
- `npm --workspace harvester run typecheck && npm --workspace harvester run test` passe à 100 % et vérifie l'export `cmsDocuments`.

---

### PHASE 2 — Sandboxes Hermétiques & Boucle d'Auto-Réparation Chirurgicale (`P1-1`, `P0-3`)

#### Objectif
Garantir qu'aucun token GPU n'est consommé sur un environnement cassé et que chaque erreur de compilation/test backend ou passivité frontend (`changed=0`) est corrigée automatiquement en 1 tour.

#### Fichiers à modifier
- **Modifier :** `ai-hybrid-factory/scripts/gpu_runners.py`
- **Modifier :** `ai-hybrid-factory/scripts/gpu_multiagent.py`
- **Modifier :** `ai-hybrid-factory/docs/prompts_systeme/02_prompt_workers.md`
- **Mettre à jour :** `ai-hybrid-factory/tests/unit/test_gpu_multiagent.py`

#### Implémentation requise

##### 2.1. Environnement de binaires hermétique (`P1-1 B`)
Dans `gpu_runners.py` (`prepare_isolated_worker_env`) :
1. Ne jamais dépendre du `PATH` présent dans `.vast_remote_env`. Construire explicitement un `PATH` déterministe :
   ```python
   bin_dirs = [
       sandbox_root / "node_modules" / ".bin",
       sandbox_root / "backend" / "node_modules" / ".bin",
       sandbox_root / "frontend" / "node_modules" / ".bin",
       sandbox_root / "harvester" / "node_modules" / ".bin",
       Path("/usr/local/bin"),
       Path("/usr/bin"),
       Path("/bin"),
   ]
   env["PATH"] = ":".join(str(p) for p in bin_dirs if p.exists()) + ":" + os.environ.get("PATH", "")
   ```
2. Exécuter systématiquement TypeScript et Vitest via `npm --workspace <pkg> exec -- tsc --noEmit --pretty false` et `npm --workspace <pkg> exec -- vitest run ...` afin d'éliminer toute ambiguïté de résolution de binaire.

##### 2.2. Gate « Pre-Flight Baseline » avant appel LLM (`P1-1 A`)
Dans `gpu_runners.py`, implémenter `verify_sandbox_baseline(sandbox_root, workspace_name) -> BaselineResult` exécutée **avant** d'envoyer le prompt au GPU :
1. Vérifier la présence exécutable de `node`, `npm`, `tsc`, `vitest`, `tsx` dans l'environnement construit.
2. Vérifier que le `tsc --noEmit` initial (à blanc, sans édition du worker) retourne `0` sur le workspace cible.
3. En cas d'échec, lever une exception dédiée `SandboxInfraError` qui :
   - interrompt immédiatement le worker **sans appeler le LLM** ;
   - logue le statut `INFRA_ERROR` dans le rapport de sprint avec la sortie complète ;
   - n'impute pas l'échec au worker IA.

##### 2.3. Diagnostic structuré `tsc` + Vitest JSON & Auto-réparation 1-shot (`P0-3 A`)
Dans `gpu_runners.py` et `gpu_multiagent.py` :
1. Remplacer la lecture des dernières lignes de sortie `npm` par deux parseurs dédiés :
   - **Parseur `tsc` :** exécuter `tsc --noEmit --pretty false` et parser les lignes `^(?P<file>[^\(]+)\((?P<line>\d+),(?P<col>\d+)\): error (?P<code>TS\d+): (?P<msg>.+)$`. Extraire les **5 premières erreurs exactes** (fichier, ligne, code TS, message).
   - **Parseur `vitest` :** exécuter `vitest run --reporter=json --outputFile=<tmp>/vitest-report.json` et extraire pour chaque test en échec : `testFile`, `fullName`, et la première ligne pertinente de `failureMessages` (avec fichier/ligne de l'assertion).
2. Lorsqu'un worker produit `changed > 0` mais échoue au typecheck ou aux tests ciblés :
   - Construire un payload de réparation compact contenant :
     1. Le tableau des erreurs structurées `(fichier, ligne, code/message)` ;
     2. Les 10 lignes de contexte autour de chaque ligne en erreur ;
     3. Les types/signatures exportés des symboles référencés (ex. le type exact de `OPENAPI_SYSTEM_PATHS: Record<string, OpenApiPathItem>` pour éviter qu'un tableau ne soit généré à la place d'un objet).
   - Déclencher **1 unique tour de réparation** (`repair_attempt=1`) soumis au même `WORKER_PLAN_JSON_SCHEMA`.

##### 2.4. Pré-injection du fichier cible & contrat « Write-First » (`P0-3 B`)
Dans `gpu_multiagent.py` :
1. Supprimer les tours d'inspection redondants pour les tâches ciblées : avant d'appeler le LLM, charger directement dans le prompt le contenu intégral des fichiers listés dans `target_files` (ainsi que leurs types importés).
2. Pour le worker `frontend` (historiquement bloqué à `changed=0`) :
   - Borner chaque ticket frontend à **1 à 2 fichiers explicites maximum** (ex. `frontend/src/components/advanced-section.tsx` + son test associé).
   - Interdire toute réponse sans édition via `"minItems": 1` dans le JSON Schema.
   - Si le modèle retourne un contenu identique au fichier source (diff vide), traiter cela comme une violation de contrat et consommer le tour de réparation avec la consigne explicite de l'évolution attendue.

#### Critères d'acceptation Phase 2
- Un test unitaire Python simulant un `PATH` vide confirme que `prepare_isolated_worker_env` retrouve bien les binaires workspace.
- Un test unitaire Python simulant une erreur `tsc` volontaire prouve que `verify_sandbox_baseline` bloque l'appel LLM (`llm_calls == 0`, statut `INFRA_ERROR`).
- Le parseur d'erreurs extrait proprement fichier/ligne/message sur des fixtures de sorties `tsc` et `vitest --reporter=json`, sans jamais remonter `npm error Lifecycle script 'test' failed` comme unique cause.

---

### PHASE 3 — Transactions par `git worktree`, Merge Incrémental & Conservation des Lots (`P0-4`, `P1-2`)

#### Objectif
Mettre fin aux rollbacks globaux destructeurs qui effacent le travail valide (comme `harvester/src/core/job-backoff.ts`) et garantir un merge incrémental résilient worker par worker.

#### Fichiers à modifier / recréer
- **Refactorer :** `ai-hybrid-factory/scripts/gpu_transactions.py`
- **Modifier :** `ai-hybrid-factory/scripts/gpu_dev_loop.py`
- **Modifier :** `ai-hybrid-factory/scripts/gpu_multiagent.py`
- **Recréer & valider :** `harvester/src/core/job-backoff.ts`, `harvester/src/core/job-backoff.test.ts`, `harvester/src/core/image-size-and-dlq.test.ts` (ou conformément au contrat du sprint harvester en cours)
- **Mettre à jour :** `ai-hybrid-factory/tests/unit/test_autonomous_factory.py`

#### Implémentation requise

##### 3.1. Isolation par `git worktree` par worker (`P0-4 A`)
Dans `gpu_transactions.py`, remplacer le mécanisme de copie/snapshot global du workspace par des `git worktree` légers :
1. Au démarrage d'un sprint `S`, créer (ou réinitialiser proprement) la branche d'intégration `sprint/S` depuis `HEAD`.
2. Pour chaque worker `W` (`backend`, `harvester`, `frontend`), créer un worktree isolé :
   ```bash
   git worktree add -b worker/S/W /tmp/factory_worktrees/S_W sprint/S
   ```
   *(Lier les `node_modules` en lecture seule via symlinks pour un démarrage instantané sans `npm ci`.)*
3. Chaque worker exécute son cycle (Pre-Flight -> LLM -> Apply -> Typecheck + Tests ciblés -> Auto-repair) exclusivement dans son worktree.

##### 3.2. Commits atomiques `verified/*` & archive `.patch` hors rollback (`P1-2 A`)
Dès qu'un worker `W` obtient `changed > 0` **et** 100 % de tests ciblés verts dans son worktree :
1. Créer immédiatement un commit atomique dans son worktree :
   ```bash
   git add -A
   git commit -m "feat(worker-W): <summary> [sprint-S verified]"
   git tag -f verified/S/W HEAD
   ```
2. Exporter immédiatement un patch horodaté dans `.factory_artifacts/verified/<timestamp>_S_<W>.patch` (`git format-patch -1 HEAD --stdout`). Ce répertoire est **exclu** de tout `git reset` ou `rsync --delete`.

##### 3.3. Merge incrémental & revert chirurgical (`P0-4 B`)
Dans `gpu_dev_loop.py` / `gpu_transactions.py`, après exécution des workers d'un sprint :
1. Itérer sur les workers ayant obtenu un tag `verified/S/W` (ordre déterministe : `shared-db` -> `backend` -> `harvester` -> `frontend`).
2. Pour chaque worker validé `W` :
   - Tenter `git merge --no-ff worker/S/W` (ou `git cherry-pick`) sur la branche `sprint/S`.
   - Lancer la validation croisée globale (`npm run typecheck && npm run test`).
   - **Si vert :** conserver le merge sur `sprint/S` et enregistrer `W` dans `merged_workers`.
   - **Si rouge :**
     1. Capturer **intégralement** la première erreur `tsc` ou `vitest` dans `logs/global_fail_S_W.json`.
     2. Exécuter un **revert chirurgical** uniquement de `W` (`git reset --hard HEAD~1` sur `sprint/S`), tout en conservant le tag `verified/S/W` et le `.patch` dans `.factory_artifacts/verified/` pour diagnostic.
     3. Continuer avec le worker validé suivant.
3. Nettoyer les worktrees temporaires (`git worktree remove --force ... && git worktree prune`).
4. Considérer le sprint comme **succès partiel ou complet** dès que `len(merged_workers) >= 1` (et ne jamais effacer les commits des workers déjà mergés avec succès).

##### 3.4. Restauration du lot `harvester` perdu (`P1-2`)
Une fois le pipeline Phase 1-3 en place, exécuter un sprint ciblé dédié au workspace `harvester` pour recréer et commiter de façon pérenne `job-backoff.ts` et sa suite de tests (`npm --workspace harvester run typecheck && npm --workspace harvester run test` verts).

#### Critères d'acceptation Phase 3
- Un test unitaire Python démontre que si `backend` échoue en validation globale mais `harvester` passe, `harvester` reste mergé sur `sprint/S`, `backend` est annulé chirurgicalement, et les deux artefacts (`.patch` + `logs/global_fail_*.json`) existent.
- Aucun worktree orphelin ne subsiste après `git worktree list` en fin de sprint.

---

### PHASE 4 — Supervision SSH Résiliente & Profil Inférence GPU Code-Only (`P2-1`, `P1-3`)

#### Objectif
Éliminer les blocages SSH/rsync et les verrous orphelins du superviseur local, et aligner l'exécution réelle sur la RTX 5090 (vLLM continuous batching + n-gram speculative decoding ou fallback Ollama optimisé) avec la documentation.

#### Fichiers à modifier
- **Modifier :** `ai-hybrid-factory/scripts/vast_supervisor.sh`
- **Modifier :** `ai-hybrid-factory/scripts/run_gpu_task.sh`
- **Modifier :** `ai-hybrid-factory/config/factory.conf`
- **Modifier :** `ai-hybrid-factory/.env.example`
- **Modifier :** `ai-hybrid-factory/scripts/gpu_context.py` (client unifié OpenAI-compatible vLLM + Ollama)
- **Mettre à jour :** `ai-hybrid-factory/docs/05_ARCHITECTURE.md`, `ai-hybrid-factory/docs/06_GUIDE_FACTORY_ET_SCRIPTS.md`

#### Implémentation requise

##### 4.1. Verrou noyau `flock` + `trap cleanup` garanti (`P2-1 B`)
Dans `vast_supervisor.sh` :
1. Remplacer toute gestion manuelle de fichier PID/`.lock` par un verrou descripteur noyau :
   ```bash
   LOCK_FILE="/tmp/ai_hybrid_factory_supervisor.lock"
   exec 200>"$LOCK_FILE"
   if ! flock -n 200; then
     echo "[supervisor] Un autre cycle est deja actif (verrou flock actif)." >&2
     exit 1
   fi
   ```
2. Ajouter un `trap cleanup EXIT INT TERM` qui :
   - tue proprement les sous-processus enfants du cycle courant ;
   - ferme le multiplexeur SSH (`ssh -O exit ...`) uniquement si `--keep-warm` n'est pas demandé ;
   - journalise l'état de sortie dans `logs/supervisor_cycle.log`.

##### 4.2. Transport mono-flux & Rapatriement Git non destructif (`P2-1 A`, `P1-2 B`)
Dans `vast_supervisor.sh` :
1. Imposer sur **tous** les appels SSH les options non bloquantes :
   ```bash
   SSH_BASE_OPTS=(
     -o BatchMode=yes
     -o ConnectTimeout=10
     -o ServerAliveInterval=15
     -o ServerAliveCountMax=3
     -o ControlMaster=auto
     -o ControlPersist=120
     -o ControlPath=/tmp/vast_ssh_%r@%h:%p
   )
   ```
2. Remplacer les synchronisations `rsync` multi-connexions et surtout tout `rsync --delete` de retour par :
   - **Envoi (Local -> GPU) :** `git bundle create /tmp/sync_push.bundle HEAD` (ou un flux unique `tar --zstd --exclude=node_modules --exclude=.git -cf - . | ssh "${SSH_BASE_OPTS[@]}" ... "tar --zstd -xf - -C /workspace"`).
   - **Rapatriement (GPU -> Local) :** générer un bundle Git distant contenant les branches `sprint/*` et les tags `verified/*` :
     ```bash
     ssh "${SSH_BASE_OPTS[@]}" "root@${HOST}" "cd /workspace && git bundle create /tmp/cycle_out.bundle --branches=sprint/* --tags=verified/*"
     scp "${SSH_BASE_OPTS[@]}" "root@${HOST}:/tmp/cycle_out.bundle" "/tmp/cycle_out.bundle"
     git fetch /tmp/cycle_out.bundle "refs/heads/sprint/*:refs/remotes/gpu/*" --tags
     ```
   - Fusionner localement via `git merge --ff-only` (ou branche dédiée `gpu/cycle-<n>`) afin qu'aucun fichier local ou lot validé ne puisse jamais être écrasé silencieusement.

##### 4.3. Moteur d'inférence adaptatif `vLLM` / `Ollama` (`P1-3 A+B`)
1. Ajouter dans `config/factory.conf` et `.env.example` les paramètres explicites :
   ```ini
   INFERENCE_ENGINE=vllm          # Valeurs autorisees: vllm | ollama
   VLLM_MODEL=Qwen/Qwen3-Coder-30B-A3B-Instruct-FP8
   VLLM_MAX_MODEL_LEN=32768
   VLLM_ENABLE_NGRAM_SPEC=true
   VLLM_NGRAM_PROMPT_LOOKUP_MAX=4
   OLLAMA_MODEL=qwen3-coder:30b
   OLLAMA_NUM_PARALLEL=3
   OLLAMA_FLASH_ATTENTION=1
   FULL_REWRITE_MAX_LINES=150
   ```
2. Dans `run_gpu_task.sh` (boot distant sur la RTX 5090 32 Go) :
   - Si `INFERENCE_ENGINE=vllm` : démarrer un serveur vLLM OpenAI-compatible sur `127.0.0.1:8000` avec `--enable-prefix-caching`, `--max-num-seqs 4` (continuous batching réel pour les 3 workers en parallèle), et si `VLLM_ENABLE_NGRAM_SPEC=true`, `--speculative-config '{"method":"ngram","num_speculative_tokens":5,"prompt_lookup_max":4}'`.
   - Si `INFERENCE_ENGINE=ollama` (ou fallback automatique si vLLM indisponible) : démarrer Ollama avec `OLLAMA_NUM_PARALLEL=3`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`.
3. Dans `gpu_context.py` : router automatiquement vers l'endpoint OpenAI `/v1/chat/completions` (`response_format: json_schema`) lorsque `INFERENCE_ENGINE=vllm`, et vers `/api/chat` (`format: WORKER_PLAN_JSON_SCHEMA`) lorsque `INFERENCE_ENGINE=ollama`.
4. Dans `gpu_multiagent.py` : lorsque le fichier cible fait `<= FULL_REWRITE_MAX_LINES`, forcer explicitement le mode `replace_file` dans le prompt.
5. Mettre à jour `docs/05_ARCHITECTURE.md` et `docs/06_GUIDE_FACTORY_ET_SCRIPTS.md` pour refléter **exactement** le comportement du moteur actif et journaliser dans `09_CYCLE_REPORT.md` le moteur réellement utilisé et le débit mesuré (tokens/s).

#### Critères d'acceptation Phase 4
- Lancer deux instances simultanées de `vast_supervisor.sh` : la seconde échoue immédiatement avec le message de verrou `flock`.
- Tuer brutalement (`kill -9`) la première instance : une relance immédiate réussit sans nettoyage manuel de fichier `.lock`.
- Un cycle complet `--keep-warm` rapatrie un commit de test via `git bundle` sur une branche locale `gpu/cycle-*` sans bloquer SSH.
- `09_CYCLE_REPORT.md` affiche le moteur actif (`vllm` ou `ollama`), le statut `structured_output=json_schema`, et la latence/débit mesurés.

---

### PHASE 5 — QA BrowserOS Incrémentale & Boucle Fermée vers le Planner (`P2-2`)

#### Objectif
Exécuter la validation visuelle et UX TDAH automatiquement dès le premier merge pertinent et transformer chaque défaut détecté en ticket prioritaire pour le sprint suivant.

#### Fichiers à modifier
- **Modifier :** `ai-hybrid-factory/scripts/localhost_browseros_qa.sh`
- **Modifier :** `ai-hybrid-factory/scripts/browseros_visual_probe.js`
- **Modifier :** `ai-hybrid-factory/scripts/visual_qa_probe.py`
- **Modifier :** `ai-hybrid-factory/scripts/gpu_planner.py`
- **Modifier :** `ai-hybrid-factory/scripts/vast_supervisor.sh` (hook post-rapatriement)
- **Mettre à jour :** `ai-hybrid-factory/tests/unit/test_improvement_and_qa.py`

#### Implémentation requise

##### 5.1. Déclenchement événementiel post-merge incrémental (`P2-2 A`)
Dans `vast_supervisor.sh`, après chaque rapatriement Git contenant au moins un commit mergé :
1. Inspecter les fichiers modifiés : `git diff --name-only HEAD..gpu/cycle-<n>`.
2. Si au moins un fichier matche `^(frontend/|backend/src/routes/|backend/src/app\.ts)` :
   - Lancer `./start.sh` puis `./scripts/wait-up.sh` (timeout borné avec diagnostic des logs conteneurs si KO).
   - Exécuter `./scripts/localhost_browseros_qa.sh --routes "/,/login,/studio" --output logs/qa_report_<cycle>.json`.
   - Ne jamais attendre la fin des 12 sprints pour lancer la QA : chaque incrément UI/API est vérifié immédiatement.

##### 5.2. QA en deux niveaux + Réinjection dans `gpu_planner.py` (`P2-2 B`)
1. **Niveau 1 — Smoke Test Headless (< 15 s) :** Vérifier sur `/`, `/login`, `/studio` :
   - Code HTTP 200 ;
   - 0 erreur `console.error`, 0 `pageerror`, 0 erreur d'hydratation React ;
   - Rendu non vide sur viewport desktop (`1440x900`) et mobile (`390x844`).
2. **Niveau 2 — Sonde Visuelle & 10 critères UX TDAH :** Exécuter `browseros_visual_probe.js` / `visual_qa_probe.py` et produire un fichier JSON normé `logs/qa_defects_latest.json` :
   ```json
   {
     "cycle": "cycle_10",
     "timestamp": "2026-12-05T01:30:00Z",
     "smoke_passed": true,
     "defects": [
       {
         "id": "UX-TDAH-03",
         "severity": "P1",
         "route": "/studio",
         "viewport": "mobile",
         "target_workspace": "frontend",
         "suspected_files": ["frontend/src/components/AtomicActionCard.tsx"],
         "description": "Zone cliquable < 44x44px sur le bouton d'action primaire",
         "suggested_fix": "Augmenter minHeight et minWidth a 48px avec padding uniforme"
       }
     ]
   }
   ```
3. Mettre à jour `docs/10_VISUAL_DEFECTS_REPORT.md` à partir de `logs/qa_defects_latest.json`.
4. Dans `gpu_planner.py` : au début de chaque planification de sprint, lire `logs/qa_defects_latest.json` et convertir automatiquement chaque défaut `P0`/`P1` en tâche de sprint ciblée (avec `allowed_paths` pré-rempli depuis `suspected_files`) placée en tête de file.

#### Critères d'acceptation Phase 5
- Un test unitaire dans `test_improvement_and_qa.py` valide la sérialisation de `qa_defects_latest.json` et son ingestion par `gpu_planner.py` sous forme de tâches avec `allowed_paths`.
- Exécuter `localhost_browseros_qa.sh` sur la stack locale produit un rapport JSON valide et met à jour `docs/10_VISUAL_DEFECTS_REPORT.md`.

---

## 3. Plan de Vérification Globale (Definition of Done)

L'agent ne doit déclarer la mission terminée qu'après avoir obtenu **100 % de succès** sur l'ensemble des vérifications ci-dessous :

```bash
# 1. Tests unitaires Python du pipeline factory
pytest ai-hybrid-factory/tests/unit/test_autonomous_factory.py \
       ai-hybrid-factory/tests/unit/test_gpu_multiagent.py \
       ai-hybrid-factory/tests/unit/test_improvement_and_qa.py

# 2. Typecheck, lint et suites de tests du monorepo TypeScript
npm run typecheck
npm run test
npm run lint

# 3. Verification specifique du contrat shared-db et du lot harvester
npm --workspace harvester run typecheck
npm --workspace harvester run test

# 4. Dry-run du verrou flock et de la synchro git bundle (sans ecrasement destructif)
./ai-hybrid-factory/scripts/vast_supervisor.sh --help

# 5. Cycle reel de validation (1 sprint complet sur Vast.ai avec --keep-warm)
# Attendu :
# - Pre-Flight Baseline = PASS
# - 0 erreur "[llm] JSON invalide"
# - Au moins 1 worker merge sur branche sprint/1 et tague verified/1/<worker>
# - Rapatriement git bundle reussi vers branche locale gpu/cycle-*
# - QA BrowserOS executee si frontend/ ou routes/ modifie
```

### Mise à jour documentaire finale obligatoire
À l'issue du premier sprint mergé et rapatrié avec succès, mettre à jour avec des preuves horodatées :
- `ai-hybrid-factory/docs/07_IMPROVEMENT_AUDIT.md` (clôture des items P0 à P2 vérifiés) ;
- `ai-hybrid-factory/docs/09_CYCLE_REPORT.md` (métriques réelles : moteur actif, temps baseline, nombre de workers mergés, zéro rollback destructif) ;
- `ai-hybrid-factory/docs/10_VISUAL_DEFECTS_REPORT.md` (résultats QA BrowserOS desktop/mobile).

---

## 4. Format de Compte-Rendu Attendu de l'Agent Après Chaque Phase

À la fin de chaque phase (Phase 1 à Phase 5), l'agent doit produire un résumé factuel concis au format suivant avant de passer à la suivante :

```markdown
### Rapport de Phase [N] — [Nom de la Phase]
- **Statut :** PASS | BLOCKED
- **Fichiers modifiés / créés :** [liste exacte]
- **Preuves d'exécution :**
  - Commande : `[commande executee]` -> `[resultat resume, ex: 42 passed]`
- **Risques / Écarts détectés :** [aucun ou description précise]
- **Prochaine étape :** [Phase N+1 ou action corrective]
```