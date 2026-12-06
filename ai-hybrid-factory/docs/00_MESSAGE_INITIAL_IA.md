# Message Initial pour l'Intelligence Artificielle — Guide Universel d'Initialisation & d'Audit de Réalité (`ai-hybrid-factory`)

> **[DIRECTIVE PRIORITAIRE POUR TOUTE INTELLIGENCE ARTIFICIELLE SUPERVISEUR]**  
> Avant d'installer, planifier, modifier du code ou louer un GPU :
> 1. **Au lancement du développement, lisez intégralement [`01_prompt_superviseur.md`](./prompts_systeme/01_prompt_superviseur.md)** : ses 100 règles condensent l'initialisation, le pilotage des cycles, les contrôles et les pièges observés.
> 2. **LISEZ CE DOCUMENT EN ENTIER**, puis consultez les chapitres ordonnés **[`01`](./01_WHITE_PAPER.md) à [`10`](./10_VISUAL_DEFECTS_REPORT.md)** dans [`docs/`](./).
> 3. **NE SUPPOSEZ JAMAIS QUE LA DOCUMENTATION EST À JOUR POUR LE PROJET ACTUEL.** Vous intervenez peut-être sur un **nouveau projet**, un **clonage vierge sans clés**, une **autre machine/OS**, ou un **stade d'avancement différent**.
> 4. **VÉRIFIEZ SYSTÉMATIQUEMENT LA RÉALITÉ DU POSTE ET DU PROJET CIBLE**, puis **adaptez la documentation (`01`..`10`) et `.env`** si vous détectez le moindre décalage — ou **demandez explicitement à l'humain** les accès/clés/informations manquants avant de continuer.

---

## 1. Phase 0 Universelle : Contrôler la Réalité Avant d'Agir

Exécutez immédiatement ce contrôle non destructif (zéro appel réseau payant, zéro fuite de secret) pour connaître l'état **exact** de la machine, des clés, du projet cible et de son stade de maturité :

```bash
cd /chemin/vers/Dev
python3 ai-hybrid-factory/scripts/env_loader.py --workdir ai-hybrid-factory --preflight
```

Ce diagnostic JSON révèle instantanément :
- si [`ai-hybrid-factory/.env`](../.env) existe et respecte les bornes (`config_errors`) ;
- quelles **clés** sont réellement présentes localement (`vast_api_key`, `vast_cli_config`, `neo_api_key`, `auth_secret`, `ssh_public_key`) ;
- quel **projet cible** est réellement configuré (`TARGET_PROJECT_DIR`), s'il existe sur le disque, s'il a son propre `.git` et s'il est bien isolé par le `.gitignore` du dépôt dev ;
- à quel **stade d'avancement** se trouve le projet (`missing`, `empty`, `scaffold`, `active_no_tests`, `mature`) ;
- quels **outils système** sont installés (`vastai`, `podman`, `docker`, `node`, `npm`, `python3`, `rsync`, `ssh`) ;
- quelles **actions humaines** (`action_required_from_human`) ou **mises à jour documentaires** (`docs_to_adapt`) sont nécessaires.

