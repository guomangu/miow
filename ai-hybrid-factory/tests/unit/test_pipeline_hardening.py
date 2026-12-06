#!/usr/bin/env python3
"""Tests des garanties P0-P2 : structured outputs, sandbox hermétique, merge Git incremental et QA."""

from __future__ import annotations

import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

FACTORY_DIR = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = FACTORY_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import env_loader  # noqa: E402
import gpu_context  # noqa: E402
import gpu_dev_loop  # noqa: E402
import gpu_multiagent  # noqa: E402
import gpu_planner  # noqa: E402
import gpu_runners  # noqa: E402
import gpu_transactions  # noqa: E402
import visual_qa_probe  # noqa: E402


class _SchemaCaptureServer(http.server.BaseHTTPRequestHandler):
    payloads: list[dict] = []

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        type(self).payloads.append({"path": self.path, "payload": payload})
        content = json.dumps(
            {
                "summary": "Creation du fichier de test",
                "edits": [
                    {
                        "path": "backend/src/generated.ts",
                        "mode": "create_file",
                        "content": "export const ok = true\n",
                    }
                ],
                "deletes": [],
            }
        )
        if self.path.endswith("/v1/chat/completions"):
            reply = {
                "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 20},
            }
        else:
            reply = {"message": {"content": content}, "done_reason": "stop"}
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(reply).encode("utf-8"))

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class StructuredOutputTests(unittest.TestCase):
    def test_extract_json_repairs_python_apostrophe_escape_only(self) -> None:
        raw = r'''{"summary":"contrainte d\'exécution","edits":[{"path":"backend/a.ts","content":"line\\\\'"}],"deletes":[]}'''
        parsed = gpu_context.extract_json_payload(raw)
        self.assertEqual(parsed["summary"], "contrainte d'exécution")
        self.assertEqual(parsed["edits"][0]["content"], "line\\\\'")

    def test_plan_schema_rejects_malformed_payloads(self) -> None:
        malformed = [
            {"edit": {"path": "backend/a.ts", "content": "x"}},
            {"summary": "Assez long", "edits": {"path": "backend/a.ts"}},
            {"summary": "Assez long", "edits": [{"path": "backend/a.ts"}]},
            {"summary": "Assez long", "edits": [{"file": "backend/a.ts", "content": "x"}], "deletes": []},
        ]
        for payload in malformed:
            ok, err = gpu_context.validate_worker_plan(payload, write_required=False)
            self.assertFalse(ok, payload)
            self.assertTrue(err)

        ok, _ = gpu_context.validate_worker_plan(
            {
                "summary": "Creation du composant",
                "edits": [{"path": "frontend/src/x.tsx", "mode": "create_file", "content": "export const x = 1\n"}],
                "deletes": [],
            },
            write_required=True,
        )
        self.assertTrue(ok)

    def test_engine_receives_strict_json_schema_for_ollama_and_openai(self) -> None:
        _SchemaCaptureServer.payloads = []
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _SchemaCaptureServer)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{port}"
            plan = gpu_context.chat_completion(
                base,
                "qwen3-coder:30b",
                [{"role": "system", "content": "system"}, {"role": "user", "content": "task"}],
                style="ollama",
                schema=gpu_context.WORKER_PLAN_JSON_SCHEMA,
                write_required=True,
                validate_plan=True,
            )
            self.assertIsNotNone(plan)
            ollama_payload = _SchemaCaptureServer.payloads[-1]["payload"]
            self.assertIsInstance(ollama_payload["format"], dict)
            self.assertEqual(ollama_payload["format"]["required"], ["summary", "edits", "deletes"])

            plan2 = gpu_context.chat_completion(
                base,
                "qwen3-coder:30b",
                [{"role": "system", "content": "system"}, {"role": "user", "content": "task"}],
                style="openai",
                schema=gpu_context.WORKER_PLAN_JSON_SCHEMA,
                write_required=True,
                validate_plan=True,
            )
            self.assertIsNotNone(plan2)
            oa_payload = _SchemaCaptureServer.payloads[-1]["payload"]
            self.assertEqual(oa_payload["response_format"]["type"], "json_schema")
            self.assertTrue(oa_payload["response_format"]["json_schema"]["strict"])
        finally:
            server.shutdown()
            server.server_close()

    def test_bad_json_dump_contains_machine_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = gpu_context.dump_bad_json(
                root,
                '{"edit": {}}',
                sprint_id="sprint1",
                worker_name="frontend",
                model="qwen",
                finish_reason="length",
                token_count=42,
                validation_error="edits doit etre un tableau",
            )
            text = path.read_text(encoding="utf-8")
            self.assertIn("sprint1_frontend", path.name)
            self.assertIn('"finish_reason": "length"', text)
            self.assertIn('"validation_error": "edits doit etre un tableau"', text)
            self.assertIn('"token_count": 42', text)


