# Reprise de développement — après audit des cycles RTX 5090

> **Priorité active : fiabiliser `ai-hybrid-factory` elle-même.** Le sprint RealStackCMS ci-dessous est en pause tant que la sélection d'hôtes, le bootstrap Ollama/SSH, le contrat QA et l'intégration après un cycle GPU réussi n'ont pas été validés. Voir [`RAPPORT_COMPLET_AI_HYBRID_FACTORY.md`](../RAPPORT_COMPLET_AI_HYBRID_FACTORY.md) pour le transfert complet.

> **Verrou du planner :** traiter les priorités P0/P1 ci-dessous dans l'ordre. Tant que les critères P0 ne sont pas validés, ne sélectionner aucune tâche des sections produit A/B/C et ne modifier aucun fichier du projet cible. Aucun démarrage GPU n'est en cours dans cette conversation; le prochain démarrage autorisé est une RTX 3090 stricte dans la conversation suivante.

- **Superviseur hôte :** `Gemini Hydrogen (High)` (remplace Gemini Neon)
- **GPU dédiée & exécuteur :** prochaine instance `RTX_3090` stricte -> `qwen3-coder:30b` (`OLLAMA_NUM_CTX=8192`, cache `q8_0`, `GPU_WORKERS=3`, réutilisation chaude)
- **Budget** : plafond cumulatif local `14.88 USD`; dépense lue `4.5449 USD`, reste `10.3351 USD`; vérifier ces fichiers à chaque reprise
- **Projet cible :** `RealStackCMS` (`../realstackCMS`)
- **Doctrine :** `03_CULTURE_COPIER_ET_FAIRE_MIEUX.md` (§4 Anti-Akira) + `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` + `docs/14_ux_tdah_zero_friction.md`

<!-- PLANNER-CORE:START -->
## PLAN PRIORITAIRE — FACTORY / RÉSILIENCE VAST (lu par le planner)

**But :** résoudre les causes racines avant tout nouveau sprint produit. Les scores Vast (verified, reliability, débit) sont des indices, pas des garanties de SSH, GitHub Release ou accès au registre du modèle.

1. **P0 — Préflight réseau exact :** sonder depuis SSH authentifié Ollama, l'asset d'installation avec redirections et le manifeste du modèle; enregistrer durée, étape, hôte, HTTP et code avant transfert/workers. **Passé sur l'offre 5090** (`logs/history/cycle_0022.preflight.log`); refaire sur la 3090 sélectionnée.
2. **P0 — Limite murale cohérente :** les cycles précédents ont montré que les workers doivent consommer la limite d'exécution réellement transmise, jamais une valeur venant du `.env` du projet cible. L'échéance absolue et sa marge sont maintenant propagées jusqu'à `gpu_dev_loop.py`; tests locaux passés. La validation réelle sur 3090 reste à faire.
3. **P0 — Diagnostics et réutilisation :** checkpoints Ollama/watchdog toutes les 60 s; préserver le bundle de code et les logs d'un cycle échoué sans intégrer ses sources. Réutiliser l'instance chaude pour éviter reinstall/reload, mais détruire et vérifier l'absence dès le plafond, une panne non récupérable ou la fin de la campagne.
4. **P0 — QA finale obligatoire :** un worker échoué, une QA refusée ou un audit final absent ne peut pas produire un succès publiable. Les corrections QA doivent rester dans leur portée et être réauditées. Les nouveaux garde-fous sont testés localement; validation GPU restante.
5. **P0 — Checkpoint Git conditionnel :** le checkpoint du projet cible est autorisé seulement après code GPU réussi **et** intégration/QA locale réussie. Le nom de cycle est pris avant l'incrément du compteur.
6. **P1 — 3090 :** rester sur l'image Ollama préinstallée si elle passe le préflight; le fallback générique ne doit s'activer qu'après échec SSH/préflight/installation clairement attribué, pas après une QA produit en échec.

**Derniers cycles (2026-12-05) :** cycle 22 sur RTX 5090 (instance `64247626`, offre `50771590`) : préflight SSH/Ollama/modèle passé et modèle opérationnel; fenêtre workers bornée à `644s` après réserve de marge. Échec QA et erreurs de workers, sans panne d'API ni OOM constatés dans les traces conservées. Le superviseur a cependant importé et auto-commité du code non validé; commit produit révoqué par `086ff94`. Cycle chaud partiel suivant : erreurs Write-First/no-op, assertion de normalisation URL incorrecte et QA `CORRECTIONS REQUISES`; arrêt manuel, logs partiels gardés. RTX 5090 détruite et absence vérifiée. Aucune 3090 n'a été lancée.

**Critères de sortie avant reprise produit :** préflight 3090 passé; `ollama ps`/`nvidia-smi` confirment le modèle chargé intégralement sur le GPU sans OOM/offload; au moins 3 sprints réels observés; échéance worker inférieure au budget mural restant; logs Ollama/watchdog archivés; chaque sprint retenu a QA approuvée; échec GPU/QA n'intègre et ne commit rien; réutilisation chaude sans rechargement; budget respecté; absence d'instance confirmée après arrêt.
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
