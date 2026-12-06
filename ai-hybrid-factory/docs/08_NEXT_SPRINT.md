# Reprise de développement — cycles RTX 3090, 2026-12-06

> **État de campagne : arrêt financier après le cycle 46.** Le code 124, le typecheck frontend échoué et l'audit QA refusé ont rendu le cycle invalide; aucun bundle du cycle n'a été intégré. Après le rapport, une correction locale RealStackCMS a supprimé les défauts HTML de titre/hiérarchie sur `/`, `/login` et `/studio`, et le serveur statique sert maintenant correctement les routes exportées. Cette correction n'a pas été intégrée au GPU; l'audit BrowserOS reste en attente.

> **Verrou de reprise :** ne reloue pas d'instance pour contourner la garde ou remplacer l'instance détruite. Une reprise GPU exige un crédit qui satisfait à nouveau le plancher, la réserve et le coût complet du cycle, ainsi qu'une autorisation applicable. Conserve `GPU_WORKERS=1`, le modèle configuré, la correction locale et l'audit BrowserOS ouvert.

- **Superviseur hôte :** boucle autonome unique, démarrée et surveillée depuis ce poste
- **GPU dédiée & exécuteur :** dernière instance RTX 3090 détruite par la garde financière; aucune GPU n'est active. Si une reprise ultérieure est autorisée et franchit la garde, relire le profil `qwen3-coder:30b`, `OLLAMA_NUM_CTX=8192`, `GPU_WORKERS=1` et n'utiliser qu'une instance épinglée confirmée active.
- **Budget** : plafond de campagne supplémentaire `3 USD`; garder le crédit Vast au-dessus de `10 USD`. Le garde réserve `0.60 USD` et le coût projeté des 10 prochaines minutes au tarif réel, puis vérifie le compte chaque minute.
- **Projet cible :** `RealStackCMS` (`../realstackCMS`)
- **Doctrine :** `03_CULTURE_COPIER_ET_FAIRE_MIEUX.md` (§4 Anti-Akira) + `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` + `../../realstackCMS/docs/14_ux_tdah_zero_friction.md`

<!-- PLANNER-CORE:START -->
## PLAN PRIORITAIRE — FACTORY / RÉSILIENCE VAST (lu par le planner)

**But :** faire avancer les objectifs RealStackCMS valides. Les contrôles d'infrastructure de la factory sont gérés par le superviseur hôte. Les scores Vast (verified, reliability, débit) sont des indices, pas des garanties de SSH, GitHub Release ou accès au registre du modèle.

1. **P0 — Préflight exact : validé sur la 3090 chaude.** SSH, Ollama, asset d'installation avec redirections et manifeste du modèle passent à chaque cycle; preuve dans `logs/history/cycle_0040.preflight.log` et `cycle_0041.preflight.log`. Le modèle reste en cache.
2. **P0 — Limite murale : validée.** Le journal distant affiche `360s` configurées, `90s` de marge et `270s` disponibles pour les workers; les tests locaux couvrent le deadline absolu et ignorent le `.env` du projet cible.
3. **P0 — Diagnostics et échéance finale : validés.** Après des sprints fusionnés, la session arrête la planification à l'échéance, exécute la vérification globale finale et journalise son résultat. Cycle 42 a montré l'appel planner dépasser la fenêtre avant le worker 3 ; le garde post-plan a empêché le démarrage du sprint 4 au cycle 43. Les tests de régression et la vérification GPU sont passés.
4. **P0 — QA et checkpoint : garde confirmée au cycle 46.** Les patchs en erreur, sans diff ou refusés par audit n'ont pas été intégrés; le rapport reste globalement en échec même si `ci-local.sh` passe.
5. **P1 — Réutilisation/budget : validés en continu.** Conserver la même instance et son cache Ollama. Refuser un nouveau cycle avant le seuil de crédit; ne pas relancer une autre instance pour contourner ce garde.
6. **P1 — Portée des workers : validée localement.** Le prompt planner exclut les tâches Vast, préflight, `gpu_dev_loop.py`, `vast_supervisor.sh` et budget hôte ; le filtre déterministe écarte aussi ces objectifs et reprend un plan produit.

**Derniers cycles et correction locale (2026-12-06) :** les cycles 44 et 45 ont réutilisé la même RTX 3090 et le modèle en cache; préflight, `ci-local.sh` et intégration PostgreSQL (2/2) réussis. Les six défauts `<title>`/`<h1>` ont persisté jusqu'au cycle 46, qui a échoué (code 124) et n'a intégré aucun bundle. Après ce cycle, les routes locales ont été corrigées; typecheck, 64 tests frontend et build statique réussis, puis sonde HTTP sur trois routes avec 0 défaut automatique. Le changement reste local; la QA BrowserOS interactive n'était pas connectée.

**Critères de reprise :** le dernier contrôle a trouvé le crédit sous le seuil complet du vérificateur, aucune instance active et `.ACCOUNT_BUDGET_STOP` présent. Garder l'arrêt; ne pas relouer une autre instance tant que le crédit ne satisfait pas le coût complet, le plancher et la réserve, que le plafond de campagne ne laisse pas de marge, et qu'une autorisation applicable n'est pas confirmée. Après levée des gardes, exiger un préflight réussi, le rapatriement et la revue de la correction locale, l'audit BrowserOS, les tests locaux et le contrôle HTML de `/`, `/login` et `/studio`.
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
