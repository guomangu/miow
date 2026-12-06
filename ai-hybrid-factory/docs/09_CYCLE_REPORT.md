# Rapport de cycle 2026-12-06T15:57:00Z (cycle 54)

- Projet cible : `/home/gamo/Bureau/Dev/realstackCMS` | Mode : `code` | Modele GPU : `qwen3-coder:30b` | Budget cumule : `6.2680 USD`
- Moteur inference : `ollama` | structured_output=json_schema | ngram_spec=true | full_rewrite_max_lines=150
- Journal des commandes locales : logs/history/cycle_0054.integration.log
- Contexte Vast.ai : offres=60627768 instance=64415125 image=docker.io/ollama/ollama:latest destruction=conservee_pour_reutilisation
- Trace Vast.ai : logs/history/cycle_0054.vast.log
- Journal GPU : logs/history/cycle_0054.gpu.log
- Journal de préflight : logs/history/cycle_0054.preflight.log
- Diagnostics Ollama : logs/history/cycle_0054.ollama/
- Execution GPU distante : ECHEC (code 124; budget des workers depasse; consulter les erreurs de worker et le journal du GPU); toute modification worker non terminee reste non validee
- Debit/usage LLM : calls=1336 prompt_tokens=9138322 completion_tokens=1606014 latency_ms=15925353

- Stack locale Podman rootless (./start.sh) : demarree
- Ports actifs recharges : API=3000, HARVESTER=3001, DB=5432, REDIS=6379, WEB=8081

- Suite locale ci-local.sh : OK
- Tests d'integration Node/TS (npm run test:integration) : OK
- Boucle d'amelioration constante : synchronisee (docs/07_IMPROVEMENT_AUDIT.md)
- Stack locale : arretee proprement

Resultat global : ECHEC
