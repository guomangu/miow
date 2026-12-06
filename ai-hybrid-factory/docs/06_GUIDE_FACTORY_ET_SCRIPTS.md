# Chapitre 6 — Guide Opérationnel de la Factory & Référence des Scripts

> **Chapitre 6 sur 10** — Vue pratique complète de [`ai-hybrid-factory/`](../) : installation multi-OS, variables `.env`, commandes quotidiennes, cycle autonome GPU et inventaire détaillé de [`scripts/`](../scripts/).  
> Références précédentes : [Chapitre 1 (`01_WHITE_PAPER.md`)](./01_WHITE_PAPER.md) · [Chapitre 3 (`03_CULTURE_COPIER_ET_FAIRE_MIEUX.md`)](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md) · [Chapitre 4 (`04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md`)](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md) · [Chapitre 5 (`05_ARCHITECTURE.md`)](./05_ARCHITECTURE.md) · [Message Initial IA](./00_MESSAGE_INITIAL_IA.md).

---

## 1. Architecture des Rôles & Services

- **Hôte Multi-OS (Linux Fedora/Debian, macOS, Windows -> Secrets, Intégration & QA BrowserOS) :**
  - Détient exclusivement les secrets et paramètres globaux dans `.env` (`TARGET_PROJECT_DIR`, temps de cycle, durée totale, GPU cible, clés API).
  - Exécute la stack conteneurisée Podman rootless ou Docker Desktop ([`compose.yaml`](../compose.yaml), `./start.sh` / `.\start.ps1`, `./stop.sh` / `.\stop.ps1`) avec réallocation automatique des ports (`scripts/select-ports.sh`) et contournement des ports privilégiés `< 1024`.
  - Exécute `ci-local.sh`, les tests d'intégration, anonymise `fixtures/` et lance la sonde HTTP; l'audit visuel/interactif BrowserOS n'est déclaré terminé qu'avec un MCP connecté et des captures/snapshots réels.
- **Worker GPU Vast.ai (`GPU_QUERY` — Multi-Agent Itératif « Akira ») :**
  - Reçoit uniquement le code non sensible, les documents de pilotage (`00..09`) et `.env.mock` (jamais `.env`), démarre **PostgreSQL 16 + PostGIS** (+ `pgvector` si requis) et **Redis 7** nativement ([`run_gpu_task.sh`](../scripts/run_gpu_task.sh)).
  - Maintient le modèle configuré résident en VRAM; le profil RealStackCMS observé utilise `qwen3-coder:30b`, `OLLAMA_NUM_PARALLEL=1` et `GPU_WORKERS=1` sur RTX 3090. Toute hausse requiert mesure VRAM et tests.
    1. `GPU Sprint Planner` ([`gpu_planner.py`](../scripts/gpu_planner.py)) : découpe en micro-sprints et active l'expansion itérative tant qu'il reste du budget temps cycle.
    2. `Contract Gate` + workers activés par `GPU_WORKERS` ([`gpu_multiagent.py`](../scripts/gpu_multiagent.py), [`gpu_transactions.py`](../scripts/gpu_transactions.py)) : verrouille le schéma et OpenAPI puis travaille par sandboxes disjointes avec préfixe KV-cache partagé et isolation DB/Redis TCP lorsque la concurrence est activée.
    3. Boucle *Zéro Erreur* + `QA & Security Auditor` ([`gpu_runners.py`](../scripts/gpu_runners.py)) : arrêt propre `os.killpg`, captures runtime, `PolicyGuard`, `apply_flexible_edit`, `StuckDetector`, merge transactionnel et re-audit QA (`logs/qa_feedback.md`).

---

## 2. Configuration Principale ([`.env.example`](../.env.example))

