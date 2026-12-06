# Développement CMS — campagne Vast.ai autorisée, 2026-12-06

> **Autorisation opérateur pour cette campagne :** dépenser au plus 5,00 USD du crédit Vast.ai mesuré à 10,594619 USD au démarrage. Comme le crédit réel est supérieur aux 10 USD estimés, le plafond de dépense implique un solde final minimal d'environ 5,594619 USD ; ne jamais dépenser davantage pour forcer un solde rond de 5 USD. Cette autorisation remplace pour cette campagne le plancher historique de 10 USD; le garde effectif est réglé à 4,994619 USD + 0,60 USD de réserve et le plafond de campagne limite l'ajout à 5,00 USD. Suivre le crédit et les journaux au moins toutes les quatre minutes. Ne créer qu'une instance à la fois; arrêter/détruire l'instance et clôturer dès qu'un de ces seuils est atteint.

> **Dernier cycle historique :** le cycle 46 a échoué (code 124), aucun bundle invalide n'a été intégré. Les corrections locales de `/`, `/login` et `/studio` ont ensuite été vérifiées par typecheck/build/sonde HTTP, mais l'audit BrowserOS interactif reste en attente. Préserver ces changements.

- **Superviseur hôte :** boucle autonome unique, démarrée et surveillée depuis ce poste
- **GPU dédiée & exécuteur :** aucune GPU n'est active. Utiliser le profil `qwen3-coder:30b`, `OLLAMA_NUM_CTX=8192`, `GPU_WORKERS=1` et une seule instance RTX 3090 épinglée.
- **Budget** : plafond de campagne supplémentaire `5 USD`; seuil d'arrêt de crédit `5,594619 USD`, réserve incluse selon le crédit mesuré au démarrage. Le garde vérifie le coût projeté au tarif réel; le superviseur hôte reste responsable du plafond et de l'arrêt.
- **Projet cible :** `RealStackCMS` (`../realstackCMS`)
- **Doctrine :** `03_CULTURE_COPIER_ET_FAIRE_MIEUX.md` (§4 Anti-Akira) + `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` + `../../realstackCMS/docs/14_ux_tdah_zero_friction.md`

<!-- PLANNER-CORE:START -->
## PLAN PRIORITAIRE — FACTORY / RÉSILIENCE VAST (lu par le planner)

**But :** intégrer au CMS les écarts Strapi utiles, selon `realstackCMS/docs/15_audit_fonctionnalites_strapi.md`. Les contrôles d'infrastructure Vast, le plafond de 5 USD et l'arrêt au crédit 5 USD restent sous contrôle du superviseur hôte.

1. **P0 — Workflows configurables (Strapi Review Workflows) :** remplacer les transitions figées de `backend/src/cms/collaboration/workflow.ts` par des règles de workflow persistées et validées, rétrocompatibles avec le flux par défaut. Configurer étapes, rôles source/destination, types de contenu concernés, assigné et étape requise pour publier. Enforce côté backend; auditer les changements et vérifier la cohérence avec Releases.
2. **P1 — Studio workflow :** un écran de configuration clair, assignation d'éditeur et filtres par étape/assigné, avec état vide, chargement, erreur récupérable et feedback accessible.
3. **P1 — Écarts CMS restants :** parcourir l'inventaire Strapi du doc 15; ne retenir que les écarts confirmés dans le code. Évaluer d'abord l'impact des options de champs, la navigation de l'audit, les dossiers DAM, et l'import/export CLI.
4. **Hors périmètre :** ne pas ajouter GraphQL ni une autre base de données; ne pas recopier le code ou les textes de Strapi. Garder `GPU_WORKERS=1`, les contrats REST/OpenAPI et les migrations explicites.

**Derniers cycles et correction locale (2026-12-06) :** les cycles 44 et 45 ont réutilisé la même RTX 3090 et le modèle en cache; préflight, `ci-local.sh` et intégration PostgreSQL (2/2) réussis. Les six défauts `<title>`/`<h1>` ont persisté jusqu'au cycle 46, qui a échoué (code 124) et n'a intégré aucun bundle. Après ce cycle, les routes locales ont été corrigées; typecheck, 64 tests frontend et build statique réussis, puis sonde HTTP sur trois routes avec 0 défaut automatique. Le changement reste local; la QA BrowserOS interactive n'était pas connectée.

