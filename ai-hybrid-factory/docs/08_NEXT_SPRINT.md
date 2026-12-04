# Prochain sprint massif — Cycle 2 / 3 (Supervision Gemini Hydrogen High)

- **Superviseur hôte :** `Gemini Hydrogen (High)` (remplace Gemini Neon)
- **GPU dédiée & exécuteur :** `RTX_5090` -> `qwen2.5-coder:32b` (`GPU_WORKERS=3`, `OLLAMA_NUM_CTX=32768`, session chaude conservée pour Cycle 3)
- **Budget temps :** Cycle 2 sur 3 (`20 min` ; enveloppe totale `1 h`)
- **Projet cible :** `RealStackCMS` (`../realstackCMS`)
- **Doctrine obligatoire :** `03_CULTURE_COPIER_ET_FAIRE_MIEUX.md` (§4 Anti-Akira) + `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` + `docs/14_ux_tdah_zero_friction.md`

## Règles impératives

- **Tests protégés :** Ne JAMAIS modifier ni supprimer les fichiers existants dans `backend/tests/`, `harvester/tests/`, `frontend/tests/`. Toujours créer de **nouveaux fichiers** de tests pour les nouveaux comportements.
- **Modularité stricte `<= 100` lignes :** Tout fichier modifié ou créé dans `frontend/src/`, `backend/src/`, `harvester/src/` doit rester `<= 100` lignes.
- **Zéro secret & Web/RN safe :** Garder `Platform.OS === 'web'` / `typeof window !== 'undefined'` pour toute API DOM.

## Objectifs massifs multi-domaines — Cycle 2 (20 → 40 min)

### Chantier A — Frontend : No-Code Zéro-Friction, Labels Permanents & Sémantique Agent-First (`frontend/src/`)
1. **Éliminer le JSON brut et les placeholders seuls dans les ateliers Studio (`FormField` + `confirmAction` + `agentProps`) :**
   - `frontend/src/app/studio/[siteSlug]/components.tsx` : remplacer les 3 `TextInput` sans label (dont le champ `Champs (JSON)`) par `FormField` + un sélecteur visuel simple de champs (`ChoiceRow` / ajout de champ par type) tout en gardant un accordéon `Mode avancé (JSON)` en Strate 3 (harmonisation Anti-Akira). Utiliser `confirmAction` à la suppression et un bouton `Créer le composant` (*Verbe + Objet*).
   - `frontend/src/app/studio/[siteSlug]/webhooks.tsx` : remplacer les `TextInput` sans label par `FormField`, remplacer la saisie texte libre des événements par des **puces sélectionnables (`ChoiceRow` / chips multi-sélection)** pour `ALL_EVENTS`, passer tous les boutons d'action (`Tester`, `Livraisons`, `Supprimer`) à `minHeight: 44`, utiliser `confirmAction`, bouton `Créer l’automatisation` (*Verbe + Objet*), et brancher `agentProps('create-webhook', slug)`.
   - `frontend/src/app/studio/[siteSlug]/releases.tsx`, `frontend/src/app/studio/[siteSlug]/mobile.tsx`, `frontend/src/app/studio/[siteSlug]/team.tsx`, `frontend/src/cms/studio/member-form.tsx`, `frontend/src/cms/studio/forms-tab.tsx` : remplacer chaque `TextInput` sans label par `FormField`, vulgariser `userId` → `Identifiant du membre`, appliquer `confirmAction`, boutons *Verbe + Objet*, cibles `>= 44 px`, `agentProps`.
2. **Modulariser les fichiers frontend dépassant 100 lignes :**
   - `frontend/src/cms/studio/site-templates.ts` (`147` lignes -> `<= 95` lignes en extrayant les définitions vers `frontend/src/cms/studio/site-template-presets.ts`).
   - `frontend/src/cms/api/cms-admin-client.ts` (`129` lignes -> `<= 95` lignes en extrayant les routes SEO/redirections vers `frontend/src/cms/api/cms-seo-client.ts` et en ré-exportant pour rétrocompatibilité totale).
   - `frontend/src/cms/studio/doc-create-bubble.tsx` (`126` lignes -> `<= 95` lignes).
   - `frontend/src/cms/studio/menu-editor.tsx` (`105` lignes -> `<= 95` lignes).
