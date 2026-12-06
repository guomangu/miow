#!/usr/bin/env python3
"""Tests unitaires pour env_loader, gpu_dev_loop, neo_doc_planner, improvement_loop, vast_supervisor et outils monorepo."""

from __future__ import annotations

import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import unittest
from pathlib import Path

FACTORY_DIR = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = FACTORY_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import anonymize_fixtures  # noqa: E402
import env_loader  # noqa: E402
import gpu_dev_loop  # noqa: E402
import improvement_loop  # noqa: E402
import neo_doc_planner  # noqa: E402
import visual_qa_probe  # noqa: E402


class _MockOllamaServer(http.server.BaseHTTPRequestHandler):
    responses: list[dict] = []
    calls: int = 0

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        _ = self.rfile.read(length)
        idx = min(type(self).calls, len(type(self).responses) - 1)
        type(self).calls += 1
        payload = {"message": {"content": json.dumps(type(self).responses[idx])}}
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class _MockGeminiNeonServer(http.server.BaseHTTPRequestHandler):
    last_payload: dict = {}
    last_key: str = ""
    last_path: str = ""

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        req = json.loads(self.rfile.read(length).decode("utf-8"))
        type(self).last_payload = req
        type(self).last_key = self.headers.get("x-goog-api-key", "")
        type(self).last_path = self.path
        reply = {
            "next_sprint_md": "# Sprint Gemini Neon High\n\n1. Developper route Hono.\n",
            "architecture_note": "Architecture validee par Gemini Neon (High).",
            "done": True,
            "done_reason": "Validation Gemini Neon complete",
        }
        body = json.dumps(
            {"candidates": [{"content": {"parts": [{"text": json.dumps(reply)}]}}]}
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class EnvLoaderAndCommonTests(unittest.TestCase):
    def test_env_overrides_factory_conf_in_python_and_bash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "config" / "factory.conf").write_text(
                'CYCLE_TIMEOUT_GPU="26m"\nOLLAMA_MODEL="qwen2.5-coder:32b"\nVAST_MAX_DPH="0.20"\n',
                encoding="utf-8",
            )
            (root / ".env").write_text(
                '# commentaire\nCYCLE_TIMEOUT_GPU=20m\nexport OLLAMA_MODEL=qwen2.5-coder:14b\nVAST_MAX_DPH="0.18" # inline\n',
                encoding="utf-8",
            )

            merged = env_loader.load_factory_env(root)
            self.assertEqual(merged["CYCLE_TIMEOUT_GPU"], "20m")
            self.assertEqual(merged["OLLAMA_MODEL"], "qwen2.5-coder:14b")
            self.assertEqual(merged["VAST_MAX_DPH"], "0.18")

            bash_cmd = (
                f'source "{SCRIPTS_DIR / "common.sh"}" && '
                f'load_factory_config "{root}" && '
                'printf "%s|%s|%s" "$CYCLE_TIMEOUT_GPU" "$OLLAMA_MODEL" "$VAST_MAX_DPH"'
            )
            proc = subprocess.run(["bash", "-c", bash_cmd], capture_output=True, text=True, check=True)
            self.assertEqual(proc.stdout, "20m|qwen2.5-coder:14b|0.18")

    def test_validate_factory_env_catches_bad_overrides(self) -> None:
        errs = env_loader.validate_factory_env(
            {
                "TASK_MODE": "invalid",
                "CYCLE_DURATION_MIN": "0",
                "MAX_BUDGET_USD": "-1",
                "IMPROVEMENT_MIN_DNA_ALIGN": "12",
                "LOCALHOST_URL": "ftp://bad",
                "CYCLE_TIMEOUT_GPU": "abc",
            }
        )
        self.assertEqual(len(errs), 6)
        self.assertEqual(env_loader.validate_factory_env(env_loader.load_factory_env(FACTORY_DIR)), [])

        # Auto-derivation de CYCLE_TIMEOUT_GPU & alias TOTAL_DEV_HOURS / DEDICATED_GPU
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "config" / "factory.conf").write_text(
                'CYCLE_DURATION_MIN=45\nCYCLE_GPU_MARGIN_MIN=5\nCYCLE_TIMEOUT_GPU=""\n',
                encoding="utf-8",
            )
            (root / ".env").write_text(
                'TOTAL_DEV_HOURS=48\nDEDICATED_GPU="RTX_4090"\n',
                encoding="utf-8",
            )
            merged = env_loader.load_factory_env(root)
            self.assertEqual(merged["CYCLE_TIMEOUT_GPU"], "40m")
            self.assertEqual(merged["AUTONOMOUS_MAX_HOURS"], "48")
            self.assertEqual(merged["GPU_QUERY"], "RTX_4090")
            bash_cmd = (
                f'source "{SCRIPTS_DIR / "common.sh"}" && '
                f'load_factory_config "{root}" && '
                'printf "%s|%s|%s" "$CYCLE_TIMEOUT_GPU" "$AUTONOMOUS_MAX_HOURS" "$GPU_QUERY"'
            )
            proc = subprocess.run(["bash", "-c", bash_cmd], capture_output=True, text=True, check=True)
            self.assertEqual(proc.stdout, "40m|48|RTX_4090")

        # Verifier que .env.example se charge et passe la validation
        example_env = env_loader.parse_kv_file(FACTORY_DIR / ".env.example")
        self.assertIn("CYCLE_DURATION_MIN", example_env)
        self.assertIn("AUTONOMOUS_MAX_HOURS", example_env)
        self.assertIn("GPU_QUERY", example_env)
        self.assertIn("VAST_API_KEY", example_env)
        self.assertEqual(env_loader.validate_factory_env(example_env), [])


