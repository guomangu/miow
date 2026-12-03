# Cycle d'Amélioration Constante : Protocole « Copier et Faire Mieux »

Document vivant opérationnalisant le protocole défini dans [culture_et_protocole_copier_et_faire_mieux.md](../../culture_et_protocole_copier_et_faire_mieux.md) à chaque itération de la boucle `ai-hybrid-factory`.

## Rappel des Règles & Formule de Décision

- **4 Piliers :** Humilité Analytique · Synthèse Sélective (*No Bloat*) · Règle d'Or de l'ADN · Transmutation (« Faire Mieux »).
- **Score de Priorité :**

$$S = \frac{I \times A}{E}$$

  - $I \in [1, 10]$ : Impact utilisateur / correction d'un défaut critique (incluant les défauts visuels détectés sous BrowserOS).
  - $A \in [1, 10]$ : Alignement ADN avec la légèreté et l'architecture du projet (**rejet automatique si $A < 5$**).
  - $E \in [1, 10]$ : Effort technique et coût de maintenance.
- **Garde-fous stricts :** Vérification des licences open source (aucune copie de code `GPL`/`AGPL` dans un projet `MIT`), zéro dépendance superflue, cohérence stylistique.

## 1. Diagnostic de Notre Projet Actuel

* **Identité & Forces à préserver :** Dossier portable `ai-hybrid-factory`, sécurité *Zero-Secret on GPU / Mock-on-GPU, Real-on-Host*, exécution rootless Podman, scripts Bash/Python sans dépendances lourdes.
* **Défauts & Manques critiques identifiés :**
  * Consulter `docs/CYCLE_REPORT.md` (résultats d'intégration réels sur l'hôte).
  * Consulter `docs/VISUAL_DEFECTS_REPORT.md` (défauts visuels et UX manqués, relevés sur `localhost` via BrowserOS neo).

## 2. Synthèse des Meilleures Qualités Concurrentes (Harvesting)

* *(Benchmarking multi-dépôts sur 6 axes : Architecture, Fonctionnalités Clés, DX/Onboarding, Robustesse, Performance, Qualité/Fiabilité — avec vérification systématique de la licence.)*
* *Exemple de format :* **[Concurrent X] (`MIT`) :** [Qualité majeure retenue] -> *Corrige notre défaut : [Lien]*

<!-- AUTO-IMPROVEMENT-SYNC-START -->
## Synthese d'Iteration Continue (Mise a jour : 2026-12-03T09:23:02Z)

- **Etat QA Localhost / BrowserOS :** Non execute
- **Ameliorations retenues :** 0 | **Rejetees (A < 5) :** 0

### Plan d'Amelioration Priorise (« Faire Mieux »)

| Priorite | Amelioration / Correction | Source d'inspiration | Comment nous allons faire mieux | Score ($S$) | Garde-fou |
| :--- | :--- | :--- | :--- | :--- | :--- |
| - | *Aucun candidat ouvert* | - | *Lancer un audit BrowserOS ou renseigner `config/improvement_candidates.json`* | - | - |

### Prochaine Action Immediate

Verifier le rendu localhost avec BrowserOS neo (`scripts/browseros_visual_probe.js`) puis completer le prochain cycle.
<!-- AUTO-IMPROVEMENT-SYNC-END -->