**État de campagne :** l'autorisation de 5 USD ci-dessus s'applique à la campagne active. Une RTX 3090 est réutilisée; le superviseur vérifie le crédit et le coût selon le garde configuré et arrête l'instance avant de dépasser le plafond ou le solde d'arrêt. Clôturer après arrêt, restaurer les gardes financiers d'origine et conserver le rapport des cycles.
<!-- PLANNER-CORE:END -->

## Règles impératives

- **Tests protégés :** Ne JAMAIS modifier ni supprimer les fichiers existants dans `backend/tests/`, `harvester/tests/`, `frontend/tests/`. Toujours créer de **nouveaux fichiers** de tests pour les nouveaux comportements.
- **Modularité stricte `<= 100` lignes :** Tout fichier modifié ou créé dans `frontend/src/`, `backend/src/`, `harvester/src/` doit rester `<= 100` lignes (helpers et styles extraits).
- **Zéro secret & Web/RN safe :** Garder `Platform.OS === 'web'` / `typeof window !== 'undefined'` pour toute API DOM.
- **Anti-Akira :** unifier les fonctionnalités opposées (no-code vs JSON, simple vs expert, brouillon vs temps réel) via un point d'entrée unique + boutons segmentés + divulgation 3 strates. Jamais deux menus ou deux CTA primaires concurrents.
- **Preuve :** chaque comportement nouveau est couvert par un test ; chaque écran respecte les 5 états (vide guidé, chargement, partiel, idéal, erreur récupérable).

## Spécifications détaillées par worker

### A. Backend — contrat, diagnostics et couverture

1. **OpenAPI exhaustif (`backend/src/cms/ai/openapi-paths.ts`, `<= 100` lignes) :** ajouter les chemins réels du routeur, vérifiés par grep, avec `get`/`post`/`delete` et réponses : `/api/v1/admin/sites/{siteSlug}/card-templates`, `/components`, `/webhooks`, `/webhooks/{id}/deliveries`, `/dlq`, `/redirects`, `/api/v1/ai/export/{siteSlug}`, `/api/v1/mcp`, `/api/v1/expo/{appSlug}/config`, `/metrics`. Si le fichier dépasse 100 lignes, extraire les familles dans `openapi-paths-admin.ts`, `openapi-paths-cms.ts`, `openapi-paths-platform.ts` et recomposer.
2. **Validation défensive :** vérifier les schémas Zod admin/public sur les routes touchées ; rejeter les slugs/UID invalides, les tableaux vides et les payloads trop grands, sans modifier les tests existants.
3. **Nouveaux tests (fichiers neufs, `<= 100` lignes) :**
   - `backend/tests/cms-ai-helpers.test.ts` : `diffBlueprints` (create/update/delete/unchanged + warnings destructifs) et `planBlueprint` (blueprint valide, relation inconnue, `$ref` inconnu, profondeur → `DEPTH_FALLBACK_TO_CHIP`).
   - `backend/tests/cms-i18n-preview.test.ts` : `findByIdOrSlugWithFallback` (direct, fallback activé, locale non activée, sans resolver) et `assertPreviewAllowed` (token OK, token absent, autorisation session).
   - `backend/tests/cms-bootstrap.test.ts` : `wireEmbeddingIndexer` (provider off vs actif, listeners) et `admin-schemas` (défauts, slug invalide, fieldType inconnu).

### B. Harvester — résilience et observabilité

1. **`harvester/src/core/job-backoff.ts` (`<= 60` lignes) :** `computeBackoffMs(attempt, {baseMs=30_000, maxMs=900_000, jitter, random})`, `classifyHttpStatus(status | null)`, `shouldRetry(status, attempt, maxAttempts)`.
2. **Intégration `webhook-delivery.ts` (`<= 100` lignes, signatures publiques inchangées) :** `retryDelayMs` délègue au helper ; sur réponse non-ok, retry seulement si transitoire ; 4xx permanent → `recordFinalDlq` immédiat ; exception réseau → retry jusqu'à `MAX_WEBHOOK_ATTEMPTS`.
3. **Tests neufs :** `harvester/tests/job-backoff.test.ts` (progression 30/60/120/240/480 s, plafond, jitter borné, classification, bornes) et `harvester/tests/image-size-and-dlq.test.ts` (PNG/GIF/minimal/inconnu + payload DLQ).

### C. Frontend — les 7 ateliers, les briques et la modularisation

