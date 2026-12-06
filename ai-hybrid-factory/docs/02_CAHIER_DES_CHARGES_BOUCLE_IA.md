# Chapitre 2 — Architecture & Cahier des Charges : Boucle de Développement IA Hybride

> **Chapitre 2 sur 10** · [← Chapitre 1](./01_WHITE_PAPER.md) · [Chapitre 3 →](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md) · [Message Initial IA](./00_MESSAGE_INITIAL_IA.md)

## 1. Objectif du Projet
Créer un **dossier portable, reproductible et agnostique** permettant d'automatiser le développement logiciel (sites web, APIs, conteneurs — aussi bien dans le monorepo intégré que sur un projet externe `TARGET_PROJECT_DIR`) et le traitement massif de médias en combinant :
1. **Un hôte local sécurisé (Multi-OS : Linux Fedora/Debian, macOS, Windows)** : Détenteur exclusif de tous les secrets (`.env`, clés SSH, tokens Git, clés API tierces), responsable de la supervision (`vastai`), des tests réels d'intégration et de la documentation (`Antigravity`).
2. **Un moteur Vast.ai configurable (`GPU_QUERY`)** : reçoit le code non sensible via `rsync`/SSH et exécute la boucle IA (`Ollama` / `vLLM` + services natifs). Selon `GPU_REUSE_WARM_INSTANCE` et `GPU_PIN_INSTANCE`, la même instance peut servir plusieurs cycles; un cycle réussi ne signifie pas qu'elle est détruite. Ne jamais lancer une seconde instance lorsqu'une instance est épinglée.
3. **Un dépôt Git (GitHub / Forgejo / Git local séparé par cible)** : Réceptacle des branches de travail validées (`ai-auto-improve`) et déclencheur de déploiement continu.

---

## 2. Principe de Sécurité : « Zero-Secret on GPU / Mock-on-GPU, Real-on-Host »
* **Aucune clé sensible** ne quitte jamais le poste hôte local : ni `.env`, ni `.git/config`, ni clés SSH, ni tokens API.
* **Données simulées sur le GPU :** L'instance distante travaille exclusivement avec `.env.mock` (ou `.vast_remote_app.env`) et des fichiers de données témoins (`fixtures/`).
* **Validation réelle sur l'Hôte :** À la fin de chaque tranche (`CYCLE_DURATION_MIN`, 10 min dans la configuration RealStackCMS observée), le code et les journaux sont rapatriés avant les tests locaux. La même instance chaude est conservée lorsque le préflight Vast/SSH la confirme; le plancher de crédit, la réserve et le coût restant sont contrôlés pendant l'exécution.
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
4. Le trap `cleanup EXIT` applique la politique configurée : vérifier les journaux pour savoir si l'instance a été conservée ou détruite. En mode chaud/épinglé, ne pas interrompre le superviseur en cours pour le recharger; le signal peut détruire le cache et aucun arrêt inter-cycle sûr n'est encore confirmé.
5. `rsync` (ou `tar+ssh`) pousse le code cible, `docs/` (isolé dans `.factory-docs` si projet externe), les scripts (`.factory-scripts` si projet externe) et `.env.mock` en excluant `.git` et le `.env` local.

### Phase B : Exécution des micro-sprints GPU (`ContainerGpu`)
1. `run_gpu_task.sh` démarre sur l'instance Vast.ai pré-validée, sous un budget dérivé de `CYCLE_DURATION_MIN` et `CYCLE_GPU_MARGIN_MIN`; le profil observé réserve quatre minutes à la préparation, au rapatriement et à la validation.
2. **Mode Code :**
   * Démarre `Ollama` (ou `vLLM`) et charge le modèle de code `qwen3-coder:30b` (Qwen3-Coder-30B-A3B-Instruct, MoE 30,5B / 3,3B actifs, ~19 Go Q4_K_M).
   * Configure `Podman` en mode rootless (`--storage-driver=vfs` ou `fuse-overlayfs`).
   * `gpu_multiagent.py` lit le noyau prioritaire de `docs/08_NEXT_SPRINT.md` et exécute des micro-sprints isolés selon `GPU_WORKERS` et le temps restant. Après un appel planner lent, aucun worker nouveau ne doit démarrer si l'échéance est dépassée; les changements fusionnés passent ensuite une vérification finale.
