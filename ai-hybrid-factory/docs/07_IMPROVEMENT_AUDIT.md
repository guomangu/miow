# Chapitre 7 — Audit & Amélioration Continue (`RealStackCMS` — Protocole « Copier et Faire Mieux »)

> **Chapitre 7 sur 10** · [← Chapitre 6](./06_GUIDE_FACTORY_ET_SCRIPTS.md) · [Chapitre 8 →](./08_NEXT_SPRINT.md) · [Chapitre 4 (UX/UI TDAH-Friendly)](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md) · [Message Initial IA](./00_MESSAGE_INITIAL_IA.md)

Audit stratégique multi-facettes de **`RealStackCMS`** supervisé par **Gemini Hydrogen (High)** selon le protocole [`03_CULTURE_COPIER_ET_FAIRE_MIEUX.md`](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md) ($S = \frac{I \times A}{E}$, filtre $A \ge 5$) et [`04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md`](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md).

## 1. Diagnostic Réel de `RealStackCMS` (Avant Cycle 1)

- **Forces acquises :** Socle technique complet et vert (`ci:local` : 139 tests backend, 21 harvester, 58 frontend, 8 CLI, 5 expo-sdui) ; API CMS multi-sites riche (Document Engine, cartes L1–L3, SSR/ISR, SEO/redirections, RAG pgvector, releases atomiques, plugins, collab locks/workflow/diff, DAM sharp/S3, Studio TDAH v1).
- **Écarts d'harmonisation Anti-Akira, UX TDAH-Friendly & Qualité détectés :**
  1. **Sémantique Agent-First absente du frontend :** 0 attribut `data-agent-action` / `data-agent-context` / `factory:action-status` dans `frontend/src/` (`01_WHITE_PAPER.md` §2.4 & BrowserOS QA).
  2. **Rupture d'architecture UX « Contenus » vs « Médias » :** `media.tsx` mélange DAM médias et création de documents, alors que l'atelier complet `content/[entityUid].tsx` (`DocEditorOverlay`, workflow, verrous, révisions, i18n, live preview) est caché (`href: null`) sans point d'entrée évident depuis `Entités` ou `Contenus`.
  3. **Duplication & dette de modularité (`> 100` lignes) :** 14 fichiers dépassent 100 lignes (`domains.tsx` 174L, `site-templates.ts` 147L, `media.tsx` 138L, `cms-admin-client.ts` 129L, `doc-create-bubble.tsx` 126L, `studio.tsx` 123L, `entity-card-editor.tsx` 115L, `views.tsx` 112L, `entities.tsx` 111L, `menu-editor.tsx` 105L, `view-builder.tsx` 104L, `backend/src/app.ts` 104L) ; `window.confirm(...)` est dupliqué dans 7 fichiers sans abstraction unifiée Web/Mobile.
  4. **Friction cognitive sur formulaires & constructeurs (Chapitre 4) :**
     - Champs avec placeholder seul sans `<label>` permanent (`domains.tsx`, `components.tsx`, `mobile.tsx`, `releases.tsx`, `webhooks.tsx`, `member-form.tsx`, `forms-tab.tsx`).
     - Jargon anglais/technique visible en Strate 1 (`alias` / `primary` dans `domains.tsx`, `userId` dans `member-form.tsx`, JSON brut dans `components.tsx`).
     - `ViewBuilder` utilise un `TextInput` libre même pour les champs `boolean` / `enum` au lieu d'un contrôle *Type-Safe* (`Oui/Non` segmenté, liste d'options, presets rapides).
     - Cibles tactiles `< 44 px` sur certains liens d'action (`domains.tsx`, `views.tsx`).
  5. **Découverte & navigation rapide (« Reconnaissance plutôt que rappel ») :** Pas de palette de recherche/navigation rapide unifiée dans le Studio, ni de passerelle visible vers les contenus depuis les cartes d'entités ou le hub site.
  6. **Parité OpenAPI & couverture tests :** `/api/v1/ai/openapi.json` n'expose qu'un sous-ensemble de 5 routes système ; plusieurs modules clés (`bootstrap-*`, `blueprint-*`, `cms-ssr`, `mcp-*`, studio helpers) gagnent à être mieux couverts et durcis.

