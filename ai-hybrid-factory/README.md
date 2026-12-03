# ai-hybrid-factory

Dossier portable et reproductible pour le développement IA hybride (hôte local + GPU Vast.ai + Git).

## Installation

Depuis la racine du dépôt :

```bash
./install.sh
```

Le script détecte automatiquement l'OS (Windows, Fedora, Debian, macOS), installe les dépendances (git, python3, rsync, ssh, podman, podman-compose, vastai CLI) et initialise ce dossier. Aucune option, aucune intervention manuelle.

## Utilisation

```bash
cd ai-hybrid-factory
cp .env.mock .env   # puis renseigner les vraies clés dans .env (jamais commité)
scripts/vast_supervisor.sh        # un cycle complet de 30 min
scripts/antigravity_hook.sh       # hook git -> lance un cycle sur changement
scripts/antigravity_hook.sh --watch  # surveillance continue
```

Le code poussé sur le GPU provient exclusivement de `.env.mock` ; les vrais secrets restent sur l'hôte.