| Catégorie | Variables clés | Rôle |
| :--- | :--- | :--- |
| **Cible externe** | `TARGET_PROJECT_DIR` | Chemin du projet cible (ex. `../realstackCMS`), vide = monorepo intégré |
| **Cycle & durée** | `CYCLE_DURATION_MIN`, `CYCLE_GPU_MARGIN_MIN`, `CYCLE_TIMEOUT_GPU`, `AUTONOMOUS_MAX_HOURS`, `MAX_CYCLES`, `MAX_BUDGET_USD` | Calibre les tranches GPU et le plafond cumulatif strict, sans tolérance de dépassement |
| **Crédit Vast** | `VAST_ACCOUNT_MIN_BALANCE_USD`, `VAST_TRANSFER_RESERVE_USD`, `VAST_ACCOUNT_MONITOR_MINUTES` | Vérifie le crédit à chaque minute, avec le tarif réel de l'instance et une réserve de fin de cycle; arrête la location en échec fermé |
| **GPU & LLM** | `GPU_QUERY`, `VAST_STRICT_GPU`, `VAST_MIN_VRAM_GB`, `VAST_MAX_DPH`, `VAST_MIN_DISK_GB`, `VAST_MIN_INET_DOWN`, `VAST_IMAGE`, `OLLAMA_MODEL` | Sélection matérielle Vast.ai stricte et modèle résident VRAM |
| **Session chaude** | `GPU_REUSE_WARM_INSTANCE`, `GPU_PIN_INSTANCE`, `GPU_PIN_RETRY_DELAY_SEC`, `GPU_MAX_WARM_CYCLES`, `GPU_CHECKPOINT_INTERVAL_SEC` | Réutilisation du disque entre cycles; l'épinglage conserve le même identifiant et interdit toute relocalisation après une erreur; checkpoints toutes les 60 s |
| **Clés & sujet** | `VAST_API_KEY`, `NEO_API_KEY`, `AUTH_SECRET`, `PROJECT_SUBJECT`, `COMPETITOR_REPOS` | Identifiants hôte uniquement + cadrage produit |
| **Moteur d'inférence** | `INFERENCE_ENGINE` (`ollama`/`vllm`), `VLLM_MODEL`, `VLLM_MAX_MODEL_LEN`, `VLLM_MAX_NUM_SEQS`, `VLLM_ENABLE_NGRAM_SPEC`, `VLLM_NGRAM_PROMPT_LOOKUP_MAX`, `OLLAMA_FLASH_ATTENTION` | Routage OpenAI-compatible vLLM ou Ollama, avec fallback borné |
| **Image GPU & qualité hôte** | `VAST_OLLAMA_IMAGE`, `VAST_PREFER_OLLAMA_IMAGE`, `VAST_IMAGE`, `MIN_RELIABILITY`, `VAST_MIN_INET_DOWN` | Image Ollama prioritaire, image générique de repli et seuils Vast de fiabilité/réseau |
| **Délais et reprises** | `GPU_TASK_WALL_TIMEOUT`, `CYCLE_TIMEOUT_GPU`, `GPU_API_RECOVERY_TIMEOUT_SEC`, `OLLAMA_INSTALL_TIMEOUT_SEC`, `OLLAMA_PULL_TIMEOUT_SEC`, `APT_UPDATE_TIMEOUT_SEC`, `APT_INSTALL_TIMEOUT_SEC`, `NODE_SETUP_TIMEOUT_SEC`, `SYNC_TRANSFER_RETRIES` | Borne toute la préparation au cycle, la reprise de l'API, le runtime/modèle et les transferts |

Le superviseur lance `scripts/vast_remote_preflight.sh` après l'authentification SSH et avant la synchronisation du projet. Le rapport `logs/vast_preflight_last.log` consigne l'hôte, l'étape, la durée, le statut HTTP et le code de sortie. Il vérifie l'installateur et les assets Ollama réellement servis depuis `ollama.com/download` ainsi que le manifeste du modèle dans le registre Ollama. Une URL bloquée écarte l'offre avant le transfert du code.

La garde `scripts/check_vast_account_floor.py` relit le champ `credit` de `vastai show user --raw` pendant le travail GPU, récupère le tarif `dph_total` de l'instance active et exige le plancher, la réserve de transfert et le coût du délai d'arrêt. Ne te fie pas au champ `balance` : l'API peut le renvoyer à zéro alors que `credit` reste positif. En cas de crédit ou de tarif indisponible, la garde ferme la dépense et bloque le cycle. `scripts/write_vast_cli_key.py` met à jour la clé locale en mode `0600` sans la placer dans les arguments d'un processus.