## 2. Backlog Priorisé (« Copier et Faire Mieux » — Score $S = \frac{I \times A}{E}$)

| Rang | Facette | Chantier d'amélioration & harmonisation | Inspiration niche (Licence) | Comment nous faisons mieux | Score $S$ | Cycle cible |
| :-: | :--- | :--- | :--- | :--- | :---: | :---: |
| **1** | **UX / Agent-First** | Helper unifié `agentProps` + `emitAgentEvent` (`data-agent-*` + `factory:action-status`) sur les parcours clés (`/`, `/login`, `/studio`, actions Studio) | `ai-hybrid-factory` / Playwright (`Apache-2.0`) | Sonde BrowserOS déterministe + feedback UI immédiat (`aria-busy`) | **45.0** ($9\times10/2$) | **Cycle 1** |
| **2** | **Harmonisation Anti-Akira** | Séparer proprement **Médias (DAM)** et **Contenus**, relier `Entités → Contenus` + hub unifié `content/` avec filtres de statut et ouverture directe de `DocEditorOverlay` | Strapi v5 / Directus (`MIT`) | Point d'entrée unique sans mélanger DAM et éditeur de documents | **40.0** ($10\times10/2.5$) | **Cycle 1** |
| **3** | **UX TDAH & Modularité** | Extraire `confirmAction` + `FormField` (label permanent + aide 10 mots) + `ActionToast` (`Annuler`), corriger labels/jargon (`domains.tsx` `alias/primary` → français clair, cibles `>= 44 px`), et ramener `domains.tsx`, `media.tsx`, `studio.tsx`, `views.tsx`, `entities.tsx` à `<= 100` lignes | Directus / Payload (`MIT`) | Composants atomiques `<= 100L`, zéro mur de champs, zéro placeholder seul | **36.0** ($9\times10/2.5$) | **Cycle 1** |
| **4** | **No-Code Type-Safe** | `ViewBuilder` Type-Safe (`boolean` → choix Oui/Non, `enum` → puces, presets « Récents » / « Publiés ») + nom de vue éditable + aperçu compteur | Directus / Sanity (`MIT`) | Impossible de saisir une règle invalide, zéro syntaxe brute | **32.0** ($8\times10/2.5$) | **Cycle 1–2** |
| **5** | **UX / Navigation** | Barre de recherche / saut rapide unifiée du Studio (`StudioQuickJump` : filtrer sites, types de fiches, pages, réglages) + divulgation progressive 3 strates dans `domains`/`team`/`ai`/`components` | Sanity / Payload (`MIT`) | Reconnaissance plutôt que rappel (Loi de Miller), 0 surcharge menu | **30.0** ($8\times9/2.4$) | **Cycle 2** |
| **6** | **Backend / Contrats** | Enrichir `openapi-generator.ts` (routes CMS, auth, media, releases, plugins, semantic) + modulariser `backend/src/app.ts` (`<= 100L`) + tests unitaires ciblés | Hono / Strapi (`MIT`) | Contrat OpenAPI 3.1 complet pour SDK/CLI/MCP | **27.0** ($9\times9/3$) | **Cycle 2** |
| **7** | **Tests & QA E2E** | Nouveaux tests Vitest (`agent-props`, `confirm-action`, `view-builder-typesafe`, `plus-menu`), tests backend (`openapi-generator`, `blueprint-diff`, `cms-mcp-semantic`), vérification BrowserOS desktop+mobile | Playwright (`Apache-2.0`) | Couverture bout-en-bout + 10/10 critères TDAH validés | **30.0** ($9\times10/3$) | **Cycle 2–3** |

<!-- AUTO-IMPROVEMENT-SYNC-START -->
## Synthese d'Iteration Continue (Supervision Gemini Hydrogen High)

- **Cycle actif :** Préparation Cycle 1 / 3 (fenêtre totale 1h, contrôles toutes les 20 min)
- **État baseline :** `npm run ci:local` vert (Backend 139, Harvester 21, Frontend 58, CLI 8, SDUI 5)
<!-- AUTO-IMPROVEMENT-SYNC-END -->
