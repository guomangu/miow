#!/usr/bin/env python3
"""Reconcile elapsed warm-instance cost using Vast.ai's live dph_total."""

from __future__ import annotations

import argparse
import fcntl
import json
import math
import os
import re
import shlex
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

TERMINAL_STATES = {"destroyed", "error", "exited", "offline", "stopped"}
LOCK_PATH = Path("/tmp/ai-hybrid-factory.lock")


def emit(status: str, **values: Any) -> None:
    print(json.dumps({"status": status, **values}, sort_keys=True))


def parse_json_record(raw: str) -> dict[str, Any]:
    value = json.loads(raw)
    if isinstance(value, list):
        value = value[0] if value else {}
    if isinstance(value, dict) and isinstance(value.get("instances"), list):
        value = value["instances"][0] if value["instances"] else {}
    if not isinstance(value, dict):
        raise ValueError("unexpected Vast.ai JSON shape")
    return value


def read_assignments(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("export "):
            stripped = stripped[7:].lstrip()
        key, separator, raw = stripped.partition("=")
        if not separator:
            continue
        try:
            tokens = shlex.split(raw, comments=True, posix=True)
        except ValueError:
            continue
        values[key.strip()] = tokens[0] if tokens else ""
    return values


def atomic_write(path: Path, content: str) -> None:
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
        dir_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def update_warm_metadata(path: Path, now: int, rate: float) -> None:
    updates = {"WARM_SAVED_EPOCH": str(now), "INSTANCE_DPH": repr(rate)}
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    written: set[str] = set()
    output: list[str] = []
    for line in lines:
        key, separator, _ = line.partition("=")
        if separator and key in updates:
            output.append(f"{key}={shlex.quote(updates[key])}")
            written.add(key)
        else:
            output.append(line)
    for key, value in updates.items():
        if key not in written:
            output.append(f"{key}={shlex.quote(value)}")
    atomic_write(path, "\n".join(output) + "\n")


def transfer_cost_delta(
    detail: dict[str, Any], previous: dict[str, Any]
) -> tuple[float, dict[str, float], float, float]:
    """Return incremental Vast transfer cost; counters are decimal KB, rates USD/GB."""
    try:
        down_billed = float(detail["inet_down_billed"])
        up_billed = float(detail["inet_up_billed"])
        down_rate = float(detail.get("inet_down_cost") or 0)
        up_rate = float(detail.get("inet_up_cost") or 0)
        if down_rate == 0:
            down_rate = float(detail.get("internet_down_cost_per_tb") or 0) / 1024
        if up_rate == 0:
            up_rate = float(detail.get("internet_up_cost_per_tb") or 0) / 1024
        previous_down = float(previous.get("down_billed_kb") or 0)
        previous_up = float(previous.get("up_billed_kb") or 0)
    except (KeyError, TypeError, ValueError):
        raise ValueError("transfer billing fields missing or invalid") from None

    values = (down_billed, up_billed, down_rate, up_rate, previous_down, previous_up)
    if not all(math.isfinite(value) and value >= 0 for value in values):
        raise ValueError("transfer billing fields missing or invalid")
    if down_billed + 1e-6 < previous_down or up_billed + 1e-6 < previous_up:
        raise ValueError("transfer billing counters regressed")

    delta_down_kb = max(0.0, down_billed - previous_down)
    delta_up_kb = max(0.0, up_billed - previous_up)
    down_gb = delta_down_kb / 1_000_000
    up_gb = delta_up_kb / 1_000_000
    added_cost = down_gb * down_rate + up_gb * up_rate
    state = {"down_billed_kb": down_billed, "up_billed_kb": up_billed}
    return added_cost, state, down_gb, up_gb


def apply_pending_transaction(root: Path) -> bool:
    pending_path = root / ".BUDGET_RECONCILE_PENDING"
    if not pending_path.exists():
        return False
    try:
        transaction = json.loads(pending_path.read_text(encoding="utf-8"))
        instance_id = str(transaction["instance_id"])
        spent = float(transaction["spent_usd"])
        billed = int(transaction["billed_seconds"])
        saved = int(transaction["warm_saved_epoch"])
        rate = float(transaction["dph_total"])
        transfer = transaction.get("transfer_billed_kb")
        now = int(time.time())
        if transfer is not None:
            transfer = {
                "down_billed_kb": float(transfer["down_billed_kb"]),
                "up_billed_kb": float(transfer["up_billed_kb"]),
            }
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]+", instance_id)
            or not math.isfinite(spent)
            or not math.isfinite(rate)
            or spent < 0
            or billed < 0
            or saved <= 0
            or saved > now + 300
            or rate <= 0
            or (
                transfer is not None
                and not all(
                    math.isfinite(value) and value >= 0
                    for value in transfer.values()
                )
            )
        ):
            raise ValueError("invalid transaction fields")
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise ValueError("invalid pending reconciliation transaction") from None

    precision = 6 if transfer is not None else 4
    atomic_write(root / ".BUDGET_SPENT_USD", f"{spent:.{precision}f}\n")
    atomic_write(root / f".INSTANCE_BILLED_{instance_id}", f"{billed}\n")
    if transfer is not None:
        transfer_path = root / f".INSTANCE_TRANSFER_BILLED_{instance_id}"
        atomic_write(transfer_path, json.dumps(transfer, sort_keys=True) + "\n")
    active_path = root / ".ACTIVE_INSTANCE_ID"
    active_id = active_path.read_text(encoding="utf-8").strip() if active_path.exists() else ""
    warm_path = root / ".WARM_INSTANCE_META"
    warm = read_assignments(warm_path)
    if active_id == instance_id and warm.get("INSTANCE_ID") == instance_id:
        update_warm_metadata(warm_path, saved, rate)
    pending_path.unlink()
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--lock-file", type=Path, default=LOCK_PATH, help=argparse.SUPPRESS)
    parser.add_argument("--record-snapshot", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--supervisor-locked", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    root = args.workdir.resolve()

    if args.supervisor_locked and not args.record_snapshot:
        parser.error("--supervisor-locked requires --record-snapshot")
    lock_fd: int | None = None
    if not args.supervisor_locked:
        try:
            lock_fd = os.open(args.lock_file, os.O_CREAT | os.O_RDWR, 0o600)
        except OSError:
            emit("lock_unavailable")
            return 1
    try:
        if lock_fd is not None:
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                emit("supervisor_busy")
                return 0

        try:
            pending_recovered = apply_pending_transaction(root)
        except ValueError:
            emit("pending_transaction_invalid")
            return 1

        if args.record_snapshot:
            try:
                detail = parse_json_record(sys.stdin.read())
            except (ValueError, json.JSONDecodeError):
                emit("instance_snapshot_invalid")
                return 1
            active = [detail]
        else:
            try:
                raw_instances = subprocess.run(
                    ["vastai", "show", "instances", "--raw"],
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout
                data = json.loads(raw_instances)
            except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
                emit("vast_list_unavailable")
                return 1
            if isinstance(data, dict):
                items = list(data.values()) if "instances" not in data else data["instances"]
            elif isinstance(data, list):
                items = data
            else:
                emit("vast_list_invalid")
                return 1
            active = [
                item
                for item in items
                if isinstance(item, dict)
                and str(item.get("actual_status") or item.get("cur_state") or "unknown").lower()
                not in TERMINAL_STATES
            ]
            if len(active) > 1:
                emit("multiple_instances", active_count=len(active))
                return 2
            if not active:
                emit("no_active_instance", pending_recovered=pending_recovered)
                return 0

        try:
            active_id = str((root / ".ACTIVE_INSTANCE_ID").read_text(encoding="utf-8").strip())
        except OSError:
            emit("active_marker_missing")
            return 2
        listed_id = str(active[0].get("id") or "")
        if not active_id or active_id != listed_id:
            emit("active_marker_mismatch", listed_instance=listed_id or None)
            return 2

        warm_path = root / ".WARM_INSTANCE_META"
        warm = read_assignments(warm_path)
        if not args.record_snapshot and warm.get("INSTANCE_ID") != active_id:
            emit("warm_marker_mismatch", instance_id=active_id)
            return 2

        try:
            if not args.record_snapshot:
                detail_raw = subprocess.run(
                    ["vastai", "show", "instance", active_id, "--raw"],
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout
                detail = parse_json_record(detail_raw)
            rate = float(detail.get("dph_total") or 0)
            start_epoch = int(float(detail.get("start_date") or 0))
            now = int(time.time())
            saved_epoch = int(warm.get("WARM_SAVED_EPOCH") or 0)
            billed_path = root / f".INSTANCE_BILLED_{active_id}"
            billed_seconds = int(billed_path.read_text(encoding="utf-8").strip() or 0) if billed_path.exists() else 0
            previous_rate = float(warm.get("INSTANCE_DPH") or 0)
            if previous_rate <= 0:
                previous_rate = float(detail.get("dph_total") or 0)
            spent_path = root / ".BUDGET_SPENT_USD"
            spent = float(spent_path.read_text(encoding="utf-8").strip() or 0) if spent_path.exists() else 0.0
            config = read_assignments(root / ".env")
            cap = float(config.get("MAX_BUDGET_USD") or 0)
            transfer_path = root / f".INSTANCE_TRANSFER_BILLED_{active_id}"
            previous_transfer = (
                json.loads(transfer_path.read_text(encoding="utf-8"))
                if transfer_path.exists()
                else {}
            )
            transfer_cost, transfer_state, transfer_down_gb, transfer_up_gb = transfer_cost_delta(
                detail, previous_transfer
            )
        except (OSError, ValueError, subprocess.SubprocessError, json.JSONDecodeError):
            emit("instance_detail_unavailable", instance_id=active_id)
            return 1

        if not all(math.isfinite(value) for value in (rate, previous_rate, spent, cap, transfer_cost)) or previous_rate < 0 or spent < 0 or cap < 0:
            emit("instance_detail_invalid", instance_id=active_id)
            return 1
        if saved_epoch > now + 300:
            emit("warm_marker_timestamp_invalid", instance_id=active_id)
            return 1

        state = str(detail.get("actual_status") or detail.get("cur_state") or "unknown").lower()
        gpu_name = str(detail.get("gpu_name") or "")
        if str(detail.get("id") or active_id) != active_id or state != "running" or "3090" not in gpu_name or rate <= 0 or start_epoch <= 0:
            emit("instance_not_ready", instance_id=active_id, state=state, gpu=gpu_name or None)
            return 1

        unbilled_seconds = max(0, now - start_epoch - billed_seconds)
        delta = min(max(0, now - saved_epoch), unbilled_seconds)
        rate_correction = billed_seconds * (rate - previous_rate) / 3600 if previous_rate > 0 else 0.0
        added_cost = delta * rate / 3600
        if delta or rate_correction or transfer_cost:
            spent = round(max(0.0, spent + rate_correction + added_cost + transfer_cost), 6)
            transaction = {
                "instance_id": active_id,
                "spent_usd": spent,
                "billed_seconds": billed_seconds + delta,
                "warm_saved_epoch": now,
                "dph_total": rate,
                "transfer_billed_kb": transfer_state,
            }
            pending_path = root / ".BUDGET_RECONCILE_PENDING"
            atomic_write(pending_path, json.dumps(transaction, sort_keys=True) + "\n")
            apply_pending_transaction(root)
        status = "cap_reached" if cap > 0 and spent >= cap else "reconciled"
        reported_correction = round(rate_correction, 6)
        if reported_correction == 0:
            reported_correction = 0.0
        emit(
            status,
            instance_id=active_id,
            dph_total=round(rate, 10),
            accounted_seconds=delta,
            rate_correction_usd=reported_correction,
            transfer_added_usd=round(transfer_cost, 6),
            transfer_down_gb=round(transfer_down_gb, 6),
            transfer_up_gb=round(transfer_up_gb, 6),
            spent_usd=round(spent, 4),
            cap_usd=round(cap, 4),
            headroom_usd=round(max(0.0, cap - spent), 4) if cap > 0 else None,
        )
        return 2 if status == "cap_reached" else 0
    finally:
        if lock_fd is not None:
            os.close(lock_fd)


if __name__ == "__main__":
    raise SystemExit(main())
