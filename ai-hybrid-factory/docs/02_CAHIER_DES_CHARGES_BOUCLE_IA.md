# Chapitre 2 — Architecture & Cahier des Charges : Boucle de Développement IA Hybride

> **Chapitre 2 sur 10** · [← Chapitre 1](./01_WHITE_PAPER.md) · [Chapitre 3 →](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md) · [Message Initial IA](./00_MESSAGE_INITIAL_IA.md)

## 1. Objectif du Projet
Créer un **dossier portable, reproductible et agnostique** permettant d'automatiser le développement logiciel (sites web, APIs, conteneurs — aussi bien dans le monorepo intégré que sur un projet externe `TARGET_PROJECT_DIR`) et le traitement massif de médias en combinant :
1. **Un hôte local sécurisé (Multi-OS : Linux Fedora/Debian, macOS, Windows)** : Détenteur exclusif de tous les secrets (`.env`, clés SSH, tokens Git, clés API tierces), responsable de la supervision (`vastai`), des tests réels d'intégration et de la documentation (`Antigravity`).
2. **Un moteur de calcul jetable et amnésique (Vast.ai GPU configurable `GPU_QUERY`)** : Loué à la seconde selon les prix du marché (ex. RTX 3090 / 4090 / 5090), recevant uniquement le code non sensible via `rsync`/SSH, exécutant la boucle de développement/rendu IA en local (`Ollama` / `vLLM` + services natifs), et détruit automatiquement dès la fin du cycle ou de l'enveloppe chaude.
3. **Un dépôt Git (GitHub / Forgejo / Git local séparé par cible)** : Réceptacle des branches de travail validées (`ai-auto-improve`) et déclencheur de déploiement continu.

---

## 2. Principe de Sécurité : « Zero-Secret on GPU / Mock-on-GPU, Real-on-Host »
* **Aucune clé sensible** ne quitte jamais le poste hôte local : ni `.env`, ni `.git/config`, ni clés SSH, ni tokens API.
* **Données simulées sur le GPU :** L'instance distante travaille exclusivement avec `.env.mock` (ou `.vast_remote_app.env`) et des fichiers de données témoins (`fixtures/`).
* **Validation réelle sur l'Hôte :** À la fin de chaque tranche (`CYCLE_DURATION_MIN`, ex. 20–30 min), le code est rapatrié sur l'hôte, l'instance est détruite (ou réutilisée à chaud dans la limite configurée), et l'hôte exécute les tests d'intégration avec le vrai fichier `.env`.
* **Mise à jour automatique des fixtures :** Lors du test réel sur l'hôte, le schéma des réponses réelles (anonymisé) est sauvegardé dans `fixtures/` afin que le cycle GPU suivant développe contre la structure exacte des données de production.

---

## 3. Structure du Dossier Portable (`ai-hybrid-factory/`)

> Voir l'arborescence à jour et l'inventaire des chapitres ordonnés `00..10` dans [`00_MESSAGE_INITIAL_IA.md`](./00_MESSAGE_INITIAL_IA.md), [`05_ARCHITECTURE.md`](./05_ARCHITECTURE.md) et [`06_GUIDE_FACTORY_ET_SCRIPTS.md`](./06_GUIDE_FACTORY_ET_SCRIPTS.md). Les fichiers historiques (`compose.yaml`, `config/factory.conf`, `docs/01..10`, `backend/`, `harvester/`, `frontend/`, `packages/` selon la cible, `scripts/`, `tests/`) doivent être vérifiés et documentés selon le projet réel.

---

## 4. Flux d'Exécution Détaillé (Cycle Configurable `CYCLE_DURATION_MIN`)

### Phase A : Provisionnement & Injection (`Hôte -> Vast.ai`)
1. L'opérateur ou `Antigravity` vérifie d'abord la réalité du poste (`env_loader.py --preflight`) et lance `scripts/vast_supervisor.sh`.
2. `vast_supervisor.sh` vérifie les gardes (`.DONE`, `.CYCLE_COUNT`, `MAX_CYCLES`, `MAX_BUDGET_USD`, `AUTONOMOUS_MAX_HOURS`).
3. Il interroge `vastai search offers` selon les paramètres configurés (`GPU_QUERY`, `VAST_STRICT_GPU`, `VAST_MIN_VRAM_GB`, `VAST_MAX_DPH`, `VAST_MIN_INET_DOWN`, `MIN_RELIABILITY`).
4. Un piège système (`trap cleanup EXIT`) garantit l'appel à `vastai destroy instance -y` en cas d'erreur, d'interruption (`Ctrl+C`) ou de fin normale.
5. `rsync` (ou `tar+ssh`) pousse le code cible, `docs/` (isolé dans `.factory-docs` si projet externe), les scripts (`.factory-scripts` si projet externe) et `.env.mock` en excluant `.git` et le `.env` local.

