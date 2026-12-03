# Architecture & Spécifications : Boucle de Développement IA Hybride (Fedora + Vast.ai + Git)

## 1. Objectif du Projet
Créer un **dossier portable, reproductible et agnostique** permettant d'automatiser le développement logiciel (sites web, APIs, conteneurs) et le traitement massif de médias (génération vidéo/image) en combinant :
1. **Un hôte local sécurisé (Fedora)** : Détenteur exclusif de tous les secrets (`.env`, clés SSH, tokens Git, clés API tierces), responsable de la supervision (`VastCli`), des tests réels d'intégration et de la documentation (`Antigravity`).
2. **Un moteur de calcul jetable et amnésique (Vast.ai RTX 3090/4090)** : Loué à la seconde (~0,10 $/h), recevant uniquement le code non sensible via `rsync` sur SSH, exécutant la boucle de développement/rendu IA en local (`Ollama` / `vLLM` + `Podman rootless`), et détruit automatiquement dès la fin du cycle.
3. **Un dépôt Git (GitHub / Forgejo sur VPS)** : Réceptacle des branches de travail validées (`ai-auto-improve`) et déclencheur de déploiement continu vers le VPS de production.

---

## 2. Principe de Sécurité : « Zero-Secret on GPU / Mock-on-GPU, Real-on-Host »
* **Aucune clé sensible** ne quitte jamais le poste Fedora local : ni `.env`, ni `.git/config`, ni clés SSH, ni tokens API.
* **Données simulées sur le GPU :** Le conteneur distant travaille exclusivement avec `.env.mock` et des fichiers de données témoins (`fixtures/sample_api_response.json`).
* **Validation réelle sur Fedora :** À la fin de chaque tranche de **30 minutes**, le code est rapatrié sur Fedora, le GPU est détruit, et Fedora exécute les tests d'intégration avec le vrai fichier `.env`.
* **Mise à jour automatique des fixtures :** Lors du test réel sur Fedora, le schéma des réponses réelles (anonymisé) est sauvegardé dans `fixtures/` afin que le cycle GPU suivant développe contre la structure exacte des données de production.

---

## 3. Arborescence du Dossier Portable à Générer par Antigravity

Antigravity doit initialiser et maintenir la structure de dossiers suivante :

```text
ai-hybrid-factory/
├── .env                          # [LOCAL UNIQUEMENT - GITIGNORED] Vraies clés API & tokens
├── .env.mock                     # [SYNCHRONISÉ GPU] Variables simulées pour le dev distant
├── .gitignore                    # Exclut .env, outputs_ia/, logs/, .CYCLE_COUNT
├── docker-compose.yml            # Stack applicative (compatible Podman rootless)
├── config/
│   └── factory.conf              # Paramètres : prix max $/h, durée cycle (30m), max cycles (6)
├── docs/
│   ├── ARCHITECTURE.md           # Documentation technique vivante maintenue par Antigravity
│   ├── NEXT_SPRINT.md            # Cahier des charges du prochain cycle de 30 min
│   └── CYCLE_REPORT.md           # Rapport automatique des tests réels (Fedora) après chaque cycle
├── fixtures/
│   └── sample_api_response.json  # Exemple réel anonymisé pour le développement hors-ligne sur GPU
├── scripts/
│   ├── vast_supervisor.sh        # Orchestrateur principal exécuté sur Fedora (VastCli + Rsync + Git)
│   ├── run_gpu_task.sh           # Point d'entrée exécuté à l'intérieur du conteneur Vast.ai
│   ├── gpu_dev_loop.py           # Boucle IA locale sur RTX 3090 (Code + Tests Podman + Auto-fix)
│   └── antigravity_hook.sh       # Déclencheur Git surveillant les changements pour lancer la boucle
├── src/                          # Code source de l'application cible
├── tests/
│   ├── unit/                     # Tests exécutés sur le GPU avec .env.mock
│   └── integration/              # Tests exécutés sur Fedora avec le vrai .env
└── outputs_ia/                   # [LOCAL UNIQUEMENT] Dossier réceptacle des gros fichiers (vidéos)
```

---

## 4. Flux d'Exécution Détaillé (Cycle de 30 Minutes)

