# Cycle d'Amelioration Constante : Protocole « Copier et Faire Mieux »

Document vivant operationnalisant le protocole defini dans [culture_et_protocole_copier_et_faire_mieux.md](../../culture_et_protocole_copier_et_faire_mieux.md) a chaque iteration de la boucle `ai-hybrid-factory`.

## Rappels & Score de Priorite

$$S = \frac{I \times A}{E}$$

- $I \in [1, 10]$ : Impact utilisateur / correction critique.
- $A \in [1, 10]$ : Alignement ADN avec le monorepo Expo / Hono / Harvester & iCMSVPS (**rejet si $A < 5$**).
- $E \in [1, 10]$ : Effort technique.

<!-- AUTO-IMPROVEMENT-SYNC-START -->
## Synthese d'Iteration Continue (Mise a jour : 2026-12-03T17:27:26Z)

- **Etat QA Localhost / BrowserOS :** Non execute
- **Ameliorations retenues :** 21 | **Rejetees (A < 5) :** 0

### Plan d'Amelioration Priorise (« Faire Mieux »)

| Priorite | Amelioration / Correction | Source d'inspiration | Comment nous allons faire mieux | Score ($S$) | Garde-fou |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | [Audit Interne] Ajouter tests unitaires pour backend/src/db/locations-repo.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/db/locations-repo.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 2 | [Audit Interne] Ajouter tests unitaires pour backend/src/db/migrate.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/db/migrate.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 3 | [Audit Interne] Ajouter tests unitaires pour backend/src/db/schema.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/db/schema.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 4 | [Audit Interne] Ajouter tests unitaires pour backend/src/db/spatial-cache.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/db/spatial-cache.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 5 | [Audit Interne] Ajouter tests unitaires pour backend/src/lib/errors.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir backend/src/lib/errors.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 6 | [Audit Interne] Ajouter tests unitaires pour frontend/src/app/index.tsx | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir frontend/src/app/index.tsx dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 7 | [Audit Interne] Ajouter tests unitaires pour frontend/src/components/AtomicActionCard.tsx | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir frontend/src/components/AtomicActionCard.tsx dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 8 | [Audit Interne] Ajouter tests unitaires pour harvester/src/core/queue-manager.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir harvester/src/core/queue-manager.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 9 | [Audit Interne] Ajouter tests unitaires pour harvester/src/db/schema.ts | Audit Interne (Phase 1) (`INTERNAL`) | Couvrir harvester/src/db/schema.ts dans tests/unit/ | **36.00** (I=8, A=9, E=2) | Licence compatible (INTERNAL -> MIT) |
| 10 | [Audit Scripts] Modulariser scripts/common.sh (288 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 11 | [Audit Scripts] Modulariser scripts/ensure-dependencies.sh (235 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 12 | [Audit Scripts] Modulariser scripts/gpu_context.py (346 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 13 | [Audit Scripts] Modulariser scripts/gpu_dev_loop.py (515 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 14 | [Audit Scripts] Modulariser scripts/gpu_multiagent.py (378 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 15 | [Audit Scripts] Modulariser scripts/gpu_planner.py (240 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 16 | [Audit Scripts] Modulariser scripts/gpu_runners.py (381 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 17 | [Audit Scripts] Modulariser scripts/improvement_loop.py (502 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 18 | [Audit Scripts] Modulariser scripts/neo_doc_planner.py (373 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 19 | [Audit Scripts] Modulariser scripts/run_gpu_task.sh (327 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 20 | [Audit Scripts] Modulariser scripts/vast_supervisor.sh (929 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |
| 21 | [Audit Scripts] Modulariser scripts/visual_qa_probe.py (537 lignes) | Audit Interne (Phase 1) (`INTERNAL`) | Extraire des modules specialises pour reduire le contexte LLM | **10.00** (I=5, A=8, E=4) | Licence compatible (INTERNAL -> MIT) |

### Prochaine Action Immediate

**Priorite #1 (S=36.00) :** [Audit Interne] Ajouter tests unitaires pour backend/src/db/locations-repo.ts — Couvrir backend/src/db/locations-repo.ts dans tests/unit/
<!-- AUTO-IMPROVEMENT-SYNC-END -->
