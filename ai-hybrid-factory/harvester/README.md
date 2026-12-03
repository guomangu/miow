# Harvester (`BullMQ + Zod + PostGIS`)

Workers d'ingestion asynchrone lisant les APIs externes (ou `tests/mocks/external_api_server.mjs` `:3999` sur GPU) avec rate-limit et écriture transactionnelle idempotente.

## Fichiers Clés

- `src/core/base-adapter.ts` : Interface `BaseAdapter` (`execute()` unitaire et `executeBatch?()` par lots).
- `src/core/spatial-buffer.ts` : Calcul Haversine WGS84, médiation de zones tampons transfrontalières et découpe par lots (`chunkBatchIds`).
- `src/core/queue-manager.ts` & `src/core/http-client.ts` : Workers BullMQ avec backoff exponentiel, déduplication SHA-1 et gestion `429 Retry-After`.
- `src/adapters/example.adapter.ts` : Adaptateur de référence (cache brut + `locations` `EPSG:4326` via `ON CONFLICT DO UPDATE`).
- `shared-db` : Symlink protégé vers `../backend/src/db` (ne jamais éditer ici ; modifier `backend/src/db/`).

## Vérification

- `npm run typecheck -w harvester`
