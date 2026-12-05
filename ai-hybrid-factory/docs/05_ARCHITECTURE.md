# Chapitre 5 — Architecture Vivante (`RealStackCMS` + `ai-hybrid-factory`)

> **Chapitre 5 sur 10** · [← Chapitre 4 (UX/UI TDAH-Friendly)](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md) · [Chapitre 6 →](./06_GUIDE_FACTORY_ET_SCRIPTS.md) · [Message Initial IA](./00_MESSAGE_INITIAL_IA.md)

Document d'architecture synchronisé sur le projet cible réel **`../realstackCMS`** et supervisé par **Gemini Hydrogen (High)** en cycles de **20 minutes** (enveloppe `.env` : **2 heures** / `MAX_CYCLES=10`).

---

## Vue d'ensemble des Couches (`RealStackCMS`)

| Couche | Technologies réelles (`../realstackCMS`) | Exécution sur Poste Hôte (Podman rootless) | Exécution sur GPU Vast.ai (`RTX_5090`) |
| :--- | :--- | :--- | :--- |
| **Frontend & Studio** | Expo / React Native Web / Expo Router (`frontend/src/app/`, `frontend/src/cms/`) | `./start.sh` -> export statique `frontend/dist` servi par `scripts/serve-static.mjs` (`:8081`) + QA BrowserOS | `tsc --noEmit`, `vitest run`, `expo lint`, build Expo Web |
| **Backend API & CMS** | Hono / Drizzle / Zod / sharp (`backend/src/cms/`, `backend/src/routes/`, `backend/src/mcp/`) | Conteneur `backend` (`:3000`, `/health/live`, `/health/ready`, `/metrics`, `/api/v1/*`) | `tsc --noEmit`, `tsx --test tests/*.test.ts`, PostgreSQL natif éphémère |
| **Harvester / Workers** | Node 22+ / BullMQ / Zod / symlink `shared-db` (`harvester/src/workers/`, `core/`) | Conteneur `harvester` (`:3001`, montage `:ro,z` de `backend/src/db`) | `tsc --noEmit`, `tsx --test tests/*.test.ts`, Redis natif |
| **Packages SDK & CLI** | `@realstack/cli` (`packages/cli/`) + `@realstack/expo-sdui` (`packages/expo-sdui/`) | `npm run test:cli` & `npm run test:sdui` | Validés dans `run_scoped_checks` et `run_unit_tests` |
| **Base / Queues** | PostgreSQL 16 + PostGIS + `pgvector` (`infra/postgres`), Redis 7 (`compose.yaml`) | Conteneurs Podman (`USER root` dans `infra/postgres/Dockerfile`) | Démarrage natif sans systemd + bases isolées `factory_wt_*` |
| **Supervision IA** | **Gemini Hydrogen (High)** sur hôte <-> `qwen3-coder:30b` sur Vast.ai | `scripts/vast_supervisor.sh` (cycles 20m) + contrôle humain/agent entre cycles | `scripts/run_gpu_task.sh` + `scripts/gpu_multiagent.py` (3 workers parallèles) |

> **Modèle workers :** `qwen3-coder:30b` (Qwen3-Coder-30B-A3B-Instruct), MoE **30,5B** paramètres totaux / **3,3B** actifs par token, ~**19 Go** en Q4_K_M, **110–130+ tok/s** sur RTX 5090, laissant ~**14 Go** de VRAM pour le KV-cache des workers parallèles.

---

## Réglages Code-Only RTX 5090 (4 clés)

