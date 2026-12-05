#!/usr/bin/env python3
"""Non-regression : branches chaudes, garde Write-First vide, SCOPE_HINTS vs allowed_paths, dump erreurs formatees."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import gpu_dev_loop  # noqa: E402
import gpu_multiagent  # noqa: E402
import gpu_transactions  # noqa: E402


@unittest.skipUnless(shutil.which("git"), "git requis")
class WarmCycleBranchTests(unittest.TestCase):
    def _init_repo(self, root: Path) -> str:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.name", "t"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.email", "t@t"], cwd=root, check=True)
        (root / "src").mkdir(exist_ok=True)
        (root / "src" / "a.ts").write_text("export const v = 1;\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "c1"], cwd=root, check=True)
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True).stdout.strip()

    def test_reset_sprint_branches_clears_stale_branches_from_prior_cycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            c1 = self._init_repo(root)
            gpu_transactions.ensure_sprint_branch(root, "1")
            subprocess.run(["git", "checkout", "-q", "-b", "sprint/5"], cwd=root, check=True)
            (root / "src" / "a.ts").write_text("export const v = 2;\n", encoding="utf-8")
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "c2"], cwd=root, check=True)
            c2 = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
            self.assertNotEqual(c1, c2)

            gpu_transactions.reset_sprint_branches(root)
            new_s1 = gpu_transactions.ensure_sprint_branch(root, "1")
            s1_sha = subprocess.run(["git", "rev-parse", new_s1], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(s1_sha, c2)

    def test_has_uncommitted_changes_ignores_factory_metadata_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".factory-scripts").mkdir()
            (root / ".factory-scripts" / "m.py").write_text("x = 1\n", encoding="utf-8")
            self._init_repo(root)
            (root / ".factory-scripts" / "m.py").write_text("x = 2\n", encoding="utf-8")
            self.assertFalse(gpu_transactions.has_uncommitted_changes(root))


class WorkerGuardAndErrorDumpTests(unittest.TestCase):
    def test_dump_worker_error_parses_already_formatted_tsc_and_test_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = (
                "src/app/login.tsx(12,5): TS2322 Type 'string' is not assignable\n"
                "tests/a.test.ts :: suite a -> AssertionError: 1 !== 2\n"
            )
            path = gpu_multiagent._dump_worker_error(root, "sprint5", "frontend", "scoped_checks", out)
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(len(payload["tsc_errors"]), 1)
            self.assertEqual(payload["tsc_errors"][0]["code"], "TS2322")
            self.assertEqual(len(payload["node_test_errors"]), 1)
            self.assertEqual(payload["node_test_errors"][0]["test_file"], "tests/a.test.ts")
            self.assertEqual(payload["failing_tests"], ["suite a"])

    def test_empty_plan_rejected_before_scoped_checks_and_respects_allowed_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "frontend" / "src" / "app").mkdir(parents=True)
            (root / "frontend" / "src" / "app" / "login.tsx").write_text("export default 1;\n", encoding="utf-8")
            captured_goals: list[str] = []

            def fake_chat(**kwargs):
                for m in kwargs["messages"]:
                    if m["role"] == "user":
                        captured_goals.append(m["content"])
                return {"summary": "Rien fait"}  # ni edits ni inspection

            with (
                mock.patch.object(gpu_multiagent, "verify_sandbox_baseline", return_value=mock.Mock(ok=True)),
                mock.patch.object(gpu_multiagent, "prepare_isolated_worker_env", side_effect=lambda env, *a, **k: dict(env)),
                mock.patch.object(gpu_multiagent, "cleanup_isolated_worker_env"),
                mock.patch.object(gpu_multiagent, "chat_completion", side_effect=fake_chat),
                mock.patch.object(gpu_multiagent, "run_scoped_checks") as scoped_mock,
            ):
                res = gpu_multiagent._run_worker_task(
                    workdir=root,
                    task={
                        "worker": "frontend",
                        "scope": ["frontend"],
                        "goal": "Corriger login",
                        "allowed_paths": ["frontend/src/app/login.tsx"],
                        "qa_defect": True,
                    },
                    worker_idx=1,
                    base_env={"PATH": ""},
                    api_url="http://127.0.0.1:11434",
                    model="m",
                    style="ollama",
                    existing_tests=set(),
                    apply_fn=lambda *a, **k: (True, [], ""),
                    max_iter=2,
                )
            self.assertFalse(res["passed"])
            scoped_mock.assert_not_called()
            self.assertIn("Contrat Write-First viole", res["last_error"])
            self.assertNotIn("advanced-section.tsx", captured_goals[0])
            self.assertIn("frontend/src/app/login.tsx", captured_goals[0])

    def test_bare_path_on_line1_rejected_on_new_and_existing_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "harvester" / "src" / "core").mkdir(parents=True)
            ok, changed, note = gpu_dev_loop.apply_plan_with_rollback(
                {"edits": [{"path": "harvester/src/core/job-backoff.ts", "replace": "harvester/src/core/job-backoff.ts\nexport const x = 1;"}]},
                set(),
                target_workdir=root,
                allowed_roots=("harvester",),
            )
            self.assertFalse(ok)
            self.assertEqual(changed, [])
            self.assertIn("ligne 1 contient le chemin", note)

    def test_vitest_import_blocked_in_backend_and_harvester_tests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "harvester" / "tests").mkdir(parents=True)
            ok, changed, note = gpu_dev_loop.apply_plan_with_rollback(
                {"edits": [{"path": "harvester/tests/a.test.ts", "replace": "import { describe, it } from 'vitest';\n"}]},
                set(),
                target_workdir=root,
                allowed_roots=("harvester",),
            )
            self.assertFalse(ok)
            self.assertEqual(changed, [])
            self.assertIn("node:test", note)

    def test_vitest_import_blocked_when_worker_scope_hides_workspace_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            for scope in ("backend", "harvester"):
                ok, changed, note = gpu_dev_loop.apply_plan_with_rollback(
                    {"files": [{"path": "tests/a.test.ts", "content": "import { it } from 'vitest';\n"}]},
                    set(),
                    target_workdir=root,
                    allowed_roots=(scope,),
                    allowed_paths=("tests/**",),
                )
                self.assertFalse(ok)
                self.assertEqual(changed, [])
                self.assertIn("node:test", note)

    def test_vitest_remains_allowed_in_frontend_worker_tests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            ok, changed, note = gpu_dev_loop.apply_plan_with_rollback(
                {"files": [{"path": "tests/a.test.ts", "content": "import { it } from 'vitest';\n"}]},
                set(),
                target_workdir=root,
                allowed_roots=("frontend",),
                allowed_paths=("tests/**",),
            )
            self.assertTrue(ok, note)
            self.assertEqual(changed, ["tests/a.test.ts"])

    def test_required_export_preservation_blocks_drop_and_allows_reexport(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "harvester" / "src" / "core").mkdir(parents=True)
            (root / "harvester" / "tests").mkdir(parents=True)
            target = root / "harvester" / "src" / "core" / "webhook-delivery.ts"
            target.write_text(
                "export function retryDelayMs(n: number) { return n; }\n"
                "export function unusedHelper() { return 0; }\n",
                encoding="utf-8",
            )
            (root / "harvester" / "tests" / "cms-workers.test.ts").write_text(
                "import { retryDelayMs } from '../src/core/webhook-delivery.js';\n",
                encoding="utf-8",
            )
            # Supprimer retryDelayMs (importe par le test) -> bloque
            ok_bad, _, note_bad = gpu_dev_loop.apply_plan_with_rollback(
                {"edits": [{"path": "harvester/src/core/webhook-delivery.ts", "replace": "export function other() { return 1; }\n"}]},
                set(),
                target_workdir=root,
                allowed_roots=("harvester",),
            )
            self.assertFalse(ok_bad)
            self.assertIn("retryDelayMs", note_bad)
            # Re-exporter retryDelayMs (et supprimer unusedHelper non importe) -> autorise
            ok_good, changed_good, _ = gpu_dev_loop.apply_plan_with_rollback(
                {"edits": [{"path": "harvester/src/core/webhook-delivery.ts", "replace": "export { retryDelayMs } from './job-backoff.js';\n"}]},
                set(),
                target_workdir=root,
                allowed_roots=("harvester",),
            )
            self.assertTrue(ok_good)
            self.assertEqual(changed_good, ["harvester/src/core/webhook-delivery.ts"])


if __name__ == "__main__":
    unittest.main()
