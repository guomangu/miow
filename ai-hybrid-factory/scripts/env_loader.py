#!/usr/bin/env python3
"""Chargeur partage pour config/factory.conf avec surcharge prioritaire depuis .env."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import urllib.parse
from pathlib import Path

KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
TIMEOUT_RE = re.compile(r"^\d+[smh]?$")


def parse_kv_file(path: Path) -> dict[str, str]:
    """Parse un fichier KEY=VALUE (conf ou .env) sans execution shell."""
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if not KEY_RE.match(key):
            continue
        if val.startswith('"') and '"' in val[1:]:
            val = val[1 : val.index('"', 1)]
        elif val.startswith("'") and "'" in val[1:]:
            val = val[1 : val.index("'", 1)]
        elif " #" in val:
            val = val.split(" #", 1)[0].strip()
        values[key] = val
    return values


def load_factory_env(factory_dir: Path, apply_to_environ: bool = False) -> dict[str, str]:
    """Charge factory.conf puis .env (hote) puis l'environnement explicite du processus."""
    merged: dict[str, str] = {}
    merged.update(parse_kv_file(factory_dir / "config" / "factory.conf"))
    merged.update(parse_kv_file(factory_dir / ".env"))
    for key in list(merged):
        if key in os.environ:
            merged[key] = os.environ[key]
    if "OLLAMA_MODEL" not in merged and "MODEL_NAME" in merged:
        merged["OLLAMA_MODEL"] = merged["MODEL_NAME"]
    if "MODEL_NAME" not in merged and "OLLAMA_MODEL" in merged:
        merged["MODEL_NAME"] = merged["OLLAMA_MODEL"]
    if "VAST_MAX_DPH" not in merged and "MAX_PRICE_PER_HOUR" in merged:
        merged["VAST_MAX_DPH"] = merged["MAX_PRICE_PER_HOUR"]
    if not merged.get("AUTONOMOUS_MAX_HOURS") and merged.get("TOTAL_DEV_HOURS"):
        merged["AUTONOMOUS_MAX_HOURS"] = merged["TOTAL_DEV_HOURS"]
    if not merged.get("GPU_QUERY"):
        merged["GPU_QUERY"] = merged.get("DEDICATED_GPU") or merged.get("GPU_CARD") or "RTX_3090"
    raw_gpu_to = merged.get("CYCLE_TIMEOUT_GPU", "").strip().lower()
    if not raw_gpu_to or raw_gpu_to == "auto":
        try:
            cyc_min = int(merged.get("CYCLE_DURATION_MIN", "30"))
            margin_min = int(merged.get("CYCLE_GPU_MARGIN_MIN", "4"))
            merged["CYCLE_TIMEOUT_GPU"] = f"{max(cyc_min - margin_min, 1)}m"
        except ValueError:
            pass
    if apply_to_environ:
        for key, val in merged.items():
            os.environ.setdefault(key, val)
    return merged


DOC_CHAPTER_MAP: dict[str, str] = {
    "WHITE_PAPER.md": "01_WHITE_PAPER.md",
    "CAHIER_DES_CHARGES_BOUCLE_IA.md": "02_CAHIER_DES_CHARGES_BOUCLE_IA.md",
    "CULTURE_COPIER_ET_FAIRE_MIEUX.md": "03_CULTURE_COPIER_ET_FAIRE_MIEUX.md",
    "GUIDE_UX_UI_TDAH_ZERO_FRICTION.md": "04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md",
    "ARCHITECTURE.md": "05_ARCHITECTURE.md",
    "GUIDE_FACTORY_ET_SCRIPTS.md": "06_GUIDE_FACTORY_ET_SCRIPTS.md",
    "IMPROVEMENT_AUDIT.md": "07_IMPROVEMENT_AUDIT.md",
    "NEXT_SPRINT.md": "08_NEXT_SPRINT.md",
    "CYCLE_REPORT.md": "09_CYCLE_REPORT.md",
    "VISUAL_DEFECTS_REPORT.md": "10_VISUAL_DEFECTS_REPORT.md",
}


