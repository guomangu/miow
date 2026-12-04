# Chapitre 1 — White Paper Produit & Contrat IA (`ai-hybrid-factory`)

> **Chapitre 1 sur 10** · [← Retour au Message Initial IA](./00_MESSAGE_INITIAL_IA.md) · [Chapitre 2 →](./02_CAHIER_DES_CHARGES_BOUCLE_IA.md) · [Chapitre 4 (UX/UI TDAH-Friendly) →](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md)
>
> **Note d'adaptation universelle :** Ce chapitre sert de contrat d'ADN pour le monorepo par défaut (`Local-First` / `Agent-First`) et d'ancrage générique. Si `TARGET_PROJECT_DIR` vise un **nouveau projet** ou un **projet externe différent**, vérifiez avec `--preflight` que cette vision et ces principes correspondent bien au projet cible et **adaptez ce document** avant de lancer les cycles GPU.

Document d'ancrage fonctionnel et architectural lu en permanence par le **GPU Sprint Planner**, les workers autonomes (`backend`, `harvester`, `frontend`) et le concepteur hôte (`neo_doc_planner.py`) afin de maintenir une cohérence métier totale sur plusieurs heures d'exécution autonome sans dérive.

## 1. Vision & Proposition de Valeur

Construire une plateforme **Local-First, géolocalisée (WGS84 / EPSG:4326) et Agent-First** capable d'ingérer des sources externes de manière asynchrone et résiliente, de les indexer spatialement dans PostgreSQL + PostGIS, et de les restituer avec une latence minimale sur web et mobile (Expo).

## 2. Principes Non Négociables (Invariants)

1. **Souveraineté des données :** Aucune donnée centrale métier créée artificiellement en local (uniquement agrégation/normalisation `(source, external_id)` + entités locales autorisées : comptes, discussions, préférences, favoris).
2. **Backend 100 % asynchrone (`Hono`) :** Zéro appel HTTP externe synchrone dans `backend/`. Réponse immédiate depuis PostgreSQL/cache ou mise en file BullMQ avec HTTP `202 Accepted`. Contrat HTTP exposé et synchronisé dans `docs/openapi.json` (`GET /openapi.json`).
3. **Cache spatial déterministe & Harvesters par lots :**
   - Cache de proximité par cellule **GeoHash-6** (`TTL 24h`) avec purge automatique des entrées expirées.
   - Harvesters idempotents (`INSERT ... ON CONFLICT DO UPDATE`), supportant l'hydratation unitaire et par lots (`executeBatch`) et la médiation de zones tampons transfrontalières (`dist(u, bordure) <= R`).
4. **Frontend « Agent-First » & Offline-First (`Expo`) :**
   - Composants atomiques (`<= 100` lignes/fichier) avec design tokens unifiés (`src/constants/theme.ts`).
   - Sémantique DOM explicite (`data-agent-action`, `data-agent-context`, `aria-busy`) et émission de `CustomEvent` (`factory:action-status`) pour vérification déterministe par BrowserOS neo.
   - File locale de mutations hors-ligne rejouée au retour du réseau.
5. **Qualité & Modularité IA :**
   - Fichiers applicatifs courts (`<= 100` lignes) à responsabilité unique (SRP).
   - Documentation locale (`README.md`) dans chaque module (`backend/`, `harvester/`, `frontend/`, `scripts/`, `tests/`).
   - Aucune modification destructive des tests unitaires existants (`GPU_PROTECT_TESTS=true`).
6. **Cohérence Fractale Anti-Akira & Ergonomie TDAH-Friendly ([Chapitre 3](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md) & [Chapitre 4](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md)) :**
   - Le produit ne doit jamais gonfler en masse hétérogène (« effet boule biologique Akira ») lors des heures de développement autonome : toute nouvelle capacité ou fonctionnalité opposée inspirée d'un concurrent est unifiée dans un seul modèle conceptuel, avec **groupement fractal en 3 niveaux** (max 3–5 contrôles/carte), **divulgation progressive en 3 strates** (Essentiel / Personnalisation / Expert), **navigation chronologique $\le 5$ entrées**, boutons *Verbe + Objet* sans jargon, **5 états d'interface** (vide, chargement, partiel, idéal, erreur bienveillante), sauvegarde automatique et droit à l'erreur.
