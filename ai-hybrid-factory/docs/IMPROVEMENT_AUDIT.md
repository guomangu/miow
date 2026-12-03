# Cycle d'Amelioration Constante : Protocole « Copier et Faire Mieux »

Document vivant operationnalisant le protocole defini dans [culture_et_protocole_copier_et_faire_mieux.md](../../culture_et_protocole_copier_et_faire_mieux.md) a chaque iteration de la boucle `ai-hybrid-factory`.

## Rappels & Score de Priorite

$$S = \frac{I \times A}{E}$$

- $I \in [1, 10]$ : Impact utilisateur / correction critique.
- $A \in [1, 10]$ : Alignement ADN avec le monorepo Expo / Hono / Harvester & iCMSVPS (**rejet si $A < 5$**).
- $E \in [1, 10]$ : Effort technique.

### Audit Concurrentiel & 9 Ameliorations Majeures Implementees

| # | Carence / Probleme majeur resolu | Projets concurrents inspires (Licences) | Score ($S$) | Integration « Faire Mieux » |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Merge non transactionnel, collisions silencieuses et pollution inter-sprints | OpenHands (`MIT`), MetaGPT (`MIT`), Aider (`Apache-2.0`) | **33.33** | `scripts/gpu_transactions.py` + Contract Gate bloquant + rollback snapshot |
| 2 | Cache KV prefixe a 0 % de hit et contexte aveugle sans lecture ciblee | vLLM (`Apache-2.0`), Cline (`Apache-2.0`), Aider (`Apache-2.0`) | **30.00** | `SHARED_SYSTEM_PREFIX` en tete, classement par graphe d'imports, `read_files`/`grep` + retries |
| 3 | Fuites `killpg`, isolation PG via `su` cassee et services sans fail-fast | SWE-agent (`MIT`), Testcontainers (`MIT`) | **27.00** | `os.killpg` sur timeout, isolation PostgreSQL TCP sans `su` + cleanup, fail-fast services |
| 4 | Angles morts `PolicyGuard`, `repo_map` naif et derive OpenAPI/routes | Goose (`Apache-2.0`), Semgrep (`clean-room`), Aider (`Apache-2.0`) | **27.00** | `PolicyGuard` etendu (`backend/src/`, `sql.raw`, `sed -i`, `#31`), PageRank, `--check` OpenAPI |
| 5 | QA Auditor contournable et absence de re-audit post-correctifs | SWE-agent (`MIT`), OpenHands (`MIT`) | **40.00** | Blocage deterministe `high`/`critical`, re-audit post-fix et feedback injecte au planner |
| 6 | Cold-start GPU a chaque cycle, offres HS repetees et env SSH fragile | SkyPilot (`Apache-2.0`), dstack (`MPL-2.0`) | **20.25** | Reutilisation instance chaude (`GPU_REUSE_WARM_INSTANCE`), `.bad_vast_offers`, `.vast_remote_env` (`shlex`), preflight |
| 7 | QA BrowserOS aveugle au CSR/console/reseau et non bouclee vers audit | Playwright (`Apache-2.0`), Chrome DevTools (`Apache-2.0`) | **30.00** | Capture console/reseau/contraste, clic `data-agent-action`, `--ingest-browseros` & fallback headless |
| 8 | Audit tests tronque (`3000` chars), harvest superficiel et `.DONE` aveugle | Aider (`Apache-2.0`), OpenHands (`MIT`) | **26.67** | Parseur d'imports integral `tests/`, harvest 6 axes deduplique, `neo_doc_planner` lie a `qa_feedback` |
| 9 | Cache GeoHash-6 jamais invalide/purge, `AUTH_SECRET` dormant, queue FIFO bloquee | Hono (`MIT`), TanStack Query (`MIT`) | **30.00** | Invalidation cellulaire harvester + purge paresseuse, `X-Request-Id`/Bearer/rate-limit, DLQ 4xx |

<!-- AUTO-IMPROVEMENT-SYNC-START -->
## Synthese d'Iteration Continue (Mise a jour : 2026-12-03T17:48:03Z)

- **Etat QA Localhost / BrowserOS :** Non execute
- **Ameliorations retenues :** 27 | **Rejetees (A < 5) :** 0

### Plan d'Amelioration Priorise (« Faire Mieux »)

| Priorite | Amelioration / Correction | Source d'inspiration | Comment nous allons faire mieux | Score ($S$) | Garde-fou |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | [Audit Interne] Ajouter tests unitaires pour backend/src/db/client.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/db/client.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 2 | [Audit Interne] Ajouter tests unitaires pour backend/src/db/locations-repo.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/db/locations-repo.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 3 | [Audit Interne] Ajouter tests unitaires pour backend/src/db/migrate.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/db/migrate.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 4 | [Audit Interne] Ajouter tests unitaires pour backend/src/db/spatial-cache.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/db/spatial-cache.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 5 | [Audit Interne] Ajouter tests unitaires pour backend/src/lib/errors.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/lib/errors.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 6 | [Audit Interne] Ajouter tests unitaires pour backend/src/routes/cache.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/routes/cache.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 7 | [Audit Interne] Ajouter tests unitaires pour backend/src/routes/harvest.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/routes/harvest.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 8 | [Audit Interne] Ajouter tests unitaires pour backend/src/routes/locations.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/routes/locations.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 9 | [Audit Interne] Ajouter tests unitaires pour frontend/src/components/AtomicActionCard.tsx | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir frontend/src/components/AtomicActionCard.tsx dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 10 | [Audit Interne] Ajouter tests unitaires pour frontend/src/lib/config.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir frontend/src/lib/config.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 11 | [Audit Interne] Ajouter tests unitaires pour harvester/src/config/redis.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir harvester/src/config/redis.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 12 | [Audit Interne] Ajouter tests unitaires pour harvester/src/core/queue-manager.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir harvester/src/core/queue-manager.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 13 | [Audit Interne] Ajouter tests unitaires pour harvester/src/db/cache-invalidation.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir harvester/src/db/cache-invalidation.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 14 | [Audit Interne] Ajouter tests unitaires pour harvester/src/db/client.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir harvester/src/db/client.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 15 | [Audit Scripts] Modulariser scripts/common.sh (288 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 16 | [Audit Scripts] Modulariser scripts/ensure-dependencies.sh (235 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 17 | [Audit Scripts] Modulariser scripts/gpu_context.py (463 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 18 | [Audit Scripts] Modulariser scripts/gpu_dev_loop.py (528 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 19 | [Audit Scripts] Modulariser scripts/gpu_multiagent.py (437 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 20 | [Audit Scripts] Modulariser scripts/gpu_planner.py (291 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 21 | [Audit Scripts] Modulariser scripts/gpu_runners.py (507 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 22 | [Audit Scripts] Modulariser scripts/improvement_loop.py (592 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 23 | [Audit Scripts] Modulariser scripts/neo_doc_planner.py (404 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 24 | [Audit Scripts] Modulariser scripts/repo_map.py (229 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 25 | [Audit Scripts] Modulariser scripts/run_gpu_task.sh (385 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 26 | [Audit Scripts] Modulariser scripts/vast_supervisor.sh (1019 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 27 | [Audit Scripts] Modulariser scripts/visual_qa_probe.py (659 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |

### Prochaine Action Immediate

**Priorite #1 (S=36.00) :** [Audit Interne] Ajouter tests unitaires pour backend/src/db/client.ts — Couvrir backend/src/db/client.ts dans tests/unit/
<!-- AUTO-IMPROVEMENT-SYNC-END -->
