# Rapport complet de reprise — AI Hybrid Factory

**État au 5 décembre 2026.** Ce document transmet au prochain agent l'état réel du dépôt, l'audit des cycles Vast RTX 5090, les garde-fous ajoutés et la marche à suivre pour la prochaine campagne RTX 3090. La présente session se termine en standby : aucun GPU ne doit être démarré ici.

## État actuel — à vérifier avant toute action distante

- Dépôt factory : `/home/gamo/Bureau/Dev/ai-hybrid-factory`.
- Projet cible : `/home/gamo/Bureau/Dev/realstackCMS` (`TARGET_PROJECT_DIR="../realstackCMS"`).
- Instance RTX 5090 `64247626` : détruite; la dernière vérification `vastai show instances --raw` a retourné `[]`.
- Instance RTX 3090 : aucune lancée dans cette session.
- Dépôt cible restauré et propre; HEAD `086ff94` (`Revert "cycle 23: auto-update (integration + QA)"`). Vérifier de nouveau `git status` avant une location.
- Compteur local `.CYCLE_COUNT` : `23`.
- Dépense locale `.BUDGET_SPENT_USD` : `4.5449 USD`. Plafond cumulatif dans `.env` : `14.88 USD`; reste arithmétique `10.3351 USD`. La garde du superviseur demeure la source d'autorité; ne pas relancer si le budget ou les marqueurs d'instance sont incohérents.
- Les modifications de la factory présentes dans le workspace sont en attente de revue; elles n'ont pas été commitées ni poussées. `.env` reste local/ignoré par Git.

## Incident de confidentialité à traiter avant la location suivante

Une commande de diagnostic a affiché des valeurs sensibles contenues dans `.env` dans sa sortie de session. **Aucune valeur n'est recopiée dans ce rapport.** Considérer le jeton Vast associé comme divulgué dans la transcription : le révoquer/régénérer depuis le compte Vast, puis remplacer sa valeur locale dans `.env` avant toute nouvelle instance. Ne jamais afficher, copier dans les logs, commiter ou inclure un secret dans le rapport. Ne pas lancer le prochain GPU tant que le jeton n'a pas été renouvelé.

## Ce que les cycles 5090 ont appris

### Cycle 21 — installation générique, préparation trop longue et traces manquantes

L'offre RTX 5090 `64242998`, image générique `docker.io/vastai/base-image:cuda-12.8.1-auto`, a passé SSH, le préflight, le téléchargement du modèle et une inférence courte. Les workers ont traité deux sprints; l'API Ollama a ensuite refusé la connexion et SSH s'est interrompu près de l'échéance. Le log montrait une fenêtre worker de `1322s` alors que le superviseur avait fourni une borne GPU plus courte : le worker réutilisait une valeur du `.env` du projet cible au lieu de la limite runtime. Les traces Ollama n'ont pas été rapatriées avant destruction.

Correctifs déjà présents avant cette session : échéance murale absolue propagée au worker, budget worker plafonné par le temps restant, marge réservée, watchdog Ollama, checkpoints périodiques et archivage des diagnostics, codes d'échec mieux distingués. Le préflight reste nécessaire même si Vast annonce une offre fiable.

### Cycle 22 — image Ollama préinstallée, QA refusée et checkpoint non protégé

L'offre RTX 5090 `50771590`, instance `64247626`, image `docker.io/ollama/ollama:latest`, a passé SSH, les sondes réseau, `ollama --version`, l'accès au modèle et une vraie sonde d'inférence. Le worker a reçu `960s` configurés; le temps global restant était `734s`, avec `90s` de réserve, donc la fenêtre effective était `644s`. Les logs Ollama montrent des appels API réussis et de la génération pendant plusieurs micro-sprints. Aucune panne d'API ni erreur mémoire GPU n'est établie dans les traces conservées.

Les erreurs effectivement vues :

- `VITE_CONFIG_NATIVE_IGNORE_WARNING` était un avertissement non fatal remonté comme erreur Write-First, masquant le vrai diagnostic de modification vide.
- Plusieurs workers ont rendu le fichier inchangé (contrat Write-First), échoué une assertion de normalisation URL, tenté un `replace_file` interdit ou proposé un appel HTTP synchrone bloqué par `PolicyGuard`.
- L'auditeur QA a refusé plusieurs diffs, notamment pour une régression frontend qui supprimait le health check et des composants/navigation existants. Un re-audit après correction a également refusé un sprint.
- Malgré le code distant non réussi et les refus QA, l'ancien superviseur a rapatrié les sources et lancé l'auto-commit. L'incrément du compteur précédait le commit, d'où un message de commit de cycle décalé. Des propositions OpenAPI non vérifiées et des changements hors scope ont ainsi atteint RealStackCMS.

