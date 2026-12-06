# Rapport de cycle 2026-12-06T14:58:22Z (cycle 48)

- Projet cible : `/home/gamo/Bureau/Dev/realstackCMS` | Mode : `code` | Modele GPU : `qwen3-coder:30b` | Budget cumule : `6.0443 USD`
- Moteur inference : `ollama` | structured_output=json_schema | ngram_spec=true | full_rewrite_max_lines=150
- Journal des commandes locales : logs/history/cycle_0048.integration.log
- Contexte Vast.ai : offres=60627768 instance=64415125 image=docker.io/ollama/ollama:latest destruction=conservee_pour_reutilisation
- Trace Vast.ai : logs/history/cycle_0048.vast.log
- Journal GPU : logs/history/cycle_0048.gpu.log
- Journal de préflight : logs/history/cycle_0048.preflight.log
- Diagnostics Ollama : logs/history/cycle_0048.ollama/
- Execution GPU distante : OK
- Debit/usage LLM : calls=1254 prompt_tokens=8625824 completion_tokens=1490346 latency_ms=14597009

- Stack locale Podman rootless (./start.sh) : demarree
- Ports actifs recharges : API=3000, HARVESTER=3001, DB=5432, REDIS=6379, WEB=8081

- Suite locale ci-local.sh : OK
- Tests d'integration Node/TS (npm run test:integration) : OK
- Boucle d'amelioration constante : synchronisee (docs/07_IMPROVEMENT_AUDIT.md)
- Stack locale : arretee proprement

Resultat global : OK
