from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SUPERVISOR = ROOT / "scripts" / "vast_supervisor.sh"


def _run_pinned_warm_check(tmp_path: Path, *, preflight_status: int, active_marker: bool = True) -> subprocess.CompletedProcess[str]:
    (tmp_path / "logs" / "history").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".PINNED_INSTANCE_ID").write_text("pin-test-1\n", encoding="utf-8")
    if active_marker:
        (tmp_path / ".ACTIVE_INSTANCE_ID").write_text("pin-test-1\n", encoding="utf-8")
    (tmp_path / ".WARM_INSTANCE_META").write_text(
        "INSTANCE_ID=pin-test-1\nOFFER_ID=offer-test\nSSH_HOST=root@example.invalid\n"
        "SSH_PORT=2222\nGPU_PORT=2222\nINSTANCE_DPH=0.25\nWARM_CYCLE_USED=3\n",
        encoding="utf-8",
    )
    command = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR={str(tmp_path)!r} GPU_PIN_INSTANCE=true
source {str(SUPERVISOR)!r}
instance_is_active() {{ return 0; }}
ssh_cmd() {{ return 0; }}
refresh_instance_rate() {{ return 0; }}
preflight_remote_instance() {{ return {preflight_status}; }}
pick_offer() {{ echo OFFER_SELECTION_CALLED; return 0; }}
destroy_instance() {{ echo DESTROY_CALLED; return 0; }}
if ensure_warm_instance; then echo SAME_INSTANCE_READY; else echo SAME_INSTANCE_RETRY; fi
printf 'active=%s\\n' "$(cat "$ACTIVE_INST_FILE")"'''
    return subprocess.run(
        ["bash", "-c", command],
        env=dict(os.environ),
        capture_output=True,
        text=True,
        check=False,
    )


def _run_initial_pinned_failure(tmp_path: Path, *, failure: str) -> subprocess.CompletedProcess[str]:
    (tmp_path / "logs" / "history").mkdir(parents=True, exist_ok=True)
    command = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR={str(tmp_path)!r} GPU_PIN_INSTANCE=true
source {str(SUPERVISOR)!r}
pick_offer() {{ echo picked >>"$FACTORY_DIR/pick-count"; OFFER_ID=offer-test; return 0; }}
create_instance() {{
  INSTANCE_ID=pin-test-2 OFFER_ID=offer-test SSH_HOST=root@example.invalid SSH_PORT=2222 GPU_PORT=2222 INSTANCE_DPH=0.25
  printf '%s\\n' "$INSTANCE_ID" >"$ACTIVE_INST_FILE"
  printf '%s\\n' "$INSTANCE_ID" >"$PINNED_INST_FILE"
  return 0
}}
wait_for_ssh() {{ return {'1' if failure == 'ssh' else '0'}; }}
ssh_cmd() {{ return 0; }}
preflight_remote_instance() {{ return {'1' if failure == 'preflight' else '0'}; }}
refresh_instance_rate() {{ return 0; }}
destroy_instance() {{ [ -z "${{INSTANCE_ID:-}}" ] || echo DESTROY_CALLED; return 0; }}
if ensure_warm_instance; then echo INITIAL_INSTANCE_READY; else echo INITIAL_INSTANCE_RETRY; fi
printf 'pick_count=%s\\n' "$(wc -l <"$FACTORY_DIR/pick-count")"
printf 'pin=%s\\n' "$(cat "$PINNED_INST_FILE")"'''
    return subprocess.run(
        ["bash", "-c", command],
        env=dict(os.environ),
        capture_output=True,
        text=True,
        check=False,
    )


class PinnedInstanceTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_preflight_failure_never_destroys_or_selects_another_offer(self):
        result = _run_pinned_warm_check(self.tmp_path, preflight_status=1)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SAME_INSTANCE_RETRY", result.stdout)
        self.assertNotIn("DESTROY_CALLED", result.stdout)
        self.assertNotIn("OFFER_SELECTION_CALLED", result.stdout)
        self.assertIn("active=pin-test-1", result.stdout)

    def test_missing_active_marker_is_restored_and_same_instance_reused(self):
        result = _run_pinned_warm_check(self.tmp_path, preflight_status=0, active_marker=False)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SAME_INSTANCE_READY", result.stdout)
        self.assertNotIn("DESTROY_CALLED", result.stdout)
        self.assertNotIn("OFFER_SELECTION_CALLED", result.stdout)
        self.assertIn("active=pin-test-1", result.stdout)

    def test_initial_preflight_failure_keeps_the_first_instance(self):
        result = _run_initial_pinned_failure(self.tmp_path, failure="preflight")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("INITIAL_INSTANCE_RETRY", result.stdout)
        self.assertIn("pick_count=1", result.stdout)
        self.assertNotIn("DESTROY_CALLED", result.stdout)
        self.assertIn("pin=pin-test-2", result.stdout)

    def test_initial_ssh_failure_does_not_select_another_instance(self):
        result = _run_initial_pinned_failure(self.tmp_path, failure="ssh")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("INITIAL_INSTANCE_RETRY", result.stdout)
        self.assertIn("pick_count=1", result.stdout)
        self.assertNotIn("DESTROY_CALLED", result.stdout)
        self.assertIn("pin=pin-test-2", result.stdout)