Quand `GPU_TASK_WALL_TIMEOUT` est vide, le superviseur transmet au worker le temps qui reste dans `CYCLE_DURATION_MIN`, calculé depuis la création (ou la reprise) de l'instance. Une valeur explicite surcharge ce calcul. Après une coupure, le client attend au plus `GPU_API_RECOVERY_TIMEOUT_SEC` (30 s par défaut), sans dépasser sa marge GPU, pour laisser le watchdog relancer Ollama. Les derniers journaux Ollama, du watchdog et de la sonde sont rapatriés dans `logs/ollama/` pour diagnostiquer une perte d'API après le cycle.

Après un échec SSH, réseau Ollama ou API Ollama, l'image de repli choisie est mémorisée dans `.VAST_IMAGE_PREFERENCE` afin qu'un lancement suivant essaie l'autre chemin. Supprimer ce fichier local rétablit le choix de `.env` / `config/factory.conf`.

Les sorties détaillées de l'intégration locale sont archivées par cycle dans `logs/history/cycle_NNNN.integration.log`; le rapport garde les résultats synthétiques et un lien vers ce journal. `logs/history/cycle_NNNN.vast.log` conserve les offres, l'instance, l'image, les étapes SSH/préflight et la confirmation de destruction. Si Vast ne confirme pas la suppression, le marqueur d'instance reste présent et le superviseur bloque une nouvelle location.
| **Contrats & modules** | `FULL_REWRITE_MAX_LINES`, `SHARED_DB_REQUIRED_EXPORTS`, `GPU_GIT_WORKTREES`, `GPU_GIT_WORKTREE_ISOLATION`, `GPU_ALLOW_SCHEMA_EDIT` | Le plafond général de réécriture complète vaut 150 lignes par défaut, mais le garde d'édition est plus strict : fichiers existants de plus de 20 lignes en `edits[]` ciblés uniquement; `files` sert aux nouveaux chemins. Les exports critiques, worktrees par worker et migrations explicitement autorisées restent vérifiés. |

---

## 2 bis. Réglages de pipeline GPU (profil courant : RTX 3090)

Le profil de reprise est volontairement conservateur : `GPU_QUERY=RTX_3090`, `VAST_STRICT_GPU=true`, `OLLAMA_NUM_CTX=8192`, `OLLAMA_KV_CACHE_TYPE=q8_0`, `OLLAMA_NUM_PARALLEL=1`, `GPU_WORKERS=1` et `GPU_MAX_OUTPUT_TOKENS=4096`. Sur 3090, garder un worker et une séquence de génération à la fois jusqu'à validation de la résidence GPU et de la mémoire; un modèle signalé `100% CPU` ne compte pas comme un test GPU réussi. Les chiffres de débit avancés pour 3090/5090 ne remplacent pas cette mesure.

1. **Structured Outputs :** schéma strict et validation locale avant d'accepter un plan ou un patch.
2. **Concurrence :** workers applicatifs et séquences Ollama doivent être calibrés séparément; sur une RTX 3090 avec un modèle 30B, démarrer à un worker et une séquence, puis n'augmenter qu'après mesure de la VRAM et tests sans OOM.
3. **Budget :** garder le délai d'initialisation, le transfert et la destruction dans l'enveloppe murale; réutiliser l'instance chaude seulement après confirmation Vast + SSH.
4. **Patchs :** reprendre l'erreur complète et le diff du worker; utiliser l'édition minimale permise, lancer les vérifications ciblées, puis exiger une QA approuvée.

---

## 3. Commandes Essentielles

