# ai-hybrid-factory

Dossier portable et reproductible pour le développement IA hybride autonome (hôte local + GPU Vast.ai RTX 3090 + Git), piloté intégralement via `.env`, avec QA visuelle **BrowserOS neo** sur `localhost` et itération d'amélioration constante **« Copier et Faire Mieux »**.

## Architecture des Rôles IA

- **Hôte local (Antigravity + Gemini Neon en High via `scripts/neo_doc_planner.py`) :** conçoit les plans de développement et de corrections (`docs/NEXT_SPRINT.md`, `docs/ARCHITECTURE.md`, `docs/IMPROVEMENT_AUDIT.md`), détient exclusivement les vrais secrets dans `.env`, valide les tests d'intégration réels, anonymise les `fixtures/` et pilote la QA BrowserOS sur `localhost`.
- **GPU jetable (RTX 3090 / 4090 via `scripts/gpu_dev_loop.py`) :** exécute un agent rapide et fiable (`qwen2.5-coder:14b` par défaut sur Ollama avec `num_ctx=16384`, sortie JSON structurée, validation syntaxique préalable avec rollback et protection des tests préexistants) pour implémenter `docs/NEXT_SPRINT.md`.

## Installation

Depuis la racine du dépôt :

```bash
./install.sh
```

## Configuration complète via `.env`

Copier `.env.mock` vers `.env` (déjà initialisé par `./install.sh`) et ajuster **tous** les paramètres directement depuis `.env` (jamais poussé sur le GPU) :

- **Temps & autonomie :** `CYCLE_DURATION_MIN`, `MAX_CYCLES` (`0` = illimité), `AUTONOMOUS_MAX_HOURS`, `CYCLE_COOLDOWN_SEC`, `STAGNATION_LIMIT`
- **Budget Vast.ai :** `MAX_PRICE_PER_HOUR`, `MAX_BUDGET_USD`, `GPU_QUERY`
- **Agent RTX 3090 :** `MODEL_NAME`, `OLLAMA_NUM_CTX`, `MAX_LOOP_ITER`, `GPU_LLM_TIMEOUT_SEC`, `GPU_PROTECT_TESTS`
- **Concepteur Gemini Neon High (hôte) :** `HOST_PLANNER_MODE`, `NEO_MODEL` (`gemini-neon`), `NEO_REASONING_EFFORT` (`high`), `NEO_API_STYLE` (`auto` | `gemini` | `openai`), `NEO_API_URL`, `NEO_API_KEY`, `NEO_CLI_CMD`
- **Localhost & BrowserOS :** `BROWSEROS_ENABLED`, `LOCALHOST_URL`, `LOCALHOST_ROUTES`, `STOP_LOCALHOST_AFTER_QA`
- **Notifications & Git :** `GIT_WORK_BRANCH`, `AUTO_GIT_COMMIT`, `AUTO_GIT_PUSH`, `NOTIFY_WEBHOOK_URL`

## Utilisation

```bash
cd ai-hybrid-factory
scripts/vast_supervisor.sh                # 1 cycle complet
scripts/vast_supervisor.sh --autonomous   # boucle autonome continue (heures / jours)
scripts/antigravity_hook.sh --autonomous  # alias via hook
scripts/antigravity_hook.sh --qa          # QA localhost + BrowserOS + synchro amélioration
scripts/antigravity_hook.sh --plan        # régénère NEXT_SPRINT.md via Neo (hôte)
scripts/antigravity_hook.sh --improve     # recalcule S = (I * A) / E
```

Le code poussé sur le GPU provient exclusivement de `.env.mock` et des paramètres non sensibles ; les vrais secrets restent sur l'hôte.
