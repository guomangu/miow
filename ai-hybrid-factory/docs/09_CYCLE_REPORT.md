# Rapport de cycle 2026-12-05T19:58:31Z (cycle 26)

- Projet cible : `/home/gamo/Bureau/Dev/realstackCMS` | Mode : `code` | Modele GPU : `qwen3-coder:30b` | Budget cumule : `4.9813 USD`
- Moteur inference : `ollama` | structured_output=json_schema | ngram_spec=true | full_rewrite_max_lines=150
- Journal des commandes locales : logs/history/cycle_0026.integration.log
- Contexte Vast.ai : offres=60042128 instance=64288457 image=docker.io/ollama/ollama:latest destruction=conservee_pour_reutilisation
- Trace Vast.ai : logs/history/cycle_0026.vast.log
- Journal GPU : logs/history/cycle_0026.gpu.log
- Journal de préflight : logs/history/cycle_0026.preflight.log
- Diagnostics Ollama : logs/history/cycle_0026.ollama/
- Execution GPU distante : ECHEC (code 143; enveloppe totale de preparation et execution depassee); toute modification worker non terminee reste non validee
- Debit/usage LLM : calls=946 prompt_tokens=6639969 completion_tokens=1257148 latency_ms=11391847

- Stack locale Podman rootless (./start.sh) : demarree
- Ports actifs recharges : API=3000, HARVESTER=3001, DB=5432, REDIS=6379, WEB=8081

- Suite locale ci-local.sh : OK
- Tests d'integration Node/TS (npm run test:integration) : OK
- QA Localhost & BrowserOS : OK (voir docs/10_VISUAL_DEFECTS_REPORT.md)
- Boucle d'amelioration constante : synchronisee (docs/07_IMPROVEMENT_AUDIT.md)
- Stack locale : arretee proprement

Resultat global : ECHEC
