# Rapport de cycle 2026-12-06T01:13:21Z (cycle 46)

- Projet cible : `/home/gamo/Bureau/Dev/realstackCMS` | Mode : `code` | Modele GPU : `qwen3-coder:30b` | Budget cumule : `5.9594 USD`
- Moteur inference : `ollama` | structured_output=json_schema | ngram_spec=true | full_rewrite_max_lines=150
- `FULL_REWRITE_MAX_LINES=150` est la limite générale observée; le garde plus strict interdit une réécriture complète des fichiers existants de plus de 20 lignes et exige `edits[]`.
- Journal des commandes locales : logs/history/cycle_0046.integration.log
- Contexte Vast.ai à la clôture du cycle : instance chaude conservée temporairement après validation SSH/Vast; la garde de crédit l'a ensuite détruite avant tout nouveau cycle.
- Trace Vast.ai : logs/history/cycle_0046.vast.log
- Journal GPU : logs/history/cycle_0046.gpu.log
- Journal de préflight : logs/history/cycle_0046.preflight.log
- Diagnostics Ollama : logs/history/cycle_0046.ollama/
- Execution GPU distante : ECHEC (code 124; budget des workers depasse; consulter les erreurs de worker et le journal du GPU); toute modification worker non terminee reste non validee
- Debit/usage LLM : calls=1241 prompt_tokens=8548965 completion_tokens=1477876 latency_ms=14432786

- Stack locale Podman rootless (./start.sh) : demarree
- Ports actifs recharges : API=3000, HARVESTER=3001, DB=5432, REDIS=6379, WEB=8081

- Suite locale ci-local.sh : OK
- Tests d'integration Node/TS (npm run test:integration) : OK
- Boucle d'amelioration constante : synchronisee (docs/07_IMPROVEMENT_AUDIT.md)
- Stack locale : arretee proprement

Resultat global : ECHEC

## Clarification après clôture du cycle 46

Après l'écriture du rapport, la garde de crédit a détecté un solde de `10.600240 USD`, inférieur au seuil requis `10.642778 USD` pour engager une autre tranche (plancher `10 USD`, réserve `0.60 USD` et coût projeté). Elle a détruit l'instance chaude; le plancher utilisateur de `10 USD` est resté respecté. Aucun nouveau GPU ni travail worker suivant n'a été lancé; aucune autre instance ne doit remplacer celle-ci dans cette session.

Le cycle 46 a échoué globalement (code GPU `124`). Le typecheck du premier patch a échoué (`TS17014`), le patch suivant n'avait aucun diff et le dernier sprint a échoué son audit QA (quatre remarques). `ci-local.sh` et les deux tests d'intégration PostgreSQL ont réussi, mais le checkpoint Git a correctement refusé d'intégrer le bundle du cycle invalide.

## Suivi local après le cycle 46 (hors exécution GPU)

Dans la copie locale de RealStackCMS, `index.tsx`, `login.tsx` et `studio.tsx` placent désormais le `<title>` dans le JSX de route et déclarent le titre visible comme en-tête sémantique. `serve-static.mjs` mappe `/login` et `/studio` vers les fichiers exportés `.html` et refuse les traversées de chemin vers les dossiers frères.

Vérifications locales : frontend `npm run typecheck` réussi, `npm test` (**64 tests**) réussi, `npm run build` réussi; sonde HTTP des trois routes (**0 défaut automatique**); suite factory `unittest` (**164 tests**) réussie, avec régressions de routes exportées, traversée et liens symboliques (403), et URL mal formée (400, serveur toujours actif). Ces résultats ne font pas partie du cycle 46 et aucun bundle GPU n'a été intégré. L'audit visuel BrowserOS reste en attente.