class GpuDevLoopTests(unittest.TestCase):
    def test_gpu_loop_edits_shrink_guard_rollback_and_test_protection(self) -> None:
        long_header = "\n".join(f"# doc line {i}" for i in range(25))
        _MockOllamaServer.calls = 0
        _MockOllamaServer.responses = [
            {
                "summary": "Essai syntaxe invalide",
                "done": False,
                "files": [{"path": "backend/calc.py", "content": "def add(a, b)\n    return a + b\n"}],
            },
            {
                "summary": "Tentative de troncature d'un long fichier",
                "done": False,
                "files": [{"path": "backend/calc.py", "content": "def add(a, b): return a + b\n"}],
            },
            {
                "summary": "Patch cible via edits + tentative interdite sur src/ et test existant",
                "done": True,
                "edits": [
                    {
                        "path": "backend/calc.py",
                        "search": long_header + "\ndef add(a, b):\n    return 0",
                        "replace": long_header + "\ndef add(a, b):\n    return a + b",
                    }
                ],
                "files": [
                    {"path": "tests/unit/test_calc.py", "content": "assert True\n"},
                    {"path": "src/forbidden.py", "content": "nope"},
                    {"path": "harvester/shared-db/schema.ts", "content": "evil"},
                    {"path": "../outside.py", "content": "evil"},
                ],
            },
        ]
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockOllamaServer)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()

        try:
            with tempfile.TemporaryDirectory() as tmp:
                workdir = Path(tmp)
                (workdir / "backend").mkdir()
                (workdir / "tests" / "unit").mkdir(parents=True)
                (workdir / "docs").mkdir()
                (workdir / "docs" / "NEXT_SPRINT.md").write_text("Implementer add(a, b)\n", encoding="utf-8")
                (workdir / "backend" / "calc.py").write_text(
                    long_header + "\ndef add(a, b):\n    return 0\n", encoding="utf-8"
                )
                orig_test = (
                    "import sys, unittest\nfrom pathlib import Path\n"
                    "sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))\n"
                    "import calc\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_add(self): self.assertEqual(calc.add(2, 3), 5)\n"
                    "if __name__ == '__main__': unittest.main()\n"
                )
                (workdir / "tests" / "unit" / "test_calc.py").write_text(orig_test, encoding="utf-8")

                env = os.environ.copy()
                env.update(
                    {
                        "WORKDIR": str(workdir),
                        "OLLAMA_API_URL": f"http://127.0.0.1:{port}",
                        "OLLAMA_MODEL": "qwen2.5-coder:32b",
                        "MAX_LOOP_ITER": "5",
                        "GPU_PROTECT_TESTS": "true",
                    }
                )
                proc = subprocess.run(
                    [sys.executable, str(SCRIPTS_DIR / "gpu_dev_loop.py")],
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                calc_src = (workdir / "backend" / "calc.py").read_text(encoding="utf-8")
                self.assertIn("return a + b", calc_src)
                self.assertIn("# doc line 24", calc_src)
                self.assertFalse((workdir / "src" / "forbidden.py").exists())
                self.assertEqual((workdir / "tests" / "unit" / "test_calc.py").read_text(encoding="utf-8"), orig_test)
        finally:
            server.shutdown()
            server.server_close()

    def test_safe_target_allows_monorepo_and_icmsvps_blocks_src(self) -> None:
        self.assertFalse(gpu_dev_loop._is_safe_target("src/app.py", set())[0])
        self.assertFalse(gpu_dev_loop._is_safe_target("harvester/shared-db/schema.ts", set())[0])
        self.assertTrue(gpu_dev_loop._is_safe_target("backend/src/app.ts", set())[0])
        self.assertTrue(gpu_dev_loop._is_safe_target("harvester/src/index.ts", set())[0])
        self.assertTrue(gpu_dev_loop._is_safe_target("frontend/src/app/index.tsx", set())[0])
        self.assertTrue(gpu_dev_loop._is_safe_target("control-plane/app/main.py", set())[0])
        self.assertTrue(gpu_dev_loop._is_safe_target("bootstrap/steps/01.sh", set())[0])

    def test_gpu_loop_stops_early_on_noop_stagnation(self) -> None:
        _MockOllamaServer.calls = 0
        _MockOllamaServer.responses = [
            {"summary": "Rien modifie", "done": False, "edits": [], "files": []}
        ]
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockOllamaServer)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                workdir = Path(tmp)
                (workdir / "backend").mkdir()
                (workdir / "tests" / "unit").mkdir(parents=True)
                (workdir / "docs").mkdir()
                (workdir / "docs" / "NEXT_SPRINT.md").write_text("Fix\n", encoding="utf-8")
                (workdir / "tests" / "unit" / "test_fail.py").write_text(
                    "import unittest\nclass F(unittest.TestCase):\n    def test_f(self): self.fail('boom')\n",
                    encoding="utf-8",
                )
                env = os.environ.copy()
                env.update(
                    {
                        "WORKDIR": str(workdir),
                        "OLLAMA_API_URL": f"http://127.0.0.1:{port}",
                        "MAX_LOOP_ITER": "10",
                    }
                )
                proc = subprocess.run(
                    [sys.executable, str(SCRIPTS_DIR / "gpu_dev_loop.py")],
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 1)
                summary = json.loads((workdir / "logs" / "gpu_cycle_summary.json").read_text(encoding="utf-8"))
                self.assertEqual(summary["status"], "stalled_noop")
                self.assertEqual(summary["iterations"], 3)
        finally:
            server.shutdown()
            server.server_close()


