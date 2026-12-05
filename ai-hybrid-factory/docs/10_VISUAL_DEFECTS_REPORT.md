# Chapitre 10 — Rapport des Défauts Visuels & QA BrowserOS (Localhost)

> **Chapitre 10 sur 10** · [← Chapitre 9](./09_CYCLE_REPORT.md) · [Référentiel UX/UI Chapitre 4](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md) · [Message Initial IA](./00_MESSAGE_INITIAL_IA.md)

Document vivant recensant les essais interactifs du frontend Expo Web (`scripts/serve-static.mjs` / `./start.sh`) sur `localhost` avec **BrowserOS neo**.

<!-- AUTO-LOCALHOST-QA-START -->
## Etat Localhost & Sonde Automatique (2026-12-05T03:27:21Z)

- **URL cible :** `http://localhost:8081`
- **Disponibilite localhost :** Pret (HTTP 200)
- **Routes testees :** `/`, `/login`, `/studio`
- **Viewports BrowserOS cibles :** `1440x900`, `390x844`
- **Defauts automatiques detectes :** 7

| Route | Statut HTTP | Temps (ms) | Assets verifies | Defauts detectes |
| :--- | :--- | :--- | :--- | :--- |
| `/` | 200 | 3 | 4 | 2 |
| `/login` | 200 | 4 | 4 | 3 |
| `/studio` | 200 | 3 | 4 | 2 |

### Defauts detectes par la sonde localhost

| ID | Route | Categorie | Severite | Detail |
| :--- | :--- | :--- | :--- | :--- |
| AUTO-01 | `/` | `meta-title` | medium | Balise <title> absente ou vide |
| AUTO-02 | `/` | `hierarchy` | low | Aucun titre principal <h1> detecte |
| AUTO-03 | `/login` | `meta-title` | medium | Balise <title> absente ou vide |
| AUTO-04 | `/login` | `hierarchy` | low | Aucun titre principal <h1> detecte |
| AUTO-05 | `/login` | `ux-memory-label` | medium | 2 champ(s) reposant uniquement sur placeholder sans <label> permanent |
| AUTO-06 | `/studio` | `meta-title` | medium | Balise <title> absente ou vide |
| AUTO-07 | `/studio` | `hierarchy` | low | Aucun titre principal <h1> detecte |
<!-- AUTO-LOCALHOST-QA-END -->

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
