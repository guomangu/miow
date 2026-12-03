# Prochain sprint (30 min)

Cahier des charges du prochain cycle GPU. Rédigé/remplacé automatiquement à chaque cycle à partir de `docs/CYCLE_REPORT.md`, `docs/VISUAL_DEFECTS_REPORT.md` et `docs/IMPROVEMENT_AUDIT.md`.

## Objectifs

1. Définir ou implémenter le périmètre de l'application cible dans `src/`.
2. Écrire les tests unitaires dans `tests/unit/` (exécutés sur GPU avec `.env.mock`).
3. Valider l'intégration réelle dans `tests/integration/` (exécutés sur l'hôte avec `.env`).
4. Lancer le site sur `localhost` et l'essayer avec **BrowserOS neo** (`scripts/localhost_browseros_qa.sh` + `scripts/browseros_visual_probe.js`) pour documenter les défauts visuels manqués dans `docs/VISUAL_DEFECTS_REPORT.md`.
5. Scorer les corrections et améliorations via le protocole *Copier et Faire Mieux* (`python3 scripts/improvement_loop.py --sync --update-sprint`).
