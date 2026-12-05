import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SUPERVISOR = ROOT / "scripts" / "vast_supervisor.sh"


def _is_infrastructure_failure(tmp_path, stage=None):
    failure_file = tmp_path / "vast_failure.log"
    if stage is not None:
        failure_file.write_text(f"timestamp=now stage={stage} reason=test\n")
    command = (
        "SUPERVISOR_LIBRARY_ONLY=1; "
        f"source {str(SUPERVISOR)!r}; "
        f"VAST_FAILURE_FILE={str(failure_file)!r}; "
        "is_infrastructure_failure"
    )
    return subprocess.run(["bash", "-c", command], check=False).returncode == 0


class AutonomousRetryPolicyTests(unittest.TestCase):
    def setUp(self):
        import tempfile

        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_counts_real_infrastructure_failures(self):
        self.assertTrue(_is_infrastructure_failure(self.tmp_path, "ssh"))
        self.assertTrue(_is_infrastructure_failure(self.tmp_path, "account_budget"))
        self.assertTrue(_is_infrastructure_failure(self.tmp_path, "pull_back"))

    def test_does_not_count_worker_or_qa_failures_as_infrastructure(self):
        self.assertFalse(_is_infrastructure_failure(self.tmp_path, "worker"))
        self.assertFalse(_is_infrastructure_failure(self.tmp_path, "qa"))
        self.assertFalse(_is_infrastructure_failure(self.tmp_path))