3. **Navigation rapide « Reconnaissance plutôt que rappel » + 3 Strates (Directus / Sanity inspired) :**
   - Créer `frontend/src/cms/studio/studio-quick-jump.tsx` (`<= 90` lignes) : barre de filtre rapide permettant en 1 clic de sauter vers n'importe quel atelier ou type de fiche du site (intégrable dans `frontend/src/app/studio/[siteSlug]/plus.tsx` et `start-guide.tsx`).
   - Ajouter `frontend/src/cms/studio/advanced-section.tsx` (`<= 60` lignes) : accordéon réutilisable Strate 2 / Strate 3 (*Personnalisation* / *Mode avancé*), et l'utiliser dans `frontend/src/app/studio/[siteSlug]/ai.tsx` et `components.tsx`.
4. **Nouveaux tests Frontend (`frontend/tests/`) :**
   - `frontend/tests/studio-v3-components.test.tsx` : tester `AdvancedSection` (toggle ouverture/fermeture), `StudioQuickJump` (filtrage instantané), et `site-templates` / `cms-admin-client` rétrocompatibilité.

### Chantier B — Backend : Durcissement, Diagnostics & Couverture Tests (`backend/src/` & `backend/tests/`)
1. **Enrichir `/api/v1/ai/openapi.json` (`backend/src/cms/ai/openapi-paths.ts`) :**
   - Ajouter les routes manquantes dans `OPENAPI_SYSTEM_PATHS` : `/api/v1/admin/sites/{siteSlug}/cards`, `/api/v1/admin/sites/{siteSlug}/components`, `/api/v1/admin/sites/{siteSlug}/webhooks`, `/api/v1/admin/sites/{siteSlug}/dlq`, `/api/v1/admin/sites/{siteSlug}/redirects`, `/api/v1/cms/{siteSlug}/export`, `/api/v1/cms/{siteSlug}/mcp`, `/api/v1/expo/{siteSlug}/config`, `/metrics`.
2. **Modulariser et durcir les helpers backend (`<= 100` lignes) :**
   - Vérifier que tous les fichiers de `backend/src/` touchés restent `<= 100` lignes.
   - Ajouter des validations défensives sur les entrées publiques / admin si nécessaire sans casser aucun test existant.
3. **Nouveaux tests Backend (`backend/tests/`) :**
   - `backend/tests/cms-ai-helpers.test.ts` : couvrir `backend/src/cms/ai/blueprint-diff.ts` et `backend/src/cms/ai/blueprint-planner.ts` (planification idempotente, diff créations/modifications/suppressions).
   - `backend/tests/cms-i18n-preview.test.ts` : couvrir `backend/src/cms/i18n/document-locale-fallback.ts` et `backend/src/cms/render/preview-gate.ts` (chaînes de fallback locales, autorisation preview token vs session).
   - `backend/tests/cms-bootstrap.test.ts` : couvrir `backend/src/bootstrap-events.ts` et `backend/src/cms/admin/admin-schemas.ts`.

### Chantier C — Harvester : Résilience Workers, Métriques & Nouveaux Tests (`harvester/src/` & `harvester/tests/`)
1. **Durcir la résilience et observabilité des workers (`harvester/src/`) :**
   - Ajouter un helper pur `harvester/src/core/job-backoff.ts` (`<= 60` lignes) calculant un backoff borné avec jitter et classification d'erreurs transitoires vs permanentes (`4xx` sauf `429`), et l'intégrer proprement dans `harvester/src/core/webhook-delivery.ts` (ou `http-client.ts`) sans modifier les signatures publiques existantes ni casser `harvester/tests/`.
2. **Nouveaux tests Harvester (`harvester/tests/`) :**
   - `harvester/tests/job-backoff.test.ts` : tester le calcul de backoff, le plafonnement et la classification `4xx` vs `429`/`5xx`.
   - `harvester/tests/image-size-and-dlq.test.ts` : couvrir les cas limites de `harvester/src/core/image-size.ts` et `harvester/src/core/webhook-dlq.ts`.

## Critères d'acceptation Cycle 2
- `npm run typecheck`, `npm run test`, `npm run lint`, `npm run test:cli`, `npm run test:sdui` 100 % verts.
- Chaque nouveau fichier et chaque fichier refactorisé fait `<= 100` lignes.
- Zéro régression sur les tests préexistants protégés par SHA-256.
- Instance GPU conservée chaude (`--keep-warm`) pour le Cycle 3 / 3.
