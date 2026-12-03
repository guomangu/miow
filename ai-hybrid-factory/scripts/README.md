# Scripts Factory & Runtime (`scripts/`)

Orchestrateur hybride **Fedora 44 <-> Vast.ai GPU (RTX 3090/4090)**, QA BrowserOS et utilitaires de stack locale.

## Modules Principaux

- **Supervision Hôte :** `vast_supervisor.sh`, `antigravity_hook.sh`, `neo_doc_planner.py`, `improvement_loop.py`, `anonymize_fixtures.py`.
- **Exécution GPU Multi-Agent :** `run_gpu_task.sh`, `gpu_dev_loop.py`, `gpu_multiagent.py`, `gpu_transactions.py`, `gpu_planner.py`, `gpu_context.py`, `gpu_runners.py`, `repo_map.py`.
- **QA & Contrats :** `localhost_browseros_qa.sh`, `visual_qa_probe.py`, `browseros_visual_probe.js`, `generate_openapi.mjs`.
- **Cycle de vie App :** `common.sh`, `env_loader.py`, `ensure-dependencies.sh`, `prepare-environment.sh`, `select-ports.sh`, `sync-urls.sh`, `compose-lib.sh`, `wait-up.sh`, `serve-static.mjs`, `reset_project.mjs`.

## Règles Bash (`set -euo pipefail`)

- Jamais de `| head` (piège #30) ni de `A && B` en fin de fonction (piège #31).
