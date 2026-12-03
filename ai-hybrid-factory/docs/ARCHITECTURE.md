# Architecture vivante

Document maintenu automatiquement à chaque cycle validé en conditions réelles.

## Vue d'ensemble

- **Hôte local (Antigravity + Gemini Neon en High)** : détient tous les secrets et la configuration maître dans `.env` (surchargeant `config/factory.conf`), conçoit les plans de développement et de corrections (`scripts/neo_doc_planner.py`, `NEO_MODEL=gemini-neon`, `NEO_REASONING_EFFORT=high`), orchestre via `scripts/vast_supervisor.sh` (verrou `flock`, suivi budget `.BUDGET_SPENT_USD`, nettoyage d'instances orphelines), exécute les tests d'intégration réels, anonymise les fixtures (`scripts/anonymize_fixtures.py`) et lance la QA visuelle sur `localhost` avec **BrowserOS neo**.
- **GPU jetable (RTX 3090 / Vast.ai)** : reçoit uniquement le code non sensible (`rsync --relative`) et `.env.mock` renommé `.env`, puis exécute un agent de code rapide et fiable (`qwen2.5-coder:14b` via Ollama, pré-validation syntaxique + rollback, protection `GPU_PROTECT_TESTS`).
- **Dépôt Git** : branche `ai-auto-improve` (`AUTO_GIT_COMMIT` / `AUTO_GIT_PUSH`), points de sauvegarde avant `pull_back()`, restauration automatique en cas de altération des tests.
- **Boucle d'amélioration constante** : applique le protocole [culture_et_protocole_copier_et_faire_mieux.md](../../culture_et_protocole_copier_et_faire_mieux.md) via `docs/IMPROVEMENT_AUDIT.md` et `scripts/improvement_loop.py`.

## Phases d'un cycle autonome (`--autonomous`)

1. Gardes d'entrée : `.DONE`, `MAX_CYCLES`, `AUTONOMOUS_MAX_HOURS`, `MAX_BUDGET_USD`, `STAGNATION_LIMIT`, verrou `flock`, destruction d'éventuelles instances orphelines.
2. Provisionnement Vast.ai (offre filtrée, instance SSH).
3. Push `rsync --relative` de `src/`, `tests/`, `fixtures/`, `config/`, `docs/NEXT_SPRINT.md`, `docs/VISUAL_DEFECTS_REPORT.md`, scripts et `.env.mock`.
4. Exécution GPU sous `timeout ${CYCLE_DURATION_MIN}m` (`scripts/run_gpu_task.sh` + `scripts/gpu_dev_loop.py`).
5. Rapatriement sécurisé (`pull_back` + vérification anti-altération des tests), destruction de l'instance et comptabilisation du coût réel dans `.BUDGET_SPENT_USD`.
6. Tests d'intégration réels avec le vrai `.env` + anonymisation automatique de `fixtures/sample_api_response.json`.
7. **QA Localhost & BrowserOS neo** (`scripts/localhost_browseros_qa.sh`, `scripts/visual_qa_probe.py`, `scripts/browseros_visual_probe.js`) avec arrêt propre du serveur temporaire en sortie (`STOP_LOCALHOST_AFTER_QA`).
8. **Itération d'Amélioration Constante (« Copier et Faire Mieux »)** (`scripts/improvement_loop.py`) : scoring $S = \frac{I \times A}{E}$, rejet si $A < 5$, garde-fou de licence.
9. **Conception Documentaire Neo** (`scripts/neo_doc_planner.py`) : synthèse du prochain `docs/NEXT_SPRINT.md` et mise à jour de `docs/ARCHITECTURE.md` / `.DONE`.
10. Archivage historique (`logs/history/cycle_XXXX.md` avec rotation), détection de stagnation, checkpoint Git et notification webhook éventuelle.
