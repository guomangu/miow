# Backend (`Hono + Drizzle + PostGIS + Zod`)

API HTTP asynchrone et souveraine (*Local-First*) desservant PostgreSQL 16 + PostGIS et enfilant les tâches externes dans BullMQ (`202 Accepted`).

## Fichiers Clés

- `src/app.ts` : Assemblage Hono, middlewares (`cors`, `secureHeaders`), `/health`, `/openapi.json`.
- `src/db/schema.ts` : Source unique de vérité Drizzle (partagée en lecture seule par `harvester/shared-db`).
- `src/db/spatial-cache.ts` & `src/lib/geohash.ts` : Cache spatial GeoHash-6 (TTL 24h) et purge TTL.
- `src/routes/locations.ts` & `src/routes/harvest.ts` : Consultation géo + enqueue unitaire et `/batch` (`202 Accepted`).
- `src/lib/openapi.ts` : Contrat OpenAPI 3.1 synchronisé vers `docs/openapi.json` via `node ../scripts/generate_openapi.mjs`.

## Règles Impératives

- **Zéro appel HTTP externe synchrone** dans une route `backend/`.
- Fichiers applicatifs courts (`<= 100` lignes) avec typage strict Zod + Drizzle.
- Vérification : `npm run typecheck -w backend` et `npm run build -w backend`.
