from __future__ import annotations

import fcntl
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "reconcile_vast_budget.py"


class VastBudgetReconciliationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        bindir = self.root / "bin"
        bindir.mkdir()
        self.vastai_called = self.root / "vastai-called"
        vastai = bindir / "vastai"
        vastai.write_text(
            "#!/bin/sh\n"
            "printf called >> \"$VASTAI_CALLED\"\n"
            "if [ \"$1\" = show ] && [ \"$2\" = instances ]; then printf '%s\\n' \"$MOCK_INSTANCES\"; exit 0; fi\n"
            "if [ \"$1\" = show ] && [ \"$2\" = instance ]; then printf '%s\\n' \"$MOCK_INSTANCE\"; exit 0; fi\n"
            "exit 2\n",
            encoding="utf-8",
        )
        vastai.chmod(0o755)
        self.env = dict(
            os.environ,
            PATH=f"{bindir}:{os.environ.get('PATH', '')}",
            VASTAI_CALLED=str(self.vastai_called),
            MOCK_INSTANCES=json.dumps([{"id": "instance-1", "actual_status": "running"}]),
            MOCK_INSTANCE=json.dumps(
                {
                    "id": "instance-1",
                    "actual_status": "running",
                    "gpu_name": "RTX 3090",
                    "dph_total": 0.2566666666666667,
                    "start_date": int(time.time()) - 665,
                    "inet_down_billed": 0,
                    "inet_up_billed": 0,
                    "inet_down_cost": 0.04,
                    "inet_up_cost": 0.08,
                }
            ),
        )
        (self.root / ".env").write_text("MAX_BUDGET_USD=7.66\n", encoding="utf-8")
        (self.root / ".ACTIVE_INSTANCE_ID").write_text("instance-1\n", encoding="utf-8")
        (self.root / ".WARM_INSTANCE_META").write_text(
            "INSTANCE_ID=instance-1\nINSTANCE_DPH=0.2413888889\n"
            f"WARM_SAVED_EPOCH={int(time.time()) - 65}\n",
            encoding="utf-8",
        )
        (self.root / ".INSTANCE_BILLED_instance-1").write_text("600\n", encoding="utf-8")
        (self.root / ".BUDGET_SPENT_USD").write_text("4.5000\n", encoding="utf-8")
        self.lock_path = self.root / ".supervisor.lock"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_reconciler(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["python3", str(SCRIPT), "--workdir", str(self.root), "--lock-file", str(self.lock_path)],
            env=self.env,
            capture_output=True,
            text=True,
        )

    def test_reconciles_real_rate_elapsed_time_and_warm_marker_atomically(self) -> None:
        result = self.run_reconciler()
        self.assertEqual(result.returncode, 0, result.stderr)
        record = json.loads(result.stdout)
        self.assertEqual(record["status"], "reconciled")
        self.assertEqual(record["dph_total"], 0.2566666667)
        self.assertGreater(record["accounted_seconds"], 0)
        self.assertGreater(record["rate_correction_usd"], 0)
        self.assertGreater(float((self.root / ".BUDGET_SPENT_USD").read_text()), 4.5)
        self.assertEqual((self.root / ".INSTANCE_BILLED_instance-1").read_text().strip(), str(600 + record["accounted_seconds"]))
        marker = dict(line.split("=", 1) for line in (self.root / ".WARM_INSTANCE_META").read_text().splitlines())
        self.assertEqual(marker["INSTANCE_DPH"], "0.2566666666666667")
        self.assertGreaterEqual(int(marker["WARM_SAVED_EPOCH"]), int(time.time()) - 1)

    def test_multiple_active_instances_fail_closed_without_changing_ledger(self) -> None:
        before = (self.root / ".BUDGET_SPENT_USD").read_text()
        self.env["MOCK_INSTANCES"] = json.dumps(
            [
                {"id": "instance-1", "actual_status": "running"},
                {"id": "instance-2", "actual_status": "loading"},
            ]
        )
        result = self.run_reconciler()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "multiple_instances")
        self.assertEqual((self.root / ".BUDGET_SPENT_USD").read_text(), before)

    def test_supervisor_lock_prevents_concurrent_ledger_update(self) -> None:
        fd = os.open(self.lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            before = (self.root / ".BUDGET_SPENT_USD").read_text()
            result = self.run_reconciler()
        finally:
            os.close(fd)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "supervisor_busy")
        self.assertEqual((self.root / ".BUDGET_SPENT_USD").read_text(), before)
        self.assertFalse(self.vastai_called.exists())

    def test_pending_transaction_recovers_after_interrupted_multi_file_commit(self) -> None:
        now = int(time.time())
        pending = {
            "instance_id": "instance-1",
            "spent_usd": 4.51,
            "billed_seconds": 665,
            "warm_saved_epoch": now,
            "dph_total": 0.2566666667,
        }
        (self.root / ".BUDGET_RECONCILE_PENDING").write_text(json.dumps(pending), encoding="utf-8")
        self.env["MOCK_INSTANCES"] = "[]"

        recovered = self.run_reconciler()
        self.assertEqual(recovered.returncode, 0, recovered.stderr)
        self.assertTrue(json.loads(recovered.stdout)["pending_recovered"])
        self.assertEqual((self.root / ".BUDGET_SPENT_USD").read_text().strip(), "4.5100")
        self.assertEqual((self.root / ".INSTANCE_BILLED_instance-1").read_text().strip(), "665")
        self.assertFalse((self.root / ".BUDGET_RECONCILE_PENDING").exists())

        repeated = self.run_reconciler()
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertEqual((self.root / ".BUDGET_SPENT_USD").read_text().strip(), "4.5100")

    def test_reconciler_reports_budget_cap_after_recording_real_usage(self) -> None:
        (self.root / ".env").write_text("MAX_BUDGET_USD=4.5001\n", encoding="utf-8")
        result = self.run_reconciler()
        self.assertEqual(result.returncode, 2)
        record = json.loads(result.stdout)
        self.assertEqual(record["status"], "cap_reached")
        self.assertGreaterEqual(record["spent_usd"], record["cap_usd"])

    def test_transfer_usage_is_reconciled_incrementally_with_the_budget(self) -> None:
        detail = json.loads(self.env["MOCK_INSTANCE"])
        detail["inet_down_billed"] = 3_000_000
        detail["inet_up_billed"] = 1_500_000
        self.env["MOCK_INSTANCE"] = json.dumps(detail)
        (self.root / ".INSTANCE_TRANSFER_BILLED_instance-1").write_text(
            json.dumps({"down_billed_kb": 500_000, "up_billed_kb": 500_000}),
            encoding="utf-8",
        )

        result = self.run_reconciler()

        self.assertEqual(result.returncode, 0, result.stderr)
        record = json.loads(result.stdout)
        self.assertEqual(record["transfer_down_gb"], 2.5)
        self.assertEqual(record["transfer_up_gb"], 1.0)
        self.assertEqual(record["transfer_added_usd"], 0.18)
        saved = json.loads((self.root / ".INSTANCE_TRANSFER_BILLED_instance-1").read_text())
        self.assertEqual(saved, {"down_billed_kb": 3_000_000.0, "up_billed_kb": 1_500_000.0})
        self.assertGreater(float((self.root / ".BUDGET_SPENT_USD").read_text()), 4.68)

    def test_missing_transfer_counters_fail_closed_without_changing_ledger(self) -> None:
        detail = json.loads(self.env["MOCK_INSTANCE"])
        detail.pop("inet_down_billed")
        self.env["MOCK_INSTANCE"] = json.dumps(detail)
        before_budget = (self.root / ".BUDGET_SPENT_USD").read_text()
        before_billed = (self.root / ".INSTANCE_BILLED_instance-1").read_text()

        result = self.run_reconciler()

        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["status"], "instance_detail_unavailable")
        self.assertEqual((self.root / ".BUDGET_SPENT_USD").read_text(), before_budget)
        self.assertEqual((self.root / ".INSTANCE_BILLED_instance-1").read_text(), before_billed)
        self.assertFalse((self.root / ".BUDGET_RECONCILE_PENDING").exists())

    def test_non_finite_live_rate_fails_closed_without_changing_ledger(self) -> None:
        detail = json.loads(self.env["MOCK_INSTANCE"])
        detail["dph_total"] = float("nan")
        self.env["MOCK_INSTANCE"] = json.dumps(detail)
        before_budget = (self.root / ".BUDGET_SPENT_USD").read_text()
        before_billed = (self.root / ".INSTANCE_BILLED_instance-1").read_text()
        result = self.run_reconciler()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["status"], "instance_detail_invalid")
        self.assertEqual((self.root / ".BUDGET_SPENT_USD").read_text(), before_budget)
        self.assertEqual((self.root / ".INSTANCE_BILLED_instance-1").read_text(), before_billed)

    def test_non_finite_pending_cost_is_not_applied(self) -> None:
        pending = {
            "instance_id": "instance-1",
            "spent_usd": float("nan"),
            "billed_seconds": 665,
            "warm_saved_epoch": int(time.time()),
            "dph_total": 0.2566666667,
        }
        (self.root / ".BUDGET_RECONCILE_PENDING").write_text(json.dumps(pending), encoding="utf-8")
        before = (self.root / ".BUDGET_SPENT_USD").read_text()
        result = self.run_reconciler()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["status"], "pending_transaction_invalid")
        self.assertEqual((self.root / ".BUDGET_SPENT_USD").read_text(), before)
        self.assertTrue((self.root / ".BUDGET_RECONCILE_PENDING").exists())

    def test_future_warm_timestamp_fails_closed(self) -> None:
        marker = self.root / ".WARM_INSTANCE_META"
        marker.write_text(
            "\n".join(
                f"WARM_SAVED_EPOCH={int(time.time()) + 3600}" if line.startswith("WARM_SAVED_EPOCH=") else line
                for line in marker.read_text().splitlines()
            )
            + "\n",
            encoding="utf-8",
        )
        before_budget = (self.root / ".BUDGET_SPENT_USD").read_text()
        result = self.run_reconciler()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["status"], "warm_marker_timestamp_invalid")
        self.assertEqual((self.root / ".BUDGET_SPENT_USD").read_text(), before_budget)


if __name__ == "__main__":
    unittest.main(verbosity=2)