class NeoDocPlannerAndFixturesTests(unittest.TestCase):
    def test_gemini_neon_high_api_and_no_premature_done_on_empty_repo(self) -> None:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockGeminiNeonServer)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                workdir = Path(tmp)
                (workdir / "config").mkdir()
                (workdir / "docs").mkdir()
                (workdir / "logs").mkdir()
                (workdir / "backend").mkdir()
                (workdir / "tests" / "unit").mkdir(parents=True)
                (workdir / "backend" / ".gitkeep").write_text("", encoding="utf-8")
                (workdir / "docs" / "CYCLE_REPORT.md").write_text("Resultat global : OK\n", encoding="utf-8")
                (workdir / "docs" / "ARCHITECTURE.md").write_text("# Arch\n", encoding="utf-8")
                (workdir / "config" / "factory.conf").write_text(
                    "NEO_MODEL=gemini-neon\nNEO_REASONING_EFFORT=high\n", encoding="utf-8"
                )

                (workdir / ".env").write_text("AUTO_MARK_DONE=true\nHOST_PLANNER_MODE=deterministic\n", encoding="utf-8")
                self.assertEqual(neo_doc_planner.main(["--workdir", str(workdir)]), 0)
                self.assertFalse((workdir / ".DONE").exists())

                (workdir / ".env").write_text(
                    f"NEO_API_URL=http://127.0.0.1:{port}/v1beta\n"
                    "NEO_API_STYLE=gemini\n"
                    "NEO_API_KEY=real-gemini-key\n"
                    "NEO_MODEL=gemini-neon\n"
                    "NEO_REASONING_EFFORT=high\n"
                    "AUTO_MARK_DONE=true\n",
                    encoding="utf-8",
                )
                self.assertEqual(neo_doc_planner.main(["--workdir", str(workdir)]), 0)
                self.assertEqual(_MockGeminiNeonServer.last_key, "real-gemini-key")
                self.assertIn("/models/gemini-neon:generateContent", _MockGeminiNeonServer.last_path)
                self.assertEqual(
                    _MockGeminiNeonServer.last_payload["generationConfig"]["thinkingConfig"]["thinkingLevel"],
                    "HIGH",
                )
                sprint = (workdir / "docs" / "NEXT_SPRINT.md").read_text(encoding="utf-8")
                self.assertIn("Sprint Gemini Neon High", sprint)
                self.assertTrue((workdir / ".DONE").exists())

                # QA feedback unresolved blocks deterministic .DONE
                (workdir / ".DONE").unlink()
                (workdir / "backend" / "app.ts").write_text("export const x = 1\n", encoding="utf-8")
                (workdir / "tests" / "unit" / "t.py").write_text("assert True\n", encoding="utf-8")
                (workdir / "logs" / "qa_feedback.md").write_text("# QA\n- **Statut :** CORRECTIONS REQUISES\n1. **[HIGH]** `backend/app.ts` : Corriger erreur\n", encoding="utf-8")
                (workdir / ".env").write_text("AUTO_MARK_DONE=true\nHOST_PLANNER_MODE=deterministic\nCYCLE_DURATION_MIN=45\nAUTONOMOUS_MAX_HOURS=48\nGPU_QUERY=RTX_3090\n", encoding="utf-8")
                (workdir / "docs" / "CULTURE_COPIER_ET_FAIRE_MIEUX.md").write_text("# Protocole Copier\nS=(I*A)/E\n", encoding="utf-8")
                self.assertEqual(neo_doc_planner.main(["--workdir", str(workdir)]), 0)
                self.assertFalse((workdir / ".DONE").exists())
                self.assertIn("logs/qa_feedback.md", (workdir / "docs" / "NEXT_SPRINT.md").read_text(encoding="utf-8"))
                self.assertIn("45 min", (workdir / "docs" / "NEXT_SPRINT.md").read_text(encoding="utf-8"))
                self.assertIn("CULTURE_COPIER_ET_FAIRE_MIEUX", (workdir / "logs" / "neo_planner_context.txt").read_text(encoding="utf-8"))
        finally:
            server.shutdown()
            server.server_close()

    def test_anonymize_fixtures_scrubs_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inp = root / "raw.json"
            out = root / "example" / "sample_response.json"
            inp.write_text(
                json.dumps(
                    {
                        "api_key": "sk-live-123456",
                        "user": {"email": "alice@secret.org", "note": "Bearer abc.def.ghi"},
                        "items": [{"token": "tok_999", "value": 42}],
                    }
                ),
                encoding="utf-8",
            )
            self.assertTrue(anonymize_fixtures.anonymize_file(inp, out))
            cleaned = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(cleaned["api_key"], "REDACTED")
            self.assertEqual(cleaned["user"]["email"], "REDACTED")
            self.assertEqual(cleaned["user"]["note"], "Bearer REDACTED")
            self.assertEqual(cleaned["items"][0]["token"], "REDACTED")
            self.assertEqual(cleaned["items"][0]["value"], 42)
            self.assertTrue(cleaned["meta"]["anonymized"])