1. **Paralléliser l'exécution avec vLLM ou SGLang (Continuous Batching) :** une seule requête sur une RTX 5090 sous-exploite ses cœurs de calcul et reste limitée par la bande passante mémoire ; en envoyant **4 à 8 sous-tâches indépendantes** en parallèle à Qwen3-Coder-30B-A3B servi via vLLM en NVFP4/MXFP4, le débit cumulé de la carte grimpe à **500–800+ tokens/s**.
2. **Forcer les Structured Outputs (JSON Schema / Grammaires GBNF) :** contraindre la sortie au niveau du moteur d'inférence avec un schéma strict (par ex. `{"path": "...", "content": "..."}`) et une température de **0.0 à 0.1** élimine le texte conversationnel inutile et tout risque d'erreur de parsing dans l'orchestrateur.
3. **Activer le Prompt-Lookup / N-gram Speculative Decoding :** dans du code, une grande partie des tokens générés (noms de variables, types, imports, signatures) figure déjà mot pour mot dans le plan d'action fourni en entrée ; le décodage spéculatif par n-grams, supporté nativement par vLLM et llama.cpp sans modèle draft supplémentaire, accélère la génération de **+30 % à +60 %** à coût VRAM quasi nul.
4. **Calibrer la taille des fichiers cibles :** pour des fichiers modulaires courts (**< 150 lignes**), demander au worker de **réécrire le fichier entier** est plus rapide et évite les erreurs d'alignement de lignes ; pour des fichiers plus longs, imposer un format **Search / Replace ciblé** afin de diviser par 4 le nombre de tokens à générer.

---

## Règles Impératives pour les Agents IA (GPU & Poste Hôte)

1. **Modularité stricte (`<= 100` lignes) :** Toute nouvelle logique ou refactorisation dans `backend/src/`, `harvester/src/`, `frontend/src/` et `packages/` respecte la limite de 100 lignes par fichier applicatif (helpers et styles extraits proprement).
2. **Backend Hono & Schéma Unique :** Ne modifier le schéma SQL que dans `backend/src/db/schema/*.ts` + migration SQL associée (`backend/src/db/migrations/`). Jamais de modification directe dans `harvester/shared-db/`.
3. **Harvester Idempotent :** Upserts idempotents, protection SSRF, gestion propre de la DLQ (`cms_dlq`).
4. **Frontend Agent-First, TDAH-Friendly & Cross-Platform :**
   - Helper unifié `agentProps(action, context, busy)` + `emitAgentEvent(action, status, context, message)` (`data-agent-action`, `data-agent-context`, `aria-busy`, `CustomEvent('factory:action-status')`).
   - Helper unifié de confirmation cross-platform (Web + Mobile `Alert.alert`) et notifications réversibles (`ActionToast` avec `Annuler` quand applicable).
   - Labels permanents visibles au-dessus de chaque `TextInput` (jamais de placeholder seul).
   - Zéro secret dans `EXPO_PUBLIC_*`, zéro crash Web/RN (gardes `Platform.OS === 'web'`).
5. **Tests & Non-Régression :** Toute modification ou nouvelle fonctionnalité ajoute ou étend des tests dans `backend/tests/`, `harvester/tests/`, `frontend/tests/` ou `packages/*/tests/` sans altérer les tests préexistants protégés par SHA-256.

---

## Pipeline durci P0-P2 (2026-12-05)