```bash
# 0. Aide superviseur (aucun appel réseau, aucun GPU)
scripts/vast_supervisor.sh --help

# 0 bis. Prévisualiser les commandes et garde-fous sans appel Vast ni location
scripts/vast_supervisor.sh --dry-run

# 0 ter. Rapprocher le coût réel d'une instance chaude (aucune création/destruction)
python3 scripts/reconcile_vast_budget.py --workdir .

# 0 quater. Contrôle universel pré-vol (clés, cible, avancement, écarts documentaires)
cd /chemin/vers/Dev
python3 ai-hybrid-factory/scripts/env_loader.py --workdir ai-hybrid-factory --preflight

# 1. Installation et validation multi-OS (Windows PowerShell : .\install.ps1)
./install.sh

# 2. Démarrer / arrêter la stack locale de la factory (Windows : .\start.ps1 / .\stop.ps1)
cd ai-hybrid-factory
./start.sh
./stop.sh

# 3. Vérifications statiques, OpenAPI, lint contractuel et tests unitaires
npm run typecheck
npm run test
npm run lint
python3 -m unittest discover -s tests/unit -p 'test_*.py' -v
node scripts/generate_openapi.mjs --check

# 4. Planification, QA BrowserOS & supervision Vast.ai
bash scripts/antigravity_hook.sh --qa        # QA localhost + audit Copier et Faire Mieux
bash scripts/antigravity_hook.sh --improve   # Actualise 07_IMPROVEMENT_AUDIT.md
bash scripts/antigravity_hook.sh --plan      # Régénère 08_NEXT_SPRINT.md
bash scripts/vast_supervisor.sh              # Exécute 1 cycle GPU (détruit l'instance en fin de cycle)
bash scripts/vast_supervisor.sh --keep-warm  # Exécute 1 cycle et garde l'instance chaude pour le contrôle suivant
bash scripts/vast_supervisor.sh --autonomous # Exécute toute l'enveloppe AUTONOMOUS_MAX_HOURS
node scripts/reset_project.mjs --dry-run     # Prévisualiser la réinitialisation pour un nouveau projet
```

Le rapprochement de budget exige un seul GPU actif correspondant à `.ACTIVE_INSTANCE_ID`, lit le tarif `dph_total` depuis Vast.ai et écrit le ledger avec verrou et journal de reprise atomique. Un statut `multiple_instances`, un marqueur divergent ou une donnée de facturation invalide bloque la mise à jour; aucun GPU n'est créé ou détruit par cette commande.

`CYCLE_DURATION_MIN=10` borne la fenêtre de travail GPU d'un cycle; ce réglage ne démarre pas le superviseur. Quand `vast_supervisor.sh --autonomous` est actif, chaque cycle GPU réussi appelle `pull_back()` avant la QA locale. Le rapatriement des dossiers source est réessayé selon `SYNC_TRANSFER_RETRIES`; s'il reste incomplet, le cycle échoue et la QA ainsi que le checkpoint sont bloqués. Si un worker a démarré mais échoue transitoirement alors que Vast.ai et SSH confirment l'instance chaude, le superviseur la conserve pour reprendre le cache modèle au cycle suivant. Après le nombre maximal d'échecs, l'instance est détruite. Si le worker échoue, le superviseur rapatrie le bundle `sprint/*` et les journaux, puis bloque l'intégration. Le transfert complet se produit donc à la fin de chaque cycle réussi, après le temps de démarrage et le délai de reprise éventuels.

Le compteur `MAX_CONSECUTIVE_INFRA_ERRORS` ne s'incrémente que pour les erreurs Vast/SSH/synchronisation identifiées. Avec `GPU_PIN_INSTANCE=true`, l'échec laisse l'instance et son cache en place, puis la connexion est retentée après `GPU_PIN_RETRY_DELAY_SEC`; une instance inaccessible bloque toute nouvelle location. Les refus worker ou QA sont retentés sous la limite distincte `STAGNATION_LIMIT`, afin qu'un échec de patch ne soit pas confondu avec une panne d'infrastructure. `AUTONOMOUS_MAX_HOURS=0` enlève la limite horaire; le plafond budgétaire et le plancher de crédit restent actifs.

## 3 bis. Que Faire si `--preflight` Signale un Écart ou des Clés Manquantes ?
- **Clé `VAST_API_KEY`, clé SSH ou crédit manquant :** ne pas louer de GPU ; informer clairement l'utilisateur des éléments absents et l'inviter à les configurer localement (dans `.env` + `vastai set api-key` / `vastai create ssh-key`).
- **Nouveau projet ou changement de `TARGET_PROJECT_DIR` :** vérifier `.gitignore` racine, réinitialiser l'état runtime via `node scripts/reset_project.mjs --yes` si nécessaire, adapter [`01_WHITE_PAPER.md`](./01_WHITE_PAPER.md) & [`05_ARCHITECTURE.md`](./05_ARCHITECTURE.md) au vrai stade du projet, puis exécuter `--improve` et `--plan`.

### Pannes d'image, de SSH ou de téléchargement GPU

