# Prochain sprint massif (concu par Antigravity / Gemini Neon)

- **Modele concepteur :** `gemini-neon` (raisonnement `high`, synthese deterministe)
- **GPU dediee & executeur :** `RTX_5090` -> `qwen2.5-coder:32b`
- **Budget temps :** cycle `20 min` | developpement complet `2 h`
- **Sujet & coherence :** RealStack CMS — Plateforme CMS headless/hybride multi-sites (Web SPA/SSR + Mobile Expo SDUI/OTA), Backend Hono/Drizzle/PostGIS/pgvector, Harvester BullMQ, Studio UX TDAH-friendly & AI Control Plane MCP
- **Protocole :** `culture_et_protocole_copier_et_faire_mieux.md` (expansion iterative Akira)
- **Genere le :** 2026-12-04T21:22:36Z

## Objectifs massifs multi-domaines pour le cycle GPU

1. [Copier et Faire Mieux] Priorite #1 (`scripts/gpu_transactions.py` + Contract Gate bloquant + rollback snapshot): Merge non transactionnel, collisions silencieuses et pollution inter-sprints — **33.33**
2. [Copier et Faire Mieux] Priorite #2 (`SHARED_SYSTEM_PREFIX` en tete, classement par graphe d'imports, `read_files`/`grep` + retries): Cache KV prefixe a 0 % de hit et contexte aveugle sans lecture ciblee — **30.00**
3. [Copier et Faire Mieux] Priorite #3 (`os.killpg` sur timeout, isolation PostgreSQL TCP sans `su` + cleanup, fail-fast services): Fuites `killpg`, isolation PG via `su` cassee et services sans fail-fast — **27.00**
4. [Copier et Faire Mieux] Priorite #4 (`PolicyGuard` etendu (`backend/src/`, `sql.raw`, `sed -i`, `#31`), PageRank, `--check` OpenAPI): Angles morts `PolicyGuard`, `repo_map` naif et derive OpenAPI/routes — **27.00**
5. [Copier et Faire Mieux] Priorite #5 (Blocage deterministe `high`/`critical`, re-audit post-fix et feedback injecte au planner): QA Auditor contournable et absence de re-audit post-correctifs — **40.00**
6. [Concepts & Categories Fonctionnelles] Enrichir le modele metier, les entites Drizzle/OpenAPI et les familles fonctionnelles manquantes par rapport aux leaders de la niche (RealStack CMS — Plateforme CMS headless/hybride multi-sites (Web SPA/SSR + Mobile Expo SDUI/OTA), Backend Hono/Drizzle/PostGIS/pgvector, Harvester BullMQ, Studio UX TDAH-friendly & AI Control Plane MCP).
7. [Connexions Services Tiers & Harvester] Ajouter ou durcir des adaptateurs tiers asynchrones (202 Accepted, retries, rate-limit, fixtures anonymisees, 0 secret GPU, EPSG:4326 & invalidation GeoHash-6) inspires de : (benchmarking open source du meme sujet).
8. [UI & Design System] Elever la hierarchie visuelle, les tokens, les etats vides/chargement/erreur et le responsive desktop (1440x900) / mobile (390x844) en composants <= 100 lignes.
9. [UX & Workflows Utilisateurs E2E] Fluidifier les parcours bout-en-bout (onboarding, recherche/action, reprise hors-ligne DLQ, accessibilite a11y, sémantique `data-agent-*` & `CustomEvent` verifiee par BrowserOS).
10. [Expansion Iterative Akira] Enchainer toutes les facettes a plus fort score S=(I*A)/E (sources : (benchmarking open source du meme sujet)) sans bloat tant qu'il reste du budget temps dans ce cycle (20m / enveloppe 2h sur `RTX_5090`).

## Criteres de validation & coherence
- Verification TypeScript (`tsc --noEmit`), parite `generate_openapi.mjs --check`, build Expo Web et tests unitaires `tests/unit/` OK.
- Chaque module applicatif reste `<= 100` lignes (SRP), aligne sur `WHITE_PAPER.md` (`A >= 5`), sans dependance superflue ni regression.
- La stack conteneurisee (`./start.sh`) et la QA BrowserOS (`docs/VISUAL_DEFECTS_REPORT.md`) sont conformes.