Le commit non validé a été révoqué par `086ff94`. Le dépôt RealStackCMS est revenu propre. Il faut conserver cette frontière : un code worker échoué, une QA refusée ou une QA incomplète ne sont pas publiables, même si d'autres workers ont réussi.

### Cycle chaud partiel suivant — erreurs répétées, arrêt propre

La même instance chaude a été réutilisée pour éviter un nouveau téléchargement. Les traces `logs/cycle_0023_5090_partial.*` montrent encore des no-op Write-First, une assertion d'URL défaillante, un worker frontend qui ne produisait aucun changement conforme et des refus QA avec régression UX. Cette tentative a été arrêtée avant une validation complète; ses sorties partielles ont été conservées. L'instance a ensuite été détruite et l'absence confirmée. Elle ne constitue pas un cycle d'acceptation GPU.

## Correctifs de structure appliqués dans cette session

### Orchestration multiagent et QA

- `scripts/gpu_multiagent.py` produit un diagnostic Write-First stable lorsqu'aucun changement effectif n'existe et ignore le texte d'avertissement Vite non fatal dans le résumé d'erreur.
- Les fichiers accessibles au correctif QA sont calculés de façon ciblée : fichiers modifiés, fichiers voisins du même module et de même extension, ainsi que chemins de tests. La tâche de correction est explicitement marquée `qa_defect`.
- Une session avec QA activée retourne un échec si un sprint modifié n'a pas reçu d'approbation finale. Un re-audit approuvé compte même lorsque les transactions Git sont désactivées.

### Superviseur Vast et intégration

- `scripts/vast_supervisor.sh` récupère maintenant les bundles et les logs d'un cycle échoué sans intégrer ses sources dans le projet.
- Le checkpoint Git n'a lieu qu'après code distant réussi **et** intégration/QA locale réussie.
- Le checkpoint s'exécute avant l'incrément du compteur; le message de commit correspond donc au bon cycle.
- Un échec QA local devient un échec d'intégration et bloque le checkpoint.
- Une panne runtime après préflight ne change pas automatiquement la préférence d'image; ne basculer d'image qu'après avoir attribué l'échec au démarrage, au préflight ou à l'installation.

### Configuration préparée pour la 3090

Valeurs persistées dans `.env` et dans les valeurs suivies de `config/factory.conf`/`.env.example` :

| Paramètre | Valeur | Motif |
| --- | --- | --- |
| `GPU_QUERY` | `RTX_3090` | GPU demandé pour la prochaine campagne |
| `VAST_STRICT_GPU` | `true` | Aucun fallback 5090/4090 |
| `VAST_MAX_DPH` | `0.25` USD/h | Plafond de sélection d'offre, à comparer au coût total dans la recherche live |
| `VAST_MIN_VRAM_GB` | `24` | Classe matérielle ciblée |
| `VAST_MIN_DISK_GB` | `60` | Réserve pour modèle, dépendances et worktrees |
| `VAST_MIN_INET_DOWN` | `800` Mbps | Éviter les longues installations/téléchargements |
| `OLLAMA_MODEL` | `qwen3-coder:30b` | Tag actuellement utilisé; inspecter la quantification réelle après chargement |
| `OLLAMA_NUM_CTX` | `8192` | Profil de départ prudent sur 24 Go |
| `OLLAMA_KV_CACHE_TYPE` | `q8_0` | Réduit la pression du cache KV |
| `OLLAMA_NUM_PARALLEL` | `3` | Concurrence initiale du serveur; baisser si la VRAM sature |
| `GPU_WORKERS` | `3` | Workers applicatifs, distincts des séquences du serveur |
| `GPU_CONTEXT_MAX_CHARS` | `20000` | Garde-fou du contexte envoyé |
| `GPU_MAX_OUTPUT_TOKENS` | `4096` | Borne les réponses/sprints |
| `GPU_CHECKPOINT_INTERVAL_SEC` | `60` | Récupération fréquente des diagnostics |
| `GPU_REUSE_WARM_INSTANCE` | `true` | Éviter la réinstallation et le rechargement du modèle |
| `GPU_MAX_WARM_CYCLES` | `40` | Réutilisation; le plafond monétaire et les échecs restent prioritaires |