> **Règle de sécurité absolue (Zero-Secret in Git & Zero-Secret on GPU) :**  
> Aucune clé (`VAST_API_KEY`, `NEO_API_KEY`, `AUTH_SECRET`, tokens Git/cloud) ne doit jamais être écrite dans un fichier suivi par Git ou synchronisée sur le GPU Vast.ai (`vast_supervisor.sh` n'envoie sur le GPU que `.env.mock` ou `.vast_remote_app.env` sans secrets).

---

## 2. Bon Sens & Conduite à Tenir Selon la Situation Réelle

Faites toujours preuve de jugement par rapport à ce que le poste et le projet contiennent réellement :

| Situation détectée lors du contrôle | Ce que l'IA superviseur DOIT faire immédiatement |
| :--- | :--- |
| **1. `.env` absent ou incomplet** | Lancer `./install.sh` (qui initialise `.env` depuis [`.env.example`](../.env.example) en `chmod 600` et génère un `AUTH_SECRET` si vide via `./start.sh`), puis relancer `--preflight`. |
| **2. Clé `VAST_API_KEY` absente, factice (`mock-*`), `~/.config/vastai/vast_api_key` absent ou crédit nul** | **Ne pas lancer ni forcer de location GPU.** Vérifier `vastai show user --raw`. Si absent/invalide/solde insuffisant, **expliquer clairement à l'utilisateur ce qui manque** et lui demander sa clé API Vast.ai (ou de créditer le compte), puis l'enregistrer uniquement dans `.env` (`chmod 600`) et via `vastai set api-key <CLE>`. |
| **3. Clé SSH manquante sur le poste ou non enregistrée sur Vast.ai** | Vérifier `vastai show ssh-keys --raw`. Si aucune clé locale `~/.ssh/id_*.pub` n'existe, en générer une (`ssh-keygen -t ed25519`) avec accord utilisateur ou l'aider, puis enregistrer son **contenu** (jamais son chemin brut ! Voir §3.A) via `vastai create ssh-key "$(cat ~/.ssh/id_ed25519.pub)"`. |
| **4. `NEO_API_KEY` absent / mode planificateur** | Vérifier `HOST_PLANNER_MODE` dans `.env`. Sans clé `NEO_API_KEY`, le planificateur bascule automatiquement en mode `deterministic` local ; si l'utilisateur souhaite Gemini Neon en raisonnement `high`, lui demander sa clé pour `.env`. |
| **5. Nouveau projet ou changement de `TARGET_PROJECT_DIR`** | • Si le projet vit *dans* le monorepo `ai-hybrid-factory/`, laisser `TARGET_PROJECT_DIR=""`.<br>• Si c'est un **projet externe** (ex. `../mon-projet`), vérifier qu'il existe, configurer `TARGET_PROJECT_DIR="../mon-projet"` dans `.env`, l'ajouter au `.gitignore` racine de `Dev` pour séparer les deux dépôts Git, et adapter `PROJECT_SUBJECT`, `LOCALHOST_ROUTES`, `COMPETITOR_REPOS`.<br>• Si on démarre un **nouveau projet** alors que les rapports contiennent encore l'historique d'un ancien projet : exécuter `node scripts/reset_project.mjs --dry-run` puis `--yes`, et **adapter [`01_WHITE_PAPER.md`](./01_WHITE_PAPER.md), [`05_ARCHITECTURE.md`](./05_ARCHITECTURE.md), [`07_IMPROVEMENT_AUDIT.md`](./07_IMPROVEMENT_AUDIT.md) et [`08_NEXT_SPRINT.md`](./08_NEXT_SPRINT.md)** pour refléter exactement le nouveau projet ! |
| **6. Documentation désynchronisée de la structure ou du projet** | **Lire et corriger les documents concernés** dans `docs/` (chapitres, prompts et OpenAPI) dès qu'un écart réel existe (nouveaux dossiers, autre langage, nouvelles routes, changement d'architecture, nouvel outil) avant de lancer des cycles GPU. |
| **7. Temps de dev, budget & carte GPU** | Ne jamais partir d'une valeur mémorisée : lire `.env` (`AUTONOMOUS_MAX_HOURS`, `CYCLE_DURATION_MIN`, `MAX_CYCLES`, `MAX_BUDGET_USD`, `GPU_QUERY`, `VAST_STRICT_GPU`, `VAST_MAX_DPH`, `VAST_ACCOUNT_MIN_BALANCE_USD`, `VAST_TRANSFER_RESERVE_USD`) et l'autorisation de campagne. Appliquer le plafond le plus bas et le plancher de crédit. Dans le profil RealStackCMS observé : `qwen3-coder:30b` sur RTX 3090, contexte `8192`, un worker; ne jamais remplacer automatiquement une instance chaude épinglée. |

### Adaptation au Stade d'Avancement du Projet (`stage`)

Ne appliquez **jamais** les mêmes attentes à un dépôt vide qu'à une plateforme avancée :
- **`empty` / `scaffold` (Démarrage de zéro) :** Rédiger/adapter d'abord [`01_WHITE_PAPER.md`](./01_WHITE_PAPER.md) (vision & invariants du projet) et [`05_ARCHITECTURE.md`](./05_ARCHITECTURE.md), initialiser la structure minimale (schéma DB / OpenAPI / tests unitaires de base / CI), puis lancer `antigravity_hook.sh --improve --plan` pour générer un premier sprint fondateur.
- **`active_no_tests` (Code existant sans tests ou stack instable) :** Vérifier d'abord le démarrage local (`./start.sh` -> `/health` -> `./stop.sh`), ajouter une couverture de tests unitaires protectible par SHA-256, et corriger les bloquants d'infrastructure avant l'expansion fonctionnelle.
- **`mature` (Projet riche en itérations longues) :** Activer pleinement la boucle *Copier et Faire Mieux* ([Chapitre 3](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md)) avec la **doctrine Anti-Akira** (§4) et les **10 tests UX TDAH-Friendly** ([Chapitre 4](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md)) pour unifier les fonctionnalités (y compris opposées), renforcer les tests d'intégration/E2E et éviter la surcharge cognitive.

