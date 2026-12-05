#!/usr/bin/env python3
"""Check that current and next-cycle compute spend stay under the hard cap."""

from __future__ import annotations

import argparse
import math
import sys


def would_exceed(spent: float, cap: float, hourly_rate: float, minutes: float) -> bool:
    values = (spent, cap, hourly_rate, minutes)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("budget values must be finite")
    if min(values) < 0:
        raise ValueError("budget values must be non-negative")
    if cap == 0:
        return False
    projected = spent + hourly_rate * minutes / 60.0
    return spent >= cap or projected > cap


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spent", type=float, required=True)
    parser.add_argument("--max-budget", type=float, required=True)
    parser.add_argument("--hourly-rate", type=float, required=True)
    parser.add_argument("--minutes", type=float, required=True)
    args = parser.parse_args()
    try:
        exceeds = would_exceed(args.spent, args.max_budget, args.hourly_rate, args.minutes)
    except ValueError:
        print("invalid cycle budget configuration", file=sys.stderr)
        return 2
    if exceeds:
        print("next cycle exceeds the hard budget cap", file=sys.stderr)
        return 1
    print("cycle budget allowed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
