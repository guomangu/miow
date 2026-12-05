# Rapport de cycle 2026-12-05T13:31:29Z (cycle 21)

- Projet cible : `/home/gamo/Bureau/Dev/realstackCMS` | Mode : `code` | Modele GPU : `qwen3-coder:30b` | Budget cumule : `4.0864 USD`
- Moteur inference : `ollama` | structured_output=json_schema | ngram_spec=true | full_rewrite_max_lines=150
- Journal des commandes locales : logs/history/cycle_0021.integration.log
- Contexte Vast.ai : offres=58071066 instance=64242998 image=docker.io/vastai/base-image:cuda-12.8.1-auto destruction=confirmee
- Trace Vast.ai : logs/history/cycle_0021.vast.log
- Journal GPU : logs/history/cycle_0021.gpu.log
- Journal de préflight : logs/history/cycle_0021.preflight.log
- Execution GPU distante : ECHEC (code 255; connexion SSH interrompue; resultats distants potentiellement incomplets); toute modification worker non terminee reste non validee
- Debit/usage LLM : calls=846 prompt_tokens=5995876 completion_tokens=1120526 latency_ms=10165426

- Stack locale Podman rootless (./start.sh) : demarree
- Ports actifs recharges : API=3000, HARVESTER=3001, DB=5432, REDIS=6379, WEB=8081

- Suite locale ci-local.sh : OK
- Tests d'integration Node/TS (npm run test:integration) : OK
- QA Localhost & BrowserOS : OK (voir docs/10_VISUAL_DEFECTS_REPORT.md)
- Boucle d'amelioration constante : synchronisee (docs/07_IMPROVEMENT_AUDIT.md)
- Stack locale : arretee proprement

Resultat global : ECHEC
