#!/usr/bin/env python3
"""Atomically store the Vast CLI key without passing it in argv."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def main() -> int:
    key = os.environ.get("VAST_API_KEY", "")
    if not key or key.startswith("mock-"):
        return 1
    target = Path.home() / ".config" / "vastai" / "vast_api_key"
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(target.parent, 0o700)
    fd, temporary = tempfile.mkstemp(prefix=".vast_api_key.", dir=target.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(key + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        os.chmod(target, 0o600)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
