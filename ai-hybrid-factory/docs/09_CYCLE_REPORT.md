# Rapport de cycle 2026-12-04T22:31:41Z (cycle 0)

- Projet cible : `/home/gamo/Bureau/Dev/realstackCMS` | Mode : `code` | Modele GPU : `qwen2.5-coder:32b` | Budget cumule : `0.2268 USD`


[1;36m🐳 Moteur de conteneurs : podman-compose[0m

[1;36m🛑 Arrêt de l'infrastructure (compose down)...[0m
Error: no container with name or ID "realstackcms_harvester_1" found: no such container
Error: no container with name or ID "realstackcms_database_1" found: no such container
Error: no container with name or ID "realstackcms_redis_1" found: no such container
Error: no container with name or ID "realstackcms_caddy_1" found: no such container
Error: no container with name or ID "realstackcms_backend_1" found: no such container
Error: no container with ID or name "realstackcms_caddy_1" found: no such container
Error: no container with ID or name "realstackcms_harvester_1" found: no such container
Error: no container with ID or name "realstackcms_backend_1" found: no such container
Error: no container with ID or name "realstackcms_database_1" found: no such container
Error: no container with ID or name "realstackcms_redis_1" found: no such container
Error: no pod with name or ID pod_realstackcms found: no such pod

[1;36m✅ Stack arrêtée.[0m

[1;36m✅ Dépendances système présentes (moteur Compose, Node 20+, npm, curl).[0m

[1;36m⚠️ Modifications locales détectées : git pull ignoré (branche main).[0m

[1;36m🐳 Moteur de conteneurs : podman-compose[0m

[1;36m🔌 Ports : Web=8081 API=3000 DB=5432 Redis=6379 Harv=3001 HTTP=8080 HTTPS=8443[0m

[1;36m🔨 Build des images (cache moteur ; ~1 min la première fois)...[0m
STEP 1/8: FROM docker.io/node:20-alpine
STEP 1/3: FROM docker.io/library/postgres:16-bookworm
STEP 1/11: FROM docker.io/node:20-alpine
STEP 2/8: WORKDIR /app
STEP 2/11: WORKDIR /app
STEP 2/3: USER root
--> Using cache db6b6d4200a975cc39b60d61c22f6bb1f9fdf095d243da6e3eba2f3b5a3bfeaf
--> db6b6d4200a9
--> Using cache db6b6d4200a975cc39b60d61c22f6bb1f9fdf095d243da6e3eba2f3b5a3bfeaf
--> db6b6d4200a9
STEP 3/11: COPY harvester/package*.json ./
--> Using cache 10501c40298bb5ee0507627bcfc46c84fc2e4b8b5eeb4bdb4062fb51f8103340
--> 10501c40298b
STEP 3/8: COPY package*.json ./
STEP 3/3: RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends postgresql-16-postgis-3 postgresql-16-pgvector && rm -rf /var/lib/apt/lists/*
--> Using cache 6256a7dad8d8f272bc10662d4742ddb710436c6baf63c673e8bc7d0bdf9e869e
COMMIT realstack/postgres-pgvector-postgis:16-3.4
--> 6256a7dad8d8
Successfully tagged localhost/realstack/postgres-pgvector-postgis:16-3.4
6256a7dad8d8f272bc10662d4742ddb710436c6baf63c673e8bc7d0bdf9e869e
--> Using cache ebfe4891b4afdcec0d3f4085cbab1d159463681cee4d43c94fbb7e719c009378
--> ebfe4891b4af
STEP 4/11: RUN npm ci --no-audit --no-fund  && cat package.json package-lock.json | sha256sum | cut -d' ' -f1 > node_modules/.deps-hash
--> Using cache 213104ae6028435687740c70b29365e9d0efa641f47d6183de2f9d3dcd26b7ab
--> 213104ae6028
STEP 5/11: COPY harvester/tsconfig.json ./
--> Using cache d1402559774d2ee080dc768f7c63265b53d844e449d2a7db738553dbcff746e2
--> d1402559774d
STEP 4/8: RUN apk add --no-cache python3 make g++
--> Using cache d4968186deca898ce97a633b21c627c4df2db3fb6308c3033aa7c2420bdedfee
--> d4968186deca
STEP 5/8: RUN npm ci --no-audit --no-fund  && cat package.json package-lock.json | sha256sum | cut -d' ' -f1 > node_modules/.deps-hash
--> Using cache dd13650b2c9396bb8e28703981ae403fd2d0cc86a91d0e8b523693aad8ec693e
--> dd13650b2c93
STEP 6/8: COPY . .
--> Using cache 5e05cfa0ae1b5d9882f207f2b4748982a9effcec4c763eb976fbd5d6d3d9e6fc
--> 5e05cfa0ae1b
STEP 6/11: COPY harvester/src ./src
--> Using cache d1228a55d4af8301b7a5134a1d38e021a23e1f5e78110c52894b0096be50143e
--> d1228a55d4af
STEP 7/8: EXPOSE 3000
--> Using cache 3a9b36cb6f3a9a76f1313a1d5565521a458b19130cacbbbca818c4a76fdbc957
--> 3a9b36cb6f3a
STEP 8/8: CMD ["npm", "run", "dev"]
--> Using cache acd3a149c00f7ddb0aed754774999513e7cedeafb64bf1dc7b4e72c307975e51
--> acd3a149c00f
STEP 7/11: COPY harvester/docker-entrypoint.sh ./docker-entrypoint.sh
--> Using cache 84cd9f4fb26e940374a9d34b1bf2c8e8c292bec0bb481a045797f93c176f6884
COMMIT realstackcms_backend
--> 84cd9f4fb26e
Successfully tagged localhost/realstackcms_backend:latest
84cd9f4fb26e940374a9d34b1bf2c8e8c292bec0bb481a045797f93c176f6884
--> Using cache 2a46e4ff054ddf1b13b707b2fa83bae3d80b5a7b72b848a2363be505fbb8b0ab
--> 2a46e4ff054d
STEP 8/11: RUN chmod +x ./docker-entrypoint.sh
--> Using cache add311b070990f6a71a74a61207a6c9f94a2f805340b13b0b05e47becb560df1
--> add311b07099
STEP 9/11: COPY backend/src/db ./shared-db
--> Using cache e08a45337d3c3d86c9312e164797ddd20d7303f0b8fda6bcef33dbc9ebb9f236
--> e08a45337d3c
STEP 10/11: EXPOSE 3001
--> Using cache dfdd333ca1ec88a07b579b52aa808b93f82f91307694957abe601bcbb499bcec
--> dfdd333ca1ec
STEP 11/11: CMD ["npm", "run", "dev"]
--> Using cache e9985ef6b07a26d03bdb8a616de9905e8fa775b914bd4b5958a73804ebb35e9a
COMMIT realstackcms_harvester
--> e9985ef6b07a
Successfully tagged localhost/realstackcms_harvester:latest
e9985ef6b07a26d03bdb8a616de9905e8fa775b914bd4b5958a73804ebb35e9a

[1;36m🚀 Démarrage détaché de PostgreSQL/PostGIS, Redis, API et Harvester (restart: always)...[0m
6256a7dad8d8f272bc10662d4742ddb710436c6baf63c673e8bc7d0bdf9e869e
5813f7eb9b94fac4970f9f576695fe1ed1d53d41586fd3eaa350caf7c4627d9c
5509c0097c6064aa8a3b1df58f1d950e67090fffa6678ae8f3f1dc2385f12deb
6d839ab1f876dd0c4c3c92ea3ab4e7042605bca8448e0c5f936acbd45d1972dc
0f6fdef340b1b59b65e9fbc71722d8ff44cf15e6dda69b976e322ea4bdded753
e1567c032e7ff1e57e73ff7f99a7863879678335b795272e35f670c958d8bf58
fe6ca48503e194dc97a280e0e24827ded141fa8302f1d1c47df1df815e57a2ad
4edb04f4d71379dc8eedbb19803606c17d0d9e4927070d18ac6e9972bafb876e
d0964937f3a7d274045e7761fff5b173d314b7c8cb57e8627102bbc4f3b713d0
realstackcms_redis_1
realstackcms_database_1
realstackcms_backend_1
realstackcms_harvester_1
realstackcms_caddy_1
⏳ Attente du port 5432 ouvert (max 120 s) ✔
⏳ Attente du port 6379 ouvert (max 60 s) ✔
⏳ Attente de l’API sur http://127.0.0.1:3000/health (max 120 s). ✔

[1;36m🌐 Build de l'export statique web (expo export → frontend/dist)...[0m

> frontend@1.0.0 build
> expo export --platform web

Using src/app as the root directory for Expo Router.
React Compiler enabled
Expo Autolinking module resolution enabled
Starting Metro Bundler

Static rendering is enabled. Learn more: https://docs.expo.dev/router/web/static-rendering/
λ Bundled 1173ms frontend/node_modules/expo/node_modules/@expo/cli/node_modules/@expo/router-server/node/render.js (884 modules)
Web Bundled 1519ms frontend/node_modules/expo-router/entry.js (1267 modules)

› web bundles (3):
_expo/static/css/animated-icon.module-eec65aa47fc61787231f45ae14d688f6.css (121B)
_expo/static/css/global-102583351484cba56fc4100a92f08bcb.css (490B)
_expo/static/js/web/entry-568ab27581ae718597af1d674978af9d.js (2.2MB)

› Static routes (23):
/ (index) (22KB)
/login (23KB)
/studio (25KB)
/_sitemap (20KB)
/+not-found (20KB)
/s/[siteSlug] (22KB)
/studio/[siteSlug]/ai (41KB)
/s/[siteSlug]/[...path] (22KB)
/studio/[siteSlug]/plus (44KB)
/studio/[siteSlug]/team (44KB)
/studio/[siteSlug]/cards (36KB)
/studio/[siteSlug]/media (38KB)
/studio/[siteSlug]/pages (42KB)
/studio/[siteSlug]/views (37KB)
/studio/[siteSlug]/mobile (38KB)
/studio/[siteSlug]/domains (42KB)
/studio/[siteSlug]/plugins (36KB)
/studio/[siteSlug]/entities (39KB)
/studio/[siteSlug]/releases (37KB)
/studio/[siteSlug]/webhooks (38KB)
/studio/[siteSlug]/components (39KB)
/studio/[siteSlug]/plugin/[name] (36KB)
/studio/[siteSlug]/content/[entityUid] (38KB)

Exported: dist

[1;36m🌐 Service du site sur http://localhost:8081 (journaux : .logs/web.log)...[0m
⏳ Attente du site sur http://127.0.0.1:8081 (max 60 s). ✔

[1;36m✅ Stack démarrée en arrière-plan (terminal libéré).[0m

[1;36m   Site web   : http://localhost:8081[0m

[1;36m   Studio     : http://localhost:8081/login[0m

[1;36m   API health : http://localhost:3000/health[0m

[1;36m   Journaux   : .logs/web.log · podman-compose -f compose.yaml logs -f[0m

[1;36m   Arrêt      : ./stop.sh[0m
- Stack locale Podman rootless (./start.sh) : demarree
- Ports actifs recharges : API=3000, HARVESTER=3001, DB=5432, REDIS=6379, WEB=8081


[1;36m▶ Syntaxe des scripts bash (start.sh, stop.sh, scripts/*)[0m

[1;36m▶ npm ci (workspaces, racine)[0m

added 960 packages in 31s

[1;36m▶ Typecheck (backend, harvester, frontend)[0m

> typecheck
> npm run typecheck --workspaces --if-present


> typecheck
> tsc --noEmit


> frontend@1.0.0 typecheck
> tsc --noEmit


> harvester@0.1.0 typecheck
> tsc --noEmit


[1;36m▶ Tests unitaires backend (node:test, mémoire)[0m

> test
> tsx --test tests/*.test.ts

TAP version 13
# Subtest: env helpers
    # Subtest: reuses fallback when port is missing or blank instead of binding port 0
    ok 1 - reuses fallback when port is missing or blank instead of binding port 0
      ---
      duration_ms: 8.821513
      type: 'test'
      ...
    # Subtest: parses CORS_ORIGINS and REDIS_URL cleanly
    ok 2 - parses CORS_ORIGINS and REDIS_URL cleanly
      ---
      duration_ms: 7.81178
      type: 'test'
      ...
    # Subtest: parses ENABLED_PLUGINS as a clean comma list
    ok 3 - parses ENABLED_PLUGINS as a clean comma list
      ---
      duration_ms: 1.106472
      type: 'test'
      ...
    1..3
ok 1 - env helpers
  ---
  duration_ms: 27.26794
  type: 'suite'
  ...
# Subtest: queue helpers
    # Subtest: normalizes queue names and avoids delimiter collisions in jobId
    ok 1 - normalizes queue names and avoids delimiter collisions in jobId
      ---
      duration_ms: 3.311784
      type: 'test'
      ...
    1..1
ok 2 - queue helpers
  ---
  duration_ms: 4.055728
  type: 'suite'
  ...
# Subtest: HTTP API core (sans plugin)
    # Subtest: reports 200 on /health when db and redis are healthy, 503 when degraded
    ok 1 - reports 200 on /health when db and redis are healthy, 503 when degraded
      ---
      duration_ms: 317.665044
      type: 'test'
      ...
    # Subtest: ne monte aucune route legacy sans plugin : 404 sur /api/locations et /api/harvest
    ok 2 - ne monte aucune route legacy sans plugin : 404 sur /api/locations et /api/harvest
      ---
      duration_ms: 23.376335
      type: 'test'
      ...
    # Subtest: applies CORS headers only for allowed origins
    ok 3 - applies CORS headers only for allowed origins
      ---
      duration_ms: 22.265851
      type: 'test'
      ...
    1..3
ok 3 - HTTP API core (sans plugin)
  ---
  duration_ms: 365.758625
  type: 'suite'
  ...
# Subtest: Phase 4 — sécurité tokens
    # Subtest: 401 sans token, 403 avec scope insuffisant, 200 avec bootstrap
    ok 1 - 401 sans token, 403 avec scope insuffisant, 200 avec bootstrap
      ---
      duration_ms: 238.653025
      type: 'test'
      ...
    1..1
ok 4 - Phase 4 — sécurité tokens
  ---
  duration_ms: 243.601344
  type: 'suite'
  ...
# Subtest: Phase 4 — blueprint IA bout en bout
    # Subtest: dryRun n’écrit rien, apply crée le site complet, idempotencyKey évite les doublons, export + rollback + MCP
    ok 1 - dryRun n’écrit rien, apply crée le site complet, idempotencyKey évite les doublons, export + rollback + MCP
      ---
      duration_ms: 132.816532
      type: 'test'
      ...
    1..1
ok 5 - Phase 4 — blueprint IA bout en bout
  ---
  duration_ms: 133.348526
  type: 'suite'
  ...
# Subtest: auth utilisateurs (register/login/refresh/logout)
    # Subtest: premier compte = admin, suivants sur invitation ; login faux mot de passe = 401
    ok 1 - premier compte = admin, suivants sur invitation ; login faux mot de passe = 401
      ---
      duration_ms: 251.961507
      type: 'test'
      ...
    # Subtest: status public (inscription du 1er admin) + session tolérante sans cookie
    ok 2 - status public (inscription du 1er admin) + session tolérante sans cookie
      ---
      duration_ms: 51.587982
      type: 'test'
      ...
    # Subtest: refresh rotatif : ancien refresh réutilisé = session révoquée (détection vol)
    ok 3 - refresh rotatif : ancien refresh réutilisé = session révoquée (détection vol)
      ---
      duration_ms: 3.905196
      type: 'test'
      ...
    # Subtest: logout révoque la session (me -> 401 ensuite)
    ok 4 - logout révoque la session (me -> 401 ensuite)
      ---
      duration_ms: 15.346513
      type: 'test'
      ...
    1..4
ok 6 - auth utilisateurs (register/login/refresh/logout)
  ---
  duration_ms: 328.044652
  type: 'suite'
  ...
# Subtest: RBAC ligne/champ
    # Subtest: field rules : masque en lecture, bloque en écriture (403 FIELD_FORBIDDEN)
    ok 1 - field rules : masque en lecture, bloque en écriture (403 FIELD_FORBIDDEN)
      ---
      duration_ms: 3.136674
      type: 'test'
      ...
    # Subtest: row rules : ownOnly filtre les documents des autres auteurs
    ok 2 - row rules : ownOnly filtre les documents des autres auteurs
      ---
      duration_ms: 0.871643
      type: 'test'
      ...
    # Subtest: user authorizer : session valide + scopes du rôle ; membre de site attache rowRules/fieldRules
    ok 3 - user authorizer : session valide + scopes du rôle ; membre de site attache rowRules/fieldRules
      ---
      duration_ms: 10.891598
      type: 'test'
      ...
    # Subtest: authorizer composite : token API d’abord, session ensuite
    ok 4 - authorizer composite : token API d’abord, session ensuite
      ---
      duration_ms: 8.238032
      type: 'test'
      ...
    1..4
ok 7 - RBAC ligne/champ
  ---
  duration_ms: 24.44232
  type: 'suite'
  ...
# Subtest: OIDC (state signé + URL d’autorisation)
    # Subtest: state HMAC vérifié/expiré/invalide + authorization URL conforme
    ok 1 - state HMAC vérifié/expiré/invalide + authorization URL conforme
      ---
      duration_ms: 5.156868
      type: 'test'
      ...
    # Subtest: login OIDC sans config = 501
    ok 2 - login OIDC sans config = 501
      ---
      duration_ms: 4.750376
      type: 'test'
      ...
    1..2
ok 8 - OIDC (state signé + URL d’autorisation)
  ---
  duration_ms: 12.883682
  type: 'suite'
  ...
# Subtest: rate limiter auth
    # Subtest: bloque au-delà du max sur la fenêtre
    ok 1 - bloque au-delà du max sur la fenêtre
      ---
      duration_ms: 11.957564
      type: 'test'
      ...
    1..1
ok 9 - rate limiter auth
  ---
  duration_ms: 12.323167
  type: 'suite'
  ...
# Subtest: hashToken / sessions (unitaire)
    # Subtest: hash sha256 stable + révocation par access token
    ok 1 - hash sha256 stable + révocation par access token
      ---
      duration_ms: 10.802287
      type: 'test'
      ...
    1..1
ok 10 - hashToken / sessions (unitaire)
  ---
  duration_ms: 11.144083
  type: 'suite'
  ...
# Subtest: Phase 3 — cartes récursives
    # Subtest: valide 3 cartes imbriquées (categorie→article→auteur) et warn DEPTH_FALLBACK_TO_CHIP au 4e niveau
    ok 1 - valide 3 cartes imbriquées (categorie→article→auteur) et warn DEPTH_FALLBACK_TO_CHIP au 4e niveau
      ---
      duration_ms: 67.244804
      type: 'test'
      ...
    # Subtest: extractPopulateFromCard génère l’arbre PopulateInput depuis les nested_card
    ok 2 - extractPopulateFromCard génère l’arbre PopulateInput depuis les nested_card
      ---
      duration_ms: 20.225483
      type: 'test'
      ...
    1..2
ok 11 - Phase 3 — cartes récursives
  ---
  duration_ms: 99.436808
  type: 'suite'
  ...
# Subtest: Phase 3 — vues, pages, render
    # Subtest: executeView fusionne query_config + filtres exposés (rejette un filtre non exposé)
    ok 1 - executeView fusionne query_config + filtres exposés (rejette un filtre non exposé)
      ---
      duration_ms: 55.949526
      type: 'test'
      ...
    # Subtest: matchPath supporte les chemins statiques et paramétrés
    ok 2 - matchPath supporte les chemins statiques et paramétrés
      ---
      duration_ms: 5.544713
      type: 'test'
      ...
    # Subtest: resolve: page statique, entity_detail, alias 301, ETag/304, sitemap.xml
    ok 3 - resolve: page statique, entity_detail, alias 301, ETag/304, sitemap.xml
      ---
      duration_ms: 276.656659
      type: 'test'
      ...
    1..3
ok 12 - Phase 3 — vues, pages, render
  ---
  duration_ms: 339.009348
  type: 'suite'
  ...
# Subtest: Chantier 9 — workflow de statuts
    # Subtest: matrice de transitions + scope RBAC + clamp TTL
    ok 1 - matrice de transitions + scope RBAC + clamp TTL
      ---
      duration_ms: 8.368212
      type: 'test'
      ...
    # Subtest: route transition : draft -> in_review -> published, transition invalide 409, événement émis
    ok 2 - route transition : draft -> in_review -> published, transition invalide 409, événement émis
      ---
      duration_ms: 326.889878
      type: 'test'
      ...
    1..2
ok 13 - Chantier 9 — workflow de statuts
  ---
  duration_ms: 343.681564
  type: 'suite'
  ...
# Subtest: Chantier 9 — verrous souples + présence
    # Subtest: acquire 201, conflit 409 (autre user), heartbeat, release, presence
    ok 1 - acquire 201, conflit 409 (autre user), heartbeat, release, presence
      ---
      duration_ms: 68.121151
      type: 'test'
      ...
    1..1
ok 14 - Chantier 9 — verrous souples + présence
  ---
  duration_ms: 68.766106
  type: 'suite'
  ...
# Subtest: Chantier 9 — diff et restauration de révisions
    # Subtest: diffData champ par champ + GET diff + POST restore sélectif
    ok 1 - diffData champ par champ + GET diff + POST restore sélectif
      ---
      duration_ms: 41.502261
      type: 'test'
      ...
    1..1
ok 15 - Chantier 9 — diff et restauration de révisions
  ---
  duration_ms: 42.301848
  type: 'suite'
  ...
# Subtest: Phase 3 lot 3.1 — composants & blocs (D08)
    # Subtest: validation Zod : blocks polymorphe (union sur _type), composant requis, type inconnu rejeté
    ok 1 - validation Zod : blocks polymorphe (union sur _type), composant requis, type inconnu rejeté
      ---
      duration_ms: 24.86951
      type: 'test'
      ...
    # Subtest: buildSearchText indexe le texte imbriqué des blocs
    ok 2 - buildSearchText indexe le texte imbriqué des blocs
      ---
      duration_ms: 1.029449
      type: 'test'
      ...
    # Subtest: dataComponentNodes : sérialise les blocs en nœuds SDUI ComponentBlock
    ok 3 - dataComponentNodes : sérialise les blocs en nœuds SDUI ComponentBlock
      ---
      duration_ms: 1.506407
      type: 'test'
      ...
    # Subtest: blueprint : export/apply des composants (création puis mise à jour idempotente)
    ok 4 - blueprint : export/apply des composants (création puis mise à jour idempotente)
      ---
      duration_ms: 8.908859
      type: 'test'
      ...
    # Subtest: routes admin CRUD composants + service documents valide les blocs via le store
    ok 5 - routes admin CRUD composants + service documents valide les blocs via le store
      ---
      duration_ms: 250.933685
      type: 'test'
      ...
    1..5
ok 16 - Phase 3 lot 3.1 — composants & blocs (D08)
  ---
  duration_ms: 293.503542
  type: 'suite'
  ...
# Subtest: Phase 2 lot 2.3 — DLQ (D17)
    # Subtest: liste les entrées par site, rejeu webhook (ré-enfile + markReplayed), purge
    ok 1 - liste les entrées par site, rejeu webhook (ré-enfile + markReplayed), purge
      ---
      duration_ms: 362.21902
      type: 'test'
      ...
    # Subtest: rejeu job générique + 404 entrée inconnue
    ok 2 - rejeu job générique + 404 entrée inconnue
      ---
      duration_ms: 21.275125
      type: 'test'
      ...
    1..2
ok 17 - Phase 2 lot 2.3 — DLQ (D17)
  ---
  duration_ms: 394.354544
  type: 'suite'
  ...
# Subtest: Phase 2 lot 2.3 — requestId & logs structurés (D17)
    # Subtest: middleware : relaie x-request-id reçu, sinon généré + header de réponse
    ok 1 - middleware : relaie x-request-id reçu, sinon généré + header de réponse
      ---
      duration_ms: 8.744136
      type: 'test'
      ...
    # Subtest: logJson émet une ligne JSON avec level/ts/requestId
    ok 2 - logJson émet une ligne JSON avec level/ts/requestId
      ---
      duration_ms: 1.68444
      type: 'test'
      ...
    1..2
ok 18 - Phase 2 lot 2.3 — requestId & logs structurés (D17)
  ---
  duration_ms: 12.738015
  type: 'suite'
  ...
# Subtest: Phase 2 — Document Service Engine
    # Subtest: reproduit la requête Strapi findMany avec filtres, tri, limit et populate
    ok 1 - reproduit la requête Strapi findMany avec filtres, tri, limit et populate
      ---
      duration_ms: 152.527112
      type: 'test'
      ...
    # Subtest: filtres composés $or + filtre sur relation imbriquée
    ok 2 - filtres composés $or + filtre sur relation imbriquée
      ---
      duration_ms: 73.633696
      type: 'test'
      ...
    # Subtest: filtre géospatial $near (filtre) + param near (tri par distance, ordre lng,lat)
    ok 3 - filtre géospatial $near (filtre) + param near (tri par distance, ordre lng,lat)
      ---
      duration_ms: 22.780688
      type: 'test'
      ...
    # Subtest: populate profond 3 niveaux + anti-cycle _circularRef sur graphe A<->B
    ok 4 - populate profond 3 niveaux + anti-cycle _circularRef sur graphe A<->B
      ---
      duration_ms: 29.512055
      type: 'test'
      ...
    # Subtest: plafonne limit 999 à 200 et rejette un champ de filtre inconnu (400 INVALID_QUERY_FIELD)
    ok 5 - plafonne limit 999 à 200 et rejette un champ de filtre inconnu (400 INVALID_QUERY_FIELD)
      ---
      duration_ms: 395.562195
      type: 'test'
      ...
    # Subtest: tri : accepte "-champ" (desc), "champ" (asc) et "champ:dir" (regression 400 sur "-age")
    ok 6 - tri : accepte "-champ" (desc), "champ" (asc) et "champ:dir" (regression 400 sur "-age")
      ---
      duration_ms: 141.230208
      type: 'test'
      ...
    # Subtest: révision immuable + rollback v1 + soft-delete via l’API REST
    ok 7 - révision immuable + rollback v1 + soft-delete via l’API REST
      ---
      duration_ms: 27.284571
      type: 'test'
      ...
    1..7
ok 19 - Phase 2 — Document Service Engine
  ---
  duration_ms: 854.665517
  type: 'suite'
  ...
# Subtest: normalisation des hôtes
    # Subtest: minuscules, sans schéma/port/slash, domaine valide requis
    ok 1 - minuscules, sans schéma/port/slash, domaine valide requis
      ---
      duration_ms: 12.596835
      type: 'test'
      ...
    1..1
ok 20 - normalisation des hôtes
  ---
  duration_ms: 23.644245
  type: 'suite'
  ...
# Subtest: service domaines
    # Subtest: crée un domaine avec jeton + instructions DNS, 404 site inconnu, 409 doublon
    ok 1 - crée un domaine avec jeton + instructions DNS, 404 site inconnu, 409 doublon
      ---
      duration_ms: 14.539351
      type: 'test'
      ...
    # Subtest: vérifie le DNS (TXT + CNAME cible) et met à jour le statut
    ok 2 - vérifie le DNS (TXT + CNAME cible) et met à jour le statut
      ---
      duration_ms: 6.234538
      type: 'test'
      ...
    # Subtest: setPrimary bascule le rôle en transaction (un seul primary)
    ok 3 - setPrimary bascule le rôle en transaction (un seul primary)
      ---
      duration_ms: 3.829127
      type: 'test'
      ...
    1..3
ok 21 - service domaines
  ---
  duration_ms: 26.829332
  type: 'suite'
  ...
# Subtest: verifyDomainOwnership (unitaire)
    # Subtest: ok si TXT contient le jeton et CNAME pointe la cible
    ok 1 - ok si TXT contient le jeton et CNAME pointe la cible
      ---
      duration_ms: 1.940969
      type: 'test'
      ...
    # Subtest: échoue si TXT absent ou CNAME ailleurs
    ok 2 - échoue si TXT absent ou CNAME ailleurs
      ---
      duration_ms: 2.328574
      type: 'test'
      ...
    1..2
ok 22 - verifyDomainOwnership (unitaire)
  ---
  duration_ms: 7.607259
  type: 'suite'
  ...
# Subtest: HTTP domaines (routes admin + resolver + tls-ask)
    # Subtest: CRUD admin + verify + primary via HTTP
    ok 1 - CRUD admin + verify + primary via HTTP
      ---
      duration_ms: 422.770656
      type: 'test'
      ...
    # Subtest: middleware Host : 301 vers le primary (chemin+query conservés) puis CORS dynamique
    ok 2 - middleware Host : 301 vers le primary (chemin+query conservés) puis CORS dynamique
      ---
      duration_ms: 20.861136
      type: 'test'
      ...
    # Subtest: tls-ask : 200 si vérifié, 403 sinon, secret timing-safe optionnel
    ok 3 - tls-ask : 200 si vérifié, 403 sinon, secret timing-safe optionnel
      ---
      duration_ms: 12.957203
      type: 'test'
      ...
    1..3
ok 23 - HTTP domaines (routes admin + resolver + tls-ask)
  ---
  duration_ms: 458.60557
  type: 'suite'
  ...
# [event-bus] handler "document.created" : Error: boom
#     at <anonymous> (/home/gamo/Bureau/Dev/realstackCMS/backend/tests/cms-events-webhooks.test.ts:19:46)
#     at Object.emit (/home/gamo/Bureau/Dev/realstackCMS/backend/src/cms/events/event-bus.ts:53:17)
#     at async TestContext.<anonymous> (/home/gamo/Bureau/Dev/realstackCMS/backend/tests/cms-events-webhooks.test.ts:20:19)
#     at async Test.run (node:internal/test_runner/test:1054:7)
#     at async Promise.all (index 0)
#     at async Suite.run (node:internal/test_runner/test:1442:7)
#     at async startSubtestAfterBootstrap (node:internal/test_runner/harness:296:3)
# [event-bus] handler "document.created" : Error: boom
#     at <anonymous> (/home/gamo/Bureau/Dev/realstackCMS/backend/tests/cms-events-webhooks.test.ts:19:46)
#     at Object.emit (/home/gamo/Bureau/Dev/realstackCMS/backend/src/cms/events/event-bus.ts:53:17)
#     at TestContext.<anonymous> (/home/gamo/Bureau/Dev/realstackCMS/backend/tests/cms-events-webhooks.test.ts:24:15)
#     at async Test.run (node:internal/test_runner/test:1054:7)
#     at async Promise.all (index 0)
#     at async Suite.run (node:internal/test_runner/test:1442:7)
#     at async startSubtestAfterBootstrap (node:internal/test_runner/harness:296:3)
# Subtest: event bus
    # Subtest: émet vers les abonnés du type et du wildcard, capture les erreurs, unsubscribe fonctionne
    ok 1 - émet vers les abonnés du type et du wildcard, capture les erreurs, unsubscribe fonctionne
      ---
      duration_ms: 25.506065
      type: 'test'
      ...
    1..1
ok 24 - event bus
  ---
  duration_ms: 30.179342
  type: 'suite'
  ...
# Subtest: signature HMAC webhooks
    # Subtest: signe/vérifie, refuse un mauvais secret, un payload altéré et un timestamp trop vieux
    ok 1 - signe/vérifie, refuse un mauvais secret, un payload altéré et un timestamp trop vieux
      ---
      duration_ms: 3.703603
      type: 'test'
      ...
    1..1
ok 25 - signature HMAC webhooks
  ---
  duration_ms: 4.142026
  type: 'suite'
  ...
# Subtest: garde SSRF
    # Subtest: bloque IP privées littérales et hôtes résolvant en privé, accepte une IP publique
    ok 1 - bloque IP privées littérales et hôtes résolvant en privé, accepte une IP publique
      ---
      duration_ms: 20.849599
      type: 'test'
      ...
    1..1
ok 26 - garde SSRF
  ---
  duration_ms: 21.304808
  type: 'suite'
  ...
# Subtest: dispatch webhooks
    # Subtest: matchWebhooks filtre par événement et wildcard
    ok 1 - matchWebhooks filtre par événement et wildcard
      ---
      duration_ms: 0.788728
      type: 'test'
      ...
    # Subtest: livre avec signature, journalise, et enfile un retry sur HTTP 500
    ok 2 - livre avec signature, journalise, et enfile un retry sur HTTP 500
      ---
      duration_ms: 137.119593
      type: 'test'
      ...
    # Subtest: compte delivered=1 sur HTTP 200 et aucun retry
    ok 3 - compte delivered=1 sur HTTP 200 et aucun retry
      ---
      duration_ms: 2.795147
      type: 'test'
      ...
    1..3
ok 27 - dispatch webhooks
  ---
  duration_ms: 142.095004
  type: 'suite'
  ...
# Subtest: HTTP webhooks admin
    # Subtest: CRUD + test + SSRF sur création (refus 127.0.0.1) + liste deliveries
    ok 1 - CRUD + test + SSRF sur création (refus 127.0.0.1) + liste deliveries
      ---
      duration_ms: 83.116913
      type: 'test'
      ...
    1..1
ok 28 - HTTP webhooks admin
  ---
  duration_ms: 84.14729
  type: 'suite'
  ...
# Subtest: expo-service (config + preview link)
    # Subtest: buildAppConfig : bundle ids + associatedDomains des domaines vérifiés
    ok 1 - buildAppConfig : bundle ids + associatedDomains des domaines vérifiés
      ---
      duration_ms: 10.049873
      type: 'test'
      ...
    # Subtest: preview link signé : vérifié OK, expire, mauvaise signature refusée
    ok 2 - preview link signé : vérifié OK, expire, mauvaise signature refusée
      ---
      duration_ms: 12.204399
      type: 'test'
      ...
    1..2
ok 29 - expo-service (config + preview link)
  ---
  duration_ms: 27.70213
  type: 'suite'
  ...
# Subtest: protocole Expo Updates
    # Subtest: parse les en-têtes standard et sélectionne la bonne réponse
    ok 1 - parse les en-têtes standard et sélectionne la bonne réponse
      ---
      duration_ms: 206.199649
      type: 'test'
      ...
    # Subtest: manifeste conforme : launchAsset + assets + extra, URL de bundle servie par le CMS
    ok 2 - manifeste conforme : launchAsset + assets + extra, URL de bundle servie par le CMS
      ---
      duration_ms: 1.577699
      type: 'test'
      ...
    1..2
ok 30 - protocole Expo Updates
  ---
  duration_ms: 208.657102
  type: 'suite'
  ...
# Subtest: SDUI (sérialiseur déclaratif Expo)
    # Subtest: sérialise en arbre Screen avec composants natifs et filtre platforms
    ok 1 - sérialise en arbre Screen avec composants natifs et filtre platforms
      ---
      duration_ms: 3.279961
      type: 'test'
      ...
    1..1
ok 31 - SDUI (sérialiseur déclaratif Expo)
  ---
  duration_ms: 3.876361
  type: 'suite'
  ...
# Subtest: HTTP hub Expo
    # Subtest: CRUD app + releases + rollback 1 clic + config + updates + preview-link
    ok 1 - CRUD app + releases + rollback 1 clic + config + updates + preview-link
      ---
      duration_ms: 207.159543
      type: 'test'
      ...
    1..1
ok 32 - HTTP hub Expo
  ---
  duration_ms: 209.931657
  type: 'suite'
  ...
# Subtest: Chantier 8 — service de locales
    # Subtest: locales activées, chaîne de fallback (cycle coupé), préfixe de route
    ok 1 - locales activées, chaîne de fallback (cycle coupé), préfixe de route
      ---
      duration_ms: 9.577368
      type: 'test'
      ...
    1..1
ok 33 - Chantier 8 — service de locales
  ---
  duration_ms: 14.870445
  type: 'suite'
  ...
# Subtest: Chantier 8 — routage par préfixe de locale
    # Subtest: render resolve : /en/hello, ?locale=en et défaut fr
    ok 1 - render resolve : /en/hello, ?locale=en et défaut fr
      ---
      duration_ms: 196.352694
      type: 'test'
      ...
    # Subtest: findOne repli sur la chaîne de fallback (en -> fr), locale non activée -> null
    ok 2 - findOne repli sur la chaîne de fallback (en -> fr), locale non activée -> null
      ---
      duration_ms: 24.637711
      type: 'test'
      ...
    1..2
ok 34 - Chantier 8 — routage par préfixe de locale
  ---
  duration_ms: 221.656639
  type: 'suite'
  ...
# Subtest: Chantier 8 — traduction (MCP cms_translate_document_blueprint)
    # Subtest: buildTranslatedData : localisés remplacés, non localisés partagés
    ok 1 - buildTranslatedData : localisés remplacés, non localisés partagés
      ---
      duration_ms: 5.899813
      type: 'test'
      ...
    # Subtest: translateDocumentDraft crée un brouillon en locale cible + émet document.translated
    ok 2 - translateDocumentDraft crée un brouillon en locale cible + émet document.translated
      ---
      duration_ms: 10.103391
      type: 'test'
      ...
    # Subtest: appel via callMcpTool (outil enregistré)
    ok 3 - appel via callMcpTool (outil enregistré)
      ---
      duration_ms: 9.334594
      type: 'test'
      ...
    1..3
ok 35 - Chantier 8 — traduction (MCP cms_translate_document_blueprint)
  ---
  duration_ms: 27.094293
  type: 'suite'
  ...
# Subtest: Chantier 8 — route REST translate
    # Subtest: POST /translate crée un brouillon en locale cible (201), 400 si locale non activée
    ok 1 - POST /translate crée un brouillon en locale cible (201), 400 si locale non activée
      ---
      duration_ms: 30.800606
      type: 'test'
      ...
    1..1
ok 36 - Chantier 8 — route REST translate
  ---
  duration_ms: 31.740735
  type: 'suite'
  ...
# Subtest: Chantier 7 — signature SigV4
    # Subtest: déterministe, format AWS4-HMAC-SHA256, sensible au payload
    ok 1 - déterministe, format AWS4-HMAC-SHA256, sensible au payload
      ---
      duration_ms: 14.422964
      type: 'test'
      ...
    1..1
ok 37 - Chantier 7 — signature SigV4
  ---
  duration_ms: 19.880481
  type: 'suite'
  ...
# Subtest: Chantier 7 — S3CompatibleDriver
    # Subtest: PUT path-style signé, GET renvoie le buffer, 404 -> STORAGE_NOT_FOUND, DELETE ok
    ok 1 - PUT path-style signé, GET renvoie le buffer, 404 -> STORAGE_NOT_FOUND, DELETE ok
      ---
      duration_ms: 158.64343
      type: 'test'
      ...
    1..1
ok 38 - Chantier 7 — S3CompatibleDriver
  ---
  duration_ms: 159.076231
  type: 'suite'
  ...
# Subtest: Chantier 7 — transformateur sharp + presets
    # Subtest: resolveTransform fusionne preset et query, valide presets et dimensions
    ok 1 - resolveTransform fusionne preset et query, valide presets et dimensions
      ---
      duration_ms: 50.835268
      type: 'test'
      ...
    # Subtest: transformBuffer recadre selon le point focal (cover) et convertit le format
    ok 2 - transformBuffer recadre selon le point focal (cover) et convertit le format
      ---
      duration_ms: 235.669647
      type: 'test'
      ...
    # Subtest: variantes mises en cache disque sous CMS_MEDIA_DIR/variants
    ok 3 - variantes mises en cache disque sous CMS_MEDIA_DIR/variants
      ---
      duration_ms: 40.56598
      type: 'test'
      ...
    1..3
ok 39 - Chantier 7 — transformateur sharp + presets
  ---
  duration_ms: 328.294766
  type: 'suite'
  ...
# Subtest: Chantier 7 — routes transform + focal
    # Subtest: GET transform (miss puis hit cache, immutable) + PATCH focal 0..1
    ok 1 - GET transform (miss puis hit cache, immutable) + PATCH focal 0..1
      ---
      duration_ms: 203.527656
      type: 'test'
      ...
    1..1
ok 40 - Chantier 7 — routes transform + focal
  ---
  duration_ms: 205.243825
  type: 'suite'
  ...
# Subtest: Chantier 7 — liste médias (DAM)
    # Subtest: GET /api/v1/cms/:site/media renvoie les médias du site
    ok 1 - GET /api/v1/cms/:site/media renvoie les médias du site
      ---
      duration_ms: 24.83927
      type: 'test'
      ...
    1..1
ok 41 - Chantier 7 — liste médias (DAM)
  ---
  duration_ms: 25.935555
  type: 'suite'
  ...
# Subtest: Phase 5 — médias (stockage + service + routes)
    # Subtest: safeResolve bloque le path traversal, storageKey n’utilise jamais le nom d’origine
    ok 1 - safeResolve bloque le path traversal, storageKey n’utilise jamais le nom d’origine
      ---
      duration_ms: 31.285821
      type: 'test'
      ...
    # Subtest: upload accepte une image, rejette MIME non autorisé (400) et fichier trop gros (413), enqueue le job
    ok 2 - upload accepte une image, rejette MIME non autorisé (400) et fichier trop gros (413), enqueue le job
      ---
      duration_ms: 78.220418
      type: 'test'
      ...
    # Subtest: routes HTTP : POST multipart 201, GET fiche, DELETE soft-delete
    ok 3 - routes HTTP : POST multipart 201, GET fiche, DELETE soft-delete
      ---
      duration_ms: 440.997181
      type: 'test'
      ...
    1..3
ok 42 - Phase 5 — médias (stockage + service + routes)
  ---
  duration_ms: 557.519263
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.3 — registre de plugins (D15)
    # Subtest: parseEnabledPlugins + loadEnabledPlugins : builtin forms, inconnu rejeté, path: chargé
    ok 1 - parseEnabledPlugins + loadEnabledPlugins : builtin forms, inconnu rejeté, path: chargé
      ---
      duration_ms: 27.711802
      type: 'test'
      ...
    # Subtest: collecteurs : slots Studio, outils MCP, workers du plugin forms
    ok 2 - collecteurs : slots Studio, outils MCP, workers du plugin forms
      ---
      duration_ms: 3.707063
      type: 'test'
      ...
    1..2
ok 43 - Phase 4 lot 4.3 — registre de plugins (D15)
  ---
  duration_ms: 40.982159
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.3 — plugin forms (D12) : service anti-spam
    # Subtest: validation, honeypot, rate-limit, soumission valide + événement
    ok 1 - validation, honeypot, rate-limit, soumission valide + événement
      ---
      duration_ms: 14.26852
      type: 'test'
      ...
    1..1
ok 44 - Phase 4 lot 4.3 — plugin forms (D12) : service anti-spam
  ---
  duration_ms: 15.038042
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.3 — routes + MCP + listing plugins (D15/D12)
    # Subtest: soumission publique 201, admin forms CRUD, /api/v1/plugins, MCP plugin tools
    ok 1 - soumission publique 201, admin forms CRUD, /api/v1/plugins, MCP plugin tools
      ---
      duration_ms: 323.181897
      type: 'test'
      ...
    1..1
ok 45 - Phase 4 lot 4.3 — routes + MCP + listing plugins (D15/D12)
  ---
  duration_ms: 323.866421
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — embeddings (D14)
    # Subtest: mockEmbed déterministe, normé, cosinus significatif sur les tokens communs
    ok 1 - mockEmbed déterministe, normé, cosinus significatif sur les tokens communs
      ---
      duration_ms: 11.677913
      type: 'test'
      ...
    # Subtest: createEmbedder : mock par défaut, openai sans clé rejeté, isEmbeddingEnabled
    ok 2 - createEmbedder : mock par défaut, openai sans clé rejeté, isEmbeddingEnabled
      ---
      duration_ms: 1.472422
      type: 'test'
      ...
    # Subtest: rrfScore : somme des 1/(k+rang)
    ok 3 - rrfScore : somme des 1/(k+rang)
      ---
      duration_ms: 0.758592
      type: 'test'
      ...
    1..3
ok 46 - Phase 4 lot 4.2 — embeddings (D14)
  ---
  duration_ms: 17.424866
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — hybridSearch RRF (D14)
    # Subtest: fusionne hit lexical + hit sémantique, hydrate le sémantique pur, exclut les brouillons
    ok 1 - fusionne hit lexical + hit sémantique, hydrate le sémantique pur, exclut les brouillons
      ---
      duration_ms: 33.188813
      type: 'test'
      ...
    1..1
ok 47 - Phase 4 lot 4.2 — hybridSearch RRF (D14)
  ---
  duration_ms: 33.8661
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — route sémantique + RBAC (D14)
    # Subtest: 401 sans token, 404 site inconnu, 200 avec filtrage des champs interdits
    ok 1 - 401 sans token, 404 site inconnu, 200 avec filtrage des champs interdits
      ---
      duration_ms: 165.342058
      type: 'test'
      ...
    1..1
ok 48 - Phase 4 lot 4.2 — route sémantique + RBAC (D14)
  ---
  duration_ms: 165.671459
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — MCP cms_semantic_search + cms_blueprint_diff (D14/D03)
    # Subtest: cms_semantic_search retourne les hits RRF
    ok 1 - cms_semantic_search retourne les hits RRF
      ---
      duration_ms: 8.627367
      type: 'test'
      ...
    # Subtest: cms_blueprint_diff : create + delete destructif avec warning
    ok 2 - cms_blueprint_diff : create + delete destructif avec warning
      ---
      duration_ms: 17.85227
      type: 'test'
      ...
    1..2
ok 49 - Phase 4 lot 4.2 — MCP cms_semantic_search + cms_blueprint_diff (D14/D03)
  ---
  duration_ms: 27.450216
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — diffBlueprints unitaire
    # Subtest: create/update/delete/unchanged + alertes destructives
    ok 1 - create/update/delete/unchanged + alertes destructives
      ---
      duration_ms: 0.999102
      type: 'test'
      ...
    1..1
ok 50 - Phase 4 lot 4.2 — diffBlueprints unitaire
  ---
  duration_ms: 1.249864
  type: 'suite'
  ...
# Subtest: Phase 3 lot 3.3 — Content Releases atomiques (D11)
    # Subtest: création + ajout d’items (snapshot) + publish atomique + rollback atomique
    ok 1 - création + ajout d’items (snapshot) + publish atomique + rollback atomique
      ---
      duration_ms: 28.510415
      type: 'test'
      ...
    # Subtest: routes : CRUD + publish + rollback + schedule (enqueue) + preview render ?releaseId= avec token
    ok 2 - routes : CRUD + publish + rollback + schedule (enqueue) + preview render ?releaseId= avec token
      ---
      duration_ms: 130.330474
      type: 'test'
      ...
    1..2
ok 51 - Phase 3 lot 3.3 — Content Releases atomiques (D11)
  ---
  duration_ms: 162.739774
  type: 'suite'
  ...
# Subtest: Phase 3 lot 3.2 — Rich-Text AST (D09)
    # Subtest: validateRichtextAst : doc valide, marques/niveaux/refs contrôlés
    ok 1 - validateRichtextAst : doc valide, marques/niveaux/refs contrôlés
      ---
      duration_ms: 11.594844
      type: 'test'
      ...
    # Subtest: extractRichtextRefs : docRef interne + mediaId image
    ok 2 - extractRichtextRefs : docRef interne + mediaId image
      ---
      duration_ms: 8.012923
      type: 'test'
      ...
    # Subtest: richtextToSdui : AST → nœud SDUI RichTextBlock, sinon null
    ok 3 - richtextToSdui : AST → nœud SDUI RichTextBlock, sinon null
      ---
      duration_ms: 2.098403
      type: 'test'
      ...
    # Subtest: service documents : AST valide accepté, AST invalide et lien mort rejetés
    ok 4 - service documents : AST valide accepté, AST invalide et lien mort rejetés
      ---
      duration_ms: 88.585401
      type: 'test'
      ...
    1..4
ok 52 - Phase 3 lot 3.2 — Rich-Text AST (D09)
  ---
  duration_ms: 122.056111
  type: 'suite'
  ...
# Subtest: Phase 1 — admin sites & schema (routes HTTP)
    # Subtest: crée un site puis 3 entités reliées avec champ inverse auto (categorie.articles)
    ok 1 - crée un site puis 3 entités reliées avec champ inverse auto (categorie.articles)
      ---
      duration_ms: 143.186668
      type: 'test'
      ...
    1..1
ok 53 - Phase 1 — admin sites & schema (routes HTTP)
  ---
  duration_ms: 147.370359
  type: 'suite'
  ...
# Subtest: Phase 1 — compilation Zod dynamique
    # Subtest: accepte un payload valide, rejette champ requis manquant, geo hors bornes, uid invalide
    ok 1 - accepte un payload valide, rejette champ requis manquant, geo hors bornes, uid invalide
      ---
      duration_ms: 7.926286
      type: 'test'
      ...
    # Subtest: invalide le cache SchemaRegistry après ajout d’un champ
    ok 2 - invalide le cache SchemaRegistry après ajout d’un champ
      ---
      duration_ms: 1.578924
      type: 'test'
      ...
    1..2
ok 54 - Phase 1 — compilation Zod dynamique
  ---
  duration_ms: 9.832984
  type: 'suite'
  ...
# Subtest: générateur de SDK TypeScript
    # Subtest: pascalCase convertit les uid
    ok 1 - pascalCase convertit les uid
      ---
      duration_ms: 2.4881
      type: 'test'
      ...
    # Subtest: génère interfaces par entité + client fetch compatible Web/Expo
    ok 2 - génère interfaces par entité + client fetch compatible Web/Expo
      ---
      duration_ms: 1.139593
      type: 'test'
      ...
    # Subtest: GET /api/v1/ai/sdk/:siteSlug renvoie le SDK (404 si site inconnu)
    ok 3 - GET /api/v1/ai/sdk/:siteSlug renvoie le SDK (404 si site inconnu)
      ---
      duration_ms: 104.310338
      type: 'test'
      ...
    1..3
ok 55 - générateur de SDK TypeScript
  ---
  duration_ms: 111.070125
  type: 'suite'
  ...
# Subtest: Live Preview SSE
    # Subtest: isPreviewEvent filtre les événements du canal
    ok 1 - isPreviewEvent filtre les événements du canal
      ---
      duration_ms: 0.370132
      type: 'test'
      ...
    # Subtest: flux SSE : heartbeat puis preview.updated du bon site uniquement, 401 sans token quand exigé
    ok 2 - flux SSE : heartbeat puis preview.updated du bon site uniquement, 401 sans token quand exigé
      ---
      duration_ms: 45.350615
      type: 'test'
      ...
    1..2
ok 56 - Live Preview SSE
  ---
  duration_ms: 46.452492
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.1 — source maps SDUI (D10)
    # Subtest: rsSourceOf : entityUid:docId:field:locale
    ok 1 - rsSourceOf : entityUid:docId:field:locale
      ---
      duration_ms: 3.218839
      type: 'test'
      ...
    # Subtest: toSdui sans sourceMap : aucun data-rs-source
    ok 2 - toSdui sans sourceMap : aucun data-rs-source
      ---
      duration_ms: 4.063281
      type: 'test'
      ...
    # Subtest: toSdui avec sourceMap : marqueurs sur DetailBlock + champs du document
    ok 3 - toSdui avec sourceMap : marqueurs sur DetailBlock + champs du document
      ---
      duration_ms: 0.802067
      type: 'test'
      ...
    # Subtest: route : sourceMap=1 → 401 sans token, 200 + marqueurs avec x-preview-token
    ok 4 - route : sourceMap=1 → 401 sans token, 200 + marqueurs avec x-preview-token
      ---
      duration_ms: 178.099869
      type: 'test'
      ...
    1..4
ok 57 - Phase 4 lot 4.1 — source maps SDUI (D10)
  ---
  duration_ms: 191.560902
  type: 'suite'
  ...
# Subtest: Phase 2 — redirect-service (unitaire)
    # Subtest: normalizeRedirectPath + compileSource (exact, wildcard, regex) + applyTarget
    ok 1 - normalizeRedirectPath + compileSource (exact, wildcard, regex) + applyTarget
      ---
      duration_ms: 3.557909
      type: 'test'
      ...
    # Subtest: matchRedirect : exact prioritaire, wildcard, 410
    ok 2 - matchRedirect : exact prioritaire, wildcard, 410
      ---
      duration_ms: 1.714395
      type: 'test'
      ...
    # Subtest: resolveChain : chaîne A→B→final, boucle → 508, 410, compteur de hits
    ok 3 - resolveChain : chaîne A→B→final, boucle → 508, 410, compteur de hits
      ---
      duration_ms: 7.190047
      type: 'test'
      ...
    # Subtest: validateRedirectInput : statut et chemins requis
    ok 4 - validateRedirectInput : statut et chemins requis
      ---
      duration_ms: 0.665123
      type: 'test'
      ...
    1..4
ok 58 - Phase 2 — redirect-service (unitaire)
  ---
  duration_ms: 15.777122
  type: 'suite'
  ...
# Subtest: Phase 2 — robots.txt & métadonnées SEO
    # Subtest: buildRobots : disallow API/studio + sitemap ; staging tout bloqué
    ok 1 - buildRobots : disallow API/studio + sitemap ; staging tout bloqué
      ---
      duration_ms: 0.818228
      type: 'test'
      ...
    # Subtest: buildSeoMeta : article (doc) vs page, canonical préfixée, hreflang, JSON-LD
    ok 2 - buildSeoMeta : article (doc) vs page, canonical préfixée, hreflang, JSON-LD
      ---
      duration_ms: 0.809844
      type: 'test'
      ...
    1..2
ok 59 - Phase 2 — robots.txt & métadonnées SEO
  ---
  duration_ms: 1.988775
  type: 'suite'
  ...
# Subtest: Phase 2 — sitemap hreflang
    # Subtest: avec hreflangFor : xmlns:xhtml + xhtml:link, brouillon exclu
    ok 1 - avec hreflangFor : xmlns:xhtml + xhtml:link, brouillon exclu
      ---
      duration_ms: 1.139261
      type: 'test'
      ...
    # Subtest: sans hreflangFor : pas de xhtml
    ok 2 - sans hreflangFor : pas de xhtml
      ---
      duration_ms: 0.435749
      type: 'test'
      ...
    1..2
ok 60 - Phase 2 — sitemap hreflang
  ---
  duration_ms: 2.146292
  type: 'suite'
  ...
# Subtest: Phase 2 — rate-limit v2 & métriques Prometheus
    # Subtest: mémoire : fenêtre glissante puis blocage avec retryAfterSec ; env sans REDIS_URL → mémoire
    ok 1 - mémoire : fenêtre glissante puis blocage avec retryAfterSec ; env sans REDIS_URL → mémoire
      ---
      duration_ms: 0.972769
      type: 'test'
      ...
    # Subtest: redis (Lua) via client factice + profils
    ok 2 - redis (Lua) via client factice + profils
      ---
      duration_ms: 1.083365
      type: 'test'
      ...
    # Subtest: métriques : compteur + rendu Prometheus
    ok 3 - métriques : compteur + rendu Prometheus
      ---
      duration_ms: 0.528201
      type: 'test'
      ...
    1..3
ok 61 - Phase 2 — rate-limit v2 & métriques Prometheus
  ---
  duration_ms: 2.850991
  type: 'suite'
  ...
# Subtest: Phase 2 — routes SEO, health & auto-301
    # Subtest: CRUD admin redirects + validation 400
    ok 1 - CRUD admin redirects + validation 400
      ---
      duration_ms: 139.831969
      type: 'test'
      ...
    # Subtest: PATCH admin redirect : met à jour cible/statut, normalise les chemins, 400 si statut invalide
    ok 2 - PATCH admin redirect : met à jour cible/statut, normalise les chemins, 400 si statut invalide
      ---
      duration_ms: 14.734915
      type: 'test'
      ...
    # Subtest: robots.txt public + résolution /redirect (301 Location, 410, null)
    ok 3 - robots.txt public + résolution /redirect (301 Location, 410, null)
      ---
      duration_ms: 6.822772
      type: 'test'
      ...
    # Subtest: render resolve suit la redirection + sitemap.xml hreflang + sondes health/metrics
    ok 4 - render resolve suit la redirection + sitemap.xml hreflang + sondes health/metrics
      ---
      duration_ms: 6.345119
      type: 'test'
      ...
    # Subtest: changement de slug publié → redirection 301 auto (sans doublon)
    ok 5 - changement de slug publié → redirection 301 auto (sans doublon)
      ---
      duration_ms: 9.518124
      type: 'test'
      ...
    1..5
ok 62 - Phase 2 — routes SEO, health & auto-301
  ---
  duration_ms: 177.832315
  type: 'suite'
  ...
# Subtest: Phase 2 lot 2.1 — SSR/ISR HTML (D06)
    # Subtest: GET /s/demo/hello renvoie un HTML complet SEO (title, meta, OG, canonical, hreflang, JSON-LD, __rs-data)
    ok 1 - GET /s/demo/hello renvoie un HTML complet SEO (title, meta, OG, canonical, hreflang, JSON-LD, __rs-data)
      ---
      duration_ms: 203.868062
      type: 'test'
      ...
    # Subtest: page entity_detail : contenu sémantique + JSON-LD Article
    ok 2 - page entity_detail : contenu sémantique + JSON-LD Article
      ---
      duration_ms: 7.659771
      type: 'test'
      ...
    # Subtest: ISR : cache HTML servi, puis invalidé par tag site (re-rendu)
    ok 3 - ISR : cache HTML servi, puis invalidé par tag site (re-rendu)
      ---
      duration_ms: 16.259828
      type: 'test'
      ...
    # Subtest: ETag/304, redirection 301 sur /s/*, 404 HTML, préfixe de locale
    ok 4 - ETag/304, redirection 301 sur /s/*, 404 HTML, préfixe de locale
      ---
      duration_ms: 10.786958
      type: 'test'
      ...
    # Subtest: renderPageHtml/renderNotFoundHtml unitaires (échappement HTML)
    ok 5 - renderPageHtml/renderNotFoundHtml unitaires (échappement HTML)
      ---
      duration_ms: 0.977785
      type: 'test'
      ...
    1..5
ok 63 - Phase 2 lot 2.1 — SSR/ISR HTML (D06)
  ---
  duration_ms: 245.508981
  type: 'suite'
  ...
# Subtest: POST /api/v1/admin/sites/:slug/views — payload Studio (régression 400)
    # Subtest: accepte cardTemplateUid: '' (aucune carte liée) — payload exact de l'écran Vues
    ok 1 - accepte cardTemplateUid: '' (aucune carte liée) — payload exact de l'écran Vues
      ---
      duration_ms: 131.270881
      type: 'test'
      ...
    # Subtest: accepte un cardTemplateUid valide (slug de carte)
    ok 2 - accepte un cardTemplateUid valide (slug de carte)
      ---
      duration_ms: 12.58021
      type: 'test'
      ...
    # Subtest: rejette toujours un cardTemplateUid invalide (400 VALIDATION_ERROR)
    ok 3 - rejette toujours un cardTemplateUid invalide (400 VALIDATION_ERROR)
      ---
      duration_ms: 7.063516
      type: 'test'
      ...
    1..3
ok 64 - POST /api/v1/admin/sites/:slug/views — payload Studio (régression 400)
  ---
  duration_ms: 154.783408
  type: 'suite'
  ...
# Subtest: Intégration PostgreSQL (migrations, filter-sql, relations, domaines)
    # Subtest: migrations 0001..0010 enregistrées dans schema_migrations
    not ok 1 - migrations 0001..0010 enregistrées dans schema_migrations
      ---
      duration_ms: 0
      type: 'test'
      location: '/home/gamo/Bureau/Dev/realstackCMS/backend/tests/integration-pg.test.ts:34:3'
      failureType: 'cancelledByParent'
      error: 'test did not finish before its parent and was cancelled'
      code: 'ERR_TEST_FAILURE'
      ...
    # Subtest: CRUD documents + filtre SQL dynamique + relations + domaine résolu par Host
    not ok 2 - CRUD documents + filtre SQL dynamique + relations + domaine résolu par Host
      ---
      duration_ms: 0
      type: 'test'
      location: '/home/gamo/Bureau/Dev/realstackCMS/backend/tests/integration-pg.test.ts:42:3'
      failureType: 'cancelledByParent'
      error: 'test did not finish before its parent and was cancelled'
      code: 'ERR_TEST_FAILURE'
      ...
    1..2
not ok 65 - Intégration PostgreSQL (migrations, filter-sql, relations, domaines)
  ---
  duration_ms: 1252.374469
  type: 'suite'
  location: '/home/gamo/Bureau/Dev/realstackCMS/backend/tests/integration-pg.test.ts:21:1'
  failureType: 'hookFailed'
  error: 'getaddrinfo ENOTFOUND database'
  code: 'ENOTFOUND'
  stack: |-
    GetAddrInfoReqWrap.onlookupall [as oncomplete] (node:dns:122:26)
  ...
1..65
# tests 141
# suites 65
# pass 139
# fail 0
# cancelled 2
# skipped 0
# todo 0
# duration_ms 14549.4646
npm error Lifecycle script `test` failed with error:
npm error code 1
npm error path /home/gamo/Bureau/Dev/realstackCMS/backend
npm error workspace backend
npm error location /home/gamo/Bureau/Dev/realstackCMS/backend
npm error command failed
npm error command sh -c tsx --test tests/*.test.ts
- Suite locale ci-local.sh : ECHEC

> test:integration
> npm --workspace backend run test:integration


> test:integration
> tsx --test tests/integration-pg.test.ts

TAP version 13
# Subtest: Intégration PostgreSQL (migrations, filter-sql, relations, domaines)
    # Subtest: migrations 0001..0010 enregistrées dans schema_migrations
    ok 1 - migrations 0001..0010 enregistrées dans schema_migrations
      ---
      duration_ms: 6.835895
      type: 'test'
      ...
    # Subtest: CRUD documents + filtre SQL dynamique + relations + domaine résolu par Host
    ok 2 - CRUD documents + filtre SQL dynamique + relations + domaine résolu par Host
      ---
      duration_ms: 301.853377
      type: 'test'
      ...
    1..2
ok 1 - Intégration PostgreSQL (migrations, filter-sql, relations, domaines)
  ---
  duration_ms: 377.479102
  type: 'suite'
  ...
1..1
# tests 2
# suites 1
# pass 2
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 1059.551672
- Tests d'integration Node/TS (npm run test:integration) : OK
[fixtures] Aucune capture brute a anonymiser (conservation du modele existant)
[browseros-qa] Serveur localhost deja actif sur http://localhost:8081
[visual-qa] Pret (HTTP 200) | routes=1 | defauts_auto=1
[browseros-qa] Sonde localhost OK. Manifeste BrowserOS pret : logs/browseros_audit_manifest.json
[browseros-qa] Rapport visuel mis a jour : docs/10_VISUAL_DEFECTS_REPORT.md
- QA Localhost & BrowserOS : OK (voir docs/10_VISUAL_DEFECTS_REPORT.md)
[improvement-loop] retenues=327 rejetees=0 top=[QA Localhost /,/login,/studio] Corriger http-error
- Boucle d'amelioration constante : synchronisee (docs/07_IMPROVEMENT_AUDIT.md)
- Stack locale : arretee proprement

Resultat global : ECHEC