def resolve_doc_file(docs_dir: Path, filename: str, *, for_write: bool = False) -> Path:
    """Resout un document vers son chapitre numerote (`01_...`) ou son nom historique."""
    numbered = DOC_CHAPTER_MAP.get(filename)
    if numbered and (docs_dir / numbered).exists():
        return docs_dir / numbered
    legacy = docs_dir / filename
    if legacy.exists():
        return legacy
    if for_write and numbered and docs_dir.is_dir() and any(docs_dir.glob("0[0-9]_*.md")):
        return docs_dir / numbered
    return legacy


def resolve_target_project_dir(factory_dir: Path, env: dict[str, str] | None = None) -> Path:
    """Resout TARGET_PROJECT_DIR (relatif a factory_dir ou absolu), sinon factory_dir."""
    cfg = env if env is not None else load_factory_env(factory_dir)
    raw = (cfg.get("TARGET_PROJECT_DIR") or "").strip()
    if not raw:
        return factory_dir.resolve()
    cand = Path(raw)
    if not cand.is_absolute():
        cand = factory_dir / cand
    return cand.resolve()


def validate_factory_env(env: dict[str, str]) -> list[str]:
    """Valide les types, bornes et valeurs critiques de configuration."""
    errors: list[str] = []

    task_mode = env.get("TASK_MODE", "code")
    if task_mode not in {"code", "media"}:
        errors.append(f"TASK_MODE invalide '{task_mode}' (attendu : code | media)")

    llm_style = env.get("LOCAL_LLM_STYLE", "auto").strip().lower()
    if llm_style and llm_style not in {"auto", "ollama", "openai"}:
        errors.append(f"LOCAL_LLM_STYLE invalide '{llm_style}' (attendu : auto | ollama | openai)")

    timeout_gpu = env.get("CYCLE_TIMEOUT_GPU", "")
    if timeout_gpu and timeout_gpu.lower() != "auto" and not TIMEOUT_RE.match(timeout_gpu):
        errors.append(f"CYCLE_TIMEOUT_GPU invalide : '{timeout_gpu}'")

    int_bounds = [
        ("CYCLE_DURATION_MIN", 1, 1440),
        ("CYCLE_GPU_MARGIN_MIN", 0, 120),
        ("MAX_CYCLES", 0, 10000),
        ("AUTONOMOUS_MAX_HOURS", 0, 8760),
        ("MAX_LOOP_ITER", 1, 100),
        ("OLLAMA_NUM_CTX", 512, 262144),
        ("OLLAMA_NUM_PARALLEL", 1, 16),
        ("GPU_LLM_TIMEOUT_SEC", 10, 3600),
        ("GPU_COMMAND_TIMEOUT_SEC", 5, 3600),
        ("GPU_BUILD_TIMEOUT_SEC", 10, 3600),
        ("GPU_CONTEXT_MAX_CHARS", 4000, 500000),
        ("GPU_PREFIX_MAX_CHARS", 2000, 200000),
        ("GPU_CONDENSER_KEEP_SPRINTS", 1, 50),
        ("GPU_WORKERS", 1, 8),
        ("GPU_MAX_MICRO_SPRINTS", 1, 50),
        ("GPU_WORKER_MAX_ITER", 1, 30),
        ("GPU_QA_FIX_ITER", 1, 20),
        ("GPU_MIN_REMAINING_SEC", 0, 7200),
        ("GPU_DEADLINE_MARGIN_SEC", 10, 1800),
        ("GPU_CHECKPOINT_INTERVAL_SEC", 0, 86400),
        ("GPU_MAX_FILE_LINES", 40, 2000),
        ("GPU_MAX_WARM_CYCLES", 1, 50),
        ("VAST_MIN_FREE_DISK_GB", 1, 5000),
        ("STAGNATION_LIMIT", 0, 100),
        ("IMPROVEMENT_MIN_DNA_ALIGN", 1, 10),
        ("VAST_MIN_VRAM_GB", 1, 1024),
        ("VAST_MIN_DISK_GB", 10, 10000),
        ("VAST_MIN_INET_DOWN", 1, 100000),
        ("PORT", 1, 65535),
        ("API_PORT", 1, 65535),
        ("HARVESTER_PORT", 1, 65535),
        ("DB_PORT", 1, 65535),
        ("REDIS_PORT", 1, 65535),
        ("MOCK_API_PORT", 1, 65535),
        ("VISUAL_QA_MAX_ASSETS", 1, 200),
        ("SPATIAL_CACHE_TTL_HOURS", 1, 720),
        ("CACHE_PURGE_INTERVAL_MIN", 1, 1440),
        ("RATE_LIMIT_MAX", 1, 100000),
        ("RATE_LIMIT_WINDOW_MS", 1000, 3600000),
        ("HARVEST_DEDUPE_WINDOW_MS", 1000, 3600000),
        ("OFFLINE_QUEUE_MAX_RETRIES", 1, 100),
    ]
    for key, low, high in int_bounds:
        raw = env.get(key)
        if raw is None or raw == "":
            continue
        try:
            val = int(raw)
            if not (low <= val <= high):
                errors.append(f"{key}={val} hors bornes [{low}, {high}]")
        except ValueError:
            errors.append(f"{key}='{raw}' doit etre un entier")

    for key in ("MAX_PRICE_PER_HOUR", "VAST_MAX_DPH", "MAX_BUDGET_USD"):
        raw = env.get(key)
        if raw is None or raw == "":
            continue
        try:
            if float(raw) < 0:
                errors.append(f"{key}={raw} doit etre >= 0")
        except ValueError:
            errors.append(f"{key}='{raw}' doit etre numerique")

    url = env.get("LOCALHOST_URL", "")
    if url:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            errors.append(f"LOCALHOST_URL invalide : '{url}'")

    return errors