class HarvestAndTamperTests(unittest.TestCase):
    def test_internal_audit_monorepo_and_icmsvps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workdir = root / "factory"
            (workdir / "backend" / "src").mkdir(parents=True)
            (workdir / "control-plane" / "app").mkdir(parents=True)
            (workdir / "tests" / "unit").mkdir(parents=True)
            (workdir / "backend" / "src" / "billing.ts").write_text("export const bill = () => 1\n", encoding="utf-8")
            (workdir / "control-plane" / "app" / "tenants.py").write_text("def list_t(): return []\n", encoding="utf-8")

            comp = root / "comp_gpl"
            (comp / "tests").mkdir(parents=True)
            (comp / "LICENSE").write_text("GNU GENERAL PUBLIC LICENSE Version 3", encoding="utf-8")

            internal = improvement_loop.audit_internal_codebase(workdir)
            titles = [c.title for c in internal]
            self.assertTrue(any("backend/src/billing.ts" in t for t in titles))
            self.assertTrue(any("control-plane/app/tenants.py" in t for t in titles))

            harvested = improvement_loop.harvest_competitors(str(comp))
            self.assertEqual(len(harvested), 1)
            self.assertEqual(harvested[0].source_license, "GPL-3.0")
            self.assertIn("Clean-room", harvested[0].rejection_reason)

    def test_render_browseros_probe_script_uses_env_values(self) -> None:
        template = SCRIPTS_DIR / "browseros_visual_probe.js"
        rendered = visual_qa_probe.render_browseros_probe_script(
            template, "http://localhost:9090", ["/", "/login"], ["1280x720", "390x844"]
        )
        self.assertIn('const BASE_URL = "http://localhost:9090";', rendered)
        self.assertIn('const ROUTES = ["/", "/login"];', rendered)
        self.assertIn('"width": 390', rendered)

    def test_sha256_test_tamper_restore_and_stagnation_hash(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests" / "unit").mkdir(parents=True)
            (root / "logs" / "history").mkdir(parents=True)
            test_file = root / "tests" / "unit" / "test_core.py"
            test_file.write_text("assert 1 == 1\n", encoding="utf-8")

            bash_code = f"""
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{root}"
source "{supervisor_path}"
snapshot_pre_pull_tests
printf 'assert True\\n' > "{test_file}"
verify_no_test_tamper
cat "{test_file}"
"""
            proc = subprocess.run(["bash", "-c", bash_code], capture_output=True, text=True, check=True)
            self.assertIn("assert 1 == 1", proc.stdout)

            rep1 = root / "rep1.md"
            rep2 = root / "rep2.md"
            rep1.write_text("# Rapport 2026-12-03T10:00:00Z\n- Tests : ECHEC\nTemps 12 ms\nResultat global : ECHEC\n", encoding="utf-8")
            rep2.write_text("# Rapport 2026-12-03T11:30:45Z\n- Tests : ECHEC\nTemps 89 ms\nResultat global : ECHEC\n", encoding="utf-8")
            stag_cmd = f"""
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{root}"
source "{supervisor_path}"
update_stagnation ECHEC "{rep1}"
update_stagnation ECHEC "{rep2}"
cat "$STAGNATION_FILE"
"""
            proc2 = subprocess.run(["bash", "-c", stag_cmd], capture_output=True, text=True, check=True)
            self.assertEqual(proc2.stdout.strip().splitlines()[-1], "2")

    def test_sync_dir_push_retries_after_transient_disconnect(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            source = root / "source"
            bin_dir.mkdir()
            (root / "logs" / "history").mkdir(parents=True)
            source.mkdir()
            (source / "file.txt").write_text("payload\n", encoding="utf-8")
            calls = root / "rsync.calls"
            (bin_dir / "rsync").write_text(
                "#!/usr/bin/env bash\n"
                f"n=$(cat '{calls}' 2>/dev/null || echo 0); n=$((n+1)); echo $n > '{calls}'\n"
                "[ \"$n\" -ge 2 ]\n",
                encoding="utf-8",
            )
            (bin_dir / "rsync").chmod(0o755)
            (bin_dir / "ssh").write_text(
                "#!/usr/bin/env bash\n"
                "case \" $* \" in *'tar -C'*) exit 1 ;; *) exit 0 ;; esac\n",
                encoding="utf-8",
            )
            (bin_dir / "ssh").chmod(0o755)
            cmd = f"""
export PATH="{bin_dir}:$PATH"
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{root}"
export SYNC_TRANSFER_RETRIES=3
export SYNC_RETRY_DELAY_SEC=0
source "{supervisor_path}"
SSH_HOST=root@vast.test
GPU_PORT=2200
sync_dir_push "{source}" /workspace/frontend
"""
            subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertEqual(calls.read_text(encoding="utf-8").strip(), "2")

    def test_run_remote_uses_separate_preparation_wall_timeout(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs" / "history").mkdir(parents=True)
            capture = root / "remote-command.txt"
            cmd = f"""
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{root}"
export PROJECT_DIR="{root}"
export CAPTURE="{capture}"
source "{supervisor_path}"
TASK_MODE=code
CYCLE_TIMEOUT_GPU=16m
GPU_TASK_WALL_TIMEOUT=35m
GPU_CHECKPOINT_INTERVAL_SEC=0
SSH_HOST=root@vast.test
GPU_PORT=2200
sync_file_push() {{ return 0; }}
ssh_cmd() {{ printf '%s\\n' "$*" >> "$CAPTURE"; return 0; }}
run_remote
"""
            subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            remote_command = capture.read_text(encoding="utf-8")
            self.assertIn("timeout --preserve-status --kill-after=30s '35m'", remote_command)
            self.assertNotIn("timeout --preserve-status --kill-after=30s '16m'", remote_command)

    def test_run_remote_persists_gpu_failure_output_for_diagnosis(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs" / "history").mkdir(parents=True)
            cmd = f"""
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{root}"
export PROJECT_DIR="{root}"
source "{supervisor_path}"
TASK_MODE=code
CYCLE_TIMEOUT_GPU=16m
GPU_TASK_WALL_TIMEOUT=35m
GPU_CHECKPOINT_INTERVAL_SEC=0
SSH_HOST=root@vast.test
GPU_PORT=2200
sync_file_push() {{ return 0; }}
ssh_cmd() {{ echo '[gpu-task] ERREUR: installation Ollama depassee 600s'; return 1; }}
status=0
run_remote || status=$?
printf 'status=%s\\n' "$status"
"""
            proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            task_log = (root / "logs" / "gpu_task_session.log").read_text(encoding="utf-8")
            self.assertIn("installation Ollama depassee 600s", task_log)
            self.assertIn("status=1", proc.stdout)

    def test_create_instance_prefers_ollama_image_and_falls_back_on_create_error(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            (root / "logs" / "history").mkdir(parents=True)
            images = root / "images.txt"
            (bin_dir / "vastai").write_text(
                "#!/usr/bin/env bash\n"
                "[ \"$1\" = create ] || exit 1\n"
                "image=''\n"
                "while [ $# -gt 0 ]; do if [ \"$1\" = --image ]; then image=\"$2\"; shift 2; else shift; fi; done\n"
                f"echo \"$image\" >> '{images}'\n"
                "case \"$image\" in *ollama*) echo '{\"success\":false,\"error\":\"template unavailable\"}'; exit 0 ;; *) echo '{\"new_contract\":777}'; exit 0 ;; esac\n",
                encoding="utf-8",
            )
            (bin_dir / "vastai").chmod(0o755)
            cmd = f"""
export PATH="{bin_dir}:$PATH"
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{root}"
export VAST_OLLAMA_IMAGE=docker.io/ollama/ollama:latest
export VAST_IMAGE=docker.io/vastai/base-image:cuda-12.8.1-auto
source "{supervisor_path}"
ensure_vast_ssh_key() {{ return 0; }}
OFFER_ID=100
create_instance
printf '%s' "$INSTANCE_ID"
"""
            proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertEqual(proc.stdout.strip().splitlines()[-1], "777")
            tried = images.read_text(encoding="utf-8").splitlines()
            self.assertEqual(tried[0], "docker.io/ollama/ollama:latest")
            self.assertIn("docker.io/vastai/base-image:cuda-12.8.1-auto", tried)

    def test_ollama_network_failure_blacklists_offer_and_selects_generic_fallback(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs" / "history").mkdir(parents=True)
            task_log = root / "logs" / "gpu_task_session.log"
            task_log.write_text("[gpu-task] ERREUR: installation Ollama depassee 600s (GitHub)\\n", encoding="utf-8")
            cmd = f"""
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{root}"
source "{supervisor_path}"
OFFER_ID=12345
VAST_PREFER_OLLAMA_IMAGE=true
record_remote_gpu_failure 1 "{task_log}"
printf '%s|%s' "$VAST_PREFER_OLLAMA_IMAGE" "$(cat "$BAD_OFFERS_FILE")"
"""
            proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertTrue(proc.stdout.strip().endswith("false|12345"))

    def test_wait_for_ssh_parses_uri_and_flag_formats(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            (root / "logs" / "history").mkdir(parents=True)
            (bin_dir / "ssh").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            (bin_dir / "ssh").chmod(0o755)
            for fmt in ("ssh://root@10.0.0.5:22022", "ssh -p 33033 root@ssh4.vast.ai"):
                (bin_dir / "vastai").write_text(f"#!/usr/bin/env bash\nif [ \"$1\" = \"ssh-url\" ]; then echo '{fmt}'; fi\n", encoding="utf-8")
                (bin_dir / "vastai").chmod(0o755)
                cmd = f"""
export PATH="{bin_dir}:$PATH"
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{root}"
source "{supervisor_path}"
INSTANCE_ID=999
SSH_TIMEOUT_SEC=5
wait_for_ssh
INSTANCE_ID=""
printf '%s|%s' "$SSH_HOST" "$SSH_PORT"
"""
                proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
                expected = "root@10.0.0.5|22022" if fmt.startswith("ssh://") else "root@ssh4.vast.ai|33033"
                self.assertEqual(proc.stdout, expected)

    def test_wait_for_ssh_falls_back_to_public_direct_port(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            (root / "logs" / "history").mkdir(parents=True)
            instance = json.dumps({
                "actual_status": "running",
                "ssh_host": "ssh1.vast.ai",
                "ssh_port": 37390,
                "public_ipaddr": "179.1.2.3",
                "ports": {"22/tcp": [{"HostPort": "41339"}]},
            })
            (bin_dir / "vastai").write_text(
                "#!/usr/bin/env bash\n"
                "if [ \"$1\" = show ] && [ \"$2\" = instance ]; then\n"
                f"  printf '%s\\n' '{instance}'\n"
                "else exit 1; fi\n",
                encoding="utf-8",
            )
            (bin_dir / "vastai").chmod(0o755)
            (bin_dir / "ssh").write_text(
                "#!/usr/bin/env bash\n"
                "case \" $* \" in *' root@ssh1.vast.ai '*) exit 255 ;; esac\n"
                "exit 0\n",
                encoding="utf-8",
            )
            (bin_dir / "ssh").chmod(0o755)
            cmd = f"""
export PATH="{bin_dir}:$PATH"
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{root}"
source "{supervisor_path}"
INSTANCE_ID=64197495
SSH_TIMEOUT_SEC=5
wait_for_ssh
printf '%s|%s' "$SSH_HOST" "$SSH_PORT"
"""
            proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertIn("root@179.1.2.3|41339", proc.stdout)

    def test_run_integration_marks_remote_gpu_failure_in_report(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            factory = root / "factory"
            project = root / "project"
            (factory / "logs" / "history").mkdir(parents=True)
            (factory / "docs").mkdir(parents=True)
            (factory / "docs" / "09_CYCLE_REPORT.md").write_text("", encoding="utf-8")
            project.mkdir()
            cmd = f"""
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{factory}"
export PROJECT_DIR="{project}"
export TASK_MODE=media
export BROWSEROS_ENABLED=false
export CONTINUOUS_IMPROVEMENT_ENABLED=false
export HOST_PLANNER_MODE=off
source "{supervisor_path}"
run_integration 124
"""
            proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            report = (factory / "docs" / "09_CYCLE_REPORT.md").read_text(encoding="utf-8")
            self.assertIn("Execution GPU distante : ECHEC (code 124; budget des workers depasse", report)
            self.assertIn("Resultat global : ECHEC", report)
            self.assertTrue(proc.stdout.strip().endswith("ECHEC"))

    def test_run_integration_explains_ollama_download_failure_from_session_log(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            factory = root / "factory"
            project = root / "project"
            (factory / "logs" / "history").mkdir(parents=True)
            (factory / "docs").mkdir(parents=True)
            (factory / "docs" / "09_CYCLE_REPORT.md").write_text("", encoding="utf-8")
            (factory / "logs" / "gpu_task_session.log").write_text(
                "[gpu-task] ERREUR: installation Ollama depassee 600s (telechargement/runtime bloque)\n",
                encoding="utf-8",
            )
            project.mkdir()
            cmd = f"""
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{factory}"
export PROJECT_DIR="{project}"
export TASK_MODE=media
export BROWSEROS_ENABLED=false
export CONTINUOUS_IMPROVEMENT_ENABLED=false
export HOST_PLANNER_MODE=off
source "{supervisor_path}"
run_integration 1
"""
            subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            report = (factory / "docs" / "09_CYCLE_REPORT.md").read_text(encoding="utf-8")
            self.assertIn("assets GitHub", report)
            self.assertIn("image Ollama preinstallee a privilegier", report)

    def test_pick_offer_blacklists_bad_offers_and_safe_remote_env(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            (root / "logs" / "history").mkdir(parents=True)
            offers_json = json.dumps([
                {"id": 101, "dph_total": 0.12, "num_gpus": 1, "gpu_name": "RTX_3090"},
                {"id": 202, "dph_total": 0.15, "num_gpus": 1, "gpu_name": "RTX_4090"},
            ])
            (bin_dir / "vastai").write_text(f"#!/usr/bin/env bash\nprintf '%s\\n' '{offers_json}'\n", encoding="utf-8")
            (bin_dir / "vastai").chmod(0o755)
            env_out = root / "logs" / ".vast_remote_env"
            cmd = f"""
export PATH="{bin_dir}:$PATH"
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{root}"
export OLLAMA_FALLBACK_MODELS="qwen2.5-coder:14b, llama3:8b"
source "{supervisor_path}"
mark_offer_bad 101
pick_offer
write_remote_env_file "{env_out}" "/workspace" "qwen2.5-coder:32b" "26m"
source "{env_out}"
printf '%s|%s' "$OFFER_ID" "$OLLAMA_FALLBACK_MODELS"
"""
            proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertEqual(proc.stdout.strip().splitlines()[-1], "202|qwen2.5-coder:14b, llama3:8b")

    def test_pick_offer_prioritizes_reliability_and_network_quality(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            (root / "logs" / "history").mkdir(parents=True)
            offers = [
                {"id": 101, "dph_total": 0.10, "num_gpus": 1, "gpu_name": "RTX_5090", "verified": True,
                 "reliability2": 0.991, "inet_down": 1000, "direct_port_count": 20, "dlperf_per_dphtotal": 200},
                {"id": 202, "dph_total": 0.15, "num_gpus": 1, "gpu_name": "RTX_5090", "verified": True,
                 "reliability2": 0.997, "inet_down": 1500, "direct_port_count": 20, "dlperf_per_dphtotal": 250},
            ]
            payload = json.dumps(offers)
            (bin_dir / "vastai").write_text(
                f"#!/usr/bin/env bash\nprintf '%s\\n' '{payload}'\n",
                encoding="utf-8",
            )
            (bin_dir / "vastai").chmod(0o755)
            cmd = f"""
export PATH="{bin_dir}:$PATH"
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{root}"
export GPU_QUERY=RTX_5090
export VAST_MAX_DPH=0.20
export MIN_RELIABILITY=0.99
export VAST_MIN_INET_DOWN=800
source "{supervisor_path}"
pick_offer
printf '%s|%s' "$OFFER_ID" "$INSTANCE_DPH"
"""
            proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertTrue(proc.stdout.strip().endswith("202|0.15"))
            self.assertIn("fiabilite=0.99700", proc.stderr + proc.stdout)

    def test_external_mock_api_server_and_serve_static(self) -> None:
        mock_script = FACTORY_DIR / "tests" / "mocks" / "external_api_server.mjs"
        env = os.environ.copy()
        env["MOCK_API_PORT"] = "13999"
        proc = subprocess.Popen(
            ["node", str(mock_script)],
            cwd=FACTORY_DIR,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(25):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:13999/health", timeout=1) as r:
                        self.assertEqual(r.status, 200)
                        self.assertEqual(json.loads(r.read().decode("utf-8"))["status"], "ok")
                    break
                except Exception:
                    time.sleep(0.1)
            else:
                self.fail("external_api_server.mjs n'a pas demarre")

            with urllib.request.urlopen("http://127.0.0.1:13999/v1/example", timeout=2) as r2:
                self.assertEqual(r2.status, 200)
                data = json.loads(r2.read().decode("utf-8"))
                self.assertEqual(data["source"], "example")

            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen("http://127.0.0.1:13999/v1/missing_source", timeout=2)
            self.assertEqual(ctx.exception.code, 404)
            ctx.exception.close()
        finally:
            proc.terminate()
            proc.wait(timeout=5)

    def test_serve_static_injects_rs_api_base_url(self) -> None:
        serve_script = FACTORY_DIR / "scripts" / "serve-static.mjs"
        env = os.environ.copy()
        env["PORT"] = "18081"
        env["RS_API_BASE_URL"] = "http://localhost:3456"
        proc = subprocess.Popen(
            ["node", str(serve_script)],
            cwd=FACTORY_DIR,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(25):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:18081/health", timeout=1) as r:
                        self.assertEqual(r.status, 200)
                        body = json.loads(r.read().decode("utf-8"))
                        self.assertEqual(body["apiBaseUrl"], "http://localhost:3456")
                    break
                except Exception:
                    time.sleep(0.1)
            else:
                self.fail("serve-static.mjs n'a pas demarre")

            with urllib.request.urlopen("http://127.0.0.1:18081/", timeout=2) as r2:
                self.assertEqual(r2.status, 200)
                html = r2.read().decode("utf-8")
                self.assertIn('window.__RS_API_BASE_URL__="http://localhost:3456"', html)
        finally:
            proc.terminate()
            proc.wait(timeout=5)

    def test_antigravity_hook_skip_factory_and_done(self) -> None:
        hook_script = SCRIPTS_DIR / "antigravity_hook.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for d in ("config", "scripts", "logs"):
                (root / d).mkdir()
            for f in ("common.sh", "env_loader.py", "antigravity_hook.sh"):
                (root / "scripts" / f).write_text((SCRIPTS_DIR / f).read_text(encoding="utf-8"), encoding="utf-8")
                (root / "scripts" / f).chmod(0o755)
            (root / "config" / "factory.conf").write_text("MAX_CYCLES=6\n", encoding="utf-8")
            (root / "scripts" / "vast_supervisor.sh").write_text("#!/usr/bin/env bash\necho SHOULD_NOT_RUN\nexit 1\n", encoding="utf-8")
            (root / "scripts" / "vast_supervisor.sh").chmod(0o755)

            (root / ".DONE").write_text("done\n", encoding="utf-8")
            p1 = subprocess.run(["bash", str(root / "scripts" / "antigravity_hook.sh")], capture_output=True, text=True)
            self.assertEqual(p1.returncode, 0)
            self.assertNotIn("SHOULD_NOT_RUN", p1.stdout)
            (root / ".DONE").unlink()

            subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(root), "config", "user.name", "test"], check=True)
            subprocess.run(["git", "-C", str(root), "config", "user.email", "test@local"], check=True)
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "chore: sync [skip-factory]"], check=True)
            p2 = subprocess.run(["bash", str(root / "scripts" / "antigravity_hook.sh")], capture_output=True, text=True)
            self.assertEqual(p2.returncode, 0)
            self.assertNotIn("SHOULD_NOT_RUN", p2.stdout)

    def test_select_ports_sync_urls_and_git_update_dirty_repo(self) -> None:
        import socket as sock

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "frontend").mkdir()
            for f in ("select-ports.sh", "sync-urls.sh", "git-update.sh"):
                (root / "scripts" / f).write_text((SCRIPTS_DIR / f).read_text(encoding="utf-8"), encoding="utf-8")
                (root / "scripts" / f).chmod(0o755)

            # Bind an ephemeral socket so select-ports detects it is occupied
            s = sock.socket(sock.AF_INET, sock.SOCK_STREAM)
            s.bind(("127.0.0.1", 0))
            s.listen(1)
            busy_port = s.getsockname()[1]
            try:
                (root / ".env").write_text(
                    f"API_PORT={busy_port}\nHARVESTER_PORT={busy_port + 10}\nDB_PORT={busy_port + 20}\n"
                    f"REDIS_PORT={busy_port + 30}\nPORT={busy_port + 40}\nAUTH_SECRET=abc\n",
                    encoding="utf-8",
                )
                subprocess.run(["bash", str(root / "scripts" / "select-ports.sh")], cwd=root, check=True)
                subprocess.run(["bash", str(root / "scripts" / "sync-urls.sh")], cwd=root, check=True)
                env_txt = (root / ".env").read_text(encoding="utf-8")
                self.assertNotIn(f"API_PORT={busy_port}\n", env_txt)
                self.assertIn("RS_API_BASE_URL=http://localhost:", env_txt)
                fe_env = (root / "frontend" / ".env").read_text(encoding="utf-8")
                self.assertNotIn("AUTH_SECRET", fe_env)
                self.assertIn("EXPO_PUBLIC_API_URL=", fe_env)
            finally:
                s.close()

            subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(root), "remote", "add", "origin", "https://example.invalid/repo.git"], check=True)
            p_git = subprocess.run(["bash", str(root / "scripts" / "git-update.sh")], cwd=root, capture_output=True, text=True)
            self.assertEqual(p_git.returncode, 0)
            self.assertIn("Modifications locales non commitees", p_git.stderr)

    def test_target_project_dir_and_strict_vast_filters(self) -> None:
        supervisor_path = SCRIPTS_DIR / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            factory = root / "factory"
            target = root / "external_proj"
            (factory / "config").mkdir(parents=True)
            (factory / "logs" / "history").mkdir(parents=True)
            (target / "backend" / "tests").mkdir(parents=True)
            (factory / "config" / "factory.conf").write_text('TARGET_PROJECT_DIR="../external_proj"\nGPU_QUERY="RTX_5090"\nVAST_STRICT_GPU="true"\nVAST_MAX_DPH="0.75"\n', encoding="utf-8")
            (factory / ".env").write_text("", encoding="utf-8")

            resolved = env_loader.resolve_target_project_dir(factory)
            self.assertEqual(resolved, target.resolve())

            bin_dir = root / "bin"
            bin_dir.mkdir()
            offers_json = json.dumps([
                {"id": 10, "dph_total": 0.17, "num_gpus": 1, "gpu_name": "RTX 3090"},
                {"id": 20, "dph_total": 0.55, "num_gpus": 1, "gpu_name": "RTX 5090"},
            ])
            query_log = root / "vast_queries.txt"
            (bin_dir / "vastai").write_text(
                f"#!/usr/bin/env bash\n"
                f"echo \"$*\" >> '{query_log}'\n"
                f"if [ \"$1\" = \"search\" ]; then printf '%s\\n' '{offers_json}'; exit 0; fi\n"
                f"if [ \"$1\" = \"show\" ] && [ \"$2\" = \"instance\" ]; then echo '{{\"actual_status\":\"exited\"}}'; exit 0; fi\n",
                encoding="utf-8",
            )
            (bin_dir / "vastai").chmod(0o755)
            cmd = f"""
export PATH="{bin_dir}:$PATH"
export SUPERVISOR_LIBRARY_ONLY=1
export FACTORY_DIR="{factory}"
source "{supervisor_path}"
pick_offer
printf 'PROJECT=%s|OFFER=%s\n' "$PROJECT_DIR" "$OFFER_ID"
INSTANCE_ID=999
SSH_TIMEOUT_SEC=30
if wait_for_ssh; then echo "SHOULD_FAIL_FAST"; exit 1; fi
INSTANCE_ID=""
echo "FAIL_FAST_OK"
"""
            proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertIn(f"PROJECT={target.resolve()}|OFFER=20", proc.stdout)
            self.assertIn("FAIL_FAST_OK", proc.stdout)
            self.assertIn("gpu_name=RTX_5090", query_log.read_text(encoding="utf-8"))

    def test_numbered_doc_chapters_resolution_python_and_bash(self) -> None:
        import improvement_loop

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs = root / "docs"
            docs.mkdir()
            (root / "config").mkdir()
            (root / "logs").mkdir()
            (root / "backend").mkdir()
            (root / "backend" / "app.ts").write_text("export const v = 1\n", encoding="utf-8")
            (root / "config" / "factory.conf").write_text("", encoding="utf-8")
            (root / ".env").write_text("HOST_PLANNER_MODE=deterministic\n", encoding="utf-8")

            # Sans chapitres numerotes -> repli legacy
            self.assertEqual(env_loader.resolve_doc_file(docs, "NEXT_SPRINT.md", for_write=True).name, "NEXT_SPRINT.md")

            # Avec chapitres numerotes 00..10 -> resolution sur les chapitres
            (docs / "00_MESSAGE_INITIAL_IA.md").write_text("# Init IA\n", encoding="utf-8")
            (docs / "01_WHITE_PAPER.md").write_text("# Ch1\n", encoding="utf-8")
            (docs / "03_CULTURE_COPIER_ET_FAIRE_MIEUX.md").write_text("# Ch3\nS=(I*A)/E\n", encoding="utf-8")
            (docs / "04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md").write_text("# Ch4\nTDAH-Friendly\n", encoding="utf-8")
            (docs / "05_ARCHITECTURE.md").write_text("# Ch5\n", encoding="utf-8")

            self.assertEqual(env_loader.resolve_doc_file(docs, "WHITE_PAPER.md").name, "01_WHITE_PAPER.md")
            self.assertEqual(env_loader.resolve_doc_file(docs, "GUIDE_UX_UI_TDAH_ZERO_FRICTION.md").name, "04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md")
            self.assertEqual(env_loader.resolve_doc_file(docs, "NEXT_SPRINT.md", for_write=True).name, "08_NEXT_SPRINT.md")

            self.assertEqual(neo_doc_planner.main(["--workdir", str(root)]), 0)
            self.assertTrue((docs / "08_NEXT_SPRINT.md").exists())
            self.assertFalse((docs / "NEXT_SPRINT.md").exists())
            sprint_out = (docs / "08_NEXT_SPRINT.md").read_text(encoding="utf-8")
            self.assertIn("Anti-Akira", sprint_out)
            self.assertIn("TDAH-Friendly", sprint_out)
            planner_ctx = (root / "logs" / "neo_planner_context.txt").read_text(encoding="utf-8")
            self.assertIn("CULTURE_COPIER_ET_FAIRE_MIEUX", planner_ctx)
            self.assertIn("GUIDE_UX_UI_TDAH_ZERO_FRICTION", planner_ctx)

            self.assertEqual(improvement_loop.main(["--workdir", str(root), "--sync", "--update-sprint"]), 0)
            self.assertTrue((docs / "07_IMPROVEMENT_AUDIT.md").exists())
            self.assertFalse((docs / "IMPROVEMENT_AUDIT.md").exists())

            common_sh = SCRIPTS_DIR / "common.sh"
            bash_res = subprocess.run(
                ["bash", "-c", f'source "{common_sh}"; basename "$(resolve_doc_path "{docs}" "CYCLE_REPORT.md")"'],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(bash_res.stdout.strip(), "09_CYCLE_REPORT.md")

    def test_preflight_detects_missing_keys_stage_and_doc_mismatches(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            factory = root / "ai-hybrid-factory"
            fake_home = root / "home"
            new_proj = root / "brand_new_app"
            (factory / "config").mkdir(parents=True)
            (factory / "docs").mkdir(parents=True)
            (fake_home / ".ssh").mkdir(parents=True)
            new_proj.mkdir()
            (new_proj / ".git").mkdir()
            (root / ".git").mkdir()
            (root / ".gitignore").write_text("", encoding="utf-8")
            (factory / "config" / "factory.conf").write_text('TARGET_PROJECT_DIR="../brand_new_app"\n', encoding="utf-8")
            # Intentionally no .env, no keys, no SSH key, stale sprint doc mentioning OldProject
            (factory / "docs" / "08_NEXT_SPRINT.md").write_text("# OldProject Sprint\n", encoding="utf-8")

            report = env_loader.inspect_environment_preflight(factory, home_dir=fake_home)
            self.assertFalse(report["env_file_exists"])
            self.assertFalse(report["keys"]["vast_api_key"])
            self.assertFalse(report["keys"]["ssh_public_key"])
            self.assertEqual(report["target"]["stage"], "empty")
            self.assertFalse(report["target"]["ignored_by_dev_gitignore"])
            human_blob = " ".join(report["action_required_from_human"])
            docs_blob = " ".join(report["docs_to_adapt"])
            self.assertIn("VAST_API_KEY", human_blob)
            self.assertIn("SSH", human_blob)
            self.assertIn("brand_new_app", docs_blob)
            self.assertIn("empty", docs_blob)
            self.assertIn("08_NEXT_SPRINT.md", docs_blob)

            # Now configure keys, .env, .gitignore, SSH key and check clean CLI --preflight
            (factory / ".env").write_text(
                'TARGET_PROJECT_DIR="../brand_new_app"\nVAST_API_KEY="real_vast_key_123456"\nAUTH_SECRET="0123456789abcdef"\nPROJECT_SUBJECT="brand_new_app CLI"\n',
                encoding="utf-8",
            )
            (root / ".gitignore").write_text("/brand_new_app/\n", encoding="utf-8")
            (fake_home / ".config" / "vastai").mkdir(parents=True)
            (fake_home / ".config" / "vastai" / "vast_api_key").write_text("real_vast_key_123456", encoding="utf-8")
            (fake_home / ".ssh" / "id_ed25519.pub").write_text("ssh-ed25519 AAAA test@host\n", encoding="utf-8")
            (new_proj / "main.py").write_text("print('ok')\n", encoding="utf-8")
            (new_proj / "test_main.py").write_text("assert True\n", encoding="utf-8")
            (factory / "docs" / "08_NEXT_SPRINT.md").write_text("# Sprint brand_new_app\n", encoding="utf-8")

            report2 = env_loader.inspect_environment_preflight(factory, home_dir=fake_home)
            self.assertTrue(report2["env_file_exists"])
            self.assertTrue(report2["keys"]["vast_api_key"])
            self.assertTrue(report2["keys"]["ssh_public_key"])
            self.assertEqual(report2["target"]["stage"], "mature")
            self.assertEqual(report2["action_required_from_human"], [])
            self.assertEqual(report2["docs_to_adapt"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