3. **Mode Médias / Vidéos lourdes :**
   * Génère les fichiers `.mp4` ou artefacts dans `/workspace/output/`.
   * En parallèle sur Fedora, `vast_supervisor.sh` exécute toutes les 15 secondes un `rsync --remove-source-files` pour aspirer les vidéos dès leur création vers `outputs_ia/` et libérer le disque du conteneur.

### Réglages d'inférence (à vérifier dans `.env`)

1. Ne pas recopier des chiffres de débit ou un profil RTX 5090 dans une configuration RTX 3090 sans mesure locale.
2. Pour le profil RTX 3090 observé, commencer à `OLLAMA_NUM_CTX=8192`, cache KV `q8_0`, `OLLAMA_NUM_PARALLEL=1` et `GPU_WORKERS=1`; vérifier résidence CUDA, mémoire et absence d'OOM avant d'augmenter la concurrence.
3. Valider chaque plan et patch par le JSON Schema configuré; traiter une génération mal formée comme un micro-sprint rejeté et conserver le diagnostic.
4. Respecter les règles d'édition de la factory (`FULL_REWRITE_MAX_LINES` et politique Write-First); les seuils ne remplacent pas la validation du diff.

### Phase C : Rapatriement, Tests & QA (`Vast.ai -> Hôte`)
1. À la fin de chaque cycle configuré ou de la tâche, `vast_supervisor.sh` rapatrie le code et les journaux par bundle Git non destructif avant l'intégration locale.
2. L'hôte lance la stack locale avec sa configuration protégée, puis exécute `ci-local.sh`, les tests d'intégration et les contrôles réellement présents dans le projet.
3. **Essai localhost & QA visuelle BrowserOS neo (`scripts/localhost_browseros_qa.sh`) :**
   * `scripts/visual_qa_probe.py` contrôle l'HTTP et le HTML initial des routes. Cette sonde n'est pas une session BrowserOS interactive : captures, snapshots et actions réelles ne sont déclarés faits que si le MCP BrowserOS neo est connecté et que leurs preuves existent.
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
   * Il importe et vérifie les bundles sans écraser les modifications locales; tout push distant reste soumis à l'autorisation et à la configuration en vigueur.
   * Il ne lance le cycle suivant que si les limites de temps, le budget, le plancher de crédit et l'état de l'instance le permettent.

---

## 5. Instructions pour Antigravity (Génération Initiale)

Lorsque tu initialises ce dossier portable, génère tous les fichiers listés dans la section 3 en respectant impérativement ces contraintes techniques :
1. **Tolérance aux pannes :** Tous les scripts Bash doivent utiliser `set -euo pipefail` et un `trap cleanup` qui applique explicitement la politique de conservation ou de destruction de l'instance.
2. **Compatibilité Podman :** Toute commande de conteneurisation dans `scripts/run_gpu_task.sh` doit fonctionner sans démon root (`podman` + `podman-compose` avec fallback `--storage-driver=vfs`).
3. **Protection anti-boucle infinie :** Implémenter un fichier compteur `.CYCLE_COUNT` sur Fedora qui stoppe l'orchestration automatique au bout de `MAX_CYCLES` itérations ou dès la présence du fichier `.DONE`.
4. **Agnosticisme :** Permettre de basculer entre `TASK_MODE=code` et `TASK_MODE=media` via une simple variable dans `config/factory.conf`.

---

## 6. Cycle configuré de l'Agent Orchestrateur

Le superviseur hôte orchestre et vérifie. Il suit `CYCLE_DURATION_MIN` (10 minutes dans la configuration RealStackCMS observée), avec une marge définie par `.env`. Le démarrage à froid et le téléchargement d'un modèle peuvent dépasser le temps worker; les cycles chauds réutilisent l'instance et le modèle vérifiés. La boucle s'arrête dès qu'un garde de temps, de budget, de crédit ou d'instance refuse la suite.

