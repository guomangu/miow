# Architecture vivante

Document maintenu automatiquement à chaque cycle validé en conditions réelles.

## Vue d'ensemble

- Hôte local (Fedora) : détient les secrets (`.env`), orchestre via `scripts/vast_supervisor.sh`.
- GPU jetable (Vast.ai) : reçoit uniquement le code non sensible, travaille avec `.env.mock` renommé `.env`.
- Dépôt Git : branche `ai-auto-improve`, déploiement continu déclenché par les commits.

## Phases d'un cycle

1. Provisionnement Vast.ai (offre filtrée, instance SSH).
2. Push `rsync` de `src/`, `tests/`, `fixtures/`, `docs/NEXT_SPRINT.md`, scripts et `.env.mock`.
3. Exécution GPU sous `timeout ${CYCLE_DURATION_MIN}m` (`scripts/run_gpu_task.sh` + `scripts/gpu_dev_loop.py`).
4. Rapatriement du code, destruction de l'instance, tests d'intégration locaux avec le vrai `.env`.
5. Rapport dans `docs/CYCLE_REPORT.md`, incrément de `.CYCLE_COUNT`, arrêt si `.DONE` ou `MAX_CYCLES`.
