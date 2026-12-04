# Prochain sprint massif — Cycle 1 / 3 (Supervision Gemini Hydrogen High)

- **Superviseur hôte :** `Gemini Hydrogen (High)` (remplace Gemini Neon)
- **GPU dédiée & exécuteur :** `RTX_5090` -> `qwen2.5-coder:32b` (`GPU_WORKERS=3`)
- **Budget temps :** Cycle 1 sur 3 (`20 min` ; enveloppe totale `1 h`)
- **Projet cible :** `RealStackCMS` (`../realstackCMS`) — Plateforme CMS multi-sites Web + Mobile Expo SDUI/OTA
- **Doctrine obligatoire :** `03_CULTURE_COPIER_ET_FAIRE_MIEUX.md` (§4 Anti-Akira) + `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` + `docs/14_ux_tdah_zero_friction.md`

## Règles impératives de ce cycle

- **Zéro régression & compatibilité Web/RN :** Ne jamais modifier les fichiers de test préexistants (`GPU_PROTECT_TESTS=true`). Ajouter de nouveaux fichiers de tests (`frontend/tests/`, `backend/tests/`, `harvester/tests/`). Tout usage de `window` ou `document` côté frontend doit être gardé (`typeof window !== 'undefined'`, `Platform.OS === 'web'`).
- **Modularité `<= 100` lignes :** Tout fichier créé ou refactorisé dans `frontend/src/`, `backend/src/`, `harvester/src/` doit rester `<= 100` lignes.
- **Zéro secret & zéro `window.confirm` dupliqué :** Utiliser des helpers partagés propres.

## Objectifs massifs multi-domaines pour le Cycle 1 (0 → 20 min)

### 1. Frontend — Socle « Agent-First » & Helpers UX TDAH-Friendly (`frontend/src/lib/` & `frontend/src/cms/studio/`)
1. **Créer `frontend/src/lib/agent-props.ts` (`<= 70` lignes) :**
   - Exporter `agentProps(action: string, context?: string, busy?: boolean)` retournant sur web (`Platform.OS === 'web'`) les attributs DOM `data-agent-action`, `data-agent-context`, `aria-busy` (et `{}` sur native pour ne pas casser RN).
   - Exporter `emitAgentEvent(action: string, status: 'pending' | 'success' | 'error', context?: string, detail?: string)` qui dispatche `new CustomEvent('factory:action-status', { detail: { action, status, context, detail, at: Date.now() } })` sur `window` si disponible.
   - Brancher `agentProps` + `emitAgentEvent` sur les actions principales de :
     - `frontend/src/app/index.tsx` (bouton `Ouvrir le Studio`)
     - `frontend/src/app/login.tsx` / `first-admin-form.tsx` / `login-form.tsx`
     - `frontend/src/app/studio.tsx` (créer un site, ouvrir un site, template picker)
     - `frontend/src/cms/studio/view-builder.tsx` (prévisualiser, enregistrer)
2. **Créer `frontend/src/cms/studio/confirm-action.ts` (`<= 50` lignes) + `frontend/src/cms/studio/form-field.tsx` (`<= 80` lignes) :**
   - `confirmAction(title, message, onConfirm)` unifié Web (`window.confirm`) + Mobile (`Alert.alert`), remplaçant les duplications dans `studio.tsx`, `domains.tsx`, `entities.tsx`, `media.tsx`, `pages.tsx`, `card-preview-section.tsx`, `content-doc-grid.tsx`.
   - `FormField` : label permanent visible (`ThemedText` au-dessus du champ) + micro-aide optionnelle (10 mots max) + `TextInput` accessible (`minHeight: 48`, bordure nette, erreur inline optionnelle).
