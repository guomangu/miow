import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.check_vast_account_floor import required_credit


GUARD = ROOT / "scripts" / "check_vast_account_floor.py"
KEY_WRITER = ROOT / "scripts" / "write_vast_cli_key.py"


def _mock_vast_cli(tmp_path, credit, balance=0):
    cli = tmp_path / "vastai"
    cli.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        "print(json.dumps({'dph_total': 0.26} if 'instance' in sys.argv else {'balance': "
        + repr(balance)
        + ", 'credit': "
        + repr(credit)
        + "}))\n"
    )
    cli.chmod(0o755)
    (tmp_path / ".ACTIVE_INSTANCE_ID").write_text("mock-instance\n")
    return cli


class AccountGuardTests(unittest.TestCase):
    def test_required_credit_includes_floor_transfer_reserve_and_runtime_buffer(self):
        self.assertAlmostEqual(required_credit(10, 0.6, 0.25, 2), 10.608333333333333)

    def test_guard_allows_credit_above_reserved_floor(self):
        cli = _mock_vast_cli(self.tmp_path, 10.7, balance=0)
        env = {**os.environ, "PATH": f"{self.tmp_path}:{os.environ['PATH']}"}
        result = subprocess.run(
            [sys.executable, str(GUARD), "--min-balance", "10", "--reserve", "0.6", "--hourly-rate", "0.25", "--minutes", "2", "--workdir", str(self.tmp_path)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("allowed", result.stdout)
        self.assertNotIn(str(cli), result.stdout)

    def test_guard_uses_credit_when_raw_balance_is_zero(self):
        _mock_vast_cli(self.tmp_path, credit=10.7, balance=0)
        env = {**os.environ, "PATH": f"{self.tmp_path}:{os.environ['PATH']}"}
        result = subprocess.run(
            [sys.executable, str(GUARD), "--min-balance", "10", "--reserve", "0.6", "--hourly-rate", "0.25", "--minutes", "2", "--workdir", str(self.tmp_path)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("credit=10.700000", result.stdout)

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_guard_stops_before_credit_floor_or_reserve_is_breached(self):
        _mock_vast_cli(self.tmp_path, 10.6)
        env = {**os.environ, "PATH": f"{self.tmp_path}:{os.environ['PATH']}"}
        result = subprocess.run(
            [sys.executable, str(GUARD), "--min-balance", "10", "--reserve", "0.6", "--hourly-rate", "0.25", "--minutes", "2", "--workdir", str(self.tmp_path)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("stopping", result.stderr)

    def test_guard_fails_closed_when_vast_credit_is_unavailable(self):
        env = {**os.environ, "PATH": str(self.tmp_path)}
        result = subprocess.run(
            [sys.executable, str(GUARD), "--min-balance", "10", "--reserve", "0.6", "--hourly-rate", "0.25", "--minutes", "2", "--workdir", str(self.tmp_path)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("credit unavailable", result.stderr)

    def test_guard_rejects_non_finite_budget_inputs(self):
        result = subprocess.run(
            [sys.executable, str(GUARD), "--min-balance", "10", "--reserve", "0.6", "--hourly-rate", "nan", "--minutes", "2", "--workdir", str(self.tmp_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid guard configuration", result.stderr)

    def test_cli_key_writer_stores_key_with_restrictive_mode_without_output(self):
        env = {**os.environ, "HOME": str(self.tmp_path), "VAST_API_KEY": "unit-test-key"}
        result = subprocess.run(
            [sys.executable, str(KEY_WRITER)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        key_file = self.tmp_path / ".config" / "vastai" / "vast_api_key"
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")
        self.assertEqual(key_file.read_text().strip(), "unit-test-key")
        self.assertEqual(key_file.stat().st_mode & 0o777, 0o600)
