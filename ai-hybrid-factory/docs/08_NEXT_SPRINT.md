# Prochain sprint massif (concu par Antigravity / Gemini Neon)

- **Modele concepteur :** `gemini-neon` (raisonnement `high`, synthese deterministe)
- **GPU dediee & executeur :** `RTX_5090` -> `qwen2.5-coder:32b`
- **Budget temps :** cycle `20 min` | developpement complet `2 h`
- **Sujet & coherence :** RealStack CMS — Plateforme CMS headless/hybride multi-sites (Web SPA/SSR + Mobile Expo SDUI/OTA), Backend Hono/Drizzle/PostGIS/pgvector, Harvester BullMQ, Studio UX TDAH-friendly & AI Control Plane MCP
- **Protocole :** `03_CULTURE_COPIER_ET_FAIRE_MIEUX.md` + `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` (expansion iterative Anti-Akira)
- **Genere le :** 2026-12-04T21:52:49Z

## Objectifs massifs multi-domaines pour le cycle GPU

1. [Copier et Faire Mieux] Priorite #1 (**36.00** (I=8, A=9, E=2)): [Audit Interne] Ajouter tests unitaires pour backend/src/bootstrap-auth.ts — Couvrir backend/src/bootstrap-auth.ts dans tests/unit/
2. [Copier et Faire Mieux] Priorite #2 (**36.00** (I=8, A=9, E=2)): [Audit Interne] Ajouter tests unitaires pour backend/src/bootstrap-deps.ts — Couvrir backend/src/bootstrap-deps.ts dans tests/unit/
3. [Copier et Faire Mieux] Priorite #3 (**36.00** (I=8, A=9, E=2)): [Audit Interne] Ajouter tests unitaires pour backend/src/bootstrap-events.ts — Couvrir backend/src/bootstrap-events.ts dans tests/unit/
4. [Copier et Faire Mieux] Priorite #4 (**36.00** (I=8, A=9, E=2)): [Audit Interne] Ajouter tests unitaires pour backend/src/cms/admin/admin-schemas.ts — Couvrir backend/src/cms/admin/admin-schemas.ts dans tests/unit/
5. [Copier et Faire Mieux] Priorite #5 (**36.00** (I=8, A=9, E=2)): [Audit Interne] Ajouter tests unitaires pour backend/src/cms/ai/blueprint-applier.ts — Couvrir backend/src/cms/ai/blueprint-applier.ts dans tests/unit/
6. [Concepts & Categories Fonctionnelles] Enrichir le modele metier, les entites Drizzle/OpenAPI et les familles fonctionnelles manquantes par rapport aux leaders de la niche (RealStack CMS — Plateforme CMS headless/hybride multi-sites (Web SPA/SSR + Mobile Expo SDUI/OTA), Backend Hono/Drizzle/PostGIS/pgvector, Harvester BullMQ, Studio UX TDAH-friendly & AI Control Plane MCP).
7. [Faire Mieux — Harmonisation Anti-Akira] Reconcilier toute fonctionnalite inspiree ou en apparence opposee (ex. mode debutant vs mode expert, constructeur visuel vs code, brouillon auto-sauvegarde vs publication) dans un modele unique : point d'entree unique + boutons segmentes + divulgation progressive en 3 strates sans jamais dupliquer d'ecrans ni creer de surcharge visuelle.
8. [UI & Design System TDAH-Friendly (Chapitre 4)] Appliquer le groupement fractal en 3 niveaux (Super-groupes > Cartes > 3-5 controles max), espacements proportionnels, contrastes apaises WCAG AA >= 4.5:1 (sans noir pur sur blanc pur), typo >= 16px alignee a gauche, `prefers-reduced-motion` et composants atomiques <= 100 lignes en desktop (1440x900) / mobile (390x844).
9. [UX, Workflows Zero-Code & 5 Etats (Chapitre 4)] Structurer la navigation chronologiquement (<= 5 entrees, icone + texte, Construire | Exploiter), privilegier la selection a la saisie (labels permanents, boutons Verbe+Objet sans jargon en Strate 1), integrer les 5 etats (vide guide, chargement skeleton, partiel, ideal, erreur recuperable), auto-sauvegarde/Annuler, cibles >= 44x44px et semantique `data-agent-*` + `CustomEvent` verifiee par BrowserOS.
10. [Connexions Services Tiers & Harvester] Ajouter ou durcir des adaptateurs tiers asynchrones (202 Accepted, retries, rate-limit, fixtures anonymisees, 0 secret GPU, EPSG:4326 & invalidation GeoHash-6) inspires de : (benchmarking open source du meme sujet).
11. [Expansion Iterative Akira Controlee] Enchainer toutes les facettes a plus fort score S=(I*A)/E (sources : (benchmarking open source du meme sujet)) en consolidant/factorisant d'abord l'existant tant qu'il reste du budget temps dans ce cycle (20m / enveloppe 2h sur `RTX_5090`).

## Criteres de validation & coherence
- Verification TypeScript (`tsc --noEmit`), parite `generate_openapi.mjs --check`, build Expo Web et tests unitaires `tests/unit/` OK.
- Chaque module applicatif reste `<= 100` lignes (SRP), aligne sur `01_WHITE_PAPER.md` (`A >= 5`) sans bloat.
- Conformite aux 10 tests UX TDAH-Friendly (`04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` §8.2), zero mur de champs ni boutons opposes concurrents.
- La stack conteneurisee (`./start.sh`) et la QA BrowserOS (`10_VISUAL_DEFECTS_REPORT.md`) sont conformes.
