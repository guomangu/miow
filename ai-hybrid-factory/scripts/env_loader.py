#!/usr/bin/env python3
"""Chargeur partage pour config/factory.conf avec surcharge prioritaire depuis .env."""

from __future__ import annotations

import os
import re
from pathlib import Path

KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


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
    if apply_to_environ:
        for key, val in merged.items():
            os.environ.setdefault(key, val)
    return merged
