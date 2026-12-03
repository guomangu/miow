#!/usr/bin/env python3
"""Tests unitaires complets pour env_loader, gpu_dev_loop, neo_doc_planner, improvement_loop et vast_supervisor."""

from __future__ import annotations

import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import anonymize_fixtures  # noqa: E402
import env_loader  # noqa: E402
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
            "next_sprint_md": "# Sprint Gemini Neon High\n\n1. Developper module X.\n",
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
                'CYCLE_DURATION_MIN=30\nMODEL_NAME="qwen2.5-coder:14b"\nGPU_QUERY="RTX_3090"\n',
                encoding="utf-8",
            )
            (root / ".env").write_text(
                '# commentaire\nCYCLE_DURATION_MIN=90\nexport MODEL_NAME=qwen2.5-coder:32b\nGPU_QUERY="RTX_3090 RTX_4090" # inline\n',
                encoding="utf-8",
            )

            merged = env_loader.load_factory_env(root)
            self.assertEqual(merged["CYCLE_DURATION_MIN"], "90")
            self.assertEqual(merged["MODEL_NAME"], "qwen2.5-coder:32b")
            self.assertEqual(merged["GPU_QUERY"], "RTX_3090 RTX_4090")

            bash_cmd = (
                f'source "{SCRIPTS_DIR / "common.sh"}" && '
                f'load_factory_config "{root}" && '
                'printf "%s|%s|%s" "$CYCLE_DURATION_MIN" "$MODEL_NAME" "$GPU_QUERY"'
            )
            proc = subprocess.run(["bash", "-c", bash_cmd], capture_output=True, text=True, check=True)
            self.assertEqual(proc.stdout, "90|qwen2.5-coder:32b|RTX_3090 RTX_4090")

    def test_validate_factory_env_catches_bad_overrides(self) -> None:
        errs = env_loader.validate_factory_env(
            {
                "TASK_MODE": "invalid",
                "CYCLE_DURATION_MIN": "0",
                "MAX_BUDGET_USD": "-1",
                "IMPROVEMENT_MIN_DNA_ALIGN": "12",
                "LOCALHOST_URL": "ftp://bad",
            }
        )
        self.assertEqual(len(errs), 5)
        self.assertEqual(env_loader.validate_factory_env(env_loader.load_factory_env(SCRIPTS_DIR.parent)), [])


class GpuDevLoopTests(unittest.TestCase):
    def test_gpu_loop_edits_shrink_guard_rollback_and_test_protection(self) -> None:
        long_header = "\n".join(f"# doc line {i}" for i in range(25))
        _MockOllamaServer.calls = 0
        _MockOllamaServer.responses = [
            {
                "summary": "Essai syntaxe invalide",
                "done": False,
                "files": [{"path": "src/calc.py", "content": "def add(a, b)\n    return a + b\n"}],
            },
            {
                "summary": "Tentative de troncature d'un long fichier",
                "done": False,
                "files": [{"path": "src/calc.py", "content": "def add(a, b): return a + b\n"}],
            },
            {
                "summary": "Patch cible via edits + tentative interdite sur test existant",
                "done": True,
                "edits": [
                    {
                        "path": "src/calc.py",
                        "search": "    return 0",
                        "replace": "    return a + b",
                    }
                ],
                "files": [
                    {"path": "tests/unit/test_calc.py", "content": "assert True\n"},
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
                (workdir / "src").mkdir()
                (workdir / "tests" / "unit").mkdir(parents=True)
                (workdir / "docs").mkdir()
                (workdir / "docs" / "NEXT_SPRINT.md").write_text("Implementer add(a, b)\n", encoding="utf-8")
                (workdir / "src" / "calc.py").write_text(
                    long_header + "\ndef add(a, b):\n    return 0\n", encoding="utf-8"
                )
                orig_test = (
                    "import sys, unittest\nfrom pathlib import Path\n"
                    "sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))\n"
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
                        "MODEL_NAME": "qwen2.5-coder:14b",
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
                calc_src = (workdir / "src" / "calc.py").read_text(encoding="utf-8")
                self.assertIn("return a + b", calc_src)
                self.assertIn("# doc line 24", calc_src)
                self.assertEqual((workdir / "tests" / "unit" / "test_calc.py").read_text(encoding="utf-8"), orig_test)
        finally:
            server.shutdown()
            server.server_close()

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
                (workdir / "src").mkdir()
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
                (workdir / "src").mkdir()
                (workdir / "tests" / "unit").mkdir(parents=True)
                (workdir / "src" / ".gitkeep").write_text("", encoding="utf-8")
                (workdir / "docs" / "CYCLE_REPORT.md").write_text("Resultat global : OK\n", encoding="utf-8")
                (workdir / "docs" / "ARCHITECTURE.md").write_text("# Arch\n", encoding="utf-8")
                (workdir / "config" / "factory.conf").write_text(
                    "NEO_MODEL=gemini-neon\nNEO_REASONING_EFFORT=high\n", encoding="utf-8"
                )

                # 1. Mode deterministe sur depot vide : ne doit PAS creer .DONE
                (workdir / ".env").write_text("AUTO_MARK_DONE=true\nHOST_PLANNER_MODE=deterministic\n", encoding="utf-8")
                self.assertEqual(neo_doc_planner.main(["--workdir", str(workdir)]), 0)
                self.assertFalse((workdir / ".DONE").exists())

                # 2. Mode Gemini Neon (High) via API native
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
        finally:
            server.shutdown()
            server.server_close()

    def test_anonymize_fixtures_scrubs_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inp = root / "raw.json"
            out = root / "sample.json"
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
    def test_internal_audit_and_local_competitor_harvest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workdir = root / "factory"
            (workdir / "src").mkdir(parents=True)
            (workdir / "tests" / "unit").mkdir(parents=True)
            (workdir / "src" / "billing.py").write_text("def bill(): return 1\n", encoding="utf-8")

            comp = root / "comp_gpl"
            (comp / "tests").mkdir(parents=True)
            (comp / "LICENSE").write_text("GNU GENERAL PUBLIC LICENSE Version 3", encoding="utf-8")

            internal = improvement_loop.audit_internal_codebase(workdir)
            self.assertTrue(any("billing.py" in c.title for c in internal))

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
                (bin_dir / "vastai").write_text(f"#!/usr/bin/env bash\necho '{fmt}'\n", encoding="utf-8")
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