| Couche | Mécanisme | Fichiers |
| :--- | :--- | :--- |
| **Contrat LLM** | Schéma strict transmis en `format` (Ollama) ou `response_format.json_schema` strict (vLLM) : `WORKER_ENGINE_JSON_SCHEMA` (superset inspection + Full-File Rewrite/Search-Replace) validé en mode édition par `WORKER_PLAN_JSON_SCHEMA` (`minItems:1`). Dump `logs/bad_json/*.raw.txt` et **1 micro-retry** avec l'erreur exacte. | `scripts/gpu_context.py` |
| **Schéma partagé** | `PROTECTED_PATHS` (`packages/shared-db`, `harvester/src/db`, `backend/src/db/schema*`, `package-lock.json`) bloqués par `allowed_paths` + `chmod a-w` dans la sandbox. Contrat d'exports `SHARED_DB_REQUIRED_EXPORTS`. | `gpu_dev_loop.py`, `gpu_runners.py` |
| **Sandbox hermétique** | `PATH` déterministe (`node_modules/.bin`), binaires vérifiés, `verify_sandbox_baseline` avant tout appel LLM (`INFRA_ERROR`, 0 token). | `gpu_runners.py`, `gpu_multiagent.py` |
| **Diagnostics** | Parseurs `tsc --pretty false` (fichier/ligne/code) et `vitest --reporter=json` ; artefacts JSON `logs/worker_error_<sprint>_<worker>_*.json` ; 1 tour de réparation chirurgical avec contexte de 10 lignes et signatures exportées référencées. | `gpu_runners.py`, `gpu_multiagent.py` |
| **Transactions** | `git worktree` par worker, commits `verified/<sprint>/<worker>`, tags et `.factory_artifacts/verified/*.patch` hors rollback ; merge incrémental et revert du seul worker fautif (`logs/global_fail_*.json`). | `gpu_transactions.py`, `gpu_multiagent.py` |
| **Supervision** | Verrou noyau `flock` (fd 200), `trap cleanup`, SSH keepalive mono-flux, rapatriement `git bundle` non destructif (jamais de `rsync --delete` au retour), `--help`. | `vast_supervisor.sh`, `common.sh` |
| **Inférence** | `INFERENCE_ENGINE=ollama\|vllm`, continuous batching, prefix caching, n-gram speculative decoding, fallback Ollama borné. | `run_gpu_task.sh`, `config/factory.conf` |
| **QA fermée** | QA BrowserOS incrémentale et `logs/qa_defects_latest.json` (P0/P1) réinjecté en tête du planner avec `allowed_paths`. | `vast_supervisor.sh`, `visual_qa_probe.py`, `gpu_planner.py` |

**Invariant de retour :** le rapatriement ne supprime jamais un fichier local ; seuls les artefacts `verified/*` et les branches `sprint/*` sont importés, puis fusionnés explicitement.

## Résilience des hôtes Vast.ai (2026-12-05)

Les offres Vast.ai ne forment pas un parc homogène. Les scores d'hôte et le débit annoncé sont des filtres, pas une preuve que SSH, les assets GitHub ou le registre Ollama sont joignables depuis chaque machine.

- **Sélection préalable :** `pick_offer()` requiert un hôte vérifié, une fiabilité minimale (`MIN_RELIABILITY`), un port direct, le GPU/VRAM, le disque, le débit descendant et le plafond de prix. Le classement départage ensuite les offres par fiabilité, réseau, performance par dollar et prix.
- **Images :** `VAST_OLLAMA_IMAGE` est essayée en premier ; `VAST_IMAGE` est l'image de repli qui fournit SSH et les outils d'hôte. Une erreur de création ou de démarrage SSH bascule vers le repli et écarte l'offre fautive.
- **Préparation bornée :** `GPU_TASK_WALL_TIMEOUT` couvre démarrage, installations, inférence et workers ; `CYCLE_TIMEOUT_GPU` limite séparément le temps des workers. Les installations APT, Node et Ollama ont leurs propres délais et erreurs explicites.
- **Diagnostic persistant :** la sortie distante est enregistrée dans `logs/gpu_task_session.log` et intégrée au rapport. Les statuts 124 (workers), 143/137 (enveloppe totale) et 255 (SSH) sont distingués ; les erreurs runtime Ollama orientent vers une nouvelle offre.
- **Synchronisation :** rsync est retenté avec contrôle/reconnexion SSH avant l'abandon du transfert. Une offre qui échoue au contrôle réel est mise en liste noire pour la session.

Ces contrôles réduisent les échecs répétitifs, sans garantir l'absence de panne. Le prochain contrôle réel doit vérifier que l'image Ollama favorite accepte SSH puis confirme la présence du binaire et l'accès au téléchargement du modèle avant d'engager les workers.
