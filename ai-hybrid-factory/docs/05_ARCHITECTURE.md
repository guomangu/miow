# Chapitre 5 — Architecture Vivante (`RealStackCMS` + `ai-hybrid-factory`)

> **Chapitre 5 sur 10** · [← Chapitre 4 (UX/UI TDAH-Friendly)](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md) · [Chapitre 6 →](./06_GUIDE_FACTORY_ET_SCRIPTS.md) · [Message Initial IA](./00_MESSAGE_INITIAL_IA.md)

Document d'architecture synchronisé sur le projet cible réel **`../realstackCMS`** et supervisé par **Gemini Hydrogen (High)** en cycles de **20 minutes** (durée totale : **1 heure** / 3 cycles).

---

## Vue d'ensemble des Couches (`RealStackCMS`)

| Couche | Technologies réelles (`../realstackCMS`) | Exécution sur Poste Hôte (Podman rootless) | Exécution sur GPU Vast.ai (`RTX_5090`) |
| :--- | :--- | :--- | :--- |
| **Frontend & Studio** | Expo / React Native Web / Expo Router (`frontend/src/app/`, `frontend/src/cms/`) | `./start.sh` -> export statique `frontend/dist` servi par `scripts/serve-static.mjs` (`:8081`) + QA BrowserOS | `tsc --noEmit`, `vitest run`, `expo lint`, build Expo Web |
| **Backend API & CMS** | Hono / Drizzle / Zod / sharp (`backend/src/cms/`, `backend/src/routes/`, `backend/src/mcp/`) | Conteneur `backend` (`:3000`, `/health/live`, `/health/ready`, `/metrics`, `/api/v1/*`) | `tsc --noEmit`, `tsx --test tests/*.test.ts`, PostgreSQL natif éphémère |
| **Harvester / Workers** | Node 22+ / BullMQ / Zod / symlink `shared-db` (`harvester/src/workers/`, `core/`) | Conteneur `harvester` (`:3001`, montage `:ro,z` de `backend/src/db`) | `tsc --noEmit`, `tsx --test tests/*.test.ts`, Redis natif |
| **Packages SDK & CLI** | `@realstack/cli` (`packages/cli/`) + `@realstack/expo-sdui` (`packages/expo-sdui/`) | `npm run test:cli` & `npm run test:sdui` | Validés dans `run_scoped_checks` et `run_unit_tests` |
| **Base / Queues** | PostgreSQL 16 + PostGIS + `pgvector` (`infra/postgres`), Redis 7 (`compose.yaml`) | Conteneurs Podman (`USER root` dans `infra/postgres/Dockerfile`) | Démarrage natif sans systemd + bases isolées `factory_wt_*` |
| **Supervision IA** | **Gemini Hydrogen (High)** sur hôte <-> `qwen2.5-coder:32b` sur Vast.ai | `scripts/vast_supervisor.sh` (cycles 20m) + contrôle humain/agent entre cycles | `scripts/run_gpu_task.sh` + `scripts/gpu_multiagent.py` (3 workers parallèles) |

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
