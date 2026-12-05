# Rapport de reprise — audit cycles RTX 5090 (2026-12-05)

## État de la dernière campagne

- Projet cible : `/home/gamo/Bureau/Dev/realstackCMS` — statut propre après restauration, HEAD `086ff94` (`Revert "cycle 23: auto-update (integration + QA)"`).
- Cycle 22 : instance RTX 5090 `64247626`, offre `50771590`, image `docker.io/ollama/ollama:latest`. SSH, préflight, téléchargement/chargement du modèle et API Ollama passés. La fenêtre worker réelle était bornée à `644s` (`960s` configurés, `734s` restants, réserve `90s`). Les workers/QA ont échoué sur plusieurs micro-sprints; aucun OOM ni arrêt d'API n'est établi dans les traces conservées.
- Cycle chaud suivant : partiel, interrompu manuellement; les logs signalent des sorties Write-First vides, une assertion de normalisation URL qui échoue, des corrections non conformes à `PolicyGuard`, et une QA refusée pour régression frontend. Aucune intégration complète validée.
- Protection découverte après cycle 22 : malgré l'échec distant et QA, le superviseur avait rapatrié et commité des sources produit. Ce commit a été révoqué par `086ff94`; le superviseur bloque maintenant le rapatriement source et le checkpoint si le GPU échoue, et ne checkpoint qu'après intégration réussie.
- Dépense cumulée lue dans `.BUDGET_SPENT_USD` : `4.5449 USD`; plafond `.env` : `14.88 USD`; reste arithmétique `10.3351 USD`.
- État Vast vérifié : instance 5090 détruite, `vastai show instances --raw` vide. Aucune instance 3090 n'a été créée.

## Traces à consulter

- `logs/history/cycle_0022.gpu.log`, `cycle_0022.vast.log`, `cycle_0022.preflight.log`, `cycle_0022.integration.log`, `cycle_0022.ollama/` : cycle 22 et diagnostic serveur.
- `logs/cycle_0023_5090_partial.gpu.log`, `cycle_0023_5090_partial.gpu_memory.json`, `cycle_0023_5090_partial.qa_feedback.md` : tentative chaude interrompue et motifs QA.
- `logs/gpu_task_session.log` : sortie détaillée locale la plus récente; elle peut contenir plusieurs exécutions si le superviseur conserve la session chaude.
- `logs/history/cycle_NNNN.integration.log` : sortie brute des vérifications locales par cycle.

## Correctifs de structure appliqués localement

1. `scripts/gpu_multiagent.py` classe Write-First sans diff comme cause stable au lieu de prendre un avertissement Vite sans rapport; filtre cet avertissement non fatal.
2. Les correctifs QA n'ont accès qu'aux fichiers modifiés, aux modules voisins de même extension et aux tests; toute tâche QA corrective porte `qa_defect=true`.
3. Un sprint reste non vérifié si son audit final n'approuve pas le diff. Un re-audit approuvé compte même si les transactions Git sont désactivées; la session retourne un code d'échec si une QA reste refusée.
4. `scripts/vast_supervisor.sh` récupère séparément bundles et logs en cas d'échec, sans copier les sources dans le projet cible. Un code GPU ou une intégration/QA échouée interdit tout checkpoint Git. Le checkpoint précède l'incrément du compteur pour nommer le bon cycle.
5. L'échec d'une assertion fonctionnelle, la QA ou le budget temporel ne déclenchent plus à tort un changement d'image; seul un échec attribué au runtime/préflight peut influencer cette préférence.
6. La configuration persistante vise désormais strictement RTX 3090 : `VAST_STRICT_GPU=true`, plafond d'offre `0.25 USD/h`, contexte 8192, KV `q8_0`, parallélisme 3, contexte prompt ~20k caractères, sortie max 4096 tokens, et jusqu'à 40 cycles chauds pour éviter les rechargements.

## Vérifications locales récentes

Commandes exécutées depuis `ai-hybrid-factory/` :

```bash
python3 -m unittest discover -s tests/unit -p 'test_gpu_multiagent.py' -v
python3 -m unittest discover -s tests/unit -p 'test_vast_reliability.py' -v
python3 -m unittest discover -s tests/unit -p 'test_pipeline_hardening.py' -v
bash -n scripts/vast_supervisor.sh
python3 -m py_compile scripts/gpu_multiagent.py
git diff --check
```

Résultats : **118 tests Python passés** (`unittest discover` complet). `pytest` n'est pas installé; le README recommande `unittest`. Le typecheck RealStackCMS passe pour `frontend` et `harvester`. `env_loader.py --preflight` ne signale ni erreur de configuration ni document à adapter. `vast_supervisor.sh --dry-run` confirme les filtres RTX 3090 sans appel API ni location. Syntaxe Bash, compilation Python et `git diff --check` passent. Aucun cycle GPU n'a été relancé.

## Prochaine action autorisée

Dans la conversation suivante, relire `RAPPORT_COMPLET_AI_HYBRID_FACTORY.md`, revalider que Vast n'a aucune instance active et que le budget n'a pas changé, puis rechercher et louer une seule RTX 3090 qui satisfait tous les filtres. Réutiliser l'image Ollama préinstallée, faire un seul bootstrap, préflight puis smoke test court, contrôler l'allocation GPU/VRAM, et surveiller les logs chaque minute. Réutiliser l'instance chaude entre essais et l'arrêter dès la fin ou si le plafond cumulatif risque d'être dépassé. Ne jamais retomber sur RTX 5090.