### Phase A : Provisionnement & Injection (`Fedora -> Vast.ai`)
1. `Antigravity` détecte un changement sur la branche de travail ou reçoit une directive initiale et lance `scripts/vast_supervisor.sh`.
2. `vast_supervisor.sh` vérifie le compteur de sécurité (`MAX_CYCLES=6`).
3. Il interroge `vastai search offers` pour louer une instance **RTX 3090 / 4090** vérifiée (`verified=true`, `reliability>0.99`, `inet_down>500`, `dph<0.16`).
4. Un piège système (`trap cleanup EXIT`) garantit l'appel à `vastai destroy instance` en cas d'erreur, d'interruption (`Ctrl+C`) ou de fin normale.
5. `rsync` pousse `src/`, `tests/`, `fixtures/`, `docs/NEXT_SPRINT.md`, `scripts/run_gpu_task.sh` et `.env.mock` (renommé en `.env` sur le GPU) en excluant `.git` et le `.env` local.

### Phase B : Exécution Massive sur GPU (`ContainerGpu`)
1. `run_gpu_task.sh` démarre dans le conteneur Vast.ai sous un verrou temporel strict (`timeout 30m`).
2. **Mode Code :**
   * Démarre `Ollama` (ou `vLLM`) et charge le modèle de code (ex. : `qwen2.5-coder:32b`).
   * Configure `Podman` en mode rootless (`--storage-driver=vfs` ou `fuse-overlayfs`).
   * Exécute `gpu_dev_loop.py` qui lit `docs/NEXT_SPRINT.md`, modifie `src/`, lance `podman-compose` + `tests/unit/` et boucle sur ses propres erreurs jusqu'à réussite.
3. **Mode Médias / Vidéos lourdes :**
   * Génère les fichiers `.mp4` ou artefacts dans `/workspace/output/`.
   * En parallèle sur Fedora, `vast_supervisor.sh` exécute toutes les 15 secondes un `rsync --remove-source-files` pour aspirer les vidéos dès leur création vers `outputs_ia/` et libérer le disque du conteneur.

### Phase C : Rapatriement, Destruction & Test Réel (`Vast.ai -> Fedora`)
1. À l'issue des 30 minutes (ou fin de tâche), `vast_supervisor.sh` rapatrie `src/`, `tests/` et les logs vers Fedora, puis **détruit immédiatement l'instance Vast.ai**.
2. Fedora lance la stack locale avec le **vrai `.env`** (`podman-compose --env-file .env up -d --build`) et exécute `tests/integration/`.
3. Les résultats et logs d'erreurs réelles sont écrits dans `docs/CYCLE_REPORT.md`.

### Phase D : Supervision, Documentation & Bouclage (`Antigravity -> Git`)
1. `Antigravity` analyse `docs/CYCLE_REPORT.md` et le diff Git local.
2. Il met à jour `docs/ARCHITECTURE.md` avec les fonctionnalités validées en conditions réelles.
3. Si des erreurs d'intégration API subsistent ou si le cahier des charges n'est pas terminé :
   * Il rédige les corrections/étapes suivantes dans `docs/NEXT_SPRINT.md`.
   * Il commit et pousse sur la branche `ai-auto-improve` via les clés SSH locales de Fedora.
   * Il relance automatiquement le cycle suivant de 30 minutes jusqu'à création du fichier marqueur `.DONE`.

---

## 5. Instructions pour Antigravity (Génération Initiale)

Lorsque tu initialises ce dossier portable, génère tous les fichiers listés dans la section 3 en respectant impérativement ces contraintes techniques :
1. **Tolérance aux pannes :** Tous les scripts Bash doivent utiliser `set -euo pipefail` et implémenter un `trap` de destruction d'instance Vast.ai.
2. **Compatibilité Podman :** Toute commande de conteneurisation dans `scripts/run_gpu_task.sh` doit fonctionner sans démon root (`podman` + `podman-compose` avec fallback `--storage-driver=vfs`).
3. **Protection anti-boucle infinie :** Implémenter un fichier compteur `.CYCLE_COUNT` sur Fedora qui stoppe l'orchestration automatique au bout de `MAX_CYCLES` itérations ou dès la présence du fichier `.DONE`.
4. **Agnosticisme :** Permettre de basculer entre `TASK_MODE=code` et `TASK_MODE=media` via une simple variable dans `config/factory.conf`.