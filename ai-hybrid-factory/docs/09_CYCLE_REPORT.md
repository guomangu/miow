# Rapport du cycle 20 — 2026-12-05

## Résultat Vast.ai

- Offre : `63286271` — RTX 5090 à environ 0,65 USD/h.
- Instance : `64214620`, connectée par SSH puis détruite à la fin du cycle.
- Préflight : SSH authentifié, binaire Ollama et manifeste `qwen3-coder:30b` validés ; téléchargement et sonde réelle d’inférence réussis.
- Échec : au sprint 4, l’API Ollama a refusé la connexion. Le worker a terminé sur le code 143 à l’expiration de l’enveloppe totale de 20 minutes.
- Coût ajouté : `0,2608 USD`. Budget cumulé : `3,8531 USD` sur `8,64 USD` autorisés.
- Contrôle après arrêt : Vast.ai signale `0` instance active. Le dépôt RealStackCMS est revenu à son état propre initial ; aucune modification produit du cycle n’est retenue.

## Vérifications locales

- `ci-local.sh` : OK.
- Tests d’intégration Node/TypeScript : OK.
- QA localhost avec BrowserOS : OK.
- Résultat global : échec, causé par la perte de l’API Ollama en cours de cycle.

## Journaux

- Préflight : [`logs/vast_preflight_last.log`](../logs/vast_preflight_last.log).
- Session GPU : [`logs/gpu_task_session.log`](../logs/gpu_task_session.log).
- Rapport intégral produit pendant le cycle : [`logs/history/cycle_0020.md`](../logs/history/cycle_0020.md).
- Le code de supervision conserve désormais les traces Vast, préflight, worker, diagnostics Ollama et sorties d’intégration séparément pour les cycles suivants.
