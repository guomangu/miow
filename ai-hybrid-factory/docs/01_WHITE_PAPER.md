# Chapitre 1 — White Paper Produit & Contrat IA (`RealStackCMS` via `ai-hybrid-factory`)

> **Chapitre 1 sur 10** · [← Retour au Message Initial IA](./00_MESSAGE_INITIAL_IA.md) · [Chapitre 2 →](./02_CAHIER_DES_CHARGES_BOUCLE_IA.md) · [Chapitre 4 (UX/UI TDAH-Friendly) →](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md)
>
> **Cible active (`TARGET_PROJECT_DIR="../realstackCMS"`) :** RealStackCMS est développé par cycles configurés dans `.env`. Profil observé le 2026-12-06 : RTX 3090 épinglée, modèle `qwen3-coder:30b`, `CYCLE_DURATION_MIN=10`, `GPU_WORKERS=1`, contexte `8192`; relire `.env` et le préflight à chaque reprise, car ces valeurs peuvent changer.

Document d'ancrage fonctionnel et architectural lu par le GPU Sprint Planner, les workers du scope actif et le superviseur hôte configuré. Le nombre de workers et le temps disponible dépendent de `.env`; le cycle observé utilise un worker frontend à la fois.

## 1. Vision & Proposition de Valeur

Construire **RealStackCMS**, une plateforme CMS **headless/hybride multi-sites, Local-First, spatiale (PostGIS + pgvector) et Agent-First** capable de modéliser dynamiquement des types de fiches, vues, cartes récursives (L1–L3), pages SSR/ISR, médias DAM, releases atomiques, plugins full-stack et expériences mobiles Expo SDUI/OTA à partir d'une seule base TypeScript.

## 2. Principes Non Négociables (Invariants)

1. **Noyau CMS Agnostique & Local-First :** Le cœur (`backend/src/cms/`, `frontend/src/cms/`) reste 100 % agnostique de tout domaine métier (les démos historiques vivent dans `examples/locations-harvester/`).
2. **Backend 100 % Asynchrone (`Hono` + `Zod` + `Drizzle`) :** Zéro appel HTTP externe bloquant dans `backend/` ; les traitements longs passent par Redis/BullMQ (`harvester/`). Schéma Drizzle unique dans `backend/src/db/schema/*.ts` (partagé en lecture seule via `harvester/shared-db`).
3. **Harvester Idempotent & Résilient (`BullMQ`) :** Workers `cms-media-process`, `cms-scheduled-publish`, `cms-webhook-deliver`, `cms-embedding-index`, `release-publish` avec retries, DLQ inspectable et protection anti-SSRF.
4. **Frontend « Agent-First », Offline-First & Universel (`Expo` Web + iOS + Android) :**
   - Composants atomiques (`<= 100` lignes/fichier) avec design tokens unifiés (`frontend/src/constants/theme.ts`).
   - Sémantique DOM explicite (`data-agent-action`, `data-agent-context`, `aria-busy`) et émission de `CustomEvent` (`factory:action-status`) pour vérification déterministe par BrowserOS.
   - Cache local (`frontend/src/services/local-cache.ts`) et file de mutations hors-ligne (`frontend/src/cms/hooks/use-offline-queue.ts`).
5. **Qualité & Modularité IA :**
   - Fichiers applicatifs courts (`<= 100` lignes) à responsabilité unique (SRP).
   - Aucune modification destructive des tests unitaires existants (`GPU_PROTECT_TESTS=true`).
   - Compatibilité stricte Web + React Native (pas de `window.*` ou `document.*` sans garde `Platform.OS === 'web'`).
6. **Cohérence Fractale Anti-Akira & Ergonomie TDAH-Friendly ([Chapitre 3](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md), [Chapitre 4](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md) & `realstackCMS/docs/14_ux_tdah_zero_friction.md`) :**
   - Le Studio ne doit jamais gonfler en masse hétérogène : toute capacité issue du benchmark concurrentiel (Strapi, Directus, Sanity, Payload) est unifiée dans un seul modèle conceptuel (`Entités → Vues → Cartes → Pages → Médias / Contenus → Plus`).
   - Groupement fractal en 3 niveaux (`<= 3–5` contrôles/carte), divulgation progressive en 3 strates (*Essentiel / Personnalisation / Expert*), navigation `<= 6` onglets avec libellé, labels permanents au-dessus de chaque champ (jamais placeholder seul), boutons *Verbe + Objet* sans jargon, 5 états UI, droit à l'erreur (`Annuler` / confirmation unifiée), cibles `>= 44×44 px`, contrastes WCAG AA.