class GpuDeadlineBudgetTests(unittest.TestCase):
    def test_worker_timeout_uses_runtime_values_over_target_dotenv(self) -> None:
        configured, effective, margin, worker = gpu_dev_loop._gpu_soft_budget_seconds(
            {"CYCLE_TIMEOUT_GPU": "26m", "CYCLE_DURATION_MIN": "30", "GPU_DEADLINE_MARGIN_SEC": "300"},
            {"CYCLE_TIMEOUT_GPU": "16m", "CYCLE_DURATION_MIN": "20", "GPU_DEADLINE_MARGIN_SEC": "90"},
            now_epoch=1_000,
        )
        self.assertEqual((configured, effective, margin, worker), (960, 960, 90, 870))

    def test_absolute_cycle_deadline_caps_worker_budget_after_setup(self) -> None:
        configured, effective, margin, worker = gpu_dev_loop._gpu_soft_budget_seconds(
            {"CYCLE_TIMEOUT_GPU": "26m", "CYCLE_DURATION_MIN": "30"},
            {
                "CYCLE_TIMEOUT_GPU": "16m",
                "CYCLE_DURATION_MIN": "20",
                "GPU_DEADLINE_MARGIN_SEC": "90",
                "GPU_TASK_WALL_DEADLINE_EPOCH": "1500",
            },
            now_epoch=1_000,
        )
        self.assertEqual((configured, effective, margin, worker), (960, 500, 90, 410))


