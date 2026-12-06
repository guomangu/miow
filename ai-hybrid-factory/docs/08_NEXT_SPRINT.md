# Reprise de développement — cycles RTX 3090, 2026-12-06

> **Priorité active : fiabiliser `ai-hybrid-factory` sans gaspiller la session GPU chaude.** Le préflight, le cache Ollama, les limites de durée et le checkpoint sans intégration non validée ont été observés sur la même RTX 3090. Les cycles 38 à 40 ont obtenu des merges et audits QA approuvés, mais la vérification globale finale a renvoyé un code d'échec. Le journal de fin de session transmet maintenant son diagnostic; le superviseur hôte doit traiter cette preuve directement.

> **Verrou du planner :** ne crée aucune tâche RealStackCMS pour modifier `gpu_dev_loop.py`, `vast_supervisor.sh`, un préflight Vast/Ollama, le budget hôte ou la durée des workers. Ces changements appartiennent au superviseur hôte, pas aux workers `backend`, `harvester` ou `frontend`. Les workers GPU restent limités aux tâches produit A/B/C et à leurs chemins autorisés.

- **Superviseur hôte :** boucle autonome unique, démarrée et surveillée depuis ce poste
- **GPU dédiée & exécuteur :** conserver l'instance RTX 3090 épinglée et chaude; `qwen3-coder:30b`, `OLLAMA_NUM_CTX=8192`, `GPU_WORKERS=1`; ne pas remplacer l'instance ni retélécharger le modèle
- **Budget** : plafond de campagne supplémentaire `3 USD`; garder le crédit Vast au-dessus de `10 USD`. Le garde réserve `0.60 USD` et le coût projeté des 10 prochaines minutes au tarif réel, puis vérifie le compte chaque minute.
- **Projet cible :** `RealStackCMS` (`../realstackCMS`)
- **Doctrine :** `03_CULTURE_COPIER_ET_FAIRE_MIEUX.md` (§4 Anti-Akira) + `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` + `docs/14_ux_tdah_zero_friction.md`

<!-- PLANNER-CORE:START -->
## PLAN PRIORITAIRE — FACTORY / RÉSILIENCE VAST (lu par le planner)

**But :** garder les preuves d'exploitation à jour, corriger la vérification finale avec ses nouveaux diagnostics, puis laisser les workers avancer sur des objectifs RealStackCMS valides. Les scores Vast (verified, reliability, débit) sont des indices, pas des garanties de SSH, GitHub Release ou accès au registre du modèle.

1. **P0 — Préflight exact : validé sur la 3090 chaude.** SSH, Ollama, asset d'installation avec redirections et manifeste du modèle passent à chaque cycle; preuve dans `logs/history/cycle_0040.preflight.log` et `cycle_0041.preflight.log`. Le modèle reste en cache.
2. **P0 — Limite murale : validée.** Le journal distant affiche `360s` configurées, `90s` de marge et `270s` disponibles pour les workers; les tests locaux couvrent le deadline absolu et ignorent le `.env` du projet cible.
3. **P0 — Diagnostics finaux : en observation.** Les cycles 38 à 40 ont fusionné des sprints et obtenu `QA Auditor: approved=True`, puis échoué en vérification globale finale. Le résultat renvoie désormais la sortie d'échec au journal; au prochain échec, corriger la première commande/assertion observée.
4. **P0 — QA et checkpoint : validés.** Un worker échoué ou une vérification finale KO n'intègre pas son bundle dans RealStackCMS. Les sprints acceptés sont vérifiés avant publication; le projet cible reste propre tant que le cycle GPU complet n'est pas valide.
5. **P1 — Réutilisation/budget : validés en continu.** Conserver la même instance et son cache Ollama. Refuser un nouveau cycle avant le seuil de crédit; ne pas relancer une autre instance pour contourner ce garde.
6. **P1 — Portée des workers :** les tâches Vast, préflight, `gpu_dev_loop.py` ou budget hôte sont exécutées par le superviseur de la factory; elles ne doivent pas être réécrites comme objectifs pour le code produit.

**Derniers cycles (2026-12-06) :** la même RTX 3090 et le modèle chaud ont été réutilisés; préflight réussi. Cycle 39 : échec worker retryable, QA des sprints validée; intégration locale a passé le typecheck et les tests PostgreSQL (2/2). Cycle 40 : deux sprints QA approuvés et intégration locale verte; vérification globale GPU finale non validée, donc aucun code n'a été intégré à RealStackCMS. Cycle 41 poursuit sur la même instance; le seuil financier reste surveillé.

**Critères de cycle publiable :** préflight 3090 passé; délais workers bornés par l'échéance; chaque sprint retenu a QA approuvée; la vérification globale finale passe; l'intégration locale passe; échec GPU/QA n'intègre ni ne commit rien; instance chaude réutilisée; budget respecté. Après l'arrêt demandé par l'humain, confirmer l'absence de l'instance.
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