1. **`components.tsx` :** remplacer les 3 `TextInput` sans label par `FormField` ; ajouter `ComponentFieldBuilder` (nom technique, libellé, type via `ChoiceRow`, ajout/retrait de champ) ; garder le JSON brut uniquement dans `AdvancedSection` (strate 3) ; `confirmAction` à la suppression ; bouton `Créer le composant` ; `agentProps('create-component', slug)`.
2. **`webhooks.tsx` :** `FormField` pour l'URL ; `MultiChoiceRow` pour les événements (multi-sélection) ; boutons `Tester`, `Livraisons`, `Supprimer` à `>= 44 px` ; `confirmAction` ; bouton `Créer l’automatisation` ; `agentProps('create-webhook', slug)`.
3. **`releases.tsx`, `mobile.tsx`, `team.tsx`, `member-form.tsx`, `forms-tab.tsx` :** `FormField` partout, jargon vulgarisé (`Identifiant du membre`), `confirmAction` sur les suppressions, boutons *Verbe + Objet*, cibles `>= 44 px`, `agentProps`.
4. **Nouvelles briques :** `advanced-section.tsx` (`<= 60` lignes, accordéon strate 2/3), `studio-quick-jump.tsx` (`<= 90` lignes, filtre instantané + navigation), `multi-choice-row.tsx` (`<= 60` lignes), `component-field-builder.tsx` (`<= 90` lignes). Intégrer `StudioQuickJump` dans `plus.tsx` et `start-guide.tsx`.
5. **Modularisation :** `site-templates.ts` (147 → `<= 95`, extraire les presets dans des fichiers dédiés + réexporter), `cms-admin-client.ts` (129 → `<= 95`, extraire SEO/redirects dans `cms-seo-client.ts` + réexporter), `doc-create-bubble.tsx` (126 → `<= 95`, extraire le rendu des champs), `menu-editor.tsx` (105 → `<= 95`, extraire la liste des entrées).
6. **Test neuf :** `frontend/tests/studio-v3-components.test.tsx` : `AdvancedSection` (ouverture/fermeture), `StudioQuickJump` (filtrage + sélection), rétrocompatibilité `SITE_TEMPLATES` et `cmsAdmin` (redirects toujours présents).

### D. Packages — SDK, CLI, Expo SDUI

1. **SDK TypeScript :** ajouter les types et appels manquants (documents, vues, preview, releases, erreurs typées), sans `any`.
2. **CLI `realstack` :** commandes `blueprint diff`, `blueprint pull`, `blueprint push`, `snapshot` avec sortie lisible et code retour fiable.
3. **`expo-sdui` :** fallback pour composants inconnus (a11y, texte brut), tests de rendu et types stricts.

## Inspirations concurrentielles (licences permissives)

| Concurrent | Facette copiée | Comment nous faisons mieux |
| :--- | :--- | :--- |
| **Strapi (MIT)** | Content-Type Builder, RBAC, i18n | Un seul Studio, zéro JSON brut, AI Control Plane MCP natif |
| **Directus (MIT)** | No-code fields, Flows, Insights | Divulgation 3 strates + `StudioQuickJump` + tests déterministes |
| **Sanity (MIT)** | Portable Text, collaboration temps réel, Studio | RAG pgvector + releases atomiques + preview SSE unifiés |
| **Payload (MIT)** | TypeScript-first, access control, live preview | Types partagés OpenAPI + preview gate + RBAC row/field |
| **Contentful (MIT SDK)** | Localisation, workflows, releases | Fallback de locales + releases atomiques + diff/rollback |
| **Storyblok / Builder.io** | Édition visuelle par blocs | `blocks`/`component` typés + click-to-edit + aperçu live |

## Critères de sortie du cycle

- **Code :** respecter le `GPU_WORKERS` configuré; un worker actif doit produire un diff autorisé et validé par les contrôles ciblés.
- **Tests :** exécuter les suites réellement disponibles (`ci-local.sh`, tests ciblés et intégration PostgreSQL); ne déclarer le cycle réussi que si les vérifications requises finissent sans erreur.
- **UX :** 7 ateliers sans placeholder seul, 1 CTA primaire par zone, 3 strates visibles, cibles `>= 44 px`.
- **QA :** vérifier le HTML initial des routes; captures, snapshots et interactions sont en attente tant que le MCP BrowserOS n'est pas connecté.
- **Suite :** continuer un micro-sprint seulement si la marge de temps, le crédit et l'état de l'instance le permettent; sinon préserver les changements validés et clôturer.