### Phase B : Exécution Massive sur GPU (`ContainerGpu`)
1. `run_gpu_task.sh` démarre dans le conteneur Vast.ai sous un verrou temporel strict (`timeout 30m`).
2. **Mode Code :**
   * Démarre `Ollama` (ou `vLLM`) et charge le modèle de code `qwen3-coder:30b` (Qwen3-Coder-30B-A3B-Instruct, MoE 30,5B / 3,3B actifs, ~19 Go Q4_K_M).
   * Configure `Podman` en mode rootless (`--storage-driver=vfs` ou `fuse-overlayfs`).
   * Exécute `gpu_dev_loop.py` qui lit `docs/NEXT_SPRINT.md`, modifie `src/`, lance `podman-compose` + `tests/unit/` et boucle sur ses propres erreurs jusqu'à réussite.
3. **Mode Médias / Vidéos lourdes :**
   * Génère les fichiers `.mp4` ou artefacts dans `/workspace/output/`.
   * En parallèle sur Fedora, `vast_supervisor.sh` exécute toutes les 15 secondes un `rsync --remove-source-files` pour aspirer les vidéos dès leur création vers `outputs_ia/` et libérer le disque du conteneur.

### Réglages Code-Only RTX 5090 (à appliquer au moteur d'inférence)

1. **Continuous Batching vLLM / SGLang :** 4 à 8 sous-tâches indépendantes en parallèle (NVFP4/MXFP4) pour viser **500–800+ tokens/s** cumulés au lieu d'une requête unique limitée par la bande passante mémoire.
2. **Structured Outputs :** schéma JSON strict (`path`/`content`) et température **0.0–0.1** pour éliminer le texte conversationnel et les erreurs de parsing.
3. **N-gram Speculative Decoding :** activer le Prompt-Lookup dans vLLM ou llama.cpp pour réutiliser les tokens du plan et gagner **+30 % à +60 %** de vitesse.
4. **Taille des fichiers :** **< 150 lignes** → réécriture complète via `files` ; **>= 150 lignes** → `edits` Search/Replace ciblés.

### Phase C : Rapatriement, Destruction, Test Réel & QA BrowserOS (`Vast.ai -> Fedora`)
1. À l'issue des 30 minutes (ou fin de tâche), `vast_supervisor.sh` rapatrie `src/`, `tests/` et les logs vers Fedora, puis **détruit immédiatement l'instance Vast.ai**.
2. Fedora lance la stack locale avec le **vrai `.env`** (`podman-compose --env-file .env up -d --build`) et exécute `tests/integration/`.
3. **Essai localhost & QA visuelle BrowserOS neo (`scripts/localhost_browseros_qa.sh`) :**
   * Le site développé est lancé sur `localhost` (`LOCALHOST_URL`, ex. `http://localhost:8080`), sondé automatiquement (`scripts/visual_qa_probe.py`) puis essayé en conditions réelles dans **BrowserOS neo** (`scripts/browseros_visual_probe.js` via `browseros-neo:run` + `screenshot` desktop/mobile + `snapshot`/`act`).
   * Les défauts visuels manqués (débordements, images/assets cassés, contrastes, ergonomie TDAH-Friendly, états vides/erreur, responsive) sont documentés dans `docs/10_VISUAL_DEFECTS_REPORT.md`.
4. Les résultats et logs d'erreurs réelles sont écrits dans `docs/09_CYCLE_REPORT.md`.

### Phase D : Supervision, Itération d'Amélioration Constante & Bouclage (`Antigravity -> Git`)
1. `Antigravity` analyse `docs/09_CYCLE_REPORT.md`, `docs/10_VISUAL_DEFECTS_REPORT.md` et le diff Git local.
2. Il exécute la boucle d'amélioration constante décrite dans [`03_CULTURE_COPIER_ET_FAIRE_MIEUX.md`](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md) et [`04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md`](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md) (`scripts/improvement_loop.py`, `docs/07_IMPROVEMENT_AUDIT.md`) :
   * Croise l'audit interne (dont les défauts visuels BrowserOS et les 10 tests UX) et le benchmarking concurrentiel multi-facettes.
   * Calcule le score de priorité $S = \frac{I \times A}{E}$ en rejetant toute idée dont l'alignement ADN $A < 5$ et en vérifiant les licences open source.
3. Il met à jour `docs/05_ARCHITECTURE.md` avec les fonctionnalités validées en conditions réelles.
4. Si des défauts visuels, erreurs d'intégration API ou améliorations prioritaires subsistent :
   * Il rédige les corrections et améliorations « Faire Mieux » (harmonisées Anti-Akira) dans `docs/08_NEXT_SPRINT.md`.
   * Il commit et pousse sur la branche `ai-auto-improve` via les clés SSH locales de Fedora.
   * Il relance automatiquement le cycle suivant de 30 minutes jusqu'à création du fichier marqueur `.DONE`.

---

## 5. Instructions pour Antigravity (Génération Initiale)

Lorsque tu initialises ce dossier portable, génère tous les fichiers listés dans la section 3 en respectant impérativement ces contraintes techniques :
1. **Tolérance aux pannes :** Tous les scripts Bash doivent utiliser `set -euo pipefail` et implémenter un `trap` de destruction d'instance Vast.ai.
2. **Compatibilité Podman :** Toute commande de conteneurisation dans `scripts/run_gpu_task.sh` doit fonctionner sans démon root (`podman` + `podman-compose` avec fallback `--storage-driver=vfs`).
3. **Protection anti-boucle infinie :** Implémenter un fichier compteur `.CYCLE_COUNT` sur Fedora qui stoppe l'orchestration automatique au bout de `MAX_CYCLES` itérations ou dès la présence du fichier `.DONE`.
4. **Agnosticisme :** Permettre de basculer entre `TASK_MODE=code` et `TASK_MODE=media` via une simple variable dans `config/factory.conf`.

