#!/usr/bin/env python3
"""Fail closed when a Vast.ai charge could cross the configured credit floor."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path


def required_credit(min_balance: float, reserve: float, hourly_rate: float, minutes: float) -> float:
    return min_balance + reserve + hourly_rate * minutes / 60.0


def read_credit() -> float:
    result = subprocess.run(
        ["vastai", "show", "user", "--raw"],
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
    )
    data = json.loads(result.stdout)
    if isinstance(data, list):
        data = data[0] if data else {}
    if not isinstance(data, dict) or data.get("credit") is None:
        raise ValueError("account credit unavailable")
    credit = float(data["credit"])
    if not math.isfinite(credit):
        raise ValueError("account credit unavailable")
    return credit


def read_effective_hourly_rate(workdir: Path, fallback: float) -> float:
    active_file = workdir / ".ACTIVE_INSTANCE_ID"
    if not active_file.is_file():
        return fallback
    instance_id = active_file.read_text(encoding="utf-8").strip()
    if not instance_id:
        raise ValueError("active instance rate unavailable")
    result = subprocess.run(
        ["vastai", "show", "instance", instance_id, "--raw"],
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
    )
    data = json.loads(result.stdout)
    if isinstance(data, list):
        data = data[0] if data else {}
    if isinstance(data, dict) and isinstance(data.get("instances"), list):
        data = data["instances"][0] if data["instances"] else {}
    rate = float(data.get("dph_total") or 0) if isinstance(data, dict) else 0
    if not math.isfinite(rate) or rate <= 0:
        raise ValueError("active instance rate unavailable")
    return max(fallback, rate)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-balance", type=float, required=True)
    parser.add_argument("--reserve", type=float, required=True)
    parser.add_argument("--hourly-rate", type=float, required=True)
    parser.add_argument("--minutes", type=float, required=True)
    parser.add_argument("--workdir", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    values = (args.min_balance, args.reserve, args.hourly_rate, args.minutes)
    if not all(math.isfinite(value) for value in values) or min(values) < 0:
        print("invalid guard configuration", file=sys.stderr)
        return 2
    try:
        credit = read_credit()
        rate = read_effective_hourly_rate(args.workdir, args.hourly_rate)
    except Exception:
        print("credit unavailable; stopping fail-closed", file=sys.stderr)
        return 1
    required = required_credit(args.min_balance, args.reserve, rate, args.minutes)
    if credit < required:
        print(f"credit={credit:.6f} required={required:.6f}; stopping", file=sys.stderr)
        return 1
    print(f"credit={credit:.6f} required={required:.6f} rate={rate:.6f}; allowed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
