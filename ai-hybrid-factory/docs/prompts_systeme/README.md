# Prompts Système de l'Usine AI Hybrid Factory

Ce dossier contient les **prompts système officiels** à fournir aux agents avant toute mission. Au démarrage, l'agent superviseur lit intégralement `01_prompt_superviseur.md` pour intégrer rapidement l'initialisation, l'orchestration et les vérifications concrètes; il lit ensuite tous les fichiers de `docs/`, y compris les autres prompts et `openapi.json`, puis vérifie leur cohérence avec `.env` et le dépôt. Les cycles suivent `CYCLE_DURATION_MIN` (10 minutes dans la configuration RealStackCMS observée), avec une RTX 3090 et un worker à la fois. Mise à jour du 2026-12-06 : cycles 44–45 ont réutilisé l'instance chaude; le cycle 46 a échoué (code 124) sans intégrer son bundle et la garde de crédit a détruit l'instance. Depuis, les six défauts HTML de titre/hiérarchie passent la sonde dans la copie locale après un build statique; ces changements n'ont pas été intégrés au GPU. L'audit BrowserOS interactif reste en attente.

| Fichier | Agent cible | Usage |
| :--- | :--- | :--- |
| [`01_prompt_superviseur.md`](./01_prompt_superviseur.md) | Agent superviseur / orchestrateur configuré | Pilotage des cycles, objectifs mesurables, contrôle, QA, documentation, arbitrage |
| [`02_prompt_workers.md`](./02_prompt_workers.md) | Workers GPU (`backend`, `harvester`, `frontend`, `packages`) | Tâches bornées dans un scope attribué, protocole JSON, tests, qualité |
| [`03_prompt_sous_agents_workers.md`](./03_prompt_sous_agents_workers.md) | Sous-agents créés par un worker | Sous-tâches atomiques, diffs minimaux, vérifications ciblées, rapport au parent |

## Règles d'injection

1. **Fournir le prompt avant la tâche** : le prompt système est le premier message `system` de la conversation de l'agent cible.
2. **Le garder immuable** : ne pas le résumer, ne pas le réécrire à chaque tâche, afin de maximiser les hits de KV-cache.
3. **Choisir le bon prompt** : superviseur pour l'orchestrateur, workers pour les workers GPU, sous-agents pour les sous-agents.
4. **Vérifier les 100 phrases** : chaque prompt contient exactement 100 phrases numérotées, alignées sur les chapitres `00` à `10`.
5. **Mettre à jour** : toute évolution de doctrine, d'architecture ou de garde-fou doit être répercutée dans les trois prompts.

> **Règle d'or :** un agent sans son prompt système n'est pas autorisé à modifier le projet. Le prompt système est le contrat de comportement de l'agent.