### Étape 1 — Planifier depuis les preuves (`T0`)
- Lire l'état réel : `07_IMPROVEMENT_AUDIT.md`, `09_CYCLE_REPORT.md`, `10_VISUAL_DEFECTS_REPORT.md`, résultats de tests, `gpu_memory.json`, benchmark concurrentiel de la niche.
- Rédiger `08_NEXT_SPRINT.md` avec un noyau front-loadé dans les 3 500 premiers caractères : objectif atomique, fichiers cibles, critères, preuve de test et doctrine Anti-Akira; ne remplir que les workers autorisés par `GPU_WORKERS`.
- Adapter la portée au temps réellement disponible après le préflight. Un petit changement vérifiable vaut mieux qu'un patch massif qui ne peut pas être testé avant l'échéance.

### Étape 2 — Développement dans la fenêtre worker
- Le superviseur lance exactement une boucle selon le mode autorisé (`--autonomous` ou `--keep-warm`), puis suit les journaux au moins chaque minute sans interrompre une tâche active ni démarrer un second superviseur.
- Les workers utilisent les sandboxes transactionnelles et le modèle résident (`qwen3-coder:30b`). Avec `GPU_WORKERS=1`, une seule tâche est exécutée à la fois; chaque micro-sprint doit produire un diff vérifiable.
- `CYCLE_TIMEOUT_GPU` et l'échéance absolue bornent le travail; après l'échéance, le planner ne lance aucun nouveau worker et les modifications fusionnées passent la vérification finale. Une instance chaude reste épinglée si Vast/SSH la confirment.

### Étape 3 — Rapatriement, analyse et tests
- Rapatrier le code et les logs sur l'hôte ; vérifier l'intégrité des tests protégés par SHA-256 (rollback automatique en cas de modification).
- Exécuter `ci-local.sh` et les suites du dépôt; vérifier le HTML initial des routes critiques. La sonde HTTP ne prouve pas une interaction BrowserOS : captures, snapshots et actions réelles ne sont déclarés faits que si le MCP est connecté et ses preuves enregistrées.
- Consigner les résultats, les régressions, les défauts visuels et les preuves dans `09_CYCLE_REPORT.md` et `10_VISUAL_DEFECTS_REPORT.md`.

### Étape 4 — Amélioration et nouveau plan
- Analyser le diff et les rapports, mettre à jour `07_IMPROVEMENT_AUDIT.md` avec le score `S = (I × A) / E`.
- Corriger ou rollback les régressions ; mettre à jour l'architecture et les contrats si nécessaire.
- Rédiger `08_NEXT_SPRINT.md` à partir des preuves du cycle précédent et ne relancer que si le garde de temps, de budget, de crédit et d'instance l'autorise.

> **Interdiction :** réutiliser un plan précédent ou confondre approbation d'un audit avec preuve produit. Chaque cycle doit apporter un diff utile, une preuve de test et un statut QA exact.

## Exigences de fiabilité d'infrastructure — mise à jour 2026-12-05

Le périmètre actif est le projet cible réel, RealStackCMS, lorsque préflight, instance, temps et crédit sont valides. Les améliorations d'outillage relèvent du superviseur hôte; les workers GPU ne doivent pas recevoir de tâches d'exploitation Vast.

1. Séparer le budget de préparation/démarrage (`GPU_TASK_WALL_TIMEOUT`) du budget worker (`CYCLE_TIMEOUT_GPU`) et borner individuellement APT, Node, Ollama, SSH et synchronisation.
2. Favoriser l'image Ollama préinstallée, puis essayer une image générique sur une offre neuve si démarrage/SSH échoue.
3. Vérifier depuis chaque instance les chemins réseau réellement nécessaires : SSH entrant, asset GitHub après redirection, registre Ollama et téléchargement du modèle.
4. Journaliser l'étape, la durée, le code et l'hôte; classifier les échecs et préserver le diagnostic après destruction de l'instance.
5. Blacklister une offre en échec pour la session et retester le mécanisme de sélection/repli sans relouer cette offre.
6. Exiger des tests unitaires pour les statuts, reprises et rapports; le test réel Vast ne compte comme validé que si SSH, runtime, modèle, workers et destruction finale ont tous une preuve.