---

## 3. Expertise Technique Capitalisée (Pièges Réels Résolus)

Ces enseignements proviennent de débogages réels sur cette infrastructure ; les connaître d'emblée évite de perdre du temps sur n'importe quel projet :

### A. CLI `vastai` & Supervision SSH (`vast_supervisor.sh`)
1. **Enregistrement clé SSH :** `vastai create ssh-key <arg>` peut stocker littéralement un chemin de fichier au lieu de son contenu si on passe `~/.ssh/id_ed25519.pub` directement. Toujours passer `"$(cat "$pub_file")"` (géré dans `ensure_vast_ssh_key()`).
2. **Destruction d'instance :** `vastai destroy instance <ID>` rejette `--force` et requiert `-y` (`</dev/null`).
3. **Filtrage GPU côté serveur :** sans `gpu_name=...` dans la requête Vast, l'API renvoie les offres les moins chères tous GPU confondus (`P40`, `CMP`...), faussant les fallbacks. Toujours filtrer côté serveur et utiliser `VAST_STRICT_GPU="true"` quand une carte précise est voulue.
4. **Arrondi VRAM Vast.ai :** une carte de 32 Go (ex. `RTX_5090`) est souvent remontée à ~`31.8 Go`. Garder `VAST_MIN_VRAM_GB=24` avec `GPU_QUERY="RTX_5090"` et `VAST_STRICT_GPU="true"` évite de filtrer à tort de vraies 5090.
5. **Session chaude multi-cycles (`GPU_REUSE_WARM_INSTANCE=true`, `GPU_PIN_INSTANCE=true`) :** conserver la même instance vérifiée entre cycles évite de réinstaller les dépendances et de recharger le modèle à chaque tranche. Le cycle 44 a réutilisé le cache modèle et ignoré `npm ci`; vérifier chaque minute le journal, le crédit et l'état SSH/Vast sans lancer un second superviseur. Les checkpoints n'annulent pas le rapatriement Git de fin de cycle.
6. **Garde de chargement `vast_supervisor.sh` :** ne jamais `source` `vast_supervisor.sh` sans `SUPERVISOR_LIBRARY_ONLY=1` (doublé d'un garde `BASH_SOURCE[0]`), sinon `main` tente de louer une instance !
7. **Traps Bash sous `set -u` (`bash -c`) :** utiliser `${BASH_SOURCE[0]:-${0:-bash}}` dans les `trap ERR`, jamais de `| head` (piège `#30`) ni de `A && B` en fin de fonction (piège `#31`).

### B. Conteneurs Multi-OS (Podman Rootless, SELinux `:z` & Docker)
1. **Ports privilégiés `< 1024` :** sous Linux rootless (`net.ipv4.ip_unprivileged_port_start=1024`), tout port `< 1024` (ex. Caddy `80/443`) échoue en `EACCES`. Les scripts `select-ports.sh` doivent détecter ce plancher et remapper vers `8080/8443+`.
2. **Bind mount PostgreSQL `./data/postgres` + rootless Podman :** si un `Dockerfile` Postgres se termine par `USER postgres`, UID `999` n'a pas le droit de `chmod`/`initdb` sur le dossier monté appartenant à l'utilisateur hôte (`0` dans le namespace). Laisser `USER root` dans `infra/postgres/Dockerfile` afin que l'entrypoint officiel applique `chown` puis bascule via `gosu postgres`.
3. **Socket Podman & SELinux :** conserver `:z` / `:ro,z` sur les bind mounts Linux SELinux et activer `systemctl --user enable --now podman.socket` (géré par `./install.sh`).

### C. Démarrage à Froid `tsx watch`, Workspaces & Tests
1. **Blocage silencieux de `tsx watch` sur DB froide :** lors d'un premier démarrage, PostgreSQL met plusieurs secondes (`initdb` + extensions `postgis`/`pgvector`). `tsx watch` piège l'exception `ECONNREFUSED` initiale sans quitter le processus, empêchant `restart: always` de relancer le conteneur. Toujours utiliser un backoff de reconnexion (`runMigrationsWithRetry()`) avant `runMigrations()` dans `backend/src/index.ts`.
2. **Workspaces npm monorepo :** dans un monorepo géré par un `package-lock.json` racine (`workspaces`), ne jamais exécuter `(cd frontend && npm ci)` seul sous npm 10+, car npm supprime `backend/node_modules/.bin/tsx`. Toujours installer depuis la racine (`npm ci`) et vérifier `$PROJECT_DIR/node_modules/.package-lock.json`.
3. **Symlink `harvester/shared-db` & `tsc` :** si `harvester/shared-db` pointe vers `../backend/src/db`, `harvester/tsconfig.json` doit cibler `"include": ["src/**/*.ts"]` pour ne pas compiler des fichiers backend (`locations-repo.ts`) hors contexte.
4. **Collision `SCRIPT_DIR` & flux SSE en tests :** ne pas utiliser `SCRIPT_DIR` comme variable globale dans deux scripts sourcés l'un par l'autre (`start.sh`/`stop.sh` vs `ensure-dependencies.sh`), et toujours annuler les flux SSE (`body?.cancel()`) + `.unref()` les timers heartbeat pour éviter 60 s d'attente en fin de test Node.

### D. Séparation Projet Externe (`TARGET_PROJECT_DIR`) & Projets Indépendants
- Lorsque `TARGET_PROJECT_DIR` pointe hors de `ai-hybrid-factory/` :
  - L'usine isole ses scripts dans `/workspace/.factory-scripts/` et ses docs de pilotage dans `/workspace/.factory-docs/` (`FACTORY_DOCS_DIR`) sur le GPU, sans jamais écraser `scripts/` ni `docs/` du projet cible.
  - Les résolveurs [`resolve_doc_file`](../scripts/env_loader.py) et [`resolve_doc_path`](../scripts/common.sh) résolvent automatiquement les chapitres `01..10` tout en restant rétrocompatibles avec des tests/projets utilisant les noms historiques (`WHITE_PAPER.md`, `NEXT_SPRINT.md`, etc.).

### E. Cohérence « Faire Mieux » Anti-Akira & Ergonomie TDAH-Friendly
- Lors d'emprunts à de multiples concurrents aux choix parfois opposés, appliquer impérativement :
  1. **Réconciliation Anti-Akira** ([Chapitre 3 §4](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md)) : unifier via point d'entrée unique + boutons segmentés + divulgation progressive en 3 strates (Essentiel / Personnalisation / Expert), jamais deux menus/boutons concurrents.
  2. **Contrôle Qualité UX TDAH-Friendly** ([Chapitre 4](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md)) : vérifié dans `gpu_context.py`, `neo_doc_planner.py`, `gpu_planner.py`, `improvement_loop.py`, `visual_qa_probe.py` et `browseros_visual_probe.js` (groupement fractal 3 niveaux, nav `<= 5` entrées avec libellé, labels permanents, *Verbe + Objet*, 5 états UI, cibles `>= 44×44 px`, WCAG AA).

---

## 4. Ordre de Lecture & Adaptation des Chapitres (`01` à `10`)

> Chaque chapitre ci-dessous forme la colonne vertébrale de la structure de dev. Les chapitres **vivants** (`01`, `05`, `07`, `08`, `09`, `10`) doivent être contrôlés et mis à jour dès que vous changez de projet cible ou d'architecture.

1. **Chapitre 1 — [`01_WHITE_PAPER.md`](./01_WHITE_PAPER.md)** *(Vivant selon projet)* : Vision produit, invariants non négociables & ADN cible.
2. **Chapitre 2 — [`02_CAHIER_DES_CHARGES_BOUCLE_IA.md`](./02_CAHIER_DES_CHARGES_BOUCLE_IA.md)** *(Structurel)* : Cahier des charges Host ↔ GPU ↔ Git & principe Zero-Secret.
3. **Chapitre 3 — [`03_CULTURE_COPIER_ET_FAIRE_MIEUX.md`](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md)** *(Méthodologique)* : Protocole « Copier et Faire Mieux » ($S = \frac{I \times A}{E}$, filtre $A \ge 5$, licences) + doctrine Anti-Akira (§4).
4. **Chapitre 4 — [`04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md`](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md)** *(Référentiel UI/UX)* : Ergonomie cognitive, groupement fractal, workflows no-code, 5 états et 10 tests d'acceptation.
5. **Chapitre 5 — [`05_ARCHITECTURE.md`](./05_ARCHITECTURE.md)** *(Vivant selon stack)* : Architecture technique, orchestration multi-agents, sandbox DB/Redis & garde-fous.
6. **Chapitre 6 — [`06_GUIDE_FACTORY_ET_SCRIPTS.md`](./06_GUIDE_FACTORY_ET_SCRIPTS.md)** *(Opérationnel)* : Guide multi-OS, `.env`, commandes de contrôle et inventaire des scripts.
7. **Chapitre 7 — [`07_IMPROVEMENT_AUDIT.md`](./07_IMPROVEMENT_AUDIT.md)** *(Vivant auto-généré)* : Audit interne/concurrentiel et backlog priorisé par score $S$.
8. **Chapitre 8 — [`08_NEXT_SPRINT.md`](./08_NEXT_SPRINT.md)** *(Vivant auto-généré)* : Cahier des charges exécutable du prochain cycle GPU.
9. **Chapitre 9 — [`09_CYCLE_REPORT.md`](./09_CYCLE_REPORT.md)** *(Vivant auto-généré)* : Rapport des cycles GPU et tests d'intégration hôte.
10. **Chapitre 10 — [`10_VISUAL_DEFECTS_REPORT.md`](./10_VISUAL_DEFECTS_REPORT.md)** *(Vivant auto-généré)* : Défauts visuels, grille des 10 tests UX et résultats BrowserOS neo.

---

## 5. Checklist Universelle de Démarrage & de Contrôle

```bash
# 1. Diagnostiquer la réalité du poste, des clés, du projet cible et des écarts documentaires
cd /chemin/vers/Dev
python3 ai-hybrid-factory/scripts/env_loader.py --workdir ai-hybrid-factory --preflight

# 2. Vérifier / installer l'environnement système & les dépendances (multi-OS)
bash ./install.sh

# 3. Si ACTION HUMAINE REQUISE dans --preflight (ex. VAST_API_KEY ou clé SSH manquante) :
#    -> S'ARRÊTER et demander à l'utilisateur les clés/crédits manquants avant toute action GPU.
#    Si TARGET_PROJECT_DIR change ou démarre à neuf :
#    -> Adapter 01_WHITE_PAPER.md / 05_ARCHITECTURE.md / .gitignore / .env, et si nouveau projet :
#       node ai-hybrid-factory/scripts/reset_project.mjs --dry-run   # puis --yes

# 4. Vérifier la stack locale et les tests (factory + projet cible)
cd ai-hybrid-factory
npm run typecheck && npm run test:unit && python3 -m unittest discover -s tests/unit -p 'test_*.py' -v
# Et tester le projet cible (ex. ./start.sh -> curl /health -> ./stop.sh + suite de tests locale)

# 5. Aligner l'audit et le plan de sprint sur le projet réel détecté (sans louer de GPU)
bash scripts/antigravity_hook.sh --improve
bash scripts/antigravity_hook.sh --plan

# 6. UNIQUEMENT quand --preflight est vert ET que l'utilisateur ordonne de démarrer le GPU :
bash scripts/vast_supervisor.sh --autonomous
```

---

## 6. Cycle configuré de l'Agent Orchestrateur

Le superviseur hôte orchestre et vérifie. Il suit `CYCLE_DURATION_MIN` (10 minutes dans la configuration RealStackCMS observée), avec une marge de préparation/rapatriement définie par `.env`. Le démarrage à froid et le téléchargement d'un modèle peuvent dépasser le temps de travail; les cycles chauds réutilisent l'instance épinglée et son cache quand le préflight Vast/SSH le confirme.

| Étape | Moment | Responsabilité | Preuves / artefacts |
| :---: | :--- | :--- | :--- |
| **1. Planifier** | Début du cycle | Lire les docs d'état, le diff, les erreurs, les tests et le crédit; placer un objectif mesurable dans les 3 500 premiers caractères de `08_NEXT_SPRINT.md`, en respectant `GPU_WORKERS` et le scope réellement disponible. | Plan prioritaire, critères d'acceptation, score `S = I×A/E` |
| **2. Développer** | Fenêtre worker | Suivre les journaux au moins chaque minute sans interrompre une tâche active. Fusionner seulement les micro-sprints qui produisent un diff et passent leur audit; un patch mal formé ou vide n'est pas du travail livré. | Journaux GPU, diff isolé, audit par sprint |
| **3. Rapatrier et tester** | Fin de tâche | Rapatrier les bundles sans écraser les changements locaux; exécuter les vérifications disponibles, la stack locale et les tests documentés. Vérifier le HTML initial des routes critiques. | `09_CYCLE_REPORT.md`, logs d'intégration, rapport visuel |
| **4. Apprendre et replannifier** | Avant toute reprise | Distinguer succès global et défauts UX encore ouverts; corriger ou rollback les régressions, mettre à jour l'audit et le plan, puis ne continuer que si instance, budget, crédit et échéance le permettent. | `07_IMPROVEMENT_AUDIT.md`, `08_NEXT_SPRINT.md`, état de garde |

**Règle d'or :** ne jamais recycler un plan ou traiter l'approbation du QA auditor comme preuve produit suffisante. Le résultat est établi par les tests et contrôles observés; les limites `.DONE`, `MAX_CYCLES`, `AUTONOMOUS_MAX_HOURS`, `MAX_BUDGET_USD` et le plancher de crédit restent prioritaires.

---

## 7. Fourniture Obligatoire du Prompt Système à l'Agent Cible

Avant de lancer un agent, tu **dois** lui fournir le prompt système correspondant, stocké dans [`docs/prompts_systeme/`](./prompts_systeme/README.md). Un agent sans son prompt système n'est pas autorisé à modifier le projet.

| Agent cible | Prompt système à fournir | Contenu |
| :--- | :--- | :--- |
| **Superviseur / orchestrateur** | [`01_prompt_superviseur.md`](./prompts_systeme/01_prompt_superviseur.md) | Lecture intégrale au lancement, initialisation, cycle configuré, contrôle, QA, budget, sécurité, documentation |
| **Workers GPU** (`backend`, `harvester`, `frontend`, `packages`) | [`02_prompt_workers.md`](./prompts_systeme/02_prompt_workers.md) | Scope disjoint, protocole JSON, contrats, qualité, tests, UX TDAH, Anti-Akira |
| **Sous-agents workers** | [`03_prompt_sous_agents_workers.md`](./prompts_systeme/03_prompt_sous_agents_workers.md) | Sous-tâche atomique, diff minimal, vérifications ciblées, rapport au parent |

**Règles d'injection :**

1. **Premier message `system`** : injecter le prompt avant toute tâche, en tête de conversation.
2. **Immuable** : ne pas le résumer, ne pas le réécrire à chaque tâche, afin de maximiser les hits de KV-cache.
3. **100 phrases** : chaque prompt officiel contient exactement 100 phrases numérotées, alignées sur les chapitres `00` à `10`.
4. **Bon prompt, bon agent** : superviseur pour l'orchestrateur, workers pour les workers GPU, sous-agents pour les sous-agents.
5. **Mise à jour** : toute évolution de doctrine, d'architecture ou de garde-fou doit être répercutée dans les trois prompts.
6. **Vérification** : avant lancement, contrôler que le prompt choisi est présent, complet et cohérent avec le scope de l'agent.

> **Règle d'or :** le prompt système est le contrat de comportement de l'agent ; il prime sur toute instruction locale contraire et ne peut être contourné par la tâche.

## Retour d'expérience Vast.ai — 2026-12-05

Les instances Vast sont des hôtes indépendants : l'image, le réseau sortant, les règles de pare-feu, le port SSH et le runtime réellement démarré varient. Un score `verified`/`reliability` ou un débit annoncé ne certifie pas l'accès à GitHub Release ni au registre du modèle.

- Préférer l'image `VAST_OLLAMA_IMAGE`, puis tenter `VAST_IMAGE` sur une nouvelle offre si l'image ou SSH échoue.
- Avant transfert du workspace et démarrage des workers, sonder réellement SSH, le binaire Ollama, l'asset GitHub et le téléchargement du modèle avec des délais distincts.
- Préserver le journal distant et classifier les codes : 124 workers, 143/137 enveloppe globale, 255 SSH ; documenter les erreurs réseau et d'installation avec l'étape exacte.
- Une offre qui échoue à une sonde est écartée pour le reste de la session ; un échec de téléchargement ne doit pas être rejoué indéfiniment sur le même hôte.
- La sélection de meilleure qualité est un tri statistique, pas une garantie. Consigner les mesures réelles et le résultat dans `docs/09_CYCLE_REPORT.md`.
