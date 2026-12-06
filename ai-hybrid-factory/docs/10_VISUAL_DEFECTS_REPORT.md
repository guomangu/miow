# Chapitre 10 — Rapport des Défauts Visuels & QA BrowserOS (Localhost)

> **Chapitre 10 sur 10** · [← Chapitre 9](./09_CYCLE_REPORT.md) · [Référentiel UX/UI Chapitre 4](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md) · [Message Initial IA](./00_MESSAGE_INITIAL_IA.md)

Document vivant recensant les essais interactifs du frontend Expo Web (`scripts/serve-static.mjs` / `./start.sh`) sur `localhost` avec **BrowserOS neo**.

<!-- AUTO-LOCALHOST-QA-START -->
## Etat Localhost & Sonde Automatique (2026-12-06T14:58:17Z)

- **URL cible :** `http://localhost:8081`
- **Disponibilite localhost :** Pret (HTTP 200)
- **Routes testees :** `/`, `/login`, `/studio`
- **Viewports BrowserOS cibles :** `1440x900`, `390x844`
- **Defauts automatiques detectes :** 0

| Route | Statut HTTP | Temps (ms) | Assets verifies | Defauts detectes |
| :--- | :--- | :--- | :--- | :--- |
| `/` | 200 | 5 | 4 | 0 |
| `/login` | 200 | 6 | 4 | 0 |
| `/studio` | 200 | 7 | 4 | 0 |
<!-- AUTO-LOCALHOST-QA-END -->

## Portée de la dernière preuve

Après le cycle 46, le frontend local de RealStackCMS a reçu les titres dans le JSX des composants de route et des titres accessibles rendus comme `<h1>`. `npm run build` a exporté le site; `scripts/serve-static.mjs` a servi les fichiers statiques de chaque route, puis `visual_qa_probe.py` a vérifié `/`, `/login` et `/studio` en HTTP 200 avec **0 défaut automatique** (`2026-12-06T01:43:01Z`). Cette preuve concerne la copie locale; les changements ne sont pas intégrés à un bundle GPU. Les six absences observées au cycle 45 sont corrigées dans cette copie.

La sonde mesure le HTML initial, pas le rendu visuel ni les interactions. Aucun MCP BrowserOS interactif n'était disponible : captures, snapshots et actions desktop/mobile restent en attente. Le cycle 46 demeure un échec historique (code 124) sans bundle intégré.

Le message « manifeste BrowserOS prêt » de `localhost_browseros_qa.sh` ne prouve pas qu'une session navigateur a eu lieu. Aucun MCP BrowserOS interactif n'était disponible dans cette session : aucune capture, aucun snapshot ni action desktop/mobile n'a été exécuté. Garder l'audit interactif **en attente** jusqu'à l'apparition de ces artefacts.

Pour toute future modification de métadonnées ou de hiérarchie, contrôler le HTML servi au premier chargement, pas seulement le typecheck ni l'approbation du QA auditor. Confirmer ensuite la visibilité et les interactions avec BrowserOS lorsque le MCP sera disponible.

## Audit Visuel & Interactif BrowserOS neo (Desktop & Mobile)

| ID | Route / Composant | Viewport | Severite | Defaut visuel manque | Preuve (Snapshot / Screenshot) | Correction proposee | Statut |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| *A completer* | `/` | `1440x900` / `390x844` | - | *Lancer BrowserOS neo sur localhost pour relever les ecarts visuels et UX TDAH-Friendly* | - | - | En attente |

## Grille d'Acceptation UX TDAH-Friendly & Cohérence Anti-Akira ([Chapitre 4 §8.2](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md))

| # | Test UX / UI obligatoire | Critère mesurable (Sonde / BrowserOS / Relecteur) |
| :-: | :--- | :--- |
| 1 | **Test des 5 secondes** | `<h1>` clair, **1 seul bouton primaire** par zone, aucun libellé générique (`OK`, `Valider`, `Soumettre`). |
| 2 | **Groupement Fractal (3 niveaux)** | Super-groupes -> Cartes délimitées -> `3 à 5` contrôles max (aucun mur `> 8` champs non groupés). |
| 3 | **Mémoire Zéro (Loi de Miller)** | Sélection/autocomplétion privilégiée ; **labels permanents** (aucun champ reposant uniquement sur `placeholder`). |
| 4 | **Vulgarisation & UX Writing** | Zéro jargon technique bloquant en Strate 1 ; boutons formulés en **Verbe + Objet**. |
| 5 | **Chronologie & Navigation Boussole** | Flux `Structure -> Logique -> Design \| Contenu -> Publier`, **$\le 5$ entrées principales**, icône + libellé texte visible. |
| 6 | **Interactions Zéro-Code** | Filtres/vues/règles en briques visuelles *Type-Safe* + pastilles dynamiques + aperçu en direct. |
| 7 | **Feedback Immédiat ($< 400\text{ ms}$)** | État optimiste/skeleton + `factory:action-status` émis + cibles cliquables $\ge 44\times 44\text{ px}$ (Loi de Fitts). |
| 8 | **Sécurité & Réversibilité** | Auto-sauvegarde brouillon, `Annuler / Rétablir` visible, analyse d'impact avant suppression. |
| 9 | **5 États complets (dont État Vide & Erreur)** | État vide guidé (bouton + exemple), chargement squelette, partiel, idéal, erreur bienveillante sans effacer la saisie. |
| 10 | **Cohérence Anti-Akira & Confort WCAG/COGA** | Deux fonctionnalités opposées unifiées via sélecteur/Strate 2–3 ; contraste $\ge 4.5:1$ sans halo noir/blanc pur, `prefers-reduced-motion`. |

## Boucle fermée QA → Planner (2026-12-05)

La sonde produit désormais `logs/qa_defects_latest.json` au format normé :

```json
{
  "cycle": "cycle_10",
  "smoke_passed": true,
  "defects": [
    {
      "id": "UX-TDAH-03",
      "severity": "P1",
      "route": "/studio",
      "viewport": "mobile",
      "target_workspace": "frontend",
      "suspected_files": ["frontend/src/cms/studio/login-form.tsx"],
      "description": "2 champ(s) sans label permanent",
      "suggested_fix": "Ajouter un <label> permanent au-dessus de chaque champ"
    }
  ]
}
```

`gpu_planner.py` lit ce fichier au début de chaque sprint et place les défauts `P0`/`P1` en tête de file, avec `allowed_paths` pré-rempli depuis `suspected_files` (+ `frontend/tests/**` ou `backend/tests/**`). Un test unitaire (`QaDefectReinjectionTests`) verrouille ce contrat.