def _detect_project_stage(target: Path) -> str:
    """Estime le stade d'avancement du projet cible (missing, empty, scaffold, active_no_tests, mature)."""
    if not target.exists() or not target.is_dir():
        return "missing"
    ignore = {".git", "node_modules", "__pycache__", "dist", "data", ".logs", "logs"}
    code_count = 0
    test_count = 0
    for root, dirs, files in os.walk(target):
        dirs[:] = [d for d in dirs if d not in ignore]
        rel_root = Path(root).relative_to(target)
        is_test_dir = any(p in {"tests", "test", "e2e", "__tests__"} for p in rel_root.parts)
        for fname in files:
            if fname.endswith((".ts", ".tsx", ".py", ".js", ".mjs", ".go", ".rs", ".php")):
                if is_test_dir or ".test." in fname or fname.startswith("test_"):
                    test_count += 1
                else:
                    code_count += 1
    if code_count == 0 and test_count == 0:
        return "empty"
    if code_count <= 4 and test_count == 0:
        return "scaffold"
    if test_count == 0:
        return "active_no_tests"
    return "mature"


def inspect_environment_preflight(factory_dir: Path, *, home_dir: Path | None = None) -> dict:
    """Controle l'etat reel du poste, des cles, du projet cible et des incoherences documentaires."""
    home = home_dir or Path.home()
    env = load_factory_env(factory_dir)
    target = resolve_target_project_dir(factory_dir, env)
    is_external = target != factory_dir.resolve()
    docs_dir = factory_dir / "docs"

    vast_key = env.get("VAST_API_KEY", "").strip()
    vast_set = bool(vast_key and not vast_key.startswith(("mock-", "REPLACE")))
    vast_cli_cfg = (home / ".config" / "vastai" / "vast_api_key").is_file()
    neo_key = env.get("NEO_API_KEY", "").strip()
    neo_set = bool(neo_key and not neo_key.startswith(("mock-", "REPLACE")))
    auth_set = bool(env.get("AUTH_SECRET", "").strip() and not env.get("AUTH_SECRET", "").startswith("mock-"))
    ssh_pub = any((home / ".ssh").glob("id_*.pub")) if (home / ".ssh").is_dir() else False

    stage = _detect_project_stage(target)
    parent_gi = factory_dir.parent / ".gitignore"
    external_ignored = True
    if is_external and (factory_dir.parent / ".git").exists():
        gi_txt = parent_gi.read_text(encoding="utf-8", errors="ignore") if parent_gi.exists() else ""
        external_ignored = (target.name in gi_txt)

    human_actions: list[str] = []
    docs_to_adapt: list[str] = []

    if not (factory_dir / ".env").exists():
        docs_to_adapt.append(".env absent : copier .env.example vers .env (ou lancer ./install.sh)")
    if not vast_set or not vast_cli_cfg:
        human_actions.append(
            "Cle VAST_API_KEY ou ~/.config/vastai/vast_api_key manquante : demander la cle a l'humain puis executer `vastai set api-key` et mettre a jour .env."
        )
    if not ssh_pub:
        human_actions.append(
            "Cle SSH publique (~/.ssh/id_*.pub) absente : generer une cle SSH ed25519 et l'enregistrer sur Vast.ai (`vastai create ssh-key \"$(cat ~/.ssh/id_ed25519.pub)\"`)."
        )
    if not target.exists():
        human_actions.append(
            f"TARGET_PROJECT_DIR introuvable ({target}) : verifier le dossier cible ou vider TARGET_PROJECT_DIR dans .env."
        )
    elif is_external and not external_ignored:
        docs_to_adapt.append(f"Ajouter `/{target.name}/` dans `{parent_gi}` pour separer le depot dev du projet cible.")

    sprint_doc = resolve_doc_file(docs_dir, "NEXT_SPRINT.md")
    subject = env.get("PROJECT_SUBJECT", "").strip()
    if target.exists() and is_external and sprint_doc.exists():
        sprint_txt = sprint_doc.read_text(encoding="utf-8", errors="ignore").lower()
        subj_head = next((w.lower() for w in re.findall(r"[A-Za-z0-9_-]{5,}", subject)), target.name.lower())
        if target.name.lower() not in sprint_txt and subj_head not in sprint_txt:
            docs_to_adapt.append(
                f"{sprint_doc.name} et 01_WHITE_PAPER.md semblent dater d'un autre projet : adapter 01_WHITE_PAPER.md puis lancer `antigravity_hook.sh --improve --plan`."
            )
    if stage in {"empty", "scaffold"}:
        docs_to_adapt.append(
            f"Projet cible au stade '{stage}' : adapter 01_WHITE_PAPER.md / 08_NEXT_SPRINT.md pour demarrer par le schema, l'ossature et les tests initiaux."
        )

    return {
        "env_file_exists": (factory_dir / ".env").exists(),
        "keys": {
            "vast_api_key": vast_set,
            "vast_cli_config": vast_cli_cfg,
            "neo_api_key": neo_set,
            "auth_secret": auth_set,
            "ssh_public_key": ssh_pub,
        },
        "target": {
            "path": str(target),
            "name": target.name,
            "exists": target.exists(),
            "is_external": is_external,
            "has_git": (target / ".git").exists() if target.exists() else False,
            "ignored_by_dev_gitignore": external_ignored,
            "stage": stage,
        },
        "tools": {t: bool(shutil.which(t)) for t in ("vastai", "podman", "docker", "node", "npm", "python3", "rsync", "ssh")},
        "config_errors": validate_factory_env(env),
        "action_required_from_human": human_actions,
        "docs_to_adapt": docs_to_adapt,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validation et pre-vol de configuration factory.conf + .env")
    parser.add_argument("--workdir", default=".")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--preflight", action="store_true", help="Controle reel des cles, du projet cible et des ecarts documentaires")
    args = parser.parse_args(argv)
    workdir = Path(args.workdir).resolve()
    env = load_factory_env(workdir)
    if args.preflight:
        report = inspect_environment_preflight(workdir)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1 if report["config_errors"] else 0
    if args.validate:
        errs = validate_factory_env(env)
        if errs:
            for e in errs:
                print(f"[env-validate] ERREUR: {e}", file=sys.stderr)
            return 1
        print("[env-validate] Configuration OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
