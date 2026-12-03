# Rapport des Défauts Visuels & QA BrowserOS (Localhost)

Document vivant recensant les essais interactifs des sites développés sur `localhost` avec **BrowserOS neo**, les défauts visuels manqués lors des tests unitaires, et les corrections/améliorations à documenter puis injecter dans le prochain sprint.

## Protocole d'Essai BrowserOS neo (Localhost)

1. Démarrer l'application localement (`scripts/localhost_browseros_qa.sh` ou `podman-compose --env-file .env up -d --build`).
2. Initialiser la session BrowserOS neo via `browseros-neo:name_session` (`category: "testing-and-qa"`).
3. Exécuter `scripts/browseros_visual_probe.js` via `browseros-neo:run` pour ouvrir les routes sur `LOCALHOST_URL`, inspecter le DOM/layout (`scrollWidth > innerWidth`, images cassées, textes tronqués, marqueurs `{{...}}`/`undefined`, éléments interactifs de taille nulle ou sans label), et capturer les screenshots desktop (`1440x900`) et mobile (`390x844`).
4. Tester manuellement les parcours clés avec `snapshot` -> `act` (`click`, `fill`, `select`) -> vérification visuelle des états vide, chargement, erreur et responsive.
5. Consigner tout défaut visuel manqué dans le tableau ci-dessous puis exécuter `python3 scripts/improvement_loop.py --sync --update-sprint`.

<!-- AUTO-LOCALHOST-QA-START -->
## État Localhost & Sonde Automatique

- **URL cible :** `http://localhost:8080`
- **Disponibilité localhost :** En attente du premier lancement (`scripts/localhost_browseros_qa.sh`)
- **Routes configurées :** `/`
- **Viewports BrowserOS cibles :** `1440x900`, `390x844`
<!-- AUTO-LOCALHOST-QA-END -->

## Audit Visuel & Interactif BrowserOS neo (Desktop & Mobile)

| ID | Route / Composant | Viewport | Sévérité | Défaut visuel manqué | Preuve (Snapshot / Screenshot) | Correction / Amélioration proposée | Statut |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| *À compléter* | `/` | `1440x900` / `390x844` | - | *Lancer BrowserOS neo sur localhost pour relever les écarts visuels* | - | - | En attente |