3. **Harmonisation Anti-Akira « Contenus vs Médias » & Modularisation (`<= 100` lignes) :**
   - Nettoyer `frontend/src/app/studio/[siteSlug]/media.tsx` (`<= 95` lignes) pour qu'il reste focalisé sur le **DAM Médias** (upload, point focal, grille médias) sans y mélanger la création de documents CMS.
   - Offrir un accès direct et clair aux **Contenus** depuis `frontend/src/cms/studio/entity-card-editor.tsx` (bouton explicite `Gérer les fiches` / `Ouvrir les contenus` -> `/studio/${siteSlug}/content/${entity.uid}` avec `minHeight: 44`) et depuis `frontend/src/cms/studio/plus-menu.ts` / `start-guide.tsx` si pertinent, tout en gardant `<= 6` onglets dans `_layout.tsx`.
   - Découper `frontend/src/app/studio/[siteSlug]/domains.tsx` (`174` lignes -> `<= 95` lignes) en extrayant `frontend/src/cms/studio/redirects-panel.tsx` (`<= 95` lignes), en remplaçant `alias`/`primary` par des libellés français clairs (`Secondaire (alias)` / `Principal`), en ajoutant des labels permanents (`FormField`) et des cibles tactiles `>= 44 px`.
   - Ramener `frontend/src/app/studio.tsx` (`123` lignes -> `<= 95` lignes), `frontend/src/app/studio/[siteSlug]/views.tsx` (`112` -> `<= 95` lignes) et `frontend/src/app/studio/[siteSlug]/entities.tsx` (`111` -> `<= 95` lignes) sous la barre des 100 lignes.
4. **Constructeur `ViewBuilder` Type-Safe (`frontend/src/cms/studio/view-builder.tsx`, `<= 100` lignes) :**
   - Adapter la saisie de valeur au type de champ sélectionné : champ `boolean` -> sélecteur `Oui / Non` (`ChoiceRow`), champ `enum` -> puces/options si disponibles, sinon `TextInput` avec label permanent + aide contextuelle.

### 2. Backend — OpenAPI Complet & Modularisation (`backend/src/`)
1. **Enrichir `backend/src/cms/ai/openapi-generator.ts` (`<= 100` lignes, extraire `openapi-paths.ts` si besoin) :**
   - Exposer les chemins complets de l'API CMS v1 (`/api/v1/auth/status`, `/api/v1/auth/login`, `/api/v1/admin/sites`, `/api/v1/admin/sites/{siteSlug}/entities`, `/api/v1/admin/sites/{siteSlug}/views`, `/api/v1/admin/sites/{siteSlug}/pages`, `/api/v1/admin/sites/{siteSlug}/releases`, `/api/v1/admin/sites/{siteSlug}/domains`, `/api/v1/cms/{siteSlug}/media`, `/api/v1/cms/{siteSlug}/{entityUid}/semantic`, `/api/v1/plugins`, `/health`, `/health/ready`).
2. **Modulariser `backend/src/app.ts` (`104` lignes -> `<= 95` lignes) :**
   - Extraire un helper propre (ex. `backend/src/bootstrap-public-routes.ts` ou similaire) sans casser aucun import/export ni aucune signature de `createApp`.

### 3. Tests Unitaires Nouveaux (Frontend + Backend)
1. **Frontend (`frontend/tests/`) :**
   - `frontend/tests/agent-props.test.ts` : tester `agentProps` et l'émission `CustomEvent('factory:action-status')` sous jsdom.
   - `frontend/tests/studio-helpers-v2.test.ts` : tester `confirmAction` (web confirm + cancel) et les nouveaux helpers/composants (`FormField`, `plus-menu`).
2. **Backend (`backend/tests/`) :**
   - `backend/tests/cms-openapi.test.ts` : tester `generateOpenApi` avec `EntityTypeDef[]` et vérifier la présence des routes auth/admin/cms/semantic/plugins/health dans la spec OpenAPI 3.1.

## Critères d'acceptation Cycle 1
- `cd ../realstackCMS && npm run ci:local` 100 % vert (typecheck + backend + harvester + frontend lint/vitest + CLI + expo-sdui).
- Tous les fichiers modifiés/créés dans `src/` font `<= 100` lignes.
- `agentProps` et `emitAgentEvent` présents et actifs sur `/`, `/login`, `/studio`.
- `./start.sh` + QA Localhost & BrowserOS valident les routes `/`, `/login`, `/studio`.
