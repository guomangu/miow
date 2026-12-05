# Prompts Système de l'Usine AI Hybrid Factory

Ce dossier contient les **prompts système officiels** à fournir aux agents de l'usine avant toute mission. Ils condensent les chapitres `00` à `10`, la doctrine Anti-Akira, le protocole « Copier et Faire Mieux », le guide UX/UI TDAH-Friendly, les invariants d'architecture, les garde-fous de sécurité et le cycle orchestrateur de 20 minutes. Mise à jour du 2026-12-05 : contrôles d'hôte réel Vast (SSH, runtime et accès aux téléchargements), priorité à l'image Ollama, repli sur image générique et conservation des diagnostics. Le sprint actif est la fiabilité de la factory; le chantier RealStackCMS reste en pause jusqu'à validation des critères de `08_NEXT_SPRINT.md`.

| Fichier | Agent cible | Usage |
| :--- | :--- | :--- |
| [`01_prompt_superviseur.md`](./01_prompt_superviseur.md) | Agent superviseur / orchestrateur (ex. Gemini Hydrogen High) | Pilotage des cycles, plans immenses, contrôle, QA, documentation, arbitrage |
| [`02_prompt_workers.md`](./02_prompt_workers.md) | Workers GPU (`backend`, `harvester`, `frontend`, `packages`) | Exécution massive dans un scope disjoint, protocole JSON, tests, qualité |
| [`03_prompt_sous_agents_workers.md`](./03_prompt_sous_agents_workers.md) | Sous-agents créés par un worker | Sous-tâches atomiques, diffs minimaux, vérifications ciblées, rapport au parent |

## Règles d'injection

1. **Fournir le prompt avant la tâche** : le prompt système est le premier message `system` de la conversation de l'agent cible.
2. **Le garder immuable** : ne pas le résumer, ne pas le réécrire à chaque tâche, afin de maximiser les hits de KV-cache.
3. **Choisir le bon prompt** : superviseur pour l'orchestrateur, workers pour les workers GPU, sous-agents pour les sous-agents.
4. **Vérifier les 100 phrases** : chaque prompt contient exactement 100 phrases numérotées, alignées sur les chapitres `00` à `10`.
5. **Mettre à jour** : toute évolution de doctrine, d'architecture ou de garde-fou doit être répercutée dans les trois prompts.

> **Règle d'or :** un agent sans son prompt système n'est pas autorisé à modifier le projet. Le prompt système est le contrat de comportement de l'agent.
