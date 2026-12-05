# Rapport de cycle 2026-12-05T02:02:32Z (cycle 5)

- Projet cible : `/home/gamo/Bureau/Dev/realstackCMS` | Mode : `code` | Modele GPU : `qwen3-coder:30b` | Budget cumule : `0.9338 USD`
- Moteur inference : `ollama` | structured_output=json_schema | ngram_spec=true | full_rewrite_max_lines=150
- Debit/usage LLM : calls=234 prompt_tokens=1914491 completion_tokens=269740 latency_ms=1936701


[1;36m🐳 Moteur de conteneurs : podman-compose[0m

[1;36m🛑 Arrêt de l'infrastructure (compose down)...[0m
Error: no container with name or ID "realstackcms_backend_1" found: no such container
Error: no container with name or ID "realstackcms_harvester_1" found: no such container
Error: no container with name or ID "realstackcms_database_1" found: no such container
Error: no container with name or ID "realstackcms_caddy_1" found: no such container
Error: no container with name or ID "realstackcms_redis_1" found: no such container
Error: no container with ID or name "realstackcms_caddy_1" found: no such container
Error: no container with ID or name "realstackcms_harvester_1" found: no such container
Error: no container with ID or name "realstackcms_backend_1" found: no such container
Error: no container with ID or name "realstackcms_database_1" found: no such container
Error: no container with ID or name "realstackcms_redis_1" found: no such container
Error: no pod with name or ID pod_realstackcms found: no such pod

[1;36m✅ Stack arrêtée.[0m

[1;36m✅ Dépendances système présentes (moteur Compose, Node 20+, npm, curl).[0m

[1;36m⚠️ Modifications locales détectées : git pull ignoré (branche ai-auto-improve).[0m

[1;36m🐳 Moteur de conteneurs : podman-compose[0m

[1;36m🔌 Ports : Web=8081 API=3000 DB=5432 Redis=6379 Harv=3001 HTTP=8080 HTTPS=8443[0m

[1;36m🔨 Build des images (cache moteur ; ~1 min la première fois)...[0m
STEP 1/11: FROM docker.io/node:20-alpine
STEP 1/8: FROM docker.io/node:20-alpine
STEP 1/3: FROM docker.io/library/postgres:16-bookworm
STEP 2/8: WORKDIR /app
STEP 2/11: WORKDIR /app
STEP 2/3: USER root
--> Using cache db6b6d4200a975cc39b60d61c22f6bb1f9fdf095d243da6e3eba2f3b5a3bfeaf
--> db6b6d4200a9
--> Using cache db6b6d4200a975cc39b60d61c22f6bb1f9fdf095d243da6e3eba2f3b5a3bfeaf
--> db6b6d4200a9
STEP 3/8: COPY package*.json ./
STEP 3/11: COPY harvester/package*.json ./
--> Using cache 10501c40298bb5ee0507627bcfc46c84fc2e4b8b5eeb4bdb4062fb51f8103340
--> 10501c40298b
STEP 3/3: RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends postgresql-16-postgis-3 postgresql-16-pgvector && rm -rf /var/lib/apt/lists/*
--> Using cache 6256a7dad8d8f272bc10662d4742ddb710436c6baf63c673e8bc7d0bdf9e869e
COMMIT realstack/postgres-pgvector-postgis:16-3.4
--> 6256a7dad8d8
Successfully tagged localhost/realstack/postgres-pgvector-postgis:16-3.4
6256a7dad8d8f272bc10662d4742ddb710436c6baf63c673e8bc7d0bdf9e869e
--> Using cache d1402559774d2ee080dc768f7c63265b53d844e449d2a7db738553dbcff746e2
--> d1402559774d
--> Using cache ebfe4891b4afdcec0d3f4085cbab1d159463681cee4d43c94fbb7e719c009378
--> ebfe4891b4af
STEP 4/8: RUN apk add --no-cache python3 make g++
STEP 4/11: RUN npm ci --no-audit --no-fund  && cat package.json package-lock.json | sha256sum | cut -d' ' -f1 > node_modules/.deps-hash
--> Using cache d4968186deca898ce97a633b21c627c4df2db3fb6308c3033aa7c2420bdedfee
--> d4968186deca
STEP 5/8: RUN npm ci --no-audit --no-fund  && cat package.json package-lock.json | sha256sum | cut -d' ' -f1 > node_modules/.deps-hash
--> Using cache 213104ae6028435687740c70b29365e9d0efa641f47d6183de2f9d3dcd26b7ab
--> 213104ae6028
STEP 5/11: COPY harvester/tsconfig.json ./
--> Using cache dd13650b2c9396bb8e28703981ae403fd2d0cc86a91d0e8b523693aad8ec693e
--> dd13650b2c93
STEP 6/8: COPY . .
--> Using cache 5e05cfa0ae1b5d9882f207f2b4748982a9effcec4c763eb976fbd5d6d3d9e6fc
--> 5e05cfa0ae1b
STEP 6/11: COPY harvester/src ./src
--> Using cache 38f7f0dd7c2c3b85c278b95c7a1a7111489a90ceea8cd66b866fd9c9161fed8f
--> 38f7f0dd7c2c
STEP 7/8: EXPOSE 3000
--> Using cache 4016fe8c4cc570602c2a52be2e5bb7191704b276d3c724c31c101fa64e4ccba1
--> 4016fe8c4cc5
STEP 8/8: CMD ["npm", "run", "dev"]
--> Using cache f6d7c22c56b4d277d1523a59785e8caa5142bc25db839b6f223051332e51b082
COMMIT realstackcms_backend
--> Using cache d75c0faf60140f1aa6cff7c190a64be47b8c1ee625833dd1d85722c4e7b998ea
--> d75c0faf6014
STEP 7/11: COPY harvester/docker-entrypoint.sh ./docker-entrypoint.sh
--> f6d7c22c56b4
Successfully tagged localhost/realstackcms_backend:latest
f6d7c22c56b4d277d1523a59785e8caa5142bc25db839b6f223051332e51b082
--> Using cache 0cb0cbd8acd6df0732ef26cda38ce4b6ceb5a099b1e035af3a178ce9d0c2d2aa
--> 0cb0cbd8acd6
STEP 8/11: RUN chmod +x ./docker-entrypoint.sh
--> Using cache d66363e542bf5baee729c61b2ee055b19476f6aaef21b3198432f40ab820ea5f
--> d66363e542bf
STEP 9/11: COPY backend/src/db ./shared-db
--> Using cache 1216c28ae8dd470e673d3a98323a84ffef67ee2279d6c83c6fb9b10e2e1964fc
--> 1216c28ae8dd
STEP 10/11: EXPOSE 3001
--> Using cache cb1b9cdd4fee47ecec7c20c03ea6ccb3ed1a2ae9d668aab129fab02715f2e823
--> cb1b9cdd4fee
STEP 11/11: CMD ["npm", "run", "dev"]
--> Using cache 65dbb3ea88e328aab66eae1d32af77107ccf501ea0446bc4e05a89bd0f245fac
COMMIT realstackcms_harvester
--> 65dbb3ea88e3
Successfully tagged localhost/realstackcms_harvester:latest
65dbb3ea88e328aab66eae1d32af77107ccf501ea0446bc4e05a89bd0f245fac

[1;36m🚀 Démarrage détaché de PostgreSQL/PostGIS, Redis, API et Harvester (restart: always)...[0m
5813f7eb9b94fac4970f9f576695fe1ed1d53d41586fd3eaa350caf7c4627d9c
5509c0097c6064aa8a3b1df58f1d950e67090fffa6678ae8f3f1dc2385f12deb
6256a7dad8d8f272bc10662d4742ddb710436c6baf63c673e8bc7d0bdf9e869e
5cebae86f50faa1aa3d9a2d0f1624335f153a6b36173588cafbcac7eada1edf8
d32b736b8c0b1de2f4d547fa4af211b2e4a47a65ac33f440abc6ffb6c7f48841
6b0a69a07a0b7115a221ac679a520df6bf2998840633f53a2fbb6bc879d1484a
ba74260eba1ea8b2dcc3b861f7541216e6c325c21d02d86d2cea7f967c8f6f5c
5105f2c90afadf9e34efae8da08816b963de0f6fd178cd74d72760f68d83ceb3
e13564d208165b3061656158f1af4f4bfa0f9cde4839f51e072ca02df9a3d3a1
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
λ Bundled 1597ms frontend/node_modules/expo/node_modules/@expo/cli/node_modules/@expo/router-server/node/render.js (856 modules)
Web Bundled 1975ms frontend/node_modules/expo-router/entry.js (1271 modules)

› web bundles (3):
_expo/static/css/animated-icon.module-eec65aa47fc61787231f45ae14d688f6.css (121B)
_expo/static/css/global-102583351484cba56fc4100a92f08bcb.css (490B)
_expo/static/js/web/entry-0b8c38ad492394c7f41e3d85e46a8e1d.js (2.2MB)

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
/studio/[siteSlug]/media (37KB)
/studio/[siteSlug]/pages (42KB)
/studio/[siteSlug]/views (37KB)
/studio/[siteSlug]/mobile (38KB)
/studio/[siteSlug]/domains (43KB)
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

added 960 packages in 27s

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
      duration_ms: 4.461148
      type: 'test'
      ...
    # Subtest: parses CORS_ORIGINS and REDIS_URL cleanly
    ok 2 - parses CORS_ORIGINS and REDIS_URL cleanly
      ---
      duration_ms: 6.203511
      type: 'test'
      ...
    # Subtest: parses ENABLED_PLUGINS as a clean comma list
    ok 3 - parses ENABLED_PLUGINS as a clean comma list
      ---
      duration_ms: 1.170887
      type: 'test'
      ...
    1..3
ok 1 - env helpers
  ---
  duration_ms: 16.489289
  type: 'suite'
  ...
# Subtest: queue helpers
    # Subtest: normalizes queue names and avoids delimiter collisions in jobId
    ok 1 - normalizes queue names and avoids delimiter collisions in jobId
      ---
      duration_ms: 1.546128
      type: 'test'
      ...
    1..1
ok 2 - queue helpers
  ---
  duration_ms: 2.449687
  type: 'suite'
  ...
# Subtest: HTTP API core (sans plugin)
    # Subtest: reports 200 on /health when db and redis are healthy, 503 when degraded
    ok 1 - reports 200 on /health when db and redis are healthy, 503 when degraded
      ---
      duration_ms: 277.169037
      type: 'test'
      ...
    # Subtest: ne monte aucune route legacy sans plugin : 404 sur /api/locations et /api/harvest
    ok 2 - ne monte aucune route legacy sans plugin : 404 sur /api/locations et /api/harvest
      ---
      duration_ms: 36.92291
      type: 'test'
      ...
    # Subtest: applies CORS headers only for allowed origins
    ok 3 - applies CORS headers only for allowed origins
      ---
      duration_ms: 15.891819
      type: 'test'
      ...
    1..3
ok 3 - HTTP API core (sans plugin)
  ---
  duration_ms: 332.109497
  type: 'suite'
  ...
# Subtest: Phase 4 — sécurité tokens
    # Subtest: 401 sans token, 403 avec scope insuffisant, 200 avec bootstrap
    ok 1 - 401 sans token, 403 avec scope insuffisant, 200 avec bootstrap
      ---
      duration_ms: 537.700803
      type: 'test'
      ...
    1..1
ok 4 - Phase 4 — sécurité tokens
  ---
  duration_ms: 544.065034
  type: 'suite'
  ...
# Subtest: Phase 4 — blueprint IA bout en bout
    # Subtest: dryRun n’écrit rien, apply crée le site complet, idempotencyKey évite les doublons, export + rollback + MCP
    ok 1 - dryRun n’écrit rien, apply crée le site complet, idempotencyKey évite les doublons, export + rollback + MCP
      ---
      duration_ms: 257.606369
      type: 'test'
      ...
    1..1
ok 5 - Phase 4 — blueprint IA bout en bout
  ---
  duration_ms: 258.411029
  type: 'suite'
  ...
# Subtest: auth utilisateurs (register/login/refresh/logout)
    # Subtest: premier compte = admin, suivants sur invitation ; login faux mot de passe = 401
    ok 1 - premier compte = admin, suivants sur invitation ; login faux mot de passe = 401
      ---
      duration_ms: 267.027345
      type: 'test'
      ...
    # Subtest: status public (inscription du 1er admin) + session tolérante sans cookie
    ok 2 - status public (inscription du 1er admin) + session tolérante sans cookie
      ---
      duration_ms: 23.575351
      type: 'test'
      ...
    # Subtest: refresh rotatif : ancien refresh réutilisé = session révoquée (détection vol)
    ok 3 - refresh rotatif : ancien refresh réutilisé = session révoquée (détection vol)
      ---
      duration_ms: 4.70165
      type: 'test'
      ...
    # Subtest: logout révoque la session (me -> 401 ensuite)
    ok 4 - logout révoque la session (me -> 401 ensuite)
      ---
      duration_ms: 19.139747
      type: 'test'
      ...
    1..4
ok 6 - auth utilisateurs (register/login/refresh/logout)
  ---
  duration_ms: 319.016769
  type: 'suite'
  ...
# Subtest: RBAC ligne/champ
    # Subtest: field rules : masque en lecture, bloque en écriture (403 FIELD_FORBIDDEN)
    ok 1 - field rules : masque en lecture, bloque en écriture (403 FIELD_FORBIDDEN)
      ---
      duration_ms: 2.961266
      type: 'test'
      ...
    # Subtest: row rules : ownOnly filtre les documents des autres auteurs
    ok 2 - row rules : ownOnly filtre les documents des autres auteurs
      ---
      duration_ms: 0.813021
      type: 'test'
      ...
    # Subtest: user authorizer : session valide + scopes du rôle ; membre de site attache rowRules/fieldRules
    ok 3 - user authorizer : session valide + scopes du rôle ; membre de site attache rowRules/fieldRules
      ---
      duration_ms: 12.32691
      type: 'test'
      ...
    # Subtest: authorizer composite : token API d’abord, session ensuite
    ok 4 - authorizer composite : token API d’abord, session ensuite
      ---
      duration_ms: 8.614341
      type: 'test'
      ...
    1..4
ok 7 - RBAC ligne/champ
  ---
  duration_ms: 26.217287
  type: 'suite'
  ...
# Subtest: OIDC (state signé + URL d’autorisation)
    # Subtest: state HMAC vérifié/expiré/invalide + authorization URL conforme
    ok 1 - state HMAC vérifié/expiré/invalide + authorization URL conforme
      ---
      duration_ms: 5.749696
      type: 'test'
      ...
    # Subtest: login OIDC sans config = 501
    ok 2 - login OIDC sans config = 501
      ---
      duration_ms: 5.221989
      type: 'test'
      ...
    1..2
ok 8 - OIDC (state signé + URL d’autorisation)
  ---
  duration_ms: 12.028339
  type: 'suite'
  ...
# Subtest: rate limiter auth
    # Subtest: bloque au-delà du max sur la fenêtre
    ok 1 - bloque au-delà du max sur la fenêtre
      ---
      duration_ms: 5.083861
      type: 'test'
      ...
    1..1
ok 9 - rate limiter auth
  ---
  duration_ms: 5.425646
  type: 'suite'
  ...
# Subtest: hashToken / sessions (unitaire)
    # Subtest: hash sha256 stable + révocation par access token
    ok 1 - hash sha256 stable + révocation par access token
      ---
      duration_ms: 4.995823
      type: 'test'
      ...
    1..1
ok 10 - hashToken / sessions (unitaire)
  ---
  duration_ms: 6.611476
  type: 'suite'
  ...
# Subtest: Phase 3 — cartes récursives
    # Subtest: valide 3 cartes imbriquées (categorie→article→auteur) et warn DEPTH_FALLBACK_TO_CHIP au 4e niveau
    ok 1 - valide 3 cartes imbriquées (categorie→article→auteur) et warn DEPTH_FALLBACK_TO_CHIP au 4e niveau
      ---
      duration_ms: 28.42781
      type: 'test'
      ...
    # Subtest: extractPopulateFromCard génère l’arbre PopulateInput depuis les nested_card
    ok 2 - extractPopulateFromCard génère l’arbre PopulateInput depuis les nested_card
      ---
      duration_ms: 5.749969
      type: 'test'
      ...
    1..2
ok 11 - Phase 3 — cartes récursives
  ---
  duration_ms: 38.264
  type: 'suite'
  ...
# Subtest: Phase 3 — vues, pages, render
    # Subtest: executeView fusionne query_config + filtres exposés (rejette un filtre non exposé)
    ok 1 - executeView fusionne query_config + filtres exposés (rejette un filtre non exposé)
      ---
      duration_ms: 37.652291
      type: 'test'
      ...
    # Subtest: matchPath supporte les chemins statiques et paramétrés
    ok 2 - matchPath supporte les chemins statiques et paramétrés
      ---
      duration_ms: 5.875854
      type: 'test'
      ...
    # Subtest: resolve: page statique, entity_detail, alias 301, ETag/304, sitemap.xml
    ok 3 - resolve: page statique, entity_detail, alias 301, ETag/304, sitemap.xml
      ---
      duration_ms: 294.137404
      type: 'test'
      ...
    1..3
ok 12 - Phase 3 — vues, pages, render
  ---
  duration_ms: 339.506503
  type: 'suite'
  ...
# Subtest: Chantier 9 — workflow de statuts
    # Subtest: matrice de transitions + scope RBAC + clamp TTL
    ok 1 - matrice de transitions + scope RBAC + clamp TTL
      ---
      duration_ms: 5.101313
      type: 'test'
      ...
    # Subtest: route transition : draft -> in_review -> published, transition invalide 409, événement émis
    ok 2 - route transition : draft -> in_review -> published, transition invalide 409, événement émis
      ---
      duration_ms: 287.738247
      type: 'test'
      ...
    1..2
ok 13 - Chantier 9 — workflow de statuts
  ---
  duration_ms: 296.562125
  type: 'suite'
  ...
# Subtest: Chantier 9 — verrous souples + présence
    # Subtest: acquire 201, conflit 409 (autre user), heartbeat, release, presence
    ok 1 - acquire 201, conflit 409 (autre user), heartbeat, release, presence
      ---
      duration_ms: 48.476587
      type: 'test'
      ...
    1..1
ok 14 - Chantier 9 — verrous souples + présence
  ---
  duration_ms: 49.026488
  type: 'suite'
  ...
# Subtest: Chantier 9 — diff et restauration de révisions
    # Subtest: diffData champ par champ + GET diff + POST restore sélectif
    ok 1 - diffData champ par champ + GET diff + POST restore sélectif
      ---
      duration_ms: 44.111064
      type: 'test'
      ...
    1..1
ok 15 - Chantier 9 — diff et restauration de révisions
  ---
  duration_ms: 44.635748
  type: 'suite'
  ...
# Subtest: Phase 3 lot 3.1 — composants & blocs (D08)
    # Subtest: validation Zod : blocks polymorphe (union sur _type), composant requis, type inconnu rejeté
    ok 1 - validation Zod : blocks polymorphe (union sur _type), composant requis, type inconnu rejeté
      ---
      duration_ms: 45.654644
      type: 'test'
      ...
    # Subtest: buildSearchText indexe le texte imbriqué des blocs
    ok 2 - buildSearchText indexe le texte imbriqué des blocs
      ---
      duration_ms: 1.691425
      type: 'test'
      ...
    # Subtest: dataComponentNodes : sérialise les blocs en nœuds SDUI ComponentBlock
    ok 3 - dataComponentNodes : sérialise les blocs en nœuds SDUI ComponentBlock
      ---
      duration_ms: 1.897462
      type: 'test'
      ...
    # Subtest: blueprint : export/apply des composants (création puis mise à jour idempotente)
    ok 4 - blueprint : export/apply des composants (création puis mise à jour idempotente)
      ---
      duration_ms: 14.450046
      type: 'test'
      ...
    # Subtest: routes admin CRUD composants + service documents valide les blocs via le store
    ok 5 - routes admin CRUD composants + service documents valide les blocs via le store
      ---
      duration_ms: 393.741006
      type: 'test'
      ...
    1..5
ok 16 - Phase 3 lot 3.1 — composants & blocs (D08)
  ---
  duration_ms: 467.171547
  type: 'suite'
  ...
# Subtest: Phase 2 lot 2.3 — DLQ (D17)
    # Subtest: liste les entrées par site, rejeu webhook (ré-enfile + markReplayed), purge
    ok 1 - liste les entrées par site, rejeu webhook (ré-enfile + markReplayed), purge
      ---
      duration_ms: 244.757732
      type: 'test'
      ...
    # Subtest: rejeu job générique + 404 entrée inconnue
    ok 2 - rejeu job générique + 404 entrée inconnue
      ---
      duration_ms: 12.324314
      type: 'test'
      ...
    1..2
ok 17 - Phase 2 lot 2.3 — DLQ (D17)
  ---
  duration_ms: 261.019029
  type: 'suite'
  ...
# Subtest: Phase 2 lot 2.3 — requestId & logs structurés (D17)
    # Subtest: middleware : relaie x-request-id reçu, sinon généré + header de réponse
    ok 1 - middleware : relaie x-request-id reçu, sinon généré + header de réponse
      ---
      duration_ms: 5.972207
      type: 'test'
      ...
    # Subtest: logJson émet une ligne JSON avec level/ts/requestId
    ok 2 - logJson émet une ligne JSON avec level/ts/requestId
      ---
      duration_ms: 1.283973
      type: 'test'
      ...
    1..2
ok 18 - Phase 2 lot 2.3 — requestId & logs structurés (D17)
  ---
  duration_ms: 8.454962
  type: 'suite'
  ...
# Subtest: Phase 2 — Document Service Engine
    # Subtest: reproduit la requête Strapi findMany avec filtres, tri, limit et populate
    ok 1 - reproduit la requête Strapi findMany avec filtres, tri, limit et populate
      ---
      duration_ms: 184.048058
      type: 'test'
      ...
    # Subtest: filtres composés $or + filtre sur relation imbriquée
    ok 2 - filtres composés $or + filtre sur relation imbriquée
      ---
      duration_ms: 86.745348
      type: 'test'
      ...
    # Subtest: filtre géospatial $near (filtre) + param near (tri par distance, ordre lng,lat)
    ok 3 - filtre géospatial $near (filtre) + param near (tri par distance, ordre lng,lat)
      ---
      duration_ms: 38.632306
      type: 'test'
      ...
    # Subtest: populate profond 3 niveaux + anti-cycle _circularRef sur graphe A<->B
    ok 4 - populate profond 3 niveaux + anti-cycle _circularRef sur graphe A<->B
      ---
      duration_ms: 49.988853
      type: 'test'
      ...
    # Subtest: plafonne limit 999 à 200 et rejette un champ de filtre inconnu (400 INVALID_QUERY_FIELD)
    ok 5 - plafonne limit 999 à 200 et rejette un champ de filtre inconnu (400 INVALID_QUERY_FIELD)
      ---
      duration_ms: 289.32714
      type: 'test'
      ...
    # Subtest: tri : accepte "-champ" (desc), "champ" (asc) et "champ:dir" (regression 400 sur "-age")
    ok 6 - tri : accepte "-champ" (desc), "champ" (asc) et "champ:dir" (regression 400 sur "-age")
      ---
      duration_ms: 72.147583
      type: 'test'
      ...
    # Subtest: révision immuable + rollback v1 + soft-delete via l’API REST
    ok 7 - révision immuable + rollback v1 + soft-delete via l’API REST
      ---
      duration_ms: 23.807881
      type: 'test'
      ...
    1..7
ok 19 - Phase 2 — Document Service Engine
  ---
  duration_ms: 759.590943
  type: 'suite'
  ...
# Subtest: normalisation des hôtes
    # Subtest: minuscules, sans schéma/port/slash, domaine valide requis
    ok 1 - minuscules, sans schéma/port/slash, domaine valide requis
      ---
      duration_ms: 5.724235
      type: 'test'
      ...
    1..1
ok 20 - normalisation des hôtes
  ---
  duration_ms: 9.588621
  type: 'suite'
  ...
# Subtest: service domaines
    # Subtest: crée un domaine avec jeton + instructions DNS, 404 site inconnu, 409 doublon
    ok 1 - crée un domaine avec jeton + instructions DNS, 404 site inconnu, 409 doublon
      ---
      duration_ms: 8.507435
      type: 'test'
      ...
    # Subtest: vérifie le DNS (TXT + CNAME cible) et met à jour le statut
    ok 2 - vérifie le DNS (TXT + CNAME cible) et met à jour le statut
      ---
      duration_ms: 3.619718
      type: 'test'
      ...
    # Subtest: setPrimary bascule le rôle en transaction (un seul primary)
    ok 3 - setPrimary bascule le rôle en transaction (un seul primary)
      ---
      duration_ms: 2.393582
      type: 'test'
      ...
    1..3
ok 21 - service domaines
  ---
  duration_ms: 15.661558
  type: 'suite'
  ...
# Subtest: verifyDomainOwnership (unitaire)
    # Subtest: ok si TXT contient le jeton et CNAME pointe la cible
    ok 1 - ok si TXT contient le jeton et CNAME pointe la cible
      ---
      duration_ms: 0.915585
      type: 'test'
      ...
    # Subtest: échoue si TXT absent ou CNAME ailleurs
    ok 2 - échoue si TXT absent ou CNAME ailleurs
      ---
      duration_ms: 1.045268
      type: 'test'
      ...
    1..2
ok 22 - verifyDomainOwnership (unitaire)
  ---
  duration_ms: 31.708421
  type: 'suite'
  ...
# Subtest: HTTP domaines (routes admin + resolver + tls-ask)
    # Subtest: CRUD admin + verify + primary via HTTP
    ok 1 - CRUD admin + verify + primary via HTTP
      ---
      duration_ms: 451.349301
      type: 'test'
      ...
    # Subtest: middleware Host : 301 vers le primary (chemin+query conservés) puis CORS dynamique
    ok 2 - middleware Host : 301 vers le primary (chemin+query conservés) puis CORS dynamique
      ---
      duration_ms: 25.38558
      type: 'test'
      ...
    # Subtest: tls-ask : 200 si vérifié, 403 sinon, secret timing-safe optionnel
    ok 3 - tls-ask : 200 si vérifié, 403 sinon, secret timing-safe optionnel
      ---
      duration_ms: 31.396574
      type: 'test'
      ...
    1..3
ok 23 - HTTP domaines (routes admin + resolver + tls-ask)
  ---
  duration_ms: 511.726333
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
      duration_ms: 45.220478
      type: 'test'
      ...
    1..1
ok 24 - event bus
  ---
  duration_ms: 53.260286
  type: 'suite'
  ...
# Subtest: signature HMAC webhooks
    # Subtest: signe/vérifie, refuse un mauvais secret, un payload altéré et un timestamp trop vieux
    ok 1 - signe/vérifie, refuse un mauvais secret, un payload altéré et un timestamp trop vieux
      ---
      duration_ms: 3.812703
      type: 'test'
      ...
    1..1
ok 25 - signature HMAC webhooks
  ---
  duration_ms: 4.524406
  type: 'suite'
  ...
# Subtest: garde SSRF
    # Subtest: bloque IP privées littérales et hôtes résolvant en privé, accepte une IP publique
    ok 1 - bloque IP privées littérales et hôtes résolvant en privé, accepte une IP publique
      ---
      duration_ms: 65.39253
      type: 'test'
      ...
    1..1
ok 26 - garde SSRF
  ---
  duration_ms: 66.132313
  type: 'suite'
  ...
# Subtest: dispatch webhooks
    # Subtest: matchWebhooks filtre par événement et wildcard
    ok 1 - matchWebhooks filtre par événement et wildcard
      ---
      duration_ms: 9.8888
      type: 'test'
      ...
    # Subtest: livre avec signature, journalise, et enfile un retry sur HTTP 500
    ok 2 - livre avec signature, journalise, et enfile un retry sur HTTP 500
      ---
      duration_ms: 233.485281
      type: 'test'
      ...
    # Subtest: compte delivered=1 sur HTTP 200 et aucun retry
    ok 3 - compte delivered=1 sur HTTP 200 et aucun retry
      ---
      duration_ms: 4.716163
      type: 'test'
      ...
    1..3
ok 27 - dispatch webhooks
  ---
  duration_ms: 249.399983
  type: 'suite'
  ...
# Subtest: HTTP webhooks admin
    # Subtest: CRUD + test + SSRF sur création (refus 127.0.0.1) + liste deliveries
    ok 1 - CRUD + test + SSRF sur création (refus 127.0.0.1) + liste deliveries
      ---
      duration_ms: 94.964882
      type: 'test'
      ...
    1..1
ok 28 - HTTP webhooks admin
  ---
  duration_ms: 95.796269
  type: 'suite'
  ...
# Subtest: expo-service (config + preview link)
    # Subtest: buildAppConfig : bundle ids + associatedDomains des domaines vérifiés
    ok 1 - buildAppConfig : bundle ids + associatedDomains des domaines vérifiés
      ---
      duration_ms: 9.985913
      type: 'test'
      ...
    # Subtest: preview link signé : vérifié OK, expire, mauvaise signature refusée
    ok 2 - preview link signé : vérifié OK, expire, mauvaise signature refusée
      ---
      duration_ms: 3.607878
      type: 'test'
      ...
    1..2
ok 29 - expo-service (config + preview link)
  ---
  duration_ms: 18.174905
  type: 'suite'
  ...
# Subtest: protocole Expo Updates
    # Subtest: parse les en-têtes standard et sélectionne la bonne réponse
    ok 1 - parse les en-têtes standard et sélectionne la bonne réponse
      ---
      duration_ms: 133.103242
      type: 'test'
      ...
    # Subtest: manifeste conforme : launchAsset + assets + extra, URL de bundle servie par le CMS
    ok 2 - manifeste conforme : launchAsset + assets + extra, URL de bundle servie par le CMS
      ---
      duration_ms: 0.966347
      type: 'test'
      ...
    1..2
ok 30 - protocole Expo Updates
  ---
  duration_ms: 134.714939
  type: 'suite'
  ...
# Subtest: SDUI (sérialiseur déclaratif Expo)
    # Subtest: sérialise en arbre Screen avec composants natifs et filtre platforms
    ok 1 - sérialise en arbre Screen avec composants natifs et filtre platforms
      ---
      duration_ms: 2.239008
      type: 'test'
      ...
    1..1
ok 31 - SDUI (sérialiseur déclaratif Expo)
  ---
  duration_ms: 2.661359
  type: 'suite'
  ...
# Subtest: HTTP hub Expo
    # Subtest: CRUD app + releases + rollback 1 clic + config + updates + preview-link
    ok 1 - CRUD app + releases + rollback 1 clic + config + updates + preview-link
      ---
      duration_ms: 113.268609
      type: 'test'
      ...
    1..1
ok 32 - HTTP hub Expo
  ---
  duration_ms: 114.475273
  type: 'suite'
  ...
# Subtest: Chantier 8 — service de locales
    # Subtest: locales activées, chaîne de fallback (cycle coupé), préfixe de route
    ok 1 - locales activées, chaîne de fallback (cycle coupé), préfixe de route
      ---
      duration_ms: 8.616525
      type: 'test'
      ...
    1..1
ok 33 - Chantier 8 — service de locales
  ---
  duration_ms: 11.755027
  type: 'suite'
  ...
# Subtest: Chantier 8 — routage par préfixe de locale
    # Subtest: render resolve : /en/hello, ?locale=en et défaut fr
    ok 1 - render resolve : /en/hello, ?locale=en et défaut fr
      ---
      duration_ms: 311.371555
      type: 'test'
      ...
    # Subtest: findOne repli sur la chaîne de fallback (en -> fr), locale non activée -> null
    ok 2 - findOne repli sur la chaîne de fallback (en -> fr), locale non activée -> null
      ---
      duration_ms: 31.735896
      type: 'test'
      ...
    1..2
ok 34 - Chantier 8 — routage par préfixe de locale
  ---
  duration_ms: 343.758763
  type: 'suite'
  ...
# Subtest: Chantier 8 — traduction (MCP cms_translate_document_blueprint)
    # Subtest: buildTranslatedData : localisés remplacés, non localisés partagés
    ok 1 - buildTranslatedData : localisés remplacés, non localisés partagés
      ---
      duration_ms: 3.896057
      type: 'test'
      ...
    # Subtest: translateDocumentDraft crée un brouillon en locale cible + émet document.translated
    ok 2 - translateDocumentDraft crée un brouillon en locale cible + émet document.translated
      ---
      duration_ms: 26.487405
      type: 'test'
      ...
    # Subtest: appel via callMcpTool (outil enregistré)
    ok 3 - appel via callMcpTool (outil enregistré)
      ---
      duration_ms: 9.55655
      type: 'test'
      ...
    1..3
ok 35 - Chantier 8 — traduction (MCP cms_translate_document_blueprint)
  ---
  duration_ms: 42.798097
  type: 'suite'
  ...
# Subtest: Chantier 8 — route REST translate
    # Subtest: POST /translate crée un brouillon en locale cible (201), 400 si locale non activée
    ok 1 - POST /translate crée un brouillon en locale cible (201), 400 si locale non activée
      ---
      duration_ms: 26.941159
      type: 'test'
      ...
    1..1
ok 36 - Chantier 8 — route REST translate
  ---
  duration_ms: 27.799374
  type: 'suite'
  ...
# Subtest: Chantier 7 — signature SigV4
    # Subtest: déterministe, format AWS4-HMAC-SHA256, sensible au payload
    ok 1 - déterministe, format AWS4-HMAC-SHA256, sensible au payload
      ---
      duration_ms: 20.346237
      type: 'test'
      ...
    1..1
ok 37 - Chantier 7 — signature SigV4
  ---
  duration_ms: 27.80163
  type: 'suite'
  ...
# Subtest: Chantier 7 — S3CompatibleDriver
    # Subtest: PUT path-style signé, GET renvoie le buffer, 404 -> STORAGE_NOT_FOUND, DELETE ok
    ok 1 - PUT path-style signé, GET renvoie le buffer, 404 -> STORAGE_NOT_FOUND, DELETE ok
      ---
      duration_ms: 260.38352
      type: 'test'
      ...
    1..1
ok 38 - Chantier 7 — S3CompatibleDriver
  ---
  duration_ms: 261.139989
  type: 'suite'
  ...
# Subtest: Chantier 7 — transformateur sharp + presets
    # Subtest: resolveTransform fusionne preset et query, valide presets et dimensions
    ok 1 - resolveTransform fusionne preset et query, valide presets et dimensions
      ---
      duration_ms: 22.620424
      type: 'test'
      ...
    # Subtest: transformBuffer recadre selon le point focal (cover) et convertit le format
    ok 2 - transformBuffer recadre selon le point focal (cover) et convertit le format
      ---
      duration_ms: 287.503047
      type: 'test'
      ...
    # Subtest: variantes mises en cache disque sous CMS_MEDIA_DIR/variants
    ok 3 - variantes mises en cache disque sous CMS_MEDIA_DIR/variants
      ---
      duration_ms: 30.005794
      type: 'test'
      ...
    1..3
ok 39 - Chantier 7 — transformateur sharp + presets
  ---
  duration_ms: 341.710546
  type: 'suite'
  ...
# Subtest: Chantier 7 — routes transform + focal
    # Subtest: GET transform (miss puis hit cache, immutable) + PATCH focal 0..1
    ok 1 - GET transform (miss puis hit cache, immutable) + PATCH focal 0..1
      ---
      duration_ms: 232.069849
      type: 'test'
      ...
    1..1
ok 40 - Chantier 7 — routes transform + focal
  ---
  duration_ms: 233.729251
  type: 'suite'
  ...
# Subtest: Chantier 7 — liste médias (DAM)
    # Subtest: GET /api/v1/cms/:site/media renvoie les médias du site
    ok 1 - GET /api/v1/cms/:site/media renvoie les médias du site
      ---
      duration_ms: 55.636599
      type: 'test'
      ...
    1..1
ok 41 - Chantier 7 — liste médias (DAM)
  ---
  duration_ms: 56.721389
  type: 'suite'
  ...
# Subtest: Phase 5 — médias (stockage + service + routes)
    # Subtest: safeResolve bloque le path traversal, storageKey n’utilise jamais le nom d’origine
    ok 1 - safeResolve bloque le path traversal, storageKey n’utilise jamais le nom d’origine
      ---
      duration_ms: 70.094247
      type: 'test'
      ...
    # Subtest: upload accepte une image, rejette MIME non autorisé (400) et fichier trop gros (413), enqueue le job
    ok 2 - upload accepte une image, rejette MIME non autorisé (400) et fichier trop gros (413), enqueue le job
      ---
      duration_ms: 50.359285
      type: 'test'
      ...
    # Subtest: routes HTTP : POST multipart 201, GET fiche, DELETE soft-delete
    ok 3 - routes HTTP : POST multipart 201, GET fiche, DELETE soft-delete
      ---
      duration_ms: 619.449004
      type: 'test'
      ...
    1..3
ok 42 - Phase 5 — médias (stockage + service + routes)
  ---
  duration_ms: 748.880817
  type: 'suite'
  ...
# Subtest: generateOpenApi (OpenAPI 3.1 complet)
    # Subtest: expose les routes système et génère les schémas JSON par entité
    ok 1 - expose les routes système et génère les schémas JSON par entité
      ---
      duration_ms: 58.371649
      type: 'test'
      ...
    1..1
ok 43 - generateOpenApi (OpenAPI 3.1 complet)
  ---
  duration_ms: 73.671198
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.3 — registre de plugins (D15)
    # Subtest: parseEnabledPlugins + loadEnabledPlugins : builtin forms, inconnu rejeté, path: chargé
    ok 1 - parseEnabledPlugins + loadEnabledPlugins : builtin forms, inconnu rejeté, path: chargé
      ---
      duration_ms: 21.555823
      type: 'test'
      ...
    # Subtest: collecteurs : slots Studio, outils MCP, workers du plugin forms
    ok 2 - collecteurs : slots Studio, outils MCP, workers du plugin forms
      ---
      duration_ms: 9.146275
      type: 'test'
      ...
    1..2
ok 44 - Phase 4 lot 4.3 — registre de plugins (D15)
  ---
  duration_ms: 44.599154
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.3 — plugin forms (D12) : service anti-spam
    # Subtest: validation, honeypot, rate-limit, soumission valide + événement
    ok 1 - validation, honeypot, rate-limit, soumission valide + événement
      ---
      duration_ms: 8.085648
      type: 'test'
      ...
    1..1
ok 45 - Phase 4 lot 4.3 — plugin forms (D12) : service anti-spam
  ---
  duration_ms: 8.508433
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.3 — routes + MCP + listing plugins (D15/D12)
    # Subtest: soumission publique 201, admin forms CRUD, /api/v1/plugins, MCP plugin tools
    ok 1 - soumission publique 201, admin forms CRUD, /api/v1/plugins, MCP plugin tools
      ---
      duration_ms: 461.213481
      type: 'test'
      ...
    1..1
ok 46 - Phase 4 lot 4.3 — routes + MCP + listing plugins (D15/D12)
  ---
  duration_ms: 461.741104
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — embeddings (D14)
    # Subtest: mockEmbed déterministe, normé, cosinus significatif sur les tokens communs
    ok 1 - mockEmbed déterministe, normé, cosinus significatif sur les tokens communs
      ---
      duration_ms: 17.2044
      type: 'test'
      ...
    # Subtest: createEmbedder : mock par défaut, openai sans clé rejeté, isEmbeddingEnabled
    ok 2 - createEmbedder : mock par défaut, openai sans clé rejeté, isEmbeddingEnabled
      ---
      duration_ms: 3.199098
      type: 'test'
      ...
    # Subtest: rrfScore : somme des 1/(k+rang)
    ok 3 - rrfScore : somme des 1/(k+rang)
      ---
      duration_ms: 1.496024
      type: 'test'
      ...
    1..3
ok 47 - Phase 4 lot 4.2 — embeddings (D14)
  ---
  duration_ms: 28.345359
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — hybridSearch RRF (D14)
    # Subtest: fusionne hit lexical + hit sémantique, hydrate le sémantique pur, exclut les brouillons
    ok 1 - fusionne hit lexical + hit sémantique, hydrate le sémantique pur, exclut les brouillons
      ---
      duration_ms: 83.361629
      type: 'test'
      ...
    1..1
ok 48 - Phase 4 lot 4.2 — hybridSearch RRF (D14)
  ---
  duration_ms: 84.931726
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — route sémantique + RBAC (D14)
    # Subtest: 401 sans token, 404 site inconnu, 200 avec filtrage des champs interdits
    ok 1 - 401 sans token, 404 site inconnu, 200 avec filtrage des champs interdits
      ---
      duration_ms: 311.538301
      type: 'test'
      ...
    1..1
ok 49 - Phase 4 lot 4.2 — route sémantique + RBAC (D14)
  ---
  duration_ms: 312.373343
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — MCP cms_semantic_search + cms_blueprint_diff (D14/D03)
    # Subtest: cms_semantic_search retourne les hits RRF
    ok 1 - cms_semantic_search retourne les hits RRF
      ---
      duration_ms: 19.620104
      type: 'test'
      ...
    # Subtest: cms_blueprint_diff : create + delete destructif avec warning
    ok 2 - cms_blueprint_diff : create + delete destructif avec warning
      ---
      duration_ms: 45.880733
      type: 'test'
      ...
    1..2
ok 50 - Phase 4 lot 4.2 — MCP cms_semantic_search + cms_blueprint_diff (D14/D03)
  ---
  duration_ms: 68.603214
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — diffBlueprints unitaire
    # Subtest: create/update/delete/unchanged + alertes destructives
    ok 1 - create/update/delete/unchanged + alertes destructives
      ---
      duration_ms: 2.265016
      type: 'test'
      ...
    1..1
ok 51 - Phase 4 lot 4.2 — diffBlueprints unitaire
  ---
  duration_ms: 2.777084
  type: 'suite'
  ...
# Subtest: Phase 3 lot 3.3 — Content Releases atomiques (D11)
    # Subtest: création + ajout d’items (snapshot) + publish atomique + rollback atomique
    ok 1 - création + ajout d’items (snapshot) + publish atomique + rollback atomique
      ---
      duration_ms: 89.856113
      type: 'test'
      ...
    # Subtest: routes : CRUD + publish + rollback + schedule (enqueue) + preview render ?releaseId= avec token
    ok 2 - routes : CRUD + publish + rollback + schedule (enqueue) + preview render ?releaseId= avec token
      ---
      duration_ms: 244.329011
      type: 'test'
      ...
    1..2
ok 52 - Phase 3 lot 3.3 — Content Releases atomiques (D11)
  ---
  duration_ms: 345.25124
  type: 'suite'
  ...
# Subtest: Phase 3 lot 3.2 — Rich-Text AST (D09)
    # Subtest: validateRichtextAst : doc valide, marques/niveaux/refs contrôlés
    ok 1 - validateRichtextAst : doc valide, marques/niveaux/refs contrôlés
      ---
      duration_ms: 5.171831
      type: 'test'
      ...
    # Subtest: extractRichtextRefs : docRef interne + mediaId image
    ok 2 - extractRichtextRefs : docRef interne + mediaId image
      ---
      duration_ms: 5.307313
      type: 'test'
      ...
    # Subtest: richtextToSdui : AST → nœud SDUI RichTextBlock, sinon null
    ok 3 - richtextToSdui : AST → nœud SDUI RichTextBlock, sinon null
      ---
      duration_ms: 1.062663
      type: 'test'
      ...
    # Subtest: service documents : AST valide accepté, AST invalide et lien mort rejetés
    ok 4 - service documents : AST valide accepté, AST invalide et lien mort rejetés
      ---
      duration_ms: 45.320056
      type: 'test'
      ...
    1..4
ok 53 - Phase 3 lot 3.2 — Rich-Text AST (D09)
  ---
  duration_ms: 62.382153
  type: 'suite'
  ...
# Subtest: Phase 1 — admin sites & schema (routes HTTP)
    # Subtest: crée un site puis 3 entités reliées avec champ inverse auto (categorie.articles)
    ok 1 - crée un site puis 3 entités reliées avec champ inverse auto (categorie.articles)
      ---
      duration_ms: 319.493558
      type: 'test'
      ...
    1..1
ok 54 - Phase 1 — admin sites & schema (routes HTTP)
  ---
  duration_ms: 326.56603
  type: 'suite'
  ...
# Subtest: Phase 1 — compilation Zod dynamique
    # Subtest: accepte un payload valide, rejette champ requis manquant, geo hors bornes, uid invalide
    ok 1 - accepte un payload valide, rejette champ requis manquant, geo hors bornes, uid invalide
      ---
      duration_ms: 31.968994
      type: 'test'
      ...
    # Subtest: invalide le cache SchemaRegistry après ajout d’un champ
    ok 2 - invalide le cache SchemaRegistry après ajout d’un champ
      ---
      duration_ms: 4.659451
      type: 'test'
      ...
    1..2
ok 55 - Phase 1 — compilation Zod dynamique
  ---
  duration_ms: 37.699964
  type: 'suite'
  ...
# Subtest: générateur de SDK TypeScript
    # Subtest: pascalCase convertit les uid
    ok 1 - pascalCase convertit les uid
      ---
      duration_ms: 6.365009
      type: 'test'
      ...
    # Subtest: génère interfaces par entité + client fetch compatible Web/Expo
    ok 2 - génère interfaces par entité + client fetch compatible Web/Expo
      ---
      duration_ms: 2.336648
      type: 'test'
      ...
    # Subtest: GET /api/v1/ai/sdk/:siteSlug renvoie le SDK (404 si site inconnu)
    ok 3 - GET /api/v1/ai/sdk/:siteSlug renvoie le SDK (404 si site inconnu)
      ---
      duration_ms: 219.838957
      type: 'test'
      ...
    1..3
ok 56 - générateur de SDK TypeScript
  ---
  duration_ms: 234.54834
  type: 'suite'
  ...
# Subtest: Live Preview SSE
    # Subtest: isPreviewEvent filtre les événements du canal
    ok 1 - isPreviewEvent filtre les événements du canal
      ---
      duration_ms: 0.837569
      type: 'test'
      ...
    # Subtest: flux SSE : heartbeat puis preview.updated du bon site uniquement, 401 sans token quand exigé
    ok 2 - flux SSE : heartbeat puis preview.updated du bon site uniquement, 401 sans token quand exigé
      ---
      duration_ms: 66.61486
      type: 'test'
      ...
    1..2
ok 57 - Live Preview SSE
  ---
  duration_ms: 68.718724
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.1 — source maps SDUI (D10)
    # Subtest: rsSourceOf : entityUid:docId:field:locale
    ok 1 - rsSourceOf : entityUid:docId:field:locale
      ---
      duration_ms: 6.424257
      type: 'test'
      ...
    # Subtest: toSdui sans sourceMap : aucun data-rs-source
    ok 2 - toSdui sans sourceMap : aucun data-rs-source
      ---
      duration_ms: 8.997928
      type: 'test'
      ...
    # Subtest: toSdui avec sourceMap : marqueurs sur DetailBlock + champs du document
    ok 3 - toSdui avec sourceMap : marqueurs sur DetailBlock + champs du document
      ---
      duration_ms: 1.450036
      type: 'test'
      ...
    # Subtest: route : sourceMap=1 → 401 sans token, 200 + marqueurs avec x-preview-token
    ok 4 - route : sourceMap=1 → 401 sans token, 200 + marqueurs avec x-preview-token
      ---
      duration_ms: 177.302355
      type: 'test'
      ...
    1..4
ok 58 - Phase 4 lot 4.1 — source maps SDUI (D10)
  ---
  duration_ms: 201.328708
  type: 'suite'
  ...
# Subtest: Phase 2 — redirect-service (unitaire)
    # Subtest: normalizeRedirectPath + compileSource (exact, wildcard, regex) + applyTarget
    ok 1 - normalizeRedirectPath + compileSource (exact, wildcard, regex) + applyTarget
      ---
      duration_ms: 3.429987
      type: 'test'
      ...
    # Subtest: matchRedirect : exact prioritaire, wildcard, 410
    ok 2 - matchRedirect : exact prioritaire, wildcard, 410
      ---
      duration_ms: 2.575208
      type: 'test'
      ...
    # Subtest: resolveChain : chaîne A→B→final, boucle → 508, 410, compteur de hits
    ok 3 - resolveChain : chaîne A→B→final, boucle → 508, 410, compteur de hits
      ---
      duration_ms: 23.47914
      type: 'test'
      ...
    # Subtest: validateRedirectInput : statut et chemins requis
    ok 4 - validateRedirectInput : statut et chemins requis
      ---
      duration_ms: 1.100735
      type: 'test'
      ...
    1..4
ok 59 - Phase 2 — redirect-service (unitaire)
  ---
  duration_ms: 33.243641
  type: 'suite'
  ...
# Subtest: Phase 2 — robots.txt & métadonnées SEO
    # Subtest: buildRobots : disallow API/studio + sitemap ; staging tout bloqué
    ok 1 - buildRobots : disallow API/studio + sitemap ; staging tout bloqué
      ---
      duration_ms: 1.341874
      type: 'test'
      ...
    # Subtest: buildSeoMeta : article (doc) vs page, canonical préfixée, hreflang, JSON-LD
    ok 2 - buildSeoMeta : article (doc) vs page, canonical préfixée, hreflang, JSON-LD
      ---
      duration_ms: 1.69872
      type: 'test'
      ...
    1..2
ok 60 - Phase 2 — robots.txt & métadonnées SEO
  ---
  duration_ms: 3.644131
  type: 'suite'
  ...
# Subtest: Phase 2 — sitemap hreflang
    # Subtest: avec hreflangFor : xmlns:xhtml + xhtml:link, brouillon exclu
    ok 1 - avec hreflangFor : xmlns:xhtml + xhtml:link, brouillon exclu
      ---
      duration_ms: 2.205745
      type: 'test'
      ...
    # Subtest: sans hreflangFor : pas de xhtml
    ok 2 - sans hreflangFor : pas de xhtml
      ---
      duration_ms: 0.62182
      type: 'test'
      ...
    1..2
ok 61 - Phase 2 — sitemap hreflang
  ---
  duration_ms: 3.797807
  type: 'suite'
  ...
# Subtest: Phase 2 — rate-limit v2 & métriques Prometheus
    # Subtest: mémoire : fenêtre glissante puis blocage avec retryAfterSec ; env sans REDIS_URL → mémoire
    ok 1 - mémoire : fenêtre glissante puis blocage avec retryAfterSec ; env sans REDIS_URL → mémoire
      ---
      duration_ms: 2.295414
      type: 'test'
      ...
    # Subtest: redis (Lua) via client factice + profils
    ok 2 - redis (Lua) via client factice + profils
      ---
      duration_ms: 2.192831
      type: 'test'
      ...
    # Subtest: métriques : compteur + rendu Prometheus
    ok 3 - métriques : compteur + rendu Prometheus
      ---
      duration_ms: 1.069725
      type: 'test'
      ...
    1..3
ok 62 - Phase 2 — rate-limit v2 & métriques Prometheus
  ---
  duration_ms: 6.107476
  type: 'suite'
  ...
# Subtest: Phase 2 — routes SEO, health & auto-301
    # Subtest: CRUD admin redirects + validation 400
    ok 1 - CRUD admin redirects + validation 400
      ---
      duration_ms: 224.316778
      type: 'test'
      ...
    # Subtest: PATCH admin redirect : met à jour cible/statut, normalise les chemins, 400 si statut invalide
    ok 2 - PATCH admin redirect : met à jour cible/statut, normalise les chemins, 400 si statut invalide
      ---
      duration_ms: 26.660418
      type: 'test'
      ...
    # Subtest: robots.txt public + résolution /redirect (301 Location, 410, null)
    ok 3 - robots.txt public + résolution /redirect (301 Location, 410, null)
      ---
      duration_ms: 14.695189
      type: 'test'
      ...
    # Subtest: render resolve suit la redirection + sitemap.xml hreflang + sondes health/metrics
    ok 4 - render resolve suit la redirection + sitemap.xml hreflang + sondes health/metrics
      ---
      duration_ms: 30.807654
      type: 'test'
      ...
    # Subtest: changement de slug publié → redirection 301 auto (sans doublon)
    ok 5 - changement de slug publié → redirection 301 auto (sans doublon)
      ---
      duration_ms: 35.165815
      type: 'test'
      ...
    1..5
ok 63 - Phase 2 — routes SEO, health & auto-301
  ---
  duration_ms: 332.75683
  type: 'suite'
  ...
# Subtest: Phase 2 lot 2.1 — SSR/ISR HTML (D06)
    # Subtest: GET /s/demo/hello renvoie un HTML complet SEO (title, meta, OG, canonical, hreflang, JSON-LD, __rs-data)
    ok 1 - GET /s/demo/hello renvoie un HTML complet SEO (title, meta, OG, canonical, hreflang, JSON-LD, __rs-data)
      ---
      duration_ms: 264.213364
      type: 'test'
      ...
    # Subtest: page entity_detail : contenu sémantique + JSON-LD Article
    ok 2 - page entity_detail : contenu sémantique + JSON-LD Article
      ---
      duration_ms: 17.462827
      type: 'test'
      ...
    # Subtest: ISR : cache HTML servi, puis invalidé par tag site (re-rendu)
    ok 3 - ISR : cache HTML servi, puis invalidé par tag site (re-rendu)
      ---
      duration_ms: 23.848533
      type: 'test'
      ...
    # Subtest: ETag/304, redirection 301 sur /s/*, 404 HTML, préfixe de locale
    ok 4 - ETag/304, redirection 301 sur /s/*, 404 HTML, préfixe de locale
      ---
      duration_ms: 28.767146
      type: 'test'
      ...
    # Subtest: renderPageHtml/renderNotFoundHtml unitaires (échappement HTML)
    ok 5 - renderPageHtml/renderNotFoundHtml unitaires (échappement HTML)
      ---
      duration_ms: 2.320101
      type: 'test'
      ...
    1..5
ok 64 - Phase 2 lot 2.1 — SSR/ISR HTML (D06)
  ---
  duration_ms: 343.771144
  type: 'suite'
  ...
# Subtest: POST /api/v1/admin/sites/:slug/views — payload Studio (régression 400)
    # Subtest: accepte cardTemplateUid: '' (aucune carte liée) — payload exact de l'écran Vues
    ok 1 - accepte cardTemplateUid: '' (aucune carte liée) — payload exact de l'écran Vues
      ---
      duration_ms: 244.238375
      type: 'test'
      ...
    # Subtest: accepte un cardTemplateUid valide (slug de carte)
    ok 2 - accepte un cardTemplateUid valide (slug de carte)
      ---
      duration_ms: 11.489455
      type: 'test'
      ...
    # Subtest: rejette toujours un cardTemplateUid invalide (400 VALIDATION_ERROR)
    ok 3 - rejette toujours un cardTemplateUid invalide (400 VALIDATION_ERROR)
      ---
      duration_ms: 14.482442
      type: 'test'
      ...
    1..3
ok 65 - POST /api/v1/admin/sites/:slug/views — payload Studio (régression 400)
  ---
  duration_ms: 276.812939
  type: 'suite'
  ...
# Subtest: Intégration PostgreSQL (migrations, filter-sql, relations, domaines)
ok 66 - Intégration PostgreSQL (migrations, filter-sql, relations, domaines) # SKIP DATABASE_URL requis (compose.test.yaml / CI)
  ---
  duration_ms: 7.089506
  type: 'suite'
  ...
1..66
# tests 140
# suites 66
# pass 140
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 16080.853466

[1;36m▶ Tests unitaires harvester[0m

> harvester@0.1.0 test
> tsx --test tests/*.test.ts

TAP version 13
# Subtest: image-size
    # Subtest: lit PNG, GIF et JPEG (marqueurs SOF)
    ok 1 - lit PNG, GIF et JPEG (marqueurs SOF)
      ---
      duration_ms: 6.095736
      type: 'test'
      ...
    1..1
ok 1 - image-size
  ---
  duration_ms: 8.669109
  type: 'suite'
  ...
# Subtest: media-processor worker (logique pure)
    # Subtest: met à jour dimensions + variantes, ignore un média supprimé (idempotent)
    ok 1 - met à jour dimensions + variantes, ignore un média supprimé (idempotent)
      ---
      duration_ms: 0.79101
      type: 'test'
      ...
    1..1
ok 2 - media-processor worker (logique pure)
  ---
  duration_ms: 1.078865
  type: 'suite'
  ...
# Subtest: scheduled-publish worker (logique pure)
    # Subtest: publie uniquement si toujours scheduled et non supprimé, avec révision system
    ok 1 - publie uniquement si toujours scheduled et non supprimé, avec révision system
      ---
      duration_ms: 0.987132
      type: 'test'
      ...
    # Subtest: unpublish programmé repasse en draft avec révision, et ne touche pas un brouillon
    ok 2 - unpublish programmé repasse en draft avec révision, et ne touche pas un brouillon
      ---
      duration_ms: 0.774434
      type: 'test'
      ...
    1..2
ok 3 - scheduled-publish worker (logique pure)
  ---
  duration_ms: 2.035638
  type: 'suite'
  ...
# Subtest: webhook-deliver worker (logique pure)
    # Subtest: livre signé (HMAC vérifiable) et journalise, retry si HTTP 500 et attempt < 5
    ok 1 - livre signé (HMAC vérifiable) et journalise, retry si HTTP 500 et attempt < 5
      ---
      duration_ms: 62.159718
      type: 'test'
      ...
    # Subtest: échec définitif (attempt = 5, HTTP 500) → entrée DLQ, aucun retry
    ok 2 - échec définitif (attempt = 5, HTTP 500) → entrée DLQ, aucun retry
      ---
      duration_ms: 1.199718
      type: 'test'
      ...
    # Subtest: échec réseau définitif (exception) → entrée DLQ avec message
    ok 3 - échec réseau définitif (exception) → entrée DLQ avec message
      ---
      duration_ms: 1.044684
      type: 'test'
      ...
    # Subtest: ne retry pas au-delà de 5 tentatives et ignore un webhook désactivé
    ok 4 - ne retry pas au-delà de 5 tentatives et ignore un webhook désactivé
      ---
      duration_ms: 0.679525
      type: 'test'
      ...
    1..4
ok 4 - webhook-deliver worker (logique pure)
  ---
  duration_ms: 65.585763
  type: 'suite'
  ...
# Subtest: cms-sink
    # Subtest: upsert idempotent par (site, entity, source, externalId) + linkChildren
    ok 1 - upsert idempotent par (site, entity, source, externalId) + linkChildren
      ---
      duration_ms: 1.087891
      type: 'test'
      ...
    1..1
ok 5 - cms-sink
  ---
  duration_ms: 1.575491
  type: 'suite'
  ...
# Subtest: embed-mock
    # Subtest: déterministe, normé, cosinus(v,v) = 1
    ok 1 - déterministe, normé, cosinus(v,v) = 1
      ---
      duration_ms: 5.639998
      type: 'test'
      ...
    1..1
ok 6 - embed-mock
  ---
  duration_ms: 8.435914
  type: 'suite'
  ...
# Subtest: chunkText
    # Subtest: découpe par mots selon la taille, texte court inchangé
    ok 1 - découpe par mots selon la taille, texte court inchangé
      ---
      duration_ms: 0.563766
      type: 'test'
      ...
    1..1
ok 7 - chunkText
  ---
  duration_ms: 0.746662
  type: 'suite'
  ...
# Subtest: indexDocument / deindexDocument
    # Subtest: indexe les chunks d’un document publié (delete puis upsert)
    ok 1 - indexe les chunks d’un document publié (delete puis upsert)
      ---
      duration_ms: 1.092772
      type: 'test'
      ...
    # Subtest: ignore un brouillon ou un site incohérent
    ok 2 - ignore un brouillon ou un site incohérent
      ---
      duration_ms: 0.410198
      type: 'test'
      ...
    # Subtest: deindexDocument supprime les chunks du document
    ok 3 - deindexDocument supprime les chunks du document
      ---
      duration_ms: 0.307935
      type: 'test'
      ...
    1..3
ok 8 - indexDocument / deindexDocument
  ---
  duration_ms: 2.229284
  type: 'suite'
  ...
# Subtest: runEmbeddingJob (worker cms-embedding-index)
    # Subtest: dispatch index / deindex selon le nom du job
    ok 1 - dispatch index / deindex selon le nom du job
      ---
      duration_ms: 0.81215
      type: 'test'
      ...
    1..1
ok 9 - runEmbeddingJob (worker cms-embedding-index)
  ---
  duration_ms: 1.262876
  type: 'suite'
  ...
# Subtest: queue-manager
    # Subtest: sanitizes colons from queueName and keeps jobId collision-free
    ok 1 - sanitizes colons from queueName and keeps jobId collision-free
      ---
      duration_ms: 2.04962
      type: 'test'
      ...
    1..1
ok 10 - queue-manager
  ---
  duration_ms: 4.266942
  type: 'suite'
  ...
# Subtest: http-client
    # Subtest: parses Retry-After seconds and HTTP dates safely
    ok 1 - parses Retry-After seconds and HTTP dates safely
      ---
      duration_ms: 1.11547
      type: 'test'
      ...
    # Subtest: retries 408/503 but fails fast on 404, 429, bad JSON, invalid protocol and caller abort
    ok 2 - retries 408/503 but fails fast on 404, 429, bad JSON, invalid protocol and caller abort
      ---
      duration_ms: 390.234975
      type: 'test'
      ...
    1..2
ok 11 - http-client
  ---
  duration_ms: 391.767224
  type: 'suite'
  ...
# Subtest: adapter validation & redis config
    # Subtest: validates base URLs and RawPlaceSchema bounds
    ok 1 - validates base URLs and RawPlaceSchema bounds
      ---
      duration_ms: 4.009956
      type: 'test'
      ...
    1..1
ok 12 - adapter validation & redis config
  ---
  duration_ms: 4.156482
  type: 'suite'
  ...
# Subtest: release-publish (D11, worker harvester)
    # Subtest: publie atomiquement : previous sauvegardé, snapshots appliqués, release publiée, 1 transaction
    ok 1 - publie atomiquement : previous sauvegardé, snapshots appliqués, release publiée, 1 transaction
      ---
      duration_ms: 4.974658
      type: 'test'
      ...
    # Subtest: no-op si release déjà publiée, site mismatch ou introuvable
    ok 2 - no-op si release déjà publiée, site mismatch ou introuvable
      ---
      duration_ms: 0.568675
      type: 'test'
      ...
    1..2
ok 13 - release-publish (D11, worker harvester)
  ---
  duration_ms: 7.954629
  type: 'suite'
  ...
1..13
# tests 21
# suites 13
# pass 21
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 2917.957114

[1;36m▶ Lint + tests frontend (Vitest)[0m

> frontend@1.0.0 lint
> expo lint


> frontend@1.0.0 test
> vitest run

(!) Your Vite config uses features that are unsupported by `configLoader: 'native'`, which is planned to become the default in a future major version of Vite:
  - ESM syntax in a file loaded as CommonJS (vitest.config.ts:1:1). Use a `.mjs` extension or set `"type": "module"` in the closest package.json
Set `VITE_CONFIG_NATIVE_IGNORE_WARNING=true` to suppress this warning.

[1m[30m[46m RUN [49m[39m[22m [36mv5.1.2 [39m[90m/home/gamo/Bureau/Dev/realstackCMS/frontend[39m

 [32m✓[39m tests/routes-structure.test.ts [2m([22m[2m2 tests[22m[2m)[22m[32m 19[2mms[22m[39m
 [32m✓[39m tests/richtext-model.test.ts [2m([22m[2m3 tests[22m[2m)[22m[32m 22[2mms[22m[39m
 [32m✓[39m tests/site-templates.test.ts [2m([22m[2m3 tests[22m[2m)[22m[32m 19[2mms[22m[39m
 [32m✓[39m tests/blocks-model.test.ts [2m([22m[2m4 tests[22m[2m)[22m[32m 54[2mms[22m[39m
 [32m✓[39m tests/visual-edit.test.ts [2m([22m[2m4 tests[22m[2m)[22m[32m 32[2mms[22m[39m
 [32m✓[39m tests/studio-logic.test.ts [2m([22m[2m8 tests[22m[2m)[22m[32m 55[2mms[22m[39m
 [32m✓[39m tests/lib-config-env.test.ts [2m([22m[2m3 tests[22m[2m)[22m[32m 31[2mms[22m[39m
 [32m✓[39m tests/lib-api.test.ts [2m([22m[2m4 tests[22m[2m)[22m[32m 142[2mms[22m[39m
 [32m✓[39m tests/use-cms-realtime.test.tsx [2m([22m[2m1 test[22m[2m)[22m[32m 154[2mms[22m[39m
 [32m✓[39m tests/client-auth.test.ts [2m([22m[2m7 tests[22m[2m)[22m[32m 95[2mms[22m[39m
 [32m✓[39m tests/use-cms-query.test.tsx [2m([22m[2m3 tests[22m[2m)[22m[32m 238[2mms[22m[39m
 [32m✓[39m tests/use-offline-queue.test.tsx [2m([22m[2m2 tests[22m[2m)[22m[32m 150[2mms[22m[39m
 [32m✓[39m tests/cms-clients.test.ts [2m([22m[2m6 tests[22m[2m)[22m[32m 104[2mms[22m[39m
[90mstderr[2m | tests/studio-helpers-v2.test.tsx[2m > [22m[2mstudio-helpers-v2 (confirmAction, FormField, plus-menu)[2m > [22m[2mFormField affiche un label permanent et la micro-aide
[22m[39monLayout relies on ResizeObserver which is not supported by your browser. Please include a polyfill, e.g., https://github.com/que-etc/resize-observer-polyfill.

 [32m✓[39m tests/studio-helpers-v2.test.tsx [2m([22m[2m3 tests[22m[2m)[22m[32m 220[2mms[22m[39m
[90mstderr[2m | tests/recursive-card.test.tsx[2m > [22m[2mRecursiveCard[2m > [22m[2mrend le champ header du document
[22m[39monLayout relies on ResizeObserver which is not supported by your browser. Please include a polyfill, e.g., https://github.com/que-etc/resize-observer-polyfill.

 [32m✓[39m tests/recursive-card.test.tsx [2m([22m[2m2 tests[22m[2m)[22m[32m 105[2mms[22m[39m
 [32m✓[39m tests/client-base.test.ts [2m([22m[2m2 tests[22m[2m)[22m[32m 18[2mms[22m[39m
 [32m✓[39m tests/local-cache.test.ts [2m([22m[2m4 tests[22m[2m)[22m[32m 11[2mms[22m[39m
 [32m✓[39m tests/agent-props.test.ts [2m([22m[2m2 tests[22m[2m)[22m[32m 10[2mms[22m[39m

[2m Test Files [22m [1m[32m18 passed[39m[22m[90m (18)[39m
[2m      Tests [22m [1m[32m63 passed[39m[22m[90m (63)[39m
[2m   Start at [22m 03:03:50
[2m   Duration [22m 7.86s[2m (environment 68%, import 22%, transform 7%, tests 2%)[22m

[2mEnvironment [22m [33mjsdom was created 18 times[39m[2m · 55.05s total, 68% of tracked time[22m
[2m            [22m [2mcreate it once per worker with [22m[33mpool: 'vmThreads'[39m[2m (keeps per-file isolation) or [22m[33misolate: false[39m[2m (shares it across files)[22m
[2m            [22m [2mlearn more: https://vitest.dev/guide/improving-performance#test-environments[22m


[1;36m▶ Tests CLI realstack + SDK expo-sdui[0m

> test:cli
> node --test packages/cli/tests/*.test.mjs

TAP version 13
# Subtest: diffBlueprints (CLI)
    # Subtest: create/update/delete/unchanged + warnings destructifs
    ok 1 - create/update/delete/unchanged + warnings destructifs
      ---
      duration_ms: 1.300593
      type: 'test'
      ...
    1..1
ok 1 - diffBlueprints (CLI)
  ---
  duration_ms: 2.608065
  type: 'suite'
  ...
# Subtest: http client
    # Subtest: GET ok + erreur HTTP avec status
    ok 1 - GET ok + erreur HTTP avec status
      ---
      duration_ms: 52.505506
      type: 'test'
      ...
    # Subtest: resolveConfig : env > fichier > défaut
    ok 2 - resolveConfig : env > fichier > défaut
      ---
      duration_ms: 9.794117
      type: 'test'
      ...
    1..2
ok 2 - http client
  ---
  duration_ms: 62.766364
  type: 'suite'
  ...
# Subtest: init
    # Subtest: scaffold blueprint + config, refuse d’écraser sans --force
    ok 1 - scaffold blueprint + config, refuse d’écraser sans --force
      ---
      duration_ms: 7.7573
      type: 'test'
      ...
    1..1
ok 3 - init
  ---
  duration_ms: 7.996627
  type: 'suite'
  ...
# Subtest: blueprint diff/apply
    # Subtest: diff local vs export distant via client injecté
    ok 1 - diff local vs export distant via client injecté
      ---
      duration_ms: 4.199937
      type: 'test'
      ...
    # Subtest: apply envoie le blueprint local en dryRun si demandé
    ok 2 - apply envoie le blueprint local en dryRun si demandé
      ---
      duration_ms: 3.348362
      type: 'test'
      ...
    1..2
ok 4 - blueprint diff/apply
  ---
  duration_ms: 8.093865
  type: 'suite'
  ...
# Subtest: sdk generate + mcp configure
    # Subtest: sdk generate écrit openapi.json + client.mjs + README
    ok 1 - sdk generate écrit openapi.json + client.mjs + README
      ---
      duration_ms: 5.392306
      type: 'test'
      ...
    # Subtest: mcp configure écrit .mcp.json avec l’URL /api/v1/mcp
    ok 2 - mcp configure écrit .mcp.json avec l’URL /api/v1/mcp
      ---
      duration_ms: 2.651851
      type: 'test'
      ...
    1..2
ok 5 - sdk generate + mcp configure
  ---
  duration_ms: 8.498
  type: 'suite'
  ...
1..5
# tests 8
# suites 5
# pass 8
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 261.470695

> test:sdui
> node backend/node_modules/tsx/dist/cli.mjs --test packages/expo-sdui/tests/*.test.ts

TAP version 13
# Subtest: expo-sdui — visual-edit protocol
    # Subtest: format/parse data-rs-source
    ok 1 - format/parse data-rs-source
      ---
      duration_ms: 2.575344
      type: 'test'
      ...
    1..1
ok 1 - expo-sdui — visual-edit protocol
  ---
  duration_ms: 4.19624
  type: 'suite'
  ...
# Subtest: expo-sdui — view-model
    # Subtest: filtre les plateformes et extrait les sources
    ok 1 - filtre les plateformes et extrait les sources
      ---
      duration_ms: 0.43241
      type: 'test'
      ...
    1..1
ok 2 - expo-sdui — view-model
  ---
  duration_ms: 0.690525
  type: 'suite'
  ...
# Subtest: expo-sdui — registry
    # Subtest: register/resolve/has + knownTypes inclut les défauts
    ok 1 - register/resolve/has + knownTypes inclut les défauts
      ---
      duration_ms: 0.383514
      type: 'test'
      ...
    1..1
ok 3 - expo-sdui — registry
  ---
  duration_ms: 0.507245
  type: 'suite'
  ...
# Subtest: expo-sdui — client SDUI
    # Subtest: getPage construit l’URL target=expo + sourceMap et propage les headers
    ok 1 - getPage construit l’URL target=expo + sourceMap et propage les headers
      ---
      duration_ms: 46.129577
      type: 'test'
      ...
    # Subtest: erreur HTTP avec status
    ok 2 - erreur HTTP avec status
      ---
      duration_ms: 1.227899
      type: 'test'
      ...
    1..2
ok 4 - expo-sdui — client SDUI
  ---
  duration_ms: 47.807938
  type: 'suite'
  ...
1..4
# tests 5
# suites 4
# pass 5
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 326.00434

[1;32m✅ CI locale verte (hors intégration PG / e2e navigateur).[0m
Intégration + e2e : CI GitHub (artifact e2e-artifacts) ou :
  podman compose -f compose.test.yaml up -d
  DATABASE_URL=postgres://postgres:postgres_password@localhost:5433/universal_test REDIS_URL=redis://localhost:6380 npm run test:integration
  npm run test:e2e  (après build frontend + backend + scripts/serve-static.mjs)
- Suite locale ci-local.sh : OK

> test:integration
> npm --workspace backend run test:integration


> test:integration
> tsx --test tests/integration-pg.test.ts

TAP version 13
# Subtest: Intégration PostgreSQL (migrations, filter-sql, relations, domaines)
    # Subtest: migrations 0001..0010 enregistrées dans schema_migrations
    ok 1 - migrations 0001..0010 enregistrées dans schema_migrations
      ---
      duration_ms: 9.870751
      type: 'test'
      ...
    # Subtest: CRUD documents + filtre SQL dynamique + relations + domaine résolu par Host
    ok 2 - CRUD documents + filtre SQL dynamique + relations + domaine résolu par Host
      ---
      duration_ms: 317.147893
      type: 'test'
      ...
    1..2
ok 1 - Intégration PostgreSQL (migrations, filter-sql, relations, domaines)
  ---
  duration_ms: 397.227196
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
# duration_ms 1228.724933
- Tests d'integration Node/TS (npm run test:integration) : OK
[fixtures] Aucune capture brute a anonymiser (conservation du modele existant)
[improvement-loop] retenues=331 rejetees=0 top=[Audit Interne] Ajouter tests unitaires pour backend/src/bootstrap-app-routes.ts
- Boucle d'amelioration constante : synchronisee (docs/07_IMPROVEMENT_AUDIT.md)
- Stack locale : arretee proprement

Resultat global : OK
