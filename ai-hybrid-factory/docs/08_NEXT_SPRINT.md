# Sprint massif — Cycle 2 / 3 (Supervision Gemini Hydrogen High)

- **Superviseur hôte :** `Gemini Hydrogen (High)` (remplace Gemini Neon)
- **GPU dédiée & exécuteur :** `RTX_5090` -> `qwen2.5-coder:32b` (`GPU_WORKERS=3`, `OLLAMA_NUM_CTX=32768`, session chaude conservée)
- **Budget temps :** 20 min par cycle, enveloppe 1 h (3 cycles)
- **Projet cible :** `RealStackCMS` (`../realstackCMS`)
- **Doctrine :** `03_CULTURE_COPIER_ET_FAIRE_MIEUX.md` (§4 Anti-Akira) + `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` + `docs/14_ux_tdah_zero_friction.md`

<!-- PLANNER-CORE:START -->
## PLAN MAÎTRE 20 MIN — 4 WORKERS EN PARALLÈLE (lu par le planner)

**But :** surpasser Strapi, Directus, Sanity, Payload et Contentful sur 4 axes : modélisation no-code, édition visuelle, publication collaborative et AI Control Plane. Chaque worker reçoit un objectif massif, modifie de vrais fichiers, garde les tests verts et les fichiers `<= 100` lignes.

- **worker `backend` (scope `backend`)** — Contrat & robustesse : (1) rendre `OPENAPI_SYSTEM_PATHS` exhaustif (`card-templates`, `components`, `webhooks`, `webhooks/{id}/deliveries`, `dlq`, `redirects`, `ai/export/{siteSlug}`, `mcp`, `expo/{appSlug}/config`, `/metrics`) ; (2) valider défensivement les entrées publiques/admin avec Zod sans casser les tests ; (3) créer 3 tests : `cms-ai-helpers.test.ts` (diff/planner blueprint), `cms-i18n-preview.test.ts` (fallback locale + preview gate), `cms-bootstrap.test.ts` (wireEmbeddingIndexer + admin schemas). *Inspiration : Strapi/Directus. Faire mieux : une seule vérité routes ↔ OpenAPI ↔ SDK.*
- **worker `harvester` (scope `harvester`)** — Résilience : (1) `job-backoff.ts` pur (exponentiel borné 30 s→15 min, jitter, `classifyHttpStatus`, `shouldRetry`) ; (2) intégrer dans `webhook-delivery.ts` : 4xx permanent → DLQ immédiate, 408/425/429/5xx/réseau → retry ; (3) tests backoff, `image-size`, `webhook-dlq`. *Inspiration : BullMQ. Faire mieux : zéro retry inutile, DLQ inspectable, métriques.*
- **worker `frontend` (scope `frontend`)** — Studio no-code zéro-friction : transformer les 7 ateliers `components`, `webhooks`, `releases`, `mobile`, `team`, `member-form`, `forms-tab` : `FormField` avec label permanent, `MultiChoiceRow` (puces), `ComponentFieldBuilder` (champs visuels + JSON en strate 3 via `AdvancedSection`), `StudioQuickJump` (filtre ateliers/fiches), `confirmAction`, boutons *Verbe + Objet*, cibles `>= 44 px`, `agentProps`/`emitAgentEvent` ; modulariser `site-templates.ts`, `cms-admin-client.ts`, `doc-create-bubble.tsx`, `menu-editor.tsx` ; ajouter `frontend/tests/studio-v3-components.test.tsx`. *Inspiration : Directus/Sanity/Payload. Faire mieux : un seul modèle `Entités → Vues → Cartes → Pages` + 3 strates, zéro JSON brut en strate 1.*
- **worker `packages` (scope `packages`)** — SDK & CLI : (1) SDK TypeScript typé depuis OpenAPI (documents, views, preview, releases, erreurs) ; (2) CLI `realstack` (`blueprint diff`, `pull`, `push`, `snapshot`) ; (3) `expo-sdui` : fallback composants inconnus + a11y + types. *Inspiration : Contentful/Sanity SDK. Faire mieux : zéro `any`, typage généré, mode hors-ligne.*

**Critères d'acceptation globaux :** `npm run typecheck`, `npm run test`, `npm run lint`, `npm run test:cli`, `npm run test:sdui` verts ; aucun test existant modifié ; aucun fichier applicatif `> 100` lignes ; zéro secret ; documentation 09/10 mise à jour. **Ce sprint est massif : ne pas s'arrêter au premier fichier.**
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

- **Code :** 4 workers ont produit des changements réels (pas seulement des plans) ; chaque fichier `<= 100` lignes.
- **Tests :** suites backend, harvester, frontend, CLI, SDUI vertes ; tests existants intacts.
- **UX :** 7 ateliers sans placeholder seul, 1 CTA primaire par zone, 3 strates visibles, cibles `>= 44 px`.
- **Docs :** `09_CYCLE_REPORT.md` et `10_VISUAL_DEFECTS_REPORT.md` mis à jour avec les preuves.
- **Suite :** si le cycle se termine tôt, le planner enchaîne un micro-sprint de la priorité `S` suivante (`done: false`).