Les tailles exactes dépendent du tag de quantification; vérifier la variante publiée dans le [catalogue des tags Ollama Qwen3-Coder](https://ollama.com/library/qwen3-coder/tags). Ne pas prendre les estimations de débit 3090 (75–110 tokens/s) pour une garantie : mesurer sur l'offre réelle et consigner le temps jusqu'au premier token, le débit, l'usage VRAM et le statut `ollama ps`. Les prix d'offre varient; un ancien relevé a trouvé des 3090 autour de `0.213–0.243 USD/h`, mais refaire la recherche avant la location et contrôler le prix total affiché. Voir le [guide de prix Vast.ai](https://vast.ai/article/how-much-does-it-cost-to-rent-a-gpu-in-the-cloud-live-pricing-guide).

## Vérifications faites

Commandes exécutées dans `ai-hybrid-factory/` :

```bash
python3 -m unittest discover -s tests/unit -p 'test_gpu_multiagent.py' -v
python3 -m unittest discover -s tests/unit -p 'test_vast_reliability.py' -v
python3 -m unittest discover -s tests/unit -p 'test_pipeline_hardening.py' -v
bash -n scripts/vast_supervisor.sh
python3 -m py_compile scripts/gpu_multiagent.py
git diff --check
```

Résultats au moment de ce rapport : toute la suite Python `unittest` passe (**118 tests**), dont `test_gpu_multiagent` 20/20, `test_vast_reliability` 17/17 et `test_pipeline_hardening` 28/28. `pytest` n'est pas installé sur l'hôte; le README recommande `unittest`. `npm run typecheck` dans RealStackCMS passe pour `frontend` et `harvester`. `env_loader.py --preflight` renvoie `config_errors=[]` et `docs_to_adapt=[]`; `scripts/vast_supervisor.sh --dry-run` confirme RTX 3090, `0.25 USD/h`, fiabilité `0.99`, réseau `800 Mbps`, sans appel API ni location. `bash -n`, `py_compile` et `git diff --check` passent. La vérification finale retourne zéro instance Vast active et un dépôt cible propre après revert.

## Instructions au prochain agent — conversation de lancement RTX 3090

1. Lire `README.md`, `docs/00_MESSAGE_INITIAL_IA.md` puis les chapitres `docs/01` à `docs/10`, le guide scripts, et ce rapport. Exécuter `python3 scripts/env_loader.py --workdir . --preflight`; vérifier l'état réel sans afficher `.env`.
2. **Avant location**, faire révoquer/régénérer le jeton Vast divulgué dans la sortie de diagnostic précédente et le remplacer localement. Vérifier la clé sans l'imprimer. Si la rotation n'est pas terminée, rester en mode local.
3. Vérifier `vastai show instances --raw`, `.CYCLE_COUNT`, `.BUDGET_SPENT_USD`, `MAX_BUDGET_USD`, `.ACTIVE_INSTANCE_ID`/métadonnées warm et `git status` des deux dépôts. Une instance orpheline non confirmée bloque tout nouveau lancement. Le plafond est cumulatif `14.88 USD`; ne pas le dépasser.
4. Lancer `scripts/vast_supervisor.sh --help`, puis `scripts/vast_supervisor.sh --dry-run`. Ces commandes doivent rester sans location. Relire le filtre d'offre : RTX 3090 exacte, fiabilité `>0.99`, 24 Go VRAM, disque `>=60 GB`, port direct, débit descendant `>=800 Mbps`, coût total sous `0.25 USD/h`. Les disponibilités sont dynamiques; ne pas attendre un prix vu dans un ancien relevé.
5. Pour le premier vrai essai, prendre une seule offre, préférer `docker.io/ollama/ollama:latest`, exécuter SSH et préflight réseau complet, tirer/chauffer le modèle une fois, puis lancer une inférence courte limitée (environ 128 tokens). Contrôler `ollama ps` et `nvidia-smi` : chargement GPU complet, pas d'OOM ni de déport CPU. Ne poursuivre que si l'API répond.
6. Surveiller les sorties et checkpoints toutes les 60 secondes comme l'utilisateur l'a demandé. À la première erreur, lire le diagnostic complet et le fichier précis, corriger la cause, exécuter une vérification courte, puis réutiliser l'instance chaude si Vast et SSH confirment qu'elle est saine. Éviter les redémarrages et re-téléchargements inutiles.
7. Ne ramener dans RealStackCMS et ne commiter aucun code si GPU, vérifications ciblées, intégration ou QA échouent. Un sprint accepté requiert diff réel, checks ciblés verts, QA finale `approved=true` et aucune régression. Laisser les logs complets et le rapport de cycle.
8. Arrêter/détruire l'instance dès que la validation est atteinte, qu'elle devient irrécupérable ou que la dépense risque le plafond; vérifier ensuite que `vastai show instances --raw` ne montre rien et que les marqueurs locaux concordent. Ne pas relancer de RTX 5090.

## État de fin de cette session

Les garde-fous locaux, la configuration RTX 3090 et les notes de reprise ont été préparés et vérifiés. **Aucune instance n'est active; le développement est en standby jusqu'à la nouvelle conversation consacrée au lancement 3090.**
