# Durcissement Pipeline P0-P2 — Preuves du 2026-12-05

- **Statut :** PASS (validation locale, GPU non requis)
- **Moteur d'inférence :** `INFERENCE_ENGINE` configurable (`ollama` par défaut, `vllm` OpenAI-compatible avec prefix caching + n-gram speculative decoding). `structured_output=json_schema` pour les deux moteurs ; fallback Ollama si vLLM indisponible.
- **Tests Python factory :** `47 passed` (`python3 -m unittest discover -s tests/unit -p 'test_*.py'`).
- **Tests TypeScript :** `14 passed` (`npm run test`) + `3 passed` (`npm --workspace harvester run test`).
- **Typecheck :** `npm run typecheck` et `npm --workspace harvester run typecheck` → 0 erreur.
- **Lint contractuel :** `npm run lint` → 0 violation (fichiers applicatifs `<= 100` lignes).
- **Zero-Secret on GPU :** inchangé ; `.env.mock` seul synchronisé, `protected_paths` en lecture seule dans les sandboxes workers.
- **Rollback :** merge incrémental Git, tags `verified/<sprint>/<worker>` et patches `.factory_artifacts/verified/` conservés ; aucun `rsync --delete` au retour.
- **QA BrowserOS :** `logs/qa_defects_latest.json` normé (P0/P1) et réinjecté en tête de `gpu_planner.py` avec `allowed_paths`.
- **Limite :** le cycle réel Vast.ai `--keep-warm` n'a pas été exécuté dans cet environnement (pas de clé/crédit GPU) ; le dry-run `--help` et les tests locaux sont verts.

---

# Rapport de cycle 2026-12-04T23:24:18Z (cycle 0)

- Projet cible : `/home/gamo/Bureau/Dev/realstackCMS` | Mode : `code` | Modele GPU : `qwen2.5-coder:32b` | Budget cumule : `0.5093 USD`