---

## 6. Cycle Classique de l'Agent Orchestrateur (20 minutes)

Le superviseur hôte **n'implémente pas** : il pilote une boucle de quatre étapes, répétée jusqu'à la perfection du projet ou l'atteinte des garde-fous (`.DONE`, `MAX_CYCLES`, `AUTONOMOUS_MAX_HOURS`, `MAX_BUDGET_USD`).

### Étape 1 — L'orchestrateur développe un plan immense (`T0`)
- Lire l'état réel : `07_IMPROVEMENT_AUDIT.md`, `09_CYCLE_REPORT.md`, `10_VISUAL_DEFECTS_REPORT.md`, résultats de tests, `gpu_memory.json`, benchmark concurrentiel de la niche.
- Rédiger `08_NEXT_SPRINT.md` avec un **noyau multi-workers front-loadé** (les 3 500 premiers caractères sont seuls lus par le planner GPU) : un objectif massif par worker (`backend`, `harvester`, `frontend`, `packages`), les fichiers cibles, les critères d'acceptation, l'inspiration concurrentielle (licences permissives) et la doctrine Anti-Akira.
- Le plan doit être assez vaste pour occuper les 20 minutes : plusieurs fichiers, plusieurs tests, plusieurs écrans ou endpoints par worker ; interdiction de se limiter à une seule petite modification.

### Étape 2 — Les workers développent 20 minutes non-stop (`T0 → T0+20`)
- L'orchestrateur lance `scripts/vast_supervisor.sh --keep-warm` et reste en **stand-by** : il n'interrompt pas la session, ne micro-gère pas et ne relance pas les workers.
- Les workers GPU travaillent en parallèle dans des sandboxes disjointes (PostgreSQL/Redis isolés), avec le modèle résident (`qwen3-coder:30b`), contrats/schémas d'abord, puis code, puis tests.
- Le timeout GPU (`CYCLE_TIMEOUT_GPU = CYCLE_DURATION_MIN - CYCLE_GPU_MARGIN_MIN`) borne la session ; l'instance reste chaude pour le cycle suivant.

### Étape 3 — Rapatriement, analyse et tests (`T0+20 → T0+25`)
- Rapatrier le code et les logs sur l'hôte ; vérifier l'intégrité des tests protégés par SHA-256 (rollback automatique en cas de modification).
- Exécuter `npm run typecheck`, `npm run test`, `npm run lint`, `npm run test:cli`, `npm run test:sdui`, l'intégration PostgreSQL, puis la QA localhost et BrowserOS (desktop + mobile).
- Consigner les résultats, les régressions, les défauts visuels et les preuves dans `09_CYCLE_REPORT.md` et `10_VISUAL_DEFECTS_REPORT.md`.

### Étape 4 — L'orchestrateur améliore et développe un nouveau plan immense (`T0+25 → T0+30`)
- Analyser le diff et les rapports, mettre à jour `07_IMPROVEMENT_AUDIT.md` avec le score `S = (I × A) / E`.
- Corriger ou rollback les régressions ; mettre à jour l'architecture et les contrats si nécessaire.
- Rédiger un **nouveau** `08_NEXT_SPRINT.md` plus ambitieux, fondé sur les preuves du cycle précédent et les meilleures pratiques de la niche, puis relancer l'étape 2.

> **Interdiction :** réutiliser tel quel un plan précédent. Chaque cycle de 20 minutes doit apporter un lot massif, testé, harmonisé et mesurable.

## Exigences de fiabilité d'infrastructure — mise à jour 2026-12-05

Le périmètre de développement prioritaire est la factory `ai-hybrid-factory/`. Les travaux sur le projet produit cible restent en pause jusqu'à validation des conditions d'exécution Vast.

1. Séparer le budget de préparation/démarrage (`GPU_TASK_WALL_TIMEOUT`) du budget worker (`CYCLE_TIMEOUT_GPU`) et borner individuellement APT, Node, Ollama, SSH et synchronisation.
2. Favoriser l'image Ollama préinstallée, puis essayer une image générique sur une offre neuve si démarrage/SSH échoue.
3. Vérifier depuis chaque instance les chemins réseau réellement nécessaires : SSH entrant, asset GitHub après redirection, registre Ollama et téléchargement du modèle.
4. Journaliser l'étape, la durée, le code et l'hôte; classifier les échecs et préserver le diagnostic après destruction de l'instance.
5. Blacklister une offre en échec pour la session et retester le mécanisme de sélection/repli sans relouer cette offre.
6. Exiger des tests unitaires pour les statuts, reprises et rapports; le test réel Vast ne compte comme validé que si SSH, runtime, modèle, workers et destruction finale ont tous une preuve.
