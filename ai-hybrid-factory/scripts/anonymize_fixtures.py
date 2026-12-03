#!/usr/bin/env python3
"""Anonymise les captures API reelles vers fixtures/<source>/sample_response.json."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

SENSITIVE_KEYS = {
    "api_key",
    "apikey",
    "token",
    "access_token",
    "refresh_token",
    "secret",
    "password",
    "passwd",
    "authorization",
    "cookie",
    "email",
    "phone",
    "ssn",
}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
BEARER_RE = re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]+")


def _scrub_string(value: str) -> str:
    value = JWT_RE.sub("eyJ.REDACTED.SIGNATURE", value)
    value = BEARER_RE.sub("Bearer REDACTED", value)
    value = EMAIL_RE.sub("user@example.com", value)
    return value


def anonymize_value(data: Any, key_hint: str = "") -> Any:
    """Remplace recursivement les valeurs sensibles tout en preservant le schema JSON."""
    if key_hint.lower() in SENSITIVE_KEYS:
        if isinstance(data, str):
            return "REDACTED"
        if isinstance(data, (int, float)):
            return 0
    if isinstance(data, dict):
        return {k: anonymize_value(v, k) for k, v in data.items()}
    if isinstance(data, list):
        return [anonymize_value(item, key_hint) for item in data[:10]]
    if isinstance(data, str):
        return _scrub_string(data)
    return data


def anonymize_file(input_path: Path, output_path: Path) -> bool:
    if not input_path.exists():
        return False
    raw = json.loads(input_path.read_text(encoding="utf-8"))
    cleaned = anonymize_value(raw)
    if isinstance(cleaned, dict):
        meta = cleaned.setdefault("meta", {})
        if isinstance(meta, dict):
            meta["anonymized"] = True
            meta["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = output_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cleaned, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(output_path)
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Anonymisation des captures API reelles vers fixtures/<source>/")
    parser.add_argument("--workdir", default=os.environ.get("FACTORY_DIR", "."))
    parser.add_argument("--source", default="example")
    parser.add_argument("--input", default="")
    parser.add_argument("--output", default="")
    args = parser.parse_args(argv)

    workdir = Path(args.workdir).resolve()
    safe_source = re.sub(r"[^a-zA-Z0-9_-]", "", args.source) or "example"
    inp = Path(args.input) if args.input else workdir / "logs" / "raw_api_capture.json"
    out = Path(args.output) if args.output else workdir / "fixtures" / safe_source / "sample_response.json"
    if anonymize_file(inp, out):
        print(f"[fixtures] Fixture anonymisee mise a jour : {out}")
    else:
        print("[fixtures] Aucune capture brute a anonymiser (conservation du modele existant)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