[1;36m🐳 Moteur de conteneurs : podman-compose[0m

[1;36m🛑 Arrêt de l'infrastructure (compose down)...[0m
Error: no container with name or ID "realstackcms_redis_1" found: no such container
Error: no container with name or ID "realstackcms_harvester_1" found: no such container
Error: no container with name or ID "realstackcms_caddy_1" found: no such container
Error: no container with name or ID "realstackcms_database_1" found: no such container
Error: no container with name or ID "realstackcms_backend_1" found: no such container
Error: no container with ID or name "realstackcms_caddy_1" found: no such container
Error: no container with ID or name "realstackcms_harvester_1" found: no such container
Error: no container with ID or name "realstackcms_backend_1" found: no such container
Error: no container with ID or name "realstackcms_database_1" found: no such container
Error: no container with ID or name "realstackcms_redis_1" found: no such container
Error: no pod with name or ID pod_realstackcms found: no such pod

[1;36m✅ Stack arrêtée.[0m

[1;36m✅ Dépendances système présentes (moteur Compose, Node 20+, npm, curl).[0m

[1;36m⚠️ git pull --ff-only impossible (hors-ligne ou divergence) : code local conservé.[0m

[1;36m🐳 Moteur de conteneurs : podman-compose[0m

[1;36m🔌 Ports : Web=8081 API=3000 DB=5432 Redis=6379 Harv=3001 HTTP=8080 HTTPS=8443[0m

[1;36m🔨 Build des images (cache moteur ; ~1 min la première fois)...[0m
STEP 1/11: FROM docker.io/node:20-alpine
STEP 1/3: FROM docker.io/library/postgres:16-bookworm
STEP 1/8: FROM docker.io/node:20-alpine
STEP 2/11: WORKDIR /app
STEP 2/8: WORKDIR /app
STEP 2/3: USER root
--> Using cache db6b6d4200a975cc39b60d61c22f6bb1f9fdf095d243da6e3eba2f3b5a3bfeaf
--> db6b6d4200a9
--> Using cache 10501c40298bb5ee0507627bcfc46c84fc2e4b8b5eeb4bdb4062fb51f8103340
--> 10501c40298b
--> Using cache db6b6d4200a975cc39b60d61c22f6bb1f9fdf095d243da6e3eba2f3b5a3bfeaf
--> db6b6d4200a9
STEP 3/8: COPY package*.json ./
STEP 3/11: COPY harvester/package*.json ./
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
STEP 4/11: RUN npm ci --no-audit --no-fund  && cat package.json package-lock.json | sha256sum | cut -d' ' -f1 > node_modules/.deps-hash
STEP 4/8: RUN apk add --no-cache python3 make g++
--> Using cache 213104ae6028435687740c70b29365e9d0efa641f47d6183de2f9d3dcd26b7ab
--> 213104ae6028
STEP 5/11: COPY harvester/tsconfig.json ./
--> Using cache d4968186deca898ce97a633b21c627c4df2db3fb6308c3033aa7c2420bdedfee
--> d4968186deca
STEP 5/8: RUN npm ci --no-audit --no-fund  && cat package.json package-lock.json | sha256sum | cut -d' ' -f1 > node_modules/.deps-hash
--> Using cache dd13650b2c9396bb8e28703981ae403fd2d0cc86a91d0e8b523693aad8ec693e
--> dd13650b2c93
STEP 6/8: COPY . .
--> Using cache 5e05cfa0ae1b5d9882f207f2b4748982a9effcec4c763eb976fbd5d6d3d9e6fc
--> 5e05cfa0ae1b
STEP 6/11: COPY harvester/src ./src
--> Using cache acd3a149c00f7ddb0aed754774999513e7cedeafb64bf1dc7b4e72c307975e51
--> acd3a149c00f
STEP 7/11: COPY harvester/docker-entrypoint.sh ./docker-entrypoint.sh
--> 9ef643421f30
STEP 7/8: EXPOSE 3000
--> a34a8cee1174
STEP 8/8: CMD ["npm", "run", "dev"]
COMMIT realstackcms_backend
--> 4f39a4257eab
Successfully tagged localhost/realstackcms_backend:latest
--> Using cache 2a46e4ff054ddf1b13b707b2fa83bae3d80b5a7b72b848a2363be505fbb8b0ab
--> 2a46e4ff054d
4f39a4257eab10bcb30e7864802921679ddf9b4624d0c41ff084eba0348d107a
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
5813f7eb9b94fac4970f9f576695fe1ed1d53d41586fd3eaa350caf7c4627d9c
5509c0097c6064aa8a3b1df58f1d950e67090fffa6678ae8f3f1dc2385f12deb
6256a7dad8d8f272bc10662d4742ddb710436c6baf63c673e8bc7d0bdf9e869e
6bc75308c5cb131b7384b67151b60acb639e82cc056fddec782ba7c1dc77402a
37dc5124d9caeeb965a4e86e52e2a0d46d9528460185fe317a93d952b73762b1
0073ec0cbe1201fdbc6c99021152420c01e9715f45724cef60cc930146891fb5
e6b2adcaa9680be6c9db6865076d7076850b54383ee8dfae020cf5e6f70dea47
b0a165bd2d5a6888b1cbe36057407b26aa71089a7b3e2139de17769c9a3c37fc
29e4d2daa2e28bf767a0bbf0df852c8d5383f39f0551a7f218d004238845e6d1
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
λ Bundled 5829ms frontend/node_modules/expo/node_modules/@expo/cli/node_modules/@expo/router-server/node/render.js (1320 modules)
Web Bundled 7047ms frontend/node_modules/expo-router/entry.js (1271 modules)

› web bundles (3):
_expo/static/css/animated-icon.module-eec65aa47fc61787231f45ae14d688f6.css (121B)
_expo/static/css/global-102583351484cba56fc4100a92f08bcb.css (490B)
_expo/static/js/web/entry-dae6a3ed2c5cf13b21c7fe8d34f6864b.js (2.2MB)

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

added 960 packages in 43s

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
      duration_ms: 3.76186
      type: 'test'
      ...
    # Subtest: parses CORS_ORIGINS and REDIS_URL cleanly
    ok 2 - parses CORS_ORIGINS and REDIS_URL cleanly
      ---
      duration_ms: 73.03612
      type: 'test'
      ...
    # Subtest: parses ENABLED_PLUGINS as a clean comma list
    ok 3 - parses ENABLED_PLUGINS as a clean comma list
      ---
      duration_ms: 0.741212
      type: 'test'
      ...
    1..3
ok 1 - env helpers
  ---
  duration_ms: 86.504239
  type: 'suite'
  ...
# Subtest: queue helpers
    # Subtest: normalizes queue names and avoids delimiter collisions in jobId
    ok 1 - normalizes queue names and avoids delimiter collisions in jobId
      ---
      duration_ms: 40.480707
      type: 'test'
      ...
    1..1
ok 2 - queue helpers
  ---
  duration_ms: 68.785793
  type: 'suite'
  ...
# Subtest: HTTP API core (sans plugin)
    # Subtest: reports 200 on /health when db and redis are healthy, 503 when degraded
    ok 1 - reports 200 on /health when db and redis are healthy, 503 when degraded
      ---
      duration_ms: 1099.707301
      type: 'test'
      ...
    # Subtest: ne monte aucune route legacy sans plugin : 404 sur /api/locations et /api/harvest
    ok 2 - ne monte aucune route legacy sans plugin : 404 sur /api/locations et /api/harvest
      ---
      duration_ms: 27.339314
      type: 'test'
      ...
    # Subtest: applies CORS headers only for allowed origins
    ok 3 - applies CORS headers only for allowed origins
      ---
      duration_ms: 4.711471
      type: 'test'
      ...
    1..3
ok 3 - HTTP API core (sans plugin)
  ---
  duration_ms: 1132.697823
  type: 'suite'
  ...
# Subtest: Phase 4 — sécurité tokens
    # Subtest: 401 sans token, 403 avec scope insuffisant, 200 avec bootstrap
    ok 1 - 401 sans token, 403 avec scope insuffisant, 200 avec bootstrap
      ---
      duration_ms: 210.635491
      type: 'test'
      ...
    1..1
ok 4 - Phase 4 — sécurité tokens
  ---
  duration_ms: 217.606513
  type: 'suite'
  ...
# Subtest: Phase 4 — blueprint IA bout en bout
    # Subtest: dryRun n’écrit rien, apply crée le site complet, idempotencyKey évite les doublons, export + rollback + MCP
    ok 1 - dryRun n’écrit rien, apply crée le site complet, idempotencyKey évite les doublons, export + rollback + MCP
      ---
      duration_ms: 133.479456
      type: 'test'
      ...
    1..1
ok 5 - Phase 4 — blueprint IA bout en bout
  ---
  duration_ms: 133.874355
  type: 'suite'
  ...
# Subtest: auth utilisateurs (register/login/refresh/logout)
    # Subtest: premier compte = admin, suivants sur invitation ; login faux mot de passe = 401
    ok 1 - premier compte = admin, suivants sur invitation ; login faux mot de passe = 401
      ---
      duration_ms: 237.553336
      type: 'test'
      ...
    # Subtest: status public (inscription du 1er admin) + session tolérante sans cookie
    ok 2 - status public (inscription du 1er admin) + session tolérante sans cookie
      ---
      duration_ms: 12.998668
      type: 'test'
      ...
    # Subtest: refresh rotatif : ancien refresh réutilisé = session révoquée (détection vol)
    ok 3 - refresh rotatif : ancien refresh réutilisé = session révoquée (détection vol)
      ---
      duration_ms: 1.989514
      type: 'test'
      ...
    # Subtest: logout révoque la session (me -> 401 ensuite)
    ok 4 - logout révoque la session (me -> 401 ensuite)
      ---
      duration_ms: 8.276643
      type: 'test'
      ...
    1..4
ok 6 - auth utilisateurs (register/login/refresh/logout)
  ---
  duration_ms: 264.176815
  type: 'suite'
  ...
# Subtest: RBAC ligne/champ
    # Subtest: field rules : masque en lecture, bloque en écriture (403 FIELD_FORBIDDEN)
    ok 1 - field rules : masque en lecture, bloque en écriture (403 FIELD_FORBIDDEN)
      ---
      duration_ms: 1.692898
      type: 'test'
      ...
    # Subtest: row rules : ownOnly filtre les documents des autres auteurs
    ok 2 - row rules : ownOnly filtre les documents des autres auteurs
      ---
      duration_ms: 0.372867
      type: 'test'
      ...
    # Subtest: user authorizer : session valide + scopes du rôle ; membre de site attache rowRules/fieldRules
    ok 3 - user authorizer : session valide + scopes du rôle ; membre de site attache rowRules/fieldRules
      ---
      duration_ms: 4.902295
      type: 'test'
      ...
    # Subtest: authorizer composite : token API d’abord, session ensuite
    ok 4 - authorizer composite : token API d’abord, session ensuite
      ---
      duration_ms: 4.611313
      type: 'test'
      ...
    1..4
ok 7 - RBAC ligne/champ
  ---
  duration_ms: 12.230066
  type: 'suite'
  ...
# Subtest: OIDC (state signé + URL d’autorisation)
    # Subtest: state HMAC vérifié/expiré/invalide + authorization URL conforme
    ok 1 - state HMAC vérifié/expiré/invalide + authorization URL conforme
      ---
      duration_ms: 2.118501
      type: 'test'
      ...
    # Subtest: login OIDC sans config = 501
    ok 2 - login OIDC sans config = 501
      ---
      duration_ms: 2.177806
      type: 'test'
      ...
    1..2
ok 8 - OIDC (state signé + URL d’autorisation)
  ---
  duration_ms: 4.798045
  type: 'suite'
  ...
# Subtest: rate limiter auth
    # Subtest: bloque au-delà du max sur la fenêtre
    ok 1 - bloque au-delà du max sur la fenêtre
      ---
      duration_ms: 0.736859
      type: 'test'
      ...
    1..1
ok 9 - rate limiter auth
  ---
  duration_ms: 0.919138
  type: 'suite'
  ...
# Subtest: hashToken / sessions (unitaire)
    # Subtest: hash sha256 stable + révocation par access token
    ok 1 - hash sha256 stable + révocation par access token
      ---
      duration_ms: 1.091228
      type: 'test'
      ...
    1..1
ok 10 - hashToken / sessions (unitaire)
  ---
  duration_ms: 1.232531
  type: 'suite'
  ...
# Subtest: Phase 3 — cartes récursives
    # Subtest: valide 3 cartes imbriquées (categorie→article→auteur) et warn DEPTH_FALLBACK_TO_CHIP au 4e niveau
    ok 1 - valide 3 cartes imbriquées (categorie→article→auteur) et warn DEPTH_FALLBACK_TO_CHIP au 4e niveau
      ---
      duration_ms: 177.656365
      type: 'test'
      ...
    # Subtest: extractPopulateFromCard génère l’arbre PopulateInput depuis les nested_card
    ok 2 - extractPopulateFromCard génère l’arbre PopulateInput depuis les nested_card
      ---
      duration_ms: 6.291843
      type: 'test'
      ...
    1..2
ok 11 - Phase 3 — cartes récursives
  ---
  duration_ms: 190.15595
  type: 'suite'
  ...
# Subtest: Phase 3 — vues, pages, render
    # Subtest: executeView fusionne query_config + filtres exposés (rejette un filtre non exposé)
    ok 1 - executeView fusionne query_config + filtres exposés (rejette un filtre non exposé)
      ---
      duration_ms: 493.676826
      type: 'test'
      ...
    # Subtest: matchPath supporte les chemins statiques et paramétrés
    ok 2 - matchPath supporte les chemins statiques et paramétrés
      ---
      duration_ms: 11.786089
      type: 'test'
      ...
    # Subtest: resolve: page statique, entity_detail, alias 301, ETag/304, sitemap.xml
    ok 3 - resolve: page statique, entity_detail, alias 301, ETag/304, sitemap.xml
      ---
      duration_ms: 135.135986
      type: 'test'
      ...
    1..3
ok 12 - Phase 3 — vues, pages, render
  ---
  duration_ms: 641.665802
  type: 'suite'
  ...
# Subtest: Chantier 9 — workflow de statuts
    # Subtest: matrice de transitions + scope RBAC + clamp TTL
    ok 1 - matrice de transitions + scope RBAC + clamp TTL
      ---
      duration_ms: 12.579087
      type: 'test'
      ...
    # Subtest: route transition : draft -> in_review -> published, transition invalide 409, événement émis
    ok 2 - route transition : draft -> in_review -> published, transition invalide 409, événement émis
      ---
      duration_ms: 506.063285
      type: 'test'
      ...
    1..2
ok 13 - Chantier 9 — workflow de statuts
  ---
  duration_ms: 530.403625
  type: 'suite'
  ...
# Subtest: Chantier 9 — verrous souples + présence
    # Subtest: acquire 201, conflit 409 (autre user), heartbeat, release, presence
    ok 1 - acquire 201, conflit 409 (autre user), heartbeat, release, presence
      ---
      duration_ms: 45.043204
      type: 'test'
      ...
    1..1
ok 14 - Chantier 9 — verrous souples + présence
  ---
  duration_ms: 45.673774
  type: 'suite'
  ...
# Subtest: Chantier 9 — diff et restauration de révisions
    # Subtest: diffData champ par champ + GET diff + POST restore sélectif
    ok 1 - diffData champ par champ + GET diff + POST restore sélectif
      ---
      duration_ms: 33.497506
      type: 'test'
      ...
    1..1
ok 15 - Chantier 9 — diff et restauration de révisions
  ---
  duration_ms: 34.35541
  type: 'suite'
  ...
# Subtest: Phase 3 lot 3.1 — composants & blocs (D08)
    # Subtest: validation Zod : blocks polymorphe (union sur _type), composant requis, type inconnu rejeté
    ok 1 - validation Zod : blocks polymorphe (union sur _type), composant requis, type inconnu rejeté
      ---
      duration_ms: 53.915894
      type: 'test'
      ...
    # Subtest: buildSearchText indexe le texte imbriqué des blocs
    ok 2 - buildSearchText indexe le texte imbriqué des blocs
      ---
      duration_ms: 0.537864
      type: 'test'
      ...
    # Subtest: dataComponentNodes : sérialise les blocs en nœuds SDUI ComponentBlock
    ok 3 - dataComponentNodes : sérialise les blocs en nœuds SDUI ComponentBlock
      ---
      duration_ms: 0.845984
      type: 'test'
      ...
    # Subtest: blueprint : export/apply des composants (création puis mise à jour idempotente)
    ok 4 - blueprint : export/apply des composants (création puis mise à jour idempotente)
      ---
      duration_ms: 532.914469
      type: 'test'
      ...
    # Subtest: routes admin CRUD composants + service documents valide les blocs via le store
    ok 5 - routes admin CRUD composants + service documents valide les blocs via le store
      ---
      duration_ms: 175.612718
      type: 'test'
      ...
    1..5
ok 16 - Phase 3 lot 3.1 — composants & blocs (D08)
  ---
  duration_ms: 815.427617
  type: 'suite'
  ...
# Subtest: Phase 2 lot 2.3 — DLQ (D17)
    # Subtest: liste les entrées par site, rejeu webhook (ré-enfile + markReplayed), purge
    ok 1 - liste les entrées par site, rejeu webhook (ré-enfile + markReplayed), purge
      ---
      duration_ms: 758.937403
      type: 'test'
      ...
    # Subtest: rejeu job générique + 404 entrée inconnue
    ok 2 - rejeu job générique + 404 entrée inconnue
      ---
      duration_ms: 12.15045
      type: 'test'
      ...
    1..2
ok 17 - Phase 2 lot 2.3 — DLQ (D17)
  ---
  duration_ms: 778.590626
  type: 'suite'
  ...
# Subtest: Phase 2 lot 2.3 — requestId & logs structurés (D17)
    # Subtest: middleware : relaie x-request-id reçu, sinon généré + header de réponse
    ok 1 - middleware : relaie x-request-id reçu, sinon généré + header de réponse
      ---
      duration_ms: 6.265842
      type: 'test'
      ...
    # Subtest: logJson émet une ligne JSON avec level/ts/requestId
    ok 2 - logJson émet une ligne JSON avec level/ts/requestId
      ---
      duration_ms: 1.421647
      type: 'test'
      ...
    1..2
ok 18 - Phase 2 lot 2.3 — requestId & logs structurés (D17)
  ---
  duration_ms: 9.368423
  type: 'suite'
  ...
# Subtest: Phase 2 — Document Service Engine
    # Subtest: reproduit la requête Strapi findMany avec filtres, tri, limit et populate
    ok 1 - reproduit la requête Strapi findMany avec filtres, tri, limit et populate
      ---
      duration_ms: 677.20083
      type: 'test'
      ...
    # Subtest: filtres composés $or + filtre sur relation imbriquée
    ok 2 - filtres composés $or + filtre sur relation imbriquée
      ---
      duration_ms: 22.884219
      type: 'test'
      ...
    # Subtest: filtre géospatial $near (filtre) + param near (tri par distance, ordre lng,lat)
    ok 3 - filtre géospatial $near (filtre) + param near (tri par distance, ordre lng,lat)
      ---
      duration_ms: 18.590564
      type: 'test'
      ...
    # Subtest: populate profond 3 niveaux + anti-cycle _circularRef sur graphe A<->B
    ok 4 - populate profond 3 niveaux + anti-cycle _circularRef sur graphe A<->B
      ---
      duration_ms: 22.696307
      type: 'test'
      ...
    # Subtest: plafonne limit 999 à 200 et rejette un champ de filtre inconnu (400 INVALID_QUERY_FIELD)
    ok 5 - plafonne limit 999 à 200 et rejette un champ de filtre inconnu (400 INVALID_QUERY_FIELD)
      ---
      duration_ms: 241.196005
      type: 'test'
      ...
    # Subtest: tri : accepte "-champ" (desc), "champ" (asc) et "champ:dir" (regression 400 sur "-age")
    ok 6 - tri : accepte "-champ" (desc), "champ" (asc) et "champ:dir" (regression 400 sur "-age")
      ---
      duration_ms: 21.266696
      type: 'test'
      ...
    # Subtest: révision immuable + rollback v1 + soft-delete via l’API REST
    ok 7 - révision immuable + rollback v1 + soft-delete via l’API REST
      ---
      duration_ms: 11.509272
      type: 'test'
      ...
    1..7
ok 19 - Phase 2 — Document Service Engine
  ---
  duration_ms: 1023.079238
  type: 'suite'
  ...
# Subtest: normalisation des hôtes
    # Subtest: minuscules, sans schéma/port/slash, domaine valide requis
    ok 1 - minuscules, sans schéma/port/slash, domaine valide requis
      ---
      duration_ms: 8.646937
      type: 'test'
      ...
    1..1
ok 20 - normalisation des hôtes
  ---
  duration_ms: 16.443242
  type: 'suite'
  ...
# Subtest: service domaines
    # Subtest: crée un domaine avec jeton + instructions DNS, 404 site inconnu, 409 doublon
    ok 1 - crée un domaine avec jeton + instructions DNS, 404 site inconnu, 409 doublon
      ---
      duration_ms: 573.555674
      type: 'test'
      ...
    # Subtest: vérifie le DNS (TXT + CNAME cible) et met à jour le statut
    ok 2 - vérifie le DNS (TXT + CNAME cible) et met à jour le statut
      ---
      duration_ms: 4.430724
      type: 'test'
      ...
    # Subtest: setPrimary bascule le rôle en transaction (un seul primary)
    ok 3 - setPrimary bascule le rôle en transaction (un seul primary)
      ---
      duration_ms: 3.108761
      type: 'test'
      ...
    1..3
ok 21 - service domaines
  ---
  duration_ms: 585.614019
  type: 'suite'
  ...
# Subtest: verifyDomainOwnership (unitaire)
    # Subtest: ok si TXT contient le jeton et CNAME pointe la cible
    ok 1 - ok si TXT contient le jeton et CNAME pointe la cible
      ---
      duration_ms: 0.880367
      type: 'test'
      ...
    # Subtest: échoue si TXT absent ou CNAME ailleurs
    ok 2 - échoue si TXT absent ou CNAME ailleurs
      ---
      duration_ms: 0.650581
      type: 'test'
      ...
    1..2
ok 22 - verifyDomainOwnership (unitaire)
  ---
  duration_ms: 2.821001
  type: 'suite'
  ...
# Subtest: HTTP domaines (routes admin + resolver + tls-ask)
    # Subtest: CRUD admin + verify + primary via HTTP
    ok 1 - CRUD admin + verify + primary via HTTP
      ---
      duration_ms: 753.996317
      type: 'test'
      ...
    # Subtest: middleware Host : 301 vers le primary (chemin+query conservés) puis CORS dynamique
    ok 2 - middleware Host : 301 vers le primary (chemin+query conservés) puis CORS dynamique
      ---
      duration_ms: 8.004703
      type: 'test'
      ...
    # Subtest: tls-ask : 200 si vérifié, 403 sinon, secret timing-safe optionnel
    ok 3 - tls-ask : 200 si vérifié, 403 sinon, secret timing-safe optionnel
      ---
      duration_ms: 21.581047
      type: 'test'
      ...
    1..3
ok 23 - HTTP domaines (routes admin + resolver + tls-ask)
  ---
  duration_ms: 784.432615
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
      duration_ms: 816.961149
      type: 'test'
      ...
    1..1
ok 24 - event bus
  ---
  duration_ms: 823.211829
  type: 'suite'
  ...
# Subtest: signature HMAC webhooks
    # Subtest: signe/vérifie, refuse un mauvais secret, un payload altéré et un timestamp trop vieux
    ok 1 - signe/vérifie, refuse un mauvais secret, un payload altéré et un timestamp trop vieux
      ---
      duration_ms: 1.756415
      type: 'test'
      ...
    1..1
ok 25 - signature HMAC webhooks
  ---
  duration_ms: 2.014351
  type: 'suite'
  ...
# Subtest: garde SSRF
    # Subtest: bloque IP privées littérales et hôtes résolvant en privé, accepte une IP publique
    ok 1 - bloque IP privées littérales et hôtes résolvant en privé, accepte une IP publique
      ---
      duration_ms: 20.355683
      type: 'test'
      ...
    1..1
ok 26 - garde SSRF
  ---
  duration_ms: 20.950902
  type: 'suite'
  ...
# Subtest: dispatch webhooks
    # Subtest: matchWebhooks filtre par événement et wildcard
    ok 1 - matchWebhooks filtre par événement et wildcard
      ---
      duration_ms: 1.273965
      type: 'test'
      ...
    # Subtest: livre avec signature, journalise, et enfile un retry sur HTTP 500
    ok 2 - livre avec signature, journalise, et enfile un retry sur HTTP 500
      ---
      duration_ms: 131.126782
      type: 'test'
      ...
    # Subtest: compte delivered=1 sur HTTP 200 et aucun retry
    ok 3 - compte delivered=1 sur HTTP 200 et aucun retry
      ---
      duration_ms: 1.577774
      type: 'test'
      ...
    1..3
ok 27 - dispatch webhooks
  ---
  duration_ms: 135.267187
  type: 'suite'
  ...
# Subtest: HTTP webhooks admin
    # Subtest: CRUD + test + SSRF sur création (refus 127.0.0.1) + liste deliveries
    ok 1 - CRUD + test + SSRF sur création (refus 127.0.0.1) + liste deliveries
      ---
      duration_ms: 100.494949
      type: 'test'
      ...
    1..1
ok 28 - HTTP webhooks admin
  ---
  duration_ms: 101.122861
  type: 'suite'
  ...
# Subtest: expo-service (config + preview link)
    # Subtest: buildAppConfig : bundle ids + associatedDomains des domaines vérifiés
    ok 1 - buildAppConfig : bundle ids + associatedDomains des domaines vérifiés
      ---
      duration_ms: 580.265537
      type: 'test'
      ...
    # Subtest: preview link signé : vérifié OK, expire, mauvaise signature refusée
    ok 2 - preview link signé : vérifié OK, expire, mauvaise signature refusée
      ---
      duration_ms: 125.974516
      type: 'test'
      ...
    1..2
ok 29 - expo-service (config + preview link)
  ---
  duration_ms: 713.12467
  type: 'suite'
  ...
# Subtest: protocole Expo Updates
    # Subtest: parse les en-têtes standard et sélectionne la bonne réponse
    ok 1 - parse les en-têtes standard et sélectionne la bonne réponse
      ---
      duration_ms: 88.619858
      type: 'test'
      ...
    # Subtest: manifeste conforme : launchAsset + assets + extra, URL de bundle servie par le CMS
    ok 2 - manifeste conforme : launchAsset + assets + extra, URL de bundle servie par le CMS
      ---
      duration_ms: 0.635562
      type: 'test'
      ...
    1..2
ok 30 - protocole Expo Updates
  ---
  duration_ms: 89.783987
  type: 'suite'
  ...
# Subtest: SDUI (sérialiseur déclaratif Expo)
    # Subtest: sérialise en arbre Screen avec composants natifs et filtre platforms
    ok 1 - sérialise en arbre Screen avec composants natifs et filtre platforms
      ---
      duration_ms: 1.663021
      type: 'test'
      ...
    1..1
ok 31 - SDUI (sérialiseur déclaratif Expo)
  ---
  duration_ms: 1.961949
  type: 'suite'
  ...
# Subtest: HTTP hub Expo
    # Subtest: CRUD app + releases + rollback 1 clic + config + updates + preview-link
    ok 1 - CRUD app + releases + rollback 1 clic + config + updates + preview-link
      ---
      duration_ms: 111.951388
      type: 'test'
      ...
    1..1
ok 32 - HTTP hub Expo
  ---
  duration_ms: 112.721554
  type: 'suite'
  ...
# Subtest: Chantier 8 — service de locales
    # Subtest: locales activées, chaîne de fallback (cycle coupé), préfixe de route
    ok 1 - locales activées, chaîne de fallback (cycle coupé), préfixe de route
      ---
      duration_ms: 62.828497
      type: 'test'
      ...
    1..1
ok 33 - Chantier 8 — service de locales
  ---
  duration_ms: 69.033608
  type: 'suite'
  ...
# Subtest: Chantier 8 — routage par préfixe de locale
    # Subtest: render resolve : /en/hello, ?locale=en et défaut fr
    ok 1 - render resolve : /en/hello, ?locale=en et défaut fr
      ---
      duration_ms: 684.168977
      type: 'test'
      ...
    # Subtest: findOne repli sur la chaîne de fallback (en -> fr), locale non activée -> null
    ok 2 - findOne repli sur la chaîne de fallback (en -> fr), locale non activée -> null
      ---
      duration_ms: 385.6673
      type: 'test'
      ...
    1..2
ok 34 - Chantier 8 — routage par préfixe de locale
  ---
  duration_ms: 1070.605649
  type: 'suite'
  ...
# Subtest: Chantier 8 — traduction (MCP cms_translate_document_blueprint)
    # Subtest: buildTranslatedData : localisés remplacés, non localisés partagés
    ok 1 - buildTranslatedData : localisés remplacés, non localisés partagés
      ---
      duration_ms: 5.955926
      type: 'test'
      ...
    # Subtest: translateDocumentDraft crée un brouillon en locale cible + émet document.translated
    ok 2 - translateDocumentDraft crée un brouillon en locale cible + émet document.translated
      ---
      duration_ms: 16.928332
      type: 'test'
      ...
    # Subtest: appel via callMcpTool (outil enregistré)
    ok 3 - appel via callMcpTool (outil enregistré)
      ---
      duration_ms: 14.481187
      type: 'test'
      ...
    1..3
ok 35 - Chantier 8 — traduction (MCP cms_translate_document_blueprint)
  ---
  duration_ms: 40.069877
  type: 'suite'
  ...
# Subtest: Chantier 8 — route REST translate
    # Subtest: POST /translate crée un brouillon en locale cible (201), 400 si locale non activée
    ok 1 - POST /translate crée un brouillon en locale cible (201), 400 si locale non activée
      ---
      duration_ms: 23.916808
      type: 'test'
      ...
    1..1
ok 36 - Chantier 8 — route REST translate
  ---
  duration_ms: 24.882644
  type: 'suite'
  ...
# Subtest: Chantier 7 — signature SigV4
    # Subtest: déterministe, format AWS4-HMAC-SHA256, sensible au payload
    ok 1 - déterministe, format AWS4-HMAC-SHA256, sensible au payload
      ---
      duration_ms: 41.069292
      type: 'test'
      ...
    1..1
ok 37 - Chantier 7 — signature SigV4
  ---
  duration_ms: 53.167611
  type: 'suite'
  ...
# Subtest: Chantier 7 — S3CompatibleDriver
    # Subtest: PUT path-style signé, GET renvoie le buffer, 404 -> STORAGE_NOT_FOUND, DELETE ok
    ok 1 - PUT path-style signé, GET renvoie le buffer, 404 -> STORAGE_NOT_FOUND, DELETE ok
      ---
      duration_ms: 329.491856
      type: 'test'
      ...
    1..1
ok 38 - Chantier 7 — S3CompatibleDriver
  ---
  duration_ms: 330.548102
  type: 'suite'
  ...
# Subtest: Chantier 7 — transformateur sharp + presets
    # Subtest: resolveTransform fusionne preset et query, valide presets et dimensions
    ok 1 - resolveTransform fusionne preset et query, valide presets et dimensions
      ---
      duration_ms: 34.037767
      type: 'test'
      ...
    # Subtest: transformBuffer recadre selon le point focal (cover) et convertit le format
    ok 2 - transformBuffer recadre selon le point focal (cover) et convertit le format
      ---
      duration_ms: 499.560843
      type: 'test'
      ...
    # Subtest: variantes mises en cache disque sous CMS_MEDIA_DIR/variants
    ok 3 - variantes mises en cache disque sous CMS_MEDIA_DIR/variants
      ---
      duration_ms: 90.300473
      type: 'test'
      ...
    1..3
ok 39 - Chantier 7 — transformateur sharp + presets
  ---
  duration_ms: 626.703027
  type: 'suite'
  ...
# Subtest: Chantier 7 — routes transform + focal
    # Subtest: GET transform (miss puis hit cache, immutable) + PATCH focal 0..1
    ok 1 - GET transform (miss puis hit cache, immutable) + PATCH focal 0..1
      ---
      duration_ms: 365.049517
      type: 'test'
      ...
    1..1
ok 40 - Chantier 7 — routes transform + focal
  ---
  duration_ms: 368.33222
  type: 'suite'
  ...
# Subtest: Chantier 7 — liste médias (DAM)
    # Subtest: GET /api/v1/cms/:site/media renvoie les médias du site
    ok 1 - GET /api/v1/cms/:site/media renvoie les médias du site
      ---
      duration_ms: 43.999763
      type: 'test'
      ...
    1..1
ok 41 - Chantier 7 — liste médias (DAM)
  ---
  duration_ms: 46.054361
  type: 'suite'
  ...
# Subtest: Phase 5 — médias (stockage + service + routes)
    # Subtest: safeResolve bloque le path traversal, storageKey n’utilise jamais le nom d’origine
    ok 1 - safeResolve bloque le path traversal, storageKey n’utilise jamais le nom d’origine
      ---
      duration_ms: 349.18233
      type: 'test'
      ...
    # Subtest: upload accepte une image, rejette MIME non autorisé (400) et fichier trop gros (413), enqueue le job
    ok 2 - upload accepte une image, rejette MIME non autorisé (400) et fichier trop gros (413), enqueue le job
      ---
      duration_ms: 138.320739
      type: 'test'
      ...
    # Subtest: routes HTTP : POST multipart 201, GET fiche, DELETE soft-delete
    ok 3 - routes HTTP : POST multipart 201, GET fiche, DELETE soft-delete
      ---
      duration_ms: 859.728416
      type: 'test'
      ...
    1..3
ok 42 - Phase 5 — médias (stockage + service + routes)
  ---
  duration_ms: 1354.379205
  type: 'suite'
  ...
# Subtest: generateOpenApi (OpenAPI 3.1 complet)
    # Subtest: expose les routes système et génère les schémas JSON par entité
    ok 1 - expose les routes système et génère les schémas JSON par entité
      ---
      duration_ms: 9.713475
      type: 'test'
      ...
    1..1
ok 43 - generateOpenApi (OpenAPI 3.1 complet)
  ---
  duration_ms: 15.009829
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.3 — registre de plugins (D15)
    # Subtest: parseEnabledPlugins + loadEnabledPlugins : builtin forms, inconnu rejeté, path: chargé
    ok 1 - parseEnabledPlugins + loadEnabledPlugins : builtin forms, inconnu rejeté, path: chargé
      ---
      duration_ms: 36.400205
      type: 'test'
      ...
    # Subtest: collecteurs : slots Studio, outils MCP, workers du plugin forms
    ok 2 - collecteurs : slots Studio, outils MCP, workers du plugin forms
      ---
      duration_ms: 4.815642
      type: 'test'
      ...
    1..2
ok 44 - Phase 4 lot 4.3 — registre de plugins (D15)
  ---
  duration_ms: 56.822849
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.3 — plugin forms (D12) : service anti-spam
    # Subtest: validation, honeypot, rate-limit, soumission valide + événement
    ok 1 - validation, honeypot, rate-limit, soumission valide + événement
      ---
      duration_ms: 21.33381
      type: 'test'
      ...
    1..1
ok 45 - Phase 4 lot 4.3 — plugin forms (D12) : service anti-spam
  ---
  duration_ms: 22.308663
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.3 — routes + MCP + listing plugins (D15/D12)
    # Subtest: soumission publique 201, admin forms CRUD, /api/v1/plugins, MCP plugin tools
    ok 1 - soumission publique 201, admin forms CRUD, /api/v1/plugins, MCP plugin tools
      ---
      duration_ms: 375.222365
      type: 'test'
      ...
    1..1
ok 46 - Phase 4 lot 4.3 — routes + MCP + listing plugins (D15/D12)
  ---
  duration_ms: 375.894805
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — embeddings (D14)
    # Subtest: mockEmbed déterministe, normé, cosinus significatif sur les tokens communs
    ok 1 - mockEmbed déterministe, normé, cosinus significatif sur les tokens communs
      ---
      duration_ms: 6.761485
      type: 'test'
      ...
    # Subtest: createEmbedder : mock par défaut, openai sans clé rejeté, isEmbeddingEnabled
    ok 2 - createEmbedder : mock par défaut, openai sans clé rejeté, isEmbeddingEnabled
      ---
      duration_ms: 1.17595
      type: 'test'
      ...
    # Subtest: rrfScore : somme des 1/(k+rang)
    ok 3 - rrfScore : somme des 1/(k+rang)
      ---
      duration_ms: 0.669324
      type: 'test'
      ...
    1..3
ok 47 - Phase 4 lot 4.2 — embeddings (D14)
  ---
  duration_ms: 11.641713
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — hybridSearch RRF (D14)
    # Subtest: fusionne hit lexical + hit sémantique, hydrate le sémantique pur, exclut les brouillons
    ok 1 - fusionne hit lexical + hit sémantique, hydrate le sémantique pur, exclut les brouillons
      ---
      duration_ms: 23.156336
      type: 'test'
      ...
    1..1
ok 48 - Phase 4 lot 4.2 — hybridSearch RRF (D14)
  ---
  duration_ms: 23.611347
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — route sémantique + RBAC (D14)
    # Subtest: 401 sans token, 404 site inconnu, 200 avec filtrage des champs interdits
    ok 1 - 401 sans token, 404 site inconnu, 200 avec filtrage des champs interdits
      ---
      duration_ms: 122.007302
      type: 'test'
      ...
    1..1
ok 49 - Phase 4 lot 4.2 — route sémantique + RBAC (D14)
  ---
  duration_ms: 122.325146
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — MCP cms_semantic_search + cms_blueprint_diff (D14/D03)
    # Subtest: cms_semantic_search retourne les hits RRF
    ok 1 - cms_semantic_search retourne les hits RRF
      ---
      duration_ms: 9.090446
      type: 'test'
      ...
    # Subtest: cms_blueprint_diff : create + delete destructif avec warning
    ok 2 - cms_blueprint_diff : create + delete destructif avec warning
      ---
      duration_ms: 15.113845
      type: 'test'
      ...
    1..2
ok 50 - Phase 4 lot 4.2 — MCP cms_semantic_search + cms_blueprint_diff (D14/D03)
  ---
  duration_ms: 25.499877
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.2 — diffBlueprints unitaire
    # Subtest: create/update/delete/unchanged + alertes destructives
    ok 1 - create/update/delete/unchanged + alertes destructives
      ---
      duration_ms: 0.857219
      type: 'test'
      ...
    1..1
ok 51 - Phase 4 lot 4.2 — diffBlueprints unitaire
  ---
  duration_ms: 1.063367
  type: 'suite'
  ...
# Subtest: Phase 3 lot 3.3 — Content Releases atomiques (D11)
    # Subtest: création + ajout d’items (snapshot) + publish atomique + rollback atomique
    ok 1 - création + ajout d’items (snapshot) + publish atomique + rollback atomique
      ---
      duration_ms: 61.811616
      type: 'test'
      ...
    # Subtest: routes : CRUD + publish + rollback + schedule (enqueue) + preview render ?releaseId= avec token
    ok 2 - routes : CRUD + publish + rollback + schedule (enqueue) + preview render ?releaseId= avec token
      ---
      duration_ms: 164.078102
      type: 'test'
      ...
    1..2
ok 52 - Phase 3 lot 3.3 — Content Releases atomiques (D11)
  ---
  duration_ms: 233.504506
  type: 'suite'
  ...
# Subtest: Phase 3 lot 3.2 — Rich-Text AST (D09)
    # Subtest: validateRichtextAst : doc valide, marques/niveaux/refs contrôlés
    ok 1 - validateRichtextAst : doc valide, marques/niveaux/refs contrôlés
      ---
      duration_ms: 13.707778
      type: 'test'
      ...
    # Subtest: extractRichtextRefs : docRef interne + mediaId image
    ok 2 - extractRichtextRefs : docRef interne + mediaId image
      ---
      duration_ms: 11.806989
      type: 'test'
      ...
    # Subtest: richtextToSdui : AST → nœud SDUI RichTextBlock, sinon null
    ok 3 - richtextToSdui : AST → nœud SDUI RichTextBlock, sinon null
      ---
      duration_ms: 2.385619
      type: 'test'
      ...
    # Subtest: service documents : AST valide accepté, AST invalide et lien mort rejetés
    ok 4 - service documents : AST valide accepté, AST invalide et lien mort rejetés
      ---
      duration_ms: 118.862024
      type: 'test'
      ...
    1..4
ok 53 - Phase 3 lot 3.2 — Rich-Text AST (D09)
  ---
  duration_ms: 162.08236
  type: 'suite'
  ...
# Subtest: Phase 1 — admin sites & schema (routes HTTP)
    # Subtest: crée un site puis 3 entités reliées avec champ inverse auto (categorie.articles)
    ok 1 - crée un site puis 3 entités reliées avec champ inverse auto (categorie.articles)
      ---
      duration_ms: 175.617312
      type: 'test'
      ...
    1..1
ok 54 - Phase 1 — admin sites & schema (routes HTTP)
  ---
  duration_ms: 181.84767
  type: 'suite'
  ...
# Subtest: Phase 1 — compilation Zod dynamique
    # Subtest: accepte un payload valide, rejette champ requis manquant, geo hors bornes, uid invalide
    ok 1 - accepte un payload valide, rejette champ requis manquant, geo hors bornes, uid invalide
      ---
      duration_ms: 12.046185
      type: 'test'
      ...
    # Subtest: invalide le cache SchemaRegistry après ajout d’un champ
    ok 2 - invalide le cache SchemaRegistry après ajout d’un champ
      ---
      duration_ms: 1.670038
      type: 'test'
      ...
    1..2
ok 55 - Phase 1 — compilation Zod dynamique
  ---
  duration_ms: 14.079146
  type: 'suite'
  ...
# Subtest: générateur de SDK TypeScript
    # Subtest: pascalCase convertit les uid
    ok 1 - pascalCase convertit les uid
      ---
      duration_ms: 2.557197
      type: 'test'
      ...
    # Subtest: génère interfaces par entité + client fetch compatible Web/Expo
    ok 2 - génère interfaces par entité + client fetch compatible Web/Expo
      ---
      duration_ms: 1.176293
      type: 'test'
      ...
    # Subtest: GET /api/v1/ai/sdk/:siteSlug renvoie le SDK (404 si site inconnu)
    ok 3 - GET /api/v1/ai/sdk/:siteSlug renvoie le SDK (404 si site inconnu)
      ---
      duration_ms: 111.547864
      type: 'test'
      ...
    1..3
ok 56 - générateur de SDK TypeScript
  ---
  duration_ms: 118.304026
  type: 'suite'
  ...
# Subtest: Live Preview SSE
    # Subtest: isPreviewEvent filtre les événements du canal
    ok 1 - isPreviewEvent filtre les événements du canal
      ---
      duration_ms: 0.41198
      type: 'test'
      ...
    # Subtest: flux SSE : heartbeat puis preview.updated du bon site uniquement, 401 sans token quand exigé
    ok 2 - flux SSE : heartbeat puis preview.updated du bon site uniquement, 401 sans token quand exigé
      ---
      duration_ms: 48.545676
      type: 'test'
      ...
    1..2
ok 57 - Live Preview SSE
  ---
  duration_ms: 49.726879
  type: 'suite'
  ...
# Subtest: Phase 4 lot 4.1 — source maps SDUI (D10)
    # Subtest: rsSourceOf : entityUid:docId:field:locale
    ok 1 - rsSourceOf : entityUid:docId:field:locale
      ---
      duration_ms: 1.729601
      type: 'test'
      ...
    # Subtest: toSdui sans sourceMap : aucun data-rs-source
    ok 2 - toSdui sans sourceMap : aucun data-rs-source
      ---
      duration_ms: 3.50572
      type: 'test'
      ...
    # Subtest: toSdui avec sourceMap : marqueurs sur DetailBlock + champs du document
    ok 3 - toSdui avec sourceMap : marqueurs sur DetailBlock + champs du document
      ---
      duration_ms: 0.82774
      type: 'test'
      ...
    # Subtest: route : sourceMap=1 → 401 sans token, 200 + marqueurs avec x-preview-token
    ok 4 - route : sourceMap=1 → 401 sans token, 200 + marqueurs avec x-preview-token
      ---
      duration_ms: 94.898455
      type: 'test'
      ...
    1..4
ok 58 - Phase 4 lot 4.1 — source maps SDUI (D10)
  ---
  duration_ms: 103.624084
  type: 'suite'
  ...
# Subtest: Phase 2 — redirect-service (unitaire)
    # Subtest: normalizeRedirectPath + compileSource (exact, wildcard, regex) + applyTarget
    ok 1 - normalizeRedirectPath + compileSource (exact, wildcard, regex) + applyTarget
      ---
      duration_ms: 3.622151
      type: 'test'
      ...
    # Subtest: matchRedirect : exact prioritaire, wildcard, 410
    ok 2 - matchRedirect : exact prioritaire, wildcard, 410
      ---
      duration_ms: 2.031128
      type: 'test'
      ...
    # Subtest: resolveChain : chaîne A→B→final, boucle → 508, 410, compteur de hits
    ok 3 - resolveChain : chaîne A→B→final, boucle → 508, 410, compteur de hits
      ---
      duration_ms: 6.562446
      type: 'test'
      ...
    # Subtest: validateRedirectInput : statut et chemins requis
    ok 4 - validateRedirectInput : statut et chemins requis
      ---
      duration_ms: 0.607465
      type: 'test'
      ...
    1..4
ok 59 - Phase 2 — redirect-service (unitaire)
  ---
  duration_ms: 15.958312
  type: 'suite'
  ...
# Subtest: Phase 2 — robots.txt & métadonnées SEO
    # Subtest: buildRobots : disallow API/studio + sitemap ; staging tout bloqué
    ok 1 - buildRobots : disallow API/studio + sitemap ; staging tout bloqué
      ---
      duration_ms: 0.66424
      type: 'test'
      ...
    # Subtest: buildSeoMeta : article (doc) vs page, canonical préfixée, hreflang, JSON-LD
    ok 2 - buildSeoMeta : article (doc) vs page, canonical préfixée, hreflang, JSON-LD
      ---
      duration_ms: 1.007546
      type: 'test'
      ...
    1..2
ok 60 - Phase 2 — robots.txt & métadonnées SEO
  ---
  duration_ms: 2.023802
  type: 'suite'
  ...
# Subtest: Phase 2 — sitemap hreflang
    # Subtest: avec hreflangFor : xmlns:xhtml + xhtml:link, brouillon exclu
    ok 1 - avec hreflangFor : xmlns:xhtml + xhtml:link, brouillon exclu
      ---
      duration_ms: 1.293353
      type: 'test'
      ...
    # Subtest: sans hreflangFor : pas de xhtml
    ok 2 - sans hreflangFor : pas de xhtml
      ---
      duration_ms: 0.46002
      type: 'test'
      ...
    1..2
ok 61 - Phase 2 — sitemap hreflang
  ---
  duration_ms: 2.378121
  type: 'suite'
  ...
# Subtest: Phase 2 — rate-limit v2 & métriques Prometheus
    # Subtest: mémoire : fenêtre glissante puis blocage avec retryAfterSec ; env sans REDIS_URL → mémoire
    ok 1 - mémoire : fenêtre glissante puis blocage avec retryAfterSec ; env sans REDIS_URL → mémoire
      ---
      duration_ms: 1.034892
      type: 'test'
      ...
    # Subtest: redis (Lua) via client factice + profils
    ok 2 - redis (Lua) via client factice + profils
      ---
      duration_ms: 1.363932
      type: 'test'
      ...
    # Subtest: métriques : compteur + rendu Prometheus
    ok 3 - métriques : compteur + rendu Prometheus
      ---
      duration_ms: 0.600886
      type: 'test'
      ...
    1..3
ok 62 - Phase 2 — rate-limit v2 & métriques Prometheus
  ---
  duration_ms: 3.33549
  type: 'suite'
  ...
# Subtest: Phase 2 — routes SEO, health & auto-301
    # Subtest: CRUD admin redirects + validation 400
    ok 1 - CRUD admin redirects + validation 400
      ---
      duration_ms: 103.860686
      type: 'test'
      ...
    # Subtest: PATCH admin redirect : met à jour cible/statut, normalise les chemins, 400 si statut invalide
    ok 2 - PATCH admin redirect : met à jour cible/statut, normalise les chemins, 400 si statut invalide
      ---
      duration_ms: 14.679754
      type: 'test'
      ...
    # Subtest: robots.txt public + résolution /redirect (301 Location, 410, null)
    ok 3 - robots.txt public + résolution /redirect (301 Location, 410, null)
      ---
      duration_ms: 6.96003
      type: 'test'
      ...
    # Subtest: render resolve suit la redirection + sitemap.xml hreflang + sondes health/metrics
    ok 4 - render resolve suit la redirection + sitemap.xml hreflang + sondes health/metrics
      ---
      duration_ms: 6.770468
      type: 'test'
      ...
    # Subtest: changement de slug publié → redirection 301 auto (sans doublon)
    ok 5 - changement de slug publié → redirection 301 auto (sans doublon)
      ---
      duration_ms: 15.415491
      type: 'test'
      ...
    1..5
ok 63 - Phase 2 — routes SEO, health & auto-301
  ---
  duration_ms: 148.289844
  type: 'suite'
  ...
# Subtest: Phase 2 lot 2.1 — SSR/ISR HTML (D06)
    # Subtest: GET /s/demo/hello renvoie un HTML complet SEO (title, meta, OG, canonical, hreflang, JSON-LD, __rs-data)
    ok 1 - GET /s/demo/hello renvoie un HTML complet SEO (title, meta, OG, canonical, hreflang, JSON-LD, __rs-data)
      ---
      duration_ms: 161.640372
      type: 'test'
      ...
    # Subtest: page entity_detail : contenu sémantique + JSON-LD Article
    ok 2 - page entity_detail : contenu sémantique + JSON-LD Article
      ---
      duration_ms: 6.257127
      type: 'test'
      ...
    # Subtest: ISR : cache HTML servi, puis invalidé par tag site (re-rendu)
    ok 3 - ISR : cache HTML servi, puis invalidé par tag site (re-rendu)
      ---
      duration_ms: 9.265645
      type: 'test'
      ...
    # Subtest: ETag/304, redirection 301 sur /s/*, 404 HTML, préfixe de locale
    ok 4 - ETag/304, redirection 301 sur /s/*, 404 HTML, préfixe de locale
      ---
      duration_ms: 11.502289
      type: 'test'
      ...
    # Subtest: renderPageHtml/renderNotFoundHtml unitaires (échappement HTML)
    ok 5 - renderPageHtml/renderNotFoundHtml unitaires (échappement HTML)
      ---
      duration_ms: 0.969179
      type: 'test'
      ...
    1..5
ok 64 - Phase 2 lot 2.1 — SSR/ISR HTML (D06)
  ---
  duration_ms: 195.051658
  type: 'suite'
  ...
# Subtest: POST /api/v1/admin/sites/:slug/views — payload Studio (régression 400)
    # Subtest: accepte cardTemplateUid: '' (aucune carte liée) — payload exact de l'écran Vues
    ok 1 - accepte cardTemplateUid: '' (aucune carte liée) — payload exact de l'écran Vues
      ---
      duration_ms: 118.222469
      type: 'test'
      ...
    # Subtest: accepte un cardTemplateUid valide (slug de carte)
    ok 2 - accepte un cardTemplateUid valide (slug de carte)
      ---
      duration_ms: 4.875103
      type: 'test'
      ...
    # Subtest: rejette toujours un cardTemplateUid invalide (400 VALIDATION_ERROR)
    ok 3 - rejette toujours un cardTemplateUid invalide (400 VALIDATION_ERROR)
      ---
      duration_ms: 6.444501
      type: 'test'
      ...
    1..3
ok 65 - POST /api/v1/admin/sites/:slug/views — payload Studio (régression 400)
  ---
  duration_ms: 133.782367
  type: 'suite'
  ...
# Subtest: Intégration PostgreSQL (migrations, filter-sql, relations, domaines)
ok 66 - Intégration PostgreSQL (migrations, filter-sql, relations, domaines) # SKIP DATABASE_URL requis (compose.test.yaml / CI)
  ---
  duration_ms: 3.920729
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
# duration_ms 17034.962096

[1;36m▶ Tests unitaires harvester[0m

> harvester@0.1.0 test
> tsx --test tests/*.test.ts

TAP version 13
# Subtest: image-size
    # Subtest: lit PNG, GIF et JPEG (marqueurs SOF)
    ok 1 - lit PNG, GIF et JPEG (marqueurs SOF)
      ---
      duration_ms: 4.671408
      type: 'test'
      ...
    1..1
ok 1 - image-size
  ---
  duration_ms: 7.102923
  type: 'suite'
  ...
# Subtest: media-processor worker (logique pure)
    # Subtest: met à jour dimensions + variantes, ignore un média supprimé (idempotent)
    ok 1 - met à jour dimensions + variantes, ignore un média supprimé (idempotent)
      ---
      duration_ms: 0.903172
      type: 'test'
      ...
    1..1
ok 2 - media-processor worker (logique pure)
  ---
  duration_ms: 1.103985
  type: 'suite'
  ...
# Subtest: scheduled-publish worker (logique pure)
    # Subtest: publie uniquement si toujours scheduled et non supprimé, avec révision system
    ok 1 - publie uniquement si toujours scheduled et non supprimé, avec révision system
      ---
      duration_ms: 0.958295
      type: 'test'
      ...
    # Subtest: unpublish programmé repasse en draft avec révision, et ne touche pas un brouillon
    ok 2 - unpublish programmé repasse en draft avec révision, et ne touche pas un brouillon
      ---
      duration_ms: 0.728369
      type: 'test'
      ...
    1..2
ok 3 - scheduled-publish worker (logique pure)
  ---
  duration_ms: 2.066827
  type: 'suite'
  ...
# Subtest: webhook-deliver worker (logique pure)
    # Subtest: livre signé (HMAC vérifiable) et journalise, retry si HTTP 500 et attempt < 5
    ok 1 - livre signé (HMAC vérifiable) et journalise, retry si HTTP 500 et attempt < 5
      ---
      duration_ms: 65.193777
      type: 'test'
      ...
    # Subtest: échec définitif (attempt = 5, HTTP 500) → entrée DLQ, aucun retry
    ok 2 - échec définitif (attempt = 5, HTTP 500) → entrée DLQ, aucun retry
      ---
      duration_ms: 1.449409
      type: 'test'
      ...
    # Subtest: échec réseau définitif (exception) → entrée DLQ avec message
    ok 3 - échec réseau définitif (exception) → entrée DLQ avec message
      ---
      duration_ms: 1.073751
      type: 'test'
      ...
    # Subtest: ne retry pas au-delà de 5 tentatives et ignore un webhook désactivé
    ok 4 - ne retry pas au-delà de 5 tentatives et ignore un webhook désactivé
      ---
      duration_ms: 0.456928
      type: 'test'
      ...
    1..4
ok 4 - webhook-deliver worker (logique pure)
  ---
  duration_ms: 68.780344
  type: 'suite'
  ...
# Subtest: cms-sink
    # Subtest: upsert idempotent par (site, entity, source, externalId) + linkChildren
    ok 1 - upsert idempotent par (site, entity, source, externalId) + linkChildren
      ---
      duration_ms: 1.148346
      type: 'test'
      ...
    1..1
ok 5 - cms-sink
  ---
  duration_ms: 1.563059
  type: 'suite'
  ...
# Subtest: embed-mock
    # Subtest: déterministe, normé, cosinus(v,v) = 1
    ok 1 - déterministe, normé, cosinus(v,v) = 1
      ---
      duration_ms: 5.013652
      type: 'test'
      ...
    1..1
ok 6 - embed-mock
  ---
  duration_ms: 7.250102
  type: 'suite'
  ...
# Subtest: chunkText
    # Subtest: découpe par mots selon la taille, texte court inchangé
    ok 1 - découpe par mots selon la taille, texte court inchangé
      ---
      duration_ms: 0.597502
      type: 'test'
      ...
    1..1
ok 7 - chunkText
  ---
  duration_ms: 0.78413
  type: 'suite'
  ...
# Subtest: indexDocument / deindexDocument
    # Subtest: indexe les chunks d’un document publié (delete puis upsert)
    ok 1 - indexe les chunks d’un document publié (delete puis upsert)
      ---
      duration_ms: 1.33416
      type: 'test'
      ...
    # Subtest: ignore un brouillon ou un site incohérent
    ok 2 - ignore un brouillon ou un site incohérent
      ---
      duration_ms: 0.410255
      type: 'test'
      ...
    # Subtest: deindexDocument supprime les chunks du document
    ok 3 - deindexDocument supprime les chunks du document
      ---
      duration_ms: 0.353117
      type: 'test'
      ...
    1..3
ok 8 - indexDocument / deindexDocument
  ---
  duration_ms: 2.572754
  type: 'suite'
  ...
# Subtest: runEmbeddingJob (worker cms-embedding-index)
    # Subtest: dispatch index / deindex selon le nom du job
    ok 1 - dispatch index / deindex selon le nom du job
      ---
      duration_ms: 0.890065
      type: 'test'
      ...
    1..1
ok 9 - runEmbeddingJob (worker cms-embedding-index)
  ---
  duration_ms: 1.359461
  type: 'suite'
  ...
# Subtest: queue-manager
    # Subtest: sanitizes colons from queueName and keeps jobId collision-free
    ok 1 - sanitizes colons from queueName and keeps jobId collision-free
      ---
      duration_ms: 2.1429
      type: 'test'
      ...
    1..1
ok 10 - queue-manager
  ---
  duration_ms: 4.29817
  type: 'suite'
  ...
# Subtest: http-client
    # Subtest: parses Retry-After seconds and HTTP dates safely
    ok 1 - parses Retry-After seconds and HTTP dates safely
      ---
      duration_ms: 1.224901
      type: 'test'
      ...
    # Subtest: retries 408/503 but fails fast on 404, 429, bad JSON, invalid protocol and caller abort
    ok 2 - retries 408/503 but fails fast on 404, 429, bad JSON, invalid protocol and caller abort
      ---
      duration_ms: 367.190406
      type: 'test'
      ...
    1..2
ok 11 - http-client
  ---
  duration_ms: 368.796923
  type: 'suite'
  ...
# Subtest: adapter validation & redis config
    # Subtest: validates base URLs and RawPlaceSchema bounds
    ok 1 - validates base URLs and RawPlaceSchema bounds
      ---
      duration_ms: 3.572859
      type: 'test'
      ...
    1..1
ok 12 - adapter validation & redis config
  ---
  duration_ms: 3.700088
  type: 'suite'
  ...
# Subtest: release-publish (D11, worker harvester)
    # Subtest: publie atomiquement : previous sauvegardé, snapshots appliqués, release publiée, 1 transaction
    ok 1 - publie atomiquement : previous sauvegardé, snapshots appliqués, release publiée, 1 transaction
      ---
      duration_ms: 10.728276
      type: 'test'
      ...
    # Subtest: no-op si release déjà publiée, site mismatch ou introuvable
    ok 2 - no-op si release déjà publiée, site mismatch ou introuvable
      ---
      duration_ms: 1.648664
      type: 'test'
      ...
    1..2
ok 13 - release-publish (D11, worker harvester)
  ---
  duration_ms: 19.990169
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
# duration_ms 2740.4441

[1;36m▶ Lint + tests frontend (Vitest)[0m

> frontend@1.0.0 lint
> expo lint


> frontend@1.0.0 test
> vitest run

(!) Your Vite config uses features that are unsupported by `configLoader: 'native'`, which is planned to become the default in a future major version of Vite:
  - ESM syntax in a file loaded as CommonJS (vitest.config.ts:1:1). Use a `.mjs` extension or set `"type": "module"` in the closest package.json
Set `VITE_CONFIG_NATIVE_IGNORE_WARNING=true` to suppress this warning.

[1m[30m[46m RUN [49m[39m[22m [36mv5.1.2 [39m[90m/home/gamo/Bureau/Dev/realstackCMS/frontend[39m

 [32m✓[39m tests/routes-structure.test.ts [2m([22m[2m2 tests[22m[2m)[22m[32m 35[2mms[22m[39m
 [32m✓[39m tests/richtext-model.test.ts [2m([22m[2m3 tests[22m[2m)[22m[32m 27[2mms[22m[39m
 [32m✓[39m tests/blocks-model.test.ts [2m([22m[2m4 tests[22m[2m)[22m[32m 30[2mms[22m[39m
 [32m✓[39m tests/site-templates.test.ts [2m([22m[2m3 tests[22m[2m)[22m[32m 42[2mms[22m[39m
 [32m✓[39m tests/visual-edit.test.ts [2m([22m[2m4 tests[22m[2m)[22m[32m 46[2mms[22m[39m
 [32m✓[39m tests/studio-logic.test.ts [2m([22m[2m8 tests[22m[2m)[22m[32m 32[2mms[22m[39m
 [32m✓[39m tests/lib-config-env.test.ts [2m([22m[2m3 tests[22m[2m)[22m[32m 39[2mms[22m[39m
 [32m✓[39m tests/lib-api.test.ts [2m([22m[2m4 tests[22m[2m)[22m[32m 126[2mms[22m[39m
 [32m✓[39m tests/client-auth.test.ts [2m([22m[2m7 tests[22m[2m)[22m[32m 145[2mms[22m[39m
 [32m✓[39m tests/use-cms-realtime.test.tsx [2m([22m[2m1 test[22m[2m)[22m[32m 157[2mms[22m[39m
 [32m✓[39m tests/use-offline-queue.test.tsx [2m([22m[2m2 tests[22m[2m)[22m[32m 118[2mms[22m[39m
 [32m✓[39m tests/cms-clients.test.ts [2m([22m[2m6 tests[22m[2m)[22m[32m 71[2mms[22m[39m
[90mstderr[2m | tests/studio-helpers-v2.test.tsx[2m > [22m[2mstudio-helpers-v2 (confirmAction, FormField, plus-menu)[2m > [22m[2mFormField affiche un label permanent et la micro-aide
[22m[39monLayout relies on ResizeObserver which is not supported by your browser. Please include a polyfill, e.g., https://github.com/que-etc/resize-observer-polyfill.

 [32m✓[39m tests/studio-helpers-v2.test.tsx [2m([22m[2m3 tests[22m[2m)[22m[32m 176[2mms[22m[39m
 [32m✓[39m tests/use-cms-query.test.tsx [2m([22m[2m3 tests[22m[2m)[22m[32m 215[2mms[22m[39m
[90mstderr[2m | tests/recursive-card.test.tsx[2m > [22m[2mRecursiveCard[2m > [22m[2mrend le champ header du document
[22m[39monLayout relies on ResizeObserver which is not supported by your browser. Please include a polyfill, e.g., https://github.com/que-etc/resize-observer-polyfill.

 [32m✓[39m tests/recursive-card.test.tsx [2m([22m[2m2 tests[22m[2m)[22m[32m 106[2mms[22m[39m
 [32m✓[39m tests/local-cache.test.ts [2m([22m[2m4 tests[22m[2m)[22m[32m 10[2mms[22m[39m
 [32m✓[39m tests/client-base.test.ts [2m([22m[2m2 tests[22m[2m)[22m[32m 16[2mms[22m[39m
 [32m✓[39m tests/agent-props.test.ts [2m([22m[2m2 tests[22m[2m)[22m[32m 10[2mms[22m[39m

[2m Test Files [22m [1m[32m18 passed[39m[22m[90m (18)[39m
[2m      Tests [22m [1m[32m63 passed[39m[22m[90m (63)[39m
[2m   Start at [22m 00:25:58
[2m   Duration [22m 8.95s[2m (environment 69%, import 21%, transform 8%, tests 1%, worker 1%)[22m

[2mEnvironment [22m [33mjsdom was created 18 times[39m[2m · 65.81s total, 69% of tracked time[22m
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
      duration_ms: 1.500783
      type: 'test'
      ...
    1..1
ok 1 - diffBlueprints (CLI)
  ---
  duration_ms: 2.914252
  type: 'suite'
  ...
# Subtest: http client
    # Subtest: GET ok + erreur HTTP avec status
    ok 1 - GET ok + erreur HTTP avec status
      ---
      duration_ms: 54.476477
      type: 'test'
      ...
    # Subtest: resolveConfig : env > fichier > défaut
    ok 2 - resolveConfig : env > fichier > défaut
      ---
      duration_ms: 9.167597
      type: 'test'
      ...
    1..2
ok 2 - http client
  ---
  duration_ms: 64.108441
  type: 'suite'
  ...
# Subtest: init
    # Subtest: scaffold blueprint + config, refuse d’écraser sans --force
    ok 1 - scaffold blueprint + config, refuse d’écraser sans --force
      ---
      duration_ms: 7.848062
      type: 'test'
      ...
    1..1
ok 3 - init
  ---
  duration_ms: 8.082876
  type: 'suite'
  ...
# Subtest: blueprint diff/apply
    # Subtest: diff local vs export distant via client injecté
    ok 1 - diff local vs export distant via client injecté
      ---
      duration_ms: 3.287033
      type: 'test'
      ...
    # Subtest: apply envoie le blueprint local en dryRun si demandé
    ok 2 - apply envoie le blueprint local en dryRun si demandé
      ---
      duration_ms: 2.424696
      type: 'test'
      ...
    1..2
ok 4 - blueprint diff/apply
  ---
  duration_ms: 6.204862
  type: 'suite'
  ...
# Subtest: sdk generate + mcp configure
    # Subtest: sdk generate écrit openapi.json + client.mjs + README
    ok 1 - sdk generate écrit openapi.json + client.mjs + README
      ---
      duration_ms: 5.597101
      type: 'test'
      ...
    # Subtest: mcp configure écrit .mcp.json avec l’URL /api/v1/mcp
    ok 2 - mcp configure écrit .mcp.json avec l’URL /api/v1/mcp
      ---
      duration_ms: 2.484384
      type: 'test'
      ...
    1..2
ok 5 - sdk generate + mcp configure
  ---
  duration_ms: 8.496389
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
# duration_ms 270.256655

> test:sdui
> node backend/node_modules/tsx/dist/cli.mjs --test packages/expo-sdui/tests/*.test.ts

TAP version 13
# Subtest: expo-sdui — visual-edit protocol
    # Subtest: format/parse data-rs-source
    ok 1 - format/parse data-rs-source
      ---
      duration_ms: 2.376358
      type: 'test'
      ...
    1..1
ok 1 - expo-sdui — visual-edit protocol
  ---
  duration_ms: 3.867083
  type: 'suite'
  ...
# Subtest: expo-sdui — view-model
    # Subtest: filtre les plateformes et extrait les sources
    ok 1 - filtre les plateformes et extrait les sources
      ---
      duration_ms: 0.444181
      type: 'test'
      ...
    1..1
ok 2 - expo-sdui — view-model
  ---
  duration_ms: 0.665548
  type: 'suite'
  ...
# Subtest: expo-sdui — registry
    # Subtest: register/resolve/has + knownTypes inclut les défauts
    ok 1 - register/resolve/has + knownTypes inclut les défauts
      ---
      duration_ms: 0.361347
      type: 'test'
      ...
    1..1
ok 3 - expo-sdui — registry
  ---
  duration_ms: 0.472656
  type: 'suite'
  ...
# Subtest: expo-sdui — client SDUI
    # Subtest: getPage construit l’URL target=expo + sourceMap et propage les headers
    ok 1 - getPage construit l’URL target=expo + sourceMap et propage les headers
      ---
      duration_ms: 44.430857
      type: 'test'
      ...
    # Subtest: erreur HTTP avec status
    ok 2 - erreur HTTP avec status
      ---
      duration_ms: 0.95391
      type: 'test'
      ...
    1..2
ok 4 - expo-sdui — client SDUI
  ---
  duration_ms: 45.763493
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
# duration_ms 309.871856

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
      duration_ms: 8.278247
      type: 'test'
      ...
    # Subtest: CRUD documents + filtre SQL dynamique + relations + domaine résolu par Host
    ok 2 - CRUD documents + filtre SQL dynamique + relations + domaine résolu par Host
      ---
      duration_ms: 270.588496
      type: 'test'
      ...
    1..2
ok 1 - Intégration PostgreSQL (migrations, filter-sql, relations, domaines)
  ---
  duration_ms: 345.334281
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
# duration_ms 1330.878942
- Tests d'integration Node/TS (npm run test:integration) : OK
[fixtures] Aucune capture brute a anonymiser (conservation du modele existant)
[browseros-qa] Serveur localhost deja actif sur http://localhost:8081
[visual-qa] Pret (HTTP 200) | routes=3 | defauts_auto=7
[browseros-qa] Sonde localhost OK. Manifeste BrowserOS pret : logs/browseros_audit_manifest.json
[browseros-qa] Rapport visuel mis a jour : docs/10_VISUAL_DEFECTS_REPORT.md
- QA Localhost & BrowserOS : OK (voir docs/10_VISUAL_DEFECTS_REPORT.md)
[improvement-loop] retenues=331 rejetees=0 top=[Audit Interne] Ajouter tests unitaires pour backend/src/bootstrap-app-routes.ts
- Boucle d'amelioration constante : synchronisee (docs/07_IMPROVEMENT_AUDIT.md)
- Stack locale : arretee proprement

Resultat global : OK
