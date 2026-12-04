# Tests & Mocks (`tests/`)

Validation multi-niveaux garantissant la boucle « Zéro Erreur ».

## Structure

- `tests/unit/` : Tests exécutés sur GPU (`.env.mock` + mock `:3999`) et localement (`test_*.py` + `*.test.ts`). **Protégés contre toute altération par `GPU_PROTECT_TESTS=true` et contrôle SHA-256.**
- `tests/integration/` : Tests réels sur le poste hôte après `./stop.sh && ./start.sh` contre Podman/Docker et `.env` local.
- `tests/mocks/external_api_server.mjs` : Serveur HTTP Node `:3999` servant `fixtures/<source>/sample_response.json`.

## Exécution Rapide

- Python : `python3 -m unittest discover -s tests/unit -p 'test_*.py' -v`
- TS (sans deps npm pour modules purs) : `node --experimental-strip-types --test tests/unit/contracts.test.ts`
- TS complet (avec `node_modules`) : `npm run test:unit` / `npm run test:integration`