- Le sélecteur préfère `VAST_OLLAMA_IMAGE` (`ollama/ollama:latest`) et retombe sur `VAST_IMAGE` si création/SSH échoue. Le statut « verified » et `reliability2` sont des indicateurs ; vérifier le démarrage réel et le port SSH avant de synchroniser le gros workspace.
- Une coupure rsync déclenche jusqu'à `SYNC_TRANSFER_RETRIES` tentatives. Si l'API Vast indique que l'instance n'est plus disponible, le cycle échoue explicitement et l'offre est écartée.
- La sortie du worker est sauvegardée dans `logs/gpu_task_session.log`. Consulter ce fichier et `docs/09_CYCLE_REPORT.md` avant de conclure : code 124 = budget worker, 143/137 = enveloppe totale, 255 = SSH ; code 1 accompagné d'une erreur runtime Ollama = installation/téléchargement.
- Lorsqu'un hôte ne peut pas accéder aux assets GitHub, le superviseur blacklist cette offre pour la session et choisit une nouvelle instance. Le chemin GitHub de l'archive runtime n'est pas couvert par le seul test HTTP de `ollama.com`.

---

## 4. Inventaire des Scripts ([`scripts/`](../scripts/))

- **Supervision Hôte :** `vast_supervisor.sh`, `antigravity_hook.sh`, `neo_doc_planner.py`, `improvement_loop.py`, `anonymize_fixtures.py`, `reset_project.mjs`.
- **Exécution GPU Multi-Agent :** `run_gpu_task.sh`, `gpu_dev_loop.py`, `gpu_multiagent.py`, `gpu_transactions.py`, `gpu_planner.py`, `gpu_context.py`, `gpu_runners.py`, `repo_map.py`.
- **QA & Contrats :** `localhost_browseros_qa.sh`, `visual_qa_probe.py`, `browseros_visual_probe.js`, `generate_openapi.mjs`.
- **Cycle de vie App & Socle partagé :** `common.sh`, `env_loader.py`, `ensure-dependencies.sh`, `prepare-environment.sh`, `select-ports.sh`, `sync-urls.sh`, `compose-lib.sh`, `wait-up.sh`, `git-update.sh`, `serve-static.mjs`.

## 5. Règles Bash Impératives (`set -euo pipefail`)

- Toujours écrire `${BASH_SOURCE[0]:-${0:-bash}}` dans les `trap ... ERR`.
- Jamais de `| head` dans un pipeline (piège `#30`, SIGPIPE `141`) ni de `A && B` en dernière ligne de fonction (piège `#31`, `errexit`).
- Éviter les collisions de variables globales (`SCRIPT_DIR` vs `FACTORY_ROOT` / `_ENSURE_DEPS_DIR`) dans les scripts sourcés.

## 6. Retours opérationnels vérifiés (2026-12-06)

Le superviseur courant doit rester unique. Au démarrage, il vérifie le préflight et le crédit; les cycles 44–46 ont réutilisé la même instance et son modèle déjà en cache, sans refaire `npm ci`. En fin de cycle, le bundle Git a été rapatrié sans écraser les changements locaux, puis `ci-local.sh` et les tests d'intégration PostgreSQL ont réussi.

Le résultat global `OK` n'indique pas que la QA visuelle est vide : cycle 44 a conservé six défauts `<title>`/`<h1>` après un sprint frontend approuvé. La sonde locale n'a généré qu'un manifeste BrowserOS; les interactions réelles restaient en attente faute de MCP BrowserOS disponible dans la session. Voir [`10_VISUAL_DEFECTS_REPORT.md`](./10_VISUAL_DEFECTS_REPORT.md).

Après le cycle 46, un export statique local a révélé et permis de corriger un défaut du serveur QA : Expo produit `login.html` et `studio.html`, tandis que les routes demandées sont `/login` et `/studio`. `serve-static.mjs` mappe maintenant ces chemins sans extension vers leurs fichiers exportés, avant le repli SPA. Il vérifie la frontière lexicale et le chemin réel afin de refuser les traversées ou liens symboliques vers un dossier extérieur (HTTP 403); une URL mal formée reçoit HTTP 400 sans arrêter le serveur. Une régression couvre le mapping, le dossier frère, les liens symboliques et les échappements invalides; l'export local et la sonde des trois routes retournent 0 défaut automatique. L'audit BrowserOS interactif reste distinct et en attente.
