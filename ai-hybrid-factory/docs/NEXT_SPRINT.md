# Prochain sprint (30 min)

Cahier des charges du prochain cycle GPU. Redige automatiquement a chaque cycle a partir de `docs/CYCLE_REPORT.md`, `docs/VISUAL_DEFECTS_REPORT.md` et `docs/IMPROVEMENT_AUDIT.md`.

## Objectifs

1. Etendre et valider les routes Hono asynchrones (`202 Accepted`) dans `backend/` et les adaptateurs idempotents BullMQ/PostGIS dans `harvester/` (sans appel externe synchrone dans `backend/`).
2. Maintenir le schema Drizzle unique dans `backend/src/db/` (partage via `harvester/shared-db`) et la resolution `RS_API_BASE_URL` dans `frontend/`.
3. Couvrir les evolutions dans `tests/unit/` (executes sur GPU avec `.env.mock` et `tests/mocks/external_api_server.mjs` sur `:3999`).
4. Valider l'integration reelle sur Fedora 44 via `./stop.sh && ./start.sh` et `tests/integration/` (avec ports dynamiques `select-ports.sh`).
5. Auditer le rendu localhost avec **BrowserOS neo** (`scripts/localhost_browseros_qa.sh`) et synchroniser `docs/IMPROVEMENT_AUDIT.md` (`scripts/improvement_loop.py --sync --update-sprint`).