class SandboxHardeningTests(unittest.TestCase):
    def test_deterministic_path_and_isolated_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "node_modules" / ".bin"
            bin_dir.mkdir(parents=True)
            env = gpu_runners.prepare_isolated_worker_env({"PATH": ""}, "frontend", 2, sandbox_root=root)
            self.assertIn(str(bin_dir), env["PATH"])
            self.assertIn(str(Path("/usr/bin")), env["PATH"])

    def test_baseline_gate_skips_without_deps_and_runs_with_fake_binaries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "backend").mkdir()
            (root / "backend" / "tsconfig.json").write_text("{}", encoding="utf-8")
            skipped = gpu_runners.verify_sandbox_baseline(root, "backend")
            self.assertTrue(skipped.ok)
            self.assertTrue(skipped.skipped)

            bin_dir = root / "node_modules" / ".bin"
            bin_dir.mkdir(parents=True)
            for name in ("node", "npm", "tsc", "vitest", "tsx"):
                p = bin_dir / name
                p.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
                p.chmod(0o755)
            env = gpu_runners.prepare_isolated_worker_env({}, "backend", 1, sandbox_root=root)
            result = gpu_runners.verify_sandbox_baseline(root, "backend", env)
            self.assertTrue(result.ok, result.output)

    def test_tsc_and_vitest_parsers_are_structured(self) -> None:
        tsc = "backend/src/a.ts(12,5): error TS2322: Type 'string' is not assignable to type 'number'.\n"
        errors = gpu_runners.parse_tsc_errors(tsc)
        self.assertEqual(errors[0]["file"], "backend/src/a.ts")
        self.assertEqual(errors[0]["line"], 12)
        self.assertEqual(errors[0]["code"], "TS2322")

        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "vitest-report.json"
            report.write_text(
                json.dumps(
                    {
                        "testResults": [
                            {
                                "name": "frontend/tests/a.test.ts",
                                "fullName": "composant > rend le titre",
                                "status": "failed",
                                "failureMessages": ["Expected 1 element\\n at a.test.ts:10"],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            vitest = gpu_runners.parse_vitest_json(report)
            self.assertEqual(vitest[0]["test_file"], "frontend/tests/a.test.ts")
            self.assertIn("Expected 1 element", vitest[0]["message"])

    def test_protected_paths_are_locked_and_unlocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            schema = root / "harvester" / "src" / "db" / "schema.ts"
            schema.parent.mkdir(parents=True)
            schema.write_text("export const cmsDocuments = 1\n", encoding="utf-8")
            lockfile = root / "package-lock.json"
            lockfile.write_text("{}", encoding="utf-8")
            locked = gpu_runners.lock_protected_paths(root)
            self.assertFalse(schema.stat().st_mode & 0o222)
            self.assertFalse(lockfile.stat().st_mode & 0o222)
            gpu_runners.unlock_protected_paths(locked)
            self.assertTrue(schema.stat().st_mode & 0o200)

    def test_allowed_paths_and_protected_paths(self) -> None:
        ok, _ = gpu_dev_loop._is_safe_target("backend/src/app.ts", set(), allowed_paths=["backend/**"])
        self.assertTrue(ok)
        ok, reason = gpu_dev_loop._is_safe_target("frontend/src/app.tsx", set(), allowed_paths=["backend/**"])
        self.assertFalse(ok)
        self.assertIn("allowed_paths", reason)
        self.assertFalse(gpu_dev_loop._is_safe_target("package-lock.json", set())[0])
        self.assertFalse(gpu_dev_loop._is_safe_target("harvester/src/db/schema.ts", set())[0])
        self.assertTrue(
            gpu_dev_loop._is_safe_target(
                "backend/src/db/schema.ts", set(), allowed_paths=["backend/**"], allow_protected=True
            )[0]
        )

    def test_worker_baseline_failure_blocks_llm_call(self) -> None:
        _SchemaCaptureServer.payloads = []
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _SchemaCaptureServer)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                workdir = Path(tmp)
                (workdir / "backend" / "src").mkdir(parents=True)
                (workdir / "backend" / "tsconfig.json").write_text("{}", encoding="utf-8")
                (workdir / "docs").mkdir()
                (workdir / "tests" / "unit").mkdir(parents=True)
                (workdir / "package.json").write_text('{"name":"tmp"}', encoding="utf-8")
                bin_dir = workdir / "node_modules" / ".bin"
                bin_dir.mkdir(parents=True)
                for name in ("node", "tsc", "vitest", "tsx"):
                    p = bin_dir / name
                    p.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
                    p.chmod(0o755)
                bad_npm = bin_dir / "npm"
                bad_npm.write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8")
                bad_npm.chmod(0o755)

                result = gpu_multiagent._run_worker_task(
                    workdir,
                    {"worker": "backend", "scope": ["backend"], "goal": "Corriger backend"},
                    1,
                    {},
                    f"http://127.0.0.1:{port}",
                    "qwen3-coder:30b",
                    "ollama",
                    set(),
                    gpu_dev_loop.apply_plan_with_rollback,
                    max_iter=1,
                )
                self.assertEqual(result["status"], "INFRA_ERROR")
                self.assertEqual(result["llm_calls"], 0)
                self.assertEqual(_SchemaCaptureServer.payloads, [])
        finally:
            server.shutdown()
            server.server_close()

    def test_worker_baseline_runs_existing_tests_before_llm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backend = root / "backend"
            (backend / "tests").mkdir(parents=True)
            (backend / "tsconfig.json").write_text("{}", encoding="utf-8")
            (backend / "package.json").write_text('{"scripts":{"test":"tsx --test"}}', encoding="utf-8")
            bin_dir = root / "node_modules" / ".bin"
            bin_dir.mkdir(parents=True)
            for name in ("node", "tsc", "tsx"):
                path = bin_dir / name
                path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                path.chmod(0o755)
            npm = bin_dir / "npm"
            npm.write_text(
                "#!/bin/sh\ncase \" $* \" in *' tsc '*) exit 0;; *) echo 'test baseline failure'; exit 1;; esac\n",
                encoding="utf-8",
            )
            npm.chmod(0o755)
            env = {"PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"}
            result = gpu_runners.verify_sandbox_baseline(root, "backend", env)
            self.assertFalse(result.ok)
            self.assertEqual(result.reason, "tests baseline en echec")
            self.assertIn("test baseline failure", result.output)

    def test_whitespace_only_edit_is_not_effective(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "src"
            root.mkdir()
            (root / "a.ts").write_text("export const a = 1\n", encoding="utf-8")
            sandbox = Path(tmp) / "sandbox"
            sandbox.mkdir()
            (sandbox / "a.ts").write_text("export const a = 1   \n\n", encoding="utf-8")
            self.assertEqual(gpu_multiagent._effective_changes(sandbox, root, ["a.ts"]), [])
            (sandbox / "a.ts").write_text("export const a = 2\n", encoding="utf-8")
            self.assertEqual(gpu_multiagent._effective_changes(sandbox, root, ["a.ts"]), ["a.ts"])

    def test_shadow_sandbox_links_all_workspace_node_modules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            (root / "backend" / "src" / "db").mkdir(parents=True)
            (root / "harvester" / "src" / "db").mkdir(parents=True)
            (root / "backend" / "src" / "db" / "schema.ts").write_text("export const cmsDocuments = {}\n", encoding="utf-8")
            (root / "harvester" / "src" / "db" / "schema.ts").write_text(
                "export * from '../../shared-db/schema.js'\n", encoding="utf-8"
            )
            for ws in ("backend", "harvester"):
                (root / ws / "node_modules").mkdir(parents=True)
            (root / "backend" / "package.json").write_text('{"type": "module"}', encoding="utf-8")
            (root / "package.json").write_text('{"workspaces": ["backend", "harvester"]}', encoding="utf-8")
            sandbox = Path(tmp) / "sandbox"
            gpu_multiagent._create_shadow_sandbox(root, sandbox, ("harvester",))
            # Le schema partage vit dans backend/src/db : ses deps doivent etre resolubles.
            self.assertTrue((sandbox / "backend" / "node_modules").is_symlink())
            self.assertTrue((sandbox / "harvester" / "node_modules").is_symlink())
            self.assertTrue((sandbox / "harvester" / "shared-db").is_symlink())
            # Sans package.json backend, tsx traite le schema en CommonJS (exports vides).
            self.assertEqual(
                json.loads((sandbox / "backend" / "package.json").read_text(encoding="utf-8")).get("type"),
                "module",
            )

    def test_shared_db_exports_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            schema = root / "harvester" / "src" / "db" / "schema.ts"
            schema.parent.mkdir(parents=True)
            schema.write_text("export const cmsDocuments = {}\n", encoding="utf-8")
            self.assertTrue(gpu_runners.verify_shared_db_exports(root, ["cmsDocuments"])[0])
            schema.write_text("export const other = {}\n", encoding="utf-8")
            ok, msg = gpu_runners.verify_shared_db_exports(root, ["cmsDocuments"])
            self.assertFalse(ok)
            self.assertIn("cmsDocuments", msg)

    def test_shared_db_exports_follow_reexport_barrels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            schema = root / "harvester" / "src" / "db" / "schema.ts"
            schema.parent.mkdir(parents=True)
            schema.write_text("export * from '../../shared-db/schema.js'\n", encoding="utf-8")
            (root / "harvester" / "shared-db").mkdir(parents=True)
            (root / "harvester" / "shared-db" / "schema.ts").write_text(
                "export const cmsDocuments = {}\nexport const cmsMedia = {}\n", encoding="utf-8"
            )
            self.assertTrue(gpu_runners.verify_shared_db_exports(root, ["cmsDocuments", "cmsMedia"])[0])
            ok, msg = gpu_runners.verify_shared_db_exports(root, ["cmsDocuments", "absent"])
            self.assertFalse(ok)
            self.assertIn("absent", msg)


class GitIncrementalTransactionTests(unittest.TestCase):
    def _git_repo(self, root: Path) -> None:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True)
        (root / "backend" / "src").mkdir(parents=True)
        (root / "harvester" / "src").mkdir(parents=True)
        (root / "backend" / "src" / "base.ts").write_text("export const base = 1\n", encoding="utf-8")
        (root / "harvester" / "src" / "base.ts").write_text("export const base = 1\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=root, check=True)

    def test_backend_reverted_while_harvester_stays_merged(self) -> None:
        old = os.environ.get("GPU_GIT_WORKTREES")
        os.environ["GPU_GIT_WORKTREES"] = "auto"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "repo"
                root.mkdir()
                self._git_repo(root)
                logs = Path(tmp) / "logs"
                results = [
                    {
                        "worker": "backend",
                        "passed": True,
                        "staged_files": {"backend/src/broken.ts": "export const broken = \n"},
                    },
                    {
                        "worker": "harvester",
                        "passed": True,
                        "staged_files": {"harvester/src/job-backoff.ts": "export const backoff = 1\n"},
                    },
                ]

                def validate() -> tuple[bool, str]:
                    if (root / "backend" / "src" / "broken.ts").exists():
                        return False, "backend/src/broken.ts(1,1): error TS1005: ';' expected"
                    return True, "OK"

                result = gpu_transactions.merge_worker_outputs_incremental(
                    root, "1", results, validate, log_dir=logs, summary="cycle test"
                )
                self.assertEqual(result["merged_workers"], ["harvester"])
                self.assertEqual(result["failed_workers"], ["backend"])
                self.assertFalse((root / "backend" / "src" / "broken.ts").exists())
                self.assertTrue((root / "harvester" / "src" / "job-backoff.ts").exists())
                self.assertTrue((logs / "global_fail_1_backend.json").exists())
                artifacts = root / ".factory_artifacts" / "verified"
                self.assertTrue(list(artifacts.glob("*_1_harvester.patch")))
                self.assertTrue(list(artifacts.glob("*_1_backend_worktree.patch")))
                tags = subprocess.run(
                    ["git", "-C", str(root), "tag", "--list", "verified/1/harvester"],
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout
                self.assertIn("verified/1/harvester", tags)
        finally:
            if old is None:
                os.environ.pop("GPU_GIT_WORKTREES", None)
            else:
                os.environ["GPU_GIT_WORKTREES"] = old

    def test_worktree_links_every_workspace_node_modules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            self._git_repo(root)
            for ws in ("backend", "harvester"):
                (root / ws / "node_modules").mkdir(parents=True, exist_ok=True)
            gpu_transactions.ensure_sprint_branch(root, "8")
            wt = gpu_transactions.create_worker_worktree(root, "8", "harvester")
            try:
                gpu_transactions.link_node_modules(root, wt, ("harvester",))
                # Le schema partage vit dans backend/src/db : ses deps doivent etre resolubles.
                self.assertTrue((wt / "backend" / "node_modules").is_symlink())
                self.assertTrue((wt / "harvester" / "node_modules").is_symlink())
            finally:
                gpu_transactions.remove_worker_worktree(root, wt)

    def test_uncommitted_changes_ignores_pycache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            self._git_repo(root)
            pyc = root / "__pycache__" / "mod.cpython-312.pyc"
            pyc.parent.mkdir()
            pyc.write_bytes(b"old")
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "pyc"], cwd=root, check=True)
            pyc.write_bytes(b"new")
            self.assertFalse(gpu_transactions.has_uncommitted_changes(root))
            (root / "backend" / "src" / "base.ts").write_text("export const base = 2\n", encoding="utf-8")
            self.assertTrue(gpu_transactions.has_uncommitted_changes(root))

    def test_worktree_lifecycle_leaves_no_orphan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            self._git_repo(root)
            gpu_transactions.ensure_sprint_branch(root, "7")
            wt = gpu_transactions.create_worker_worktree(root, "7", "backend")
            self.assertTrue(wt.is_dir())
            before = gpu_transactions.list_worktrees(root)
            self.assertTrue(any(str(wt) in p for p in before))
            gpu_transactions.remove_worker_worktree(root, wt)
            gpu_transactions.prune_worktrees(root)
            after = gpu_transactions.list_worktrees(root)
            self.assertFalse(any(str(wt) in p for p in after))

    def test_worktree_recreation_removes_registered_path_before_reusing_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            self._git_repo(root)
            gpu_transactions.ensure_sprint_branch(root, "9")
            first = gpu_transactions.create_worker_worktree(root, "9", "backend")
            second = gpu_transactions.create_worker_worktree(root, "9", "backend")
            try:
                self.assertEqual(first, second)
                self.assertTrue(second.is_dir())
                self.assertEqual(sum(path == str(second) for path in gpu_transactions.list_worktrees(root)), 1)
            finally:
                gpu_transactions.remove_worker_worktree(root, second)
                gpu_transactions.prune_worktrees(root)


class SupervisorLockTests(unittest.TestCase):
    def test_kernel_flock_blocks_second_process(self) -> None:
        if not shutil.which("flock"):
            self.skipTest("flock indisponible")
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / "factory.lock"
            holder = subprocess.Popen(["flock", str(lock), "sleep", "5"])
            try:
                time.sleep(0.2)
                cmd = (
                    f'source "{SCRIPTS_DIR / "common.sh"}"; '
                    f'acquire_portable_lock "{lock}"; echo $?'
                )
                proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, timeout=10)
                self.assertEqual(proc.stdout.strip().splitlines()[-1], "1")
            finally:
                holder.terminate()
                holder.wait(timeout=5)

    def test_kill_9_releases_kernel_lock_without_manual_cleanup(self) -> None:
        if not shutil.which("flock"):
            self.skipTest("flock indisponible")
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / "factory.lock"
            holder = subprocess.Popen(
                ["bash", "-c", f'source "{SCRIPTS_DIR / "common.sh"}"; acquire_portable_lock "{lock}"; sleep 30'],
                start_new_session=True,
            )
            time.sleep(0.3)
            os.killpg(os.getpgid(holder.pid), 9)
            holder.wait(timeout=5)
            cmd = f'source "{SCRIPTS_DIR / "common.sh"}"; acquire_portable_lock "{lock}"; echo $?'
            proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, timeout=10)
            self.assertEqual(proc.stdout.strip().splitlines()[-1], "0")


class QaDefectReinjectionTests(unittest.TestCase):
    def test_qa_payload_and_planner_prioritization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs").mkdir()
            (root / "frontend" / "src" / "app").mkdir(parents=True)
            (root / "frontend" / "src" / "app" / "index.tsx").write_text("export default 1\n", encoding="utf-8")
            summary = {
                "localhost_ready": True,
                "route_audits": [
                    {
                        "route": "/login",
                        "defects": [
                            {
                                "route": "/login",
                                "category": "ux-memory-label",
                                "severity": "medium",
                                "detail": "2 champ(s) sans label permanent",
                            }
                        ],
                    }
                ],
            }
            payload = visual_qa_probe.build_qa_defects_payload(summary, root, cycle="cycle_1")
            self.assertTrue(payload["smoke_passed"])
            self.assertEqual(payload["defects"][0]["severity"], "P1")
            self.assertTrue(payload["defects"][0]["suspected_files"])
            (root / "logs" / "qa_defects_latest.json").write_text(json.dumps(payload), encoding="utf-8")

            tasks = gpu_planner.load_qa_defect_tasks(root, ["frontend", "backend"])
            self.assertEqual(len(tasks), 1)
            self.assertEqual(tasks[0]["worker"], "frontend")
            self.assertIn("UX-TDAH-03", tasks[0]["goal"])
            self.assertTrue(any("frontend/tests/" in p for p in tasks[0]["allowed_paths"]))

    def test_qa_noop_is_suppressed_only_for_the_same_report_fingerprint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            logs = root / "logs"
            logs.mkdir()
            report_path = logs / "qa_defects_latest.json"
            payload = {
                "timestamp": "2026-12-05T22:55:09Z",
                "defects": [
                    {
                        "id": "UX-TDAH-01",
                        "route": "/login",
                        "viewport": "desktop",
                        "category": "meta-title",
                        "description": "Balise <title> absente ou vide",
                        "suggested_fix": "Ajouter un titre de route",
                        "severity": "P1",
                        "target_workspace": "frontend",
                        "suspected_files": ["frontend/src/app/login.tsx"],
                    }
                ],
            }
            report_path.write_text(json.dumps(payload), encoding="utf-8")
            tasks = gpu_planner.load_qa_defect_tasks(root, ["frontend"])
            self.assertEqual(len(tasks), 1)
            gpu_context.record_gpu_memory(
                root,
                failure_event={
                    "category": "empty_or_noop_edit",
                    "qa_defect_keys": tasks[0]["qa_defect_keys"],
                },
            )
            self.assertEqual(gpu_planner.load_qa_defect_tasks(root, ["frontend"]), [])

            payload["timestamp"] = "2026-12-05T23:05:09Z"
            report_path.write_text(json.dumps(payload), encoding="utf-8")
            refreshed = gpu_planner.load_qa_defect_tasks(root, ["frontend"])
            self.assertEqual(len(refreshed), 1)
            gpu_context.record_gpu_memory(
                root,
                failure_event={
                    "category": "public_api_break",
                    "suppress_qa_for_report": True,
                    "qa_defect_keys": refreshed[0]["qa_defect_keys"],
                },
            )
            self.assertEqual(gpu_planner.load_qa_defect_tasks(root, ["frontend"]), [])

    def test_existing_file_over_20_lines_requires_a_targeted_patch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "backend" / "src" / "module.ts"
            target.parent.mkdir(parents=True)
            original = "\n".join(f"export const value{i} = {i};" for i in range(21)) + "\n"
            target.write_text(original, encoding="utf-8")
            ok, changed, message = gpu_dev_loop.apply_plan_with_rollback(
                {
                    "summary": "Reecrire le module existant",
                    "edits": [
                        {
                            "path": "backend/src/module.ts",
                            "mode": "replace_file",
                            "content": original + "export const extra = true;\n",
                            "allow_shrink": True,
                        }
                    ],
                    "files": [],
                    "deletes": [],
                },
                set(),
                target_workdir=root,
                allowed_roots=("backend",),
                allowed_paths=["backend/src/module.ts"],
            )
            self.assertFalse(ok)
            self.assertEqual(changed, [])
            self.assertIn("lignes > 20", message.lower())
            self.assertEqual(target.read_text(encoding="utf-8"), original)

    def test_existing_file_over_20_lines_requires_distinctive_search_of_at_least_40_chars(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "backend" / "src" / "module.ts"
            target.parent.mkdir(parents=True)
            lines = [f"export const value{i} = {i};" for i in range(21)]
            original = "\n".join(lines) + "\n"
            target.write_text(original, encoding="utf-8")
            search = "  " + lines[0] + "\n  " + lines[1]
            replace = search.replace("value0 = 0", "value0 = 1")
            ok, changed, message = gpu_dev_loop.apply_plan_with_rollback(
                {
                    "summary": "Patch ciblé",
                    "edits": [{"path": "backend/src/module.ts", "search": search, "replace": replace}],
                    "files": [],
                    "deletes": [],
                },
                set(),
                target_workdir=root,
                allowed_roots=("backend",),
                allowed_paths=["backend/src/module.ts"],
            )
            self.assertTrue(ok, message)
            self.assertEqual(changed, ["backend/src/module.ts"])
            self.assertIn("value0 = 1", target.read_text(encoding="utf-8"))

            before_bad_patch = target.read_text(encoding="utf-8")
            ok, changed, message = gpu_dev_loop.apply_plan_with_rollback(
                {
                    "summary": "Patch trop court",
                    "edits": [{"path": "backend/src/module.ts", "search": "value1", "replace": "value2"}],
                    "files": [],
                    "deletes": [],
                },
                set(),
                target_workdir=root,
                allowed_roots=("backend",),
                allowed_paths=["backend/src/module.ts"],
            )
            self.assertFalse(ok)
            self.assertEqual(changed, [])
            self.assertIn("40 caracteres", message)
            self.assertEqual(target.read_text(encoding="utf-8"), before_bad_patch)

    def test_external_target_root_is_used_for_suspected_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            factory = base / "factory"
            target = base / "target"
            (target / "frontend" / "src" / "app").mkdir(parents=True)
            (target / "frontend" / "src" / "app" / "login.tsx").write_text("export default 1\n", encoding="utf-8")
            factory.mkdir()
            resolved = visual_qa_probe.resolve_target_root(factory, {"TARGET_PROJECT_DIR": "../target"})
            self.assertEqual(resolved.resolve(), target.resolve())
            summary = {
                "localhost_ready": True,
                "route_audits": [
                    {
                        "route": "/login",
                        "defects": [
                            {"route": "/login", "category": "meta-title", "severity": "medium", "detail": "title vide"}
                        ],
                    }
                ],
            }
            payload = visual_qa_probe.build_qa_defects_payload(summary, resolved, cycle="cycle_3")
            self.assertIn("frontend/src/app/login.tsx", payload["defects"][0]["suspected_files"])
            self.assertIn('import ExpoHead from "expo-router/head"', visual_qa_probe.UX_DEFECT_MAP["meta-title"][1])
            self.assertIn("composant d'ecran `export default`", visual_qa_probe.UX_DEFECT_MAP["meta-title"][1])
            self.assertIn("fonction `Head()` isolée", visual_qa_probe.UX_DEFECT_MAP["meta-title"][1])

    def test_inference_engine_config_is_wired_end_to_end(self) -> None:
        conf = env_loader.parse_kv_file(FACTORY_DIR / "config" / "factory.conf")
        self.assertEqual(conf.get("INFERENCE_ENGINE"), "ollama")
        self.assertEqual(conf.get("VLLM_MAX_NUM_SEQS"), "4")
        self.assertEqual(conf.get("FULL_REWRITE_MAX_LINES"), "150")
        example = env_loader.parse_kv_file(FACTORY_DIR / ".env.example")
        for key in ("INFERENCE_ENGINE", "VLLM_MODEL", "VLLM_ENABLE_NGRAM_SPEC", "FULL_REWRITE_MAX_LINES"):
            self.assertIn(key, example)
        runner = (SCRIPTS_DIR / "run_gpu_task.sh").read_text(encoding="utf-8")
        self.assertIn("vllm.entrypoints.openai.api_server", runner)
        self.assertIn("--enable-prefix-caching", runner)
        self.assertIn("start_inference_engine", runner)
        context = (SCRIPTS_DIR / "gpu_context.py").read_text(encoding="utf-8")
        self.assertIn('"response_format"', context)
        self.assertIn('"json_schema"', context)

    def test_supervisor_help_is_side_effect_free(self) -> None:
        proc = subprocess.run(
            ["bash", str(SCRIPTS_DIR / "vast_supervisor.sh"), "--help"],
            cwd=FACTORY_DIR,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("flock", proc.stdout)
        self.assertIn("--keep-warm", proc.stdout)

    def test_remote_cycle_timeout_covers_setup_and_worker_run(self) -> None:
        supervisor = (SCRIPTS_DIR / "vast_supervisor.sh").read_text(encoding="utf-8")
        self.assertIn("local wall_timeout=\"${GPU_TASK_WALL_TIMEOUT:-35m}\"", supervisor)
        self.assertIn("timeout --preserve-status --kill-after=30s '${wall_timeout}' bash '${remote_runner}'", supervisor)
        runner = (SCRIPTS_DIR / "run_gpu_task.sh").read_text(encoding="utf-8")
        self.assertIn('timeout "${CYCLE_TIMEOUT_GPU}" python3 "$SCRIPTS_DIR/gpu_dev_loop.py"', runner)
        self.assertIn('timeout --kill-after=10s "${OLLAMA_INSTALL_TIMEOUT_SEC:-600}s" sh "$ollama_setup"', runner)
        self.assertIn("ERREUR: installation Ollama depassee", runner)
        self.assertIn("ERREUR: apt-get update a echoue", runner)


if __name__ == "__main__":
    unittest.main(verbosity=2)
