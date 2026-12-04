#!/usr/bin/env python3
"""Chargeur partage pour config/factory.conf avec surcharge prioritaire depuis .env."""

from __future__ import annotations

import argparse
import os
import re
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
    "ARCHITECTURE.md": "04_ARCHITECTURE.md",
    "IMPROVEMENT_AUDIT.md": "06_IMPROVEMENT_AUDIT.md",
    "NEXT_SPRINT.md": "07_NEXT_SPRINT.md",
    "CYCLE_REPORT.md": "08_CYCLE_REPORT.md",
    "VISUAL_DEFECTS_REPORT.md": "09_VISUAL_DEFECTS_REPORT.md",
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validation de configuration factory.conf + .env")
    parser.add_argument("--workdir", default=".")
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args(argv)
    env = load_factory_env(Path(args.workdir).resolve())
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
