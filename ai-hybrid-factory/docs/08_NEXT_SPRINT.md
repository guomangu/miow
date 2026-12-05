# Sprint massif — Cycle 2 / 3 (Supervision Gemini Hydrogen High)

> **Priorité active au 2026-12-05 : fiabiliser `ai-hybrid-factory` elle-même.** Le sprint RealStackCMS ci-dessous est historique et en pause tant que la sélection d'hôtes, le bootstrap Ollama/SSH et le diagnostic réseau ne sont pas validés en conditions réelles. Le prochain agent doit suivre exclusivement le noyau prioritaire ci-dessous.

> **Verrou du planner :** traiter les priorités P0/P1 ci-dessous dans l'ordre. Tant que les critères P0 ne sont pas validés, ne sélectionner aucune tâche des sections produit A/B/C et ne modifier aucun fichier du projet cible. Un cycle de validation Vast ne vaut pas autorisation de reprendre le sprint RealStackCMS.

- **Superviseur hôte :** `Gemini Hydrogen (High)` (remplace Gemini Neon)
- **GPU dédiée & exécuteur :** `RTX_5090` -> `qwen3-coder:30b` (`GPU_WORKERS=3`, `OLLAMA_NUM_CTX=32768`, session chaude conservée)
- **Budget temps :** 20 min par cycle, enveloppe 1 h (3 cycles)
- **Projet cible :** `RealStackCMS` (`../realstackCMS`)
- **Doctrine :** `03_CULTURE_COPIER_ET_FAIRE_MIEUX.md` (§4 Anti-Akira) + `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` + `docs/14_ux_tdah_zero_friction.md`

<!-- PLANNER-CORE:START -->
## PLAN PRIORITAIRE — FACTORY / RÉSILIENCE VAST (lu par le planner)

**But :** résoudre les causes racines avant tout nouveau sprint produit. Les scores Vast (verified, reliability, débit) sont des indices, pas des garanties de SSH, GitHub Release ou accès au registre du modèle.

1. **P0 — Préflight réseau exact :** sonder depuis l'instance SSH authentifié, l'installateur Ollama, l'asset courant `ollama.com/download` avec redirection comprise, et le manifeste du modèle dans le registre Ollama. Enregistrer durée, étape, hôte, statut HTTP et code de sortie avant le transfert massif ou les workers. **Implémenté et passé lors du cycle Vast du 2026-12-05** (`logs/vast_preflight_last.log`).
2. **P0 — Image préinstallée :** l'image `docker.io/ollama/ollama:latest` a passé SSH, `ollama --version`, accès au manifeste et sonde réelle d'inférence ; l'API s'est toutefois arrêtée au sprint 4. Le code bascule maintenant vers l'image générique après panne explicite de runtime Ollama et mémorise ce choix ; son acceptation GPU reste à refaire.
3. **P0 — Repli fiable :** bascule d'image, blacklist d'offre et sélection d'une nouvelle offre sont testées avec Vast simulé ; l'image générique avec installation Ollama et sa stabilité après plusieurs sprints ne sont pas validées sur GPU.
4. **P1 — Contrats de rapports :** les tests couvrent les codes 124, 143/137, 255, réseau GitHub, APT et téléchargement Ollama. Les commandes locales bruyantes sont archivées dans `logs/history/cycle_NNNN.integration.log` et gardées hors du résumé de cycle.
5. **P1 — Acceptation locale et réelle :** `scripts/vast_supervisor.sh --dry-run` affiche le plan sans appel API ni location ; les tests unitaires vérifient les filtres et replis. Le seul cycle Vast borné a échoué à l'API Ollama et a été détruit proprement. Une nouvelle validation réelle nécessite un nouvel accord de dépense ; ne reprendre RealStackCMS qu'après succès des P0.

**Dernière validation bornée (2026-12-05) :** l'offre RTX 5090 à 0,65 $/h a passé SSH, préflight réseau, `ollama --version`, téléchargement de `qwen3-coder:30b` et sonde d'inférence. Les workers ont démarré ; le cycle s'est arrêté à la limite de 20 min lorsque l'API Ollama a refusé la connexion au sprint 4. Le coût ajouté est de 0,2608 USD, l'instance a été détruite et aucune instance ne reste active. Le code local laisse désormais jusqu'à 30 s au watchdog pour rétablir l'API (non revalidé sur GPU). La stabilité prolongée et le repli générique restent à valider avant de reprendre RealStackCMS.

**Critères :** diagnostic lisible en cas d'échec, temporisation bornée à chaque étape, cause et instance conservées dans le rapport, offre fautive écartée, et aucune instance laissée active après le test.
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
