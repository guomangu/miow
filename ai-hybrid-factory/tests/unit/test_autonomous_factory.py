#!/usr/bin/env python3
"""Tests unitaires pour env_loader, gpu_dev_loop, neo_doc_planner et anonymize_fixtures."""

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
import gpu_dev_loop  # noqa: E402
import neo_doc_planner  # noqa: E402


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


class _MockNeoServer(http.server.BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        req = json.loads(self.rfile.read(length).decode("utf-8"))
        auth = self.headers.get("Authorization", "")
        model = req.get("model", "")
        reply = {
            "next_sprint_md": f"# Sprint Neo ({model})\n\n1. Implementer API ({auth[:10]}).\n",
            "architecture_note": "Module valide par Neo.",
            "done": True,
            "done_reason": "Validation Neo complete",
        }
        body = json.dumps({"choices": [{"message": {"content": json.dumps(reply)}}]}).encode("utf-8")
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


class GpuDevLoopTests(unittest.TestCase):
    def test_gpu_loop_syntax_rollback_and_test_protection(self) -> None:
        _MockOllamaServer.calls = 0
        _MockOllamaServer.responses = [
            {
                "summary": "Essai syntaxe invalide",
                "done": False,
                "files": [{"path": "src/calc.py", "content": "def add(a, b)\n    return a + b\n"}],
            },
            {
                "summary": "Correction valide avec tentative interdite sur test existant",
                "done": True,
                "files": [
                    {"path": "src/calc.py", "content": "def add(a, b):\n    return a + b\n"},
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
                (workdir / "src" / "calc.py").write_text("def add(a, b):\n    return 0\n", encoding="utf-8")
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
                        "MAX_LOOP_ITER": "4",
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
                self.assertEqual((workdir / "tests" / "unit" / "test_calc.py").read_text(encoding="utf-8"), orig_test)
                self.assertIn("return a + b", (workdir / "src" / "calc.py").read_text(encoding="utf-8"))
                summary = json.loads((workdir / "logs" / "gpu_cycle_summary.json").read_text(encoding="utf-8"))
                self.assertEqual(summary["status"], "success")
        finally:
            server.shutdown()
            server.server_close()


class NeoDocPlannerAndFixturesTests(unittest.TestCase):
    def test_neo_planner_api_and_deterministic_modes(self) -> None:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockNeoServer)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                workdir = Path(tmp)
                (workdir / "config").mkdir()
                (workdir / "docs").mkdir()
                (workdir / "logs").mkdir()
                (workdir / "docs" / "CYCLE_REPORT.md").write_text("Resultat global : OK\n", encoding="utf-8")
                (workdir / "docs" / "ARCHITECTURE.md").write_text("# Arch\n", encoding="utf-8")
                (workdir / "config" / "factory.conf").write_text("NEO_MODEL=neo\n", encoding="utf-8")
                (workdir / ".env").write_text(
                    f"NEO_API_URL=http://127.0.0.1:{port}/v1\n"
                    "NEO_API_KEY=real-secret-token\n"
                    "NEO_MODEL=neo-pro\n"
                    "AUTO_MARK_DONE=true\n",
                    encoding="utf-8",
                )
                rc = neo_doc_planner.main(["--workdir", str(workdir)])
                self.assertEqual(rc, 0)
                sprint = (workdir / "docs" / "NEXT_SPRINT.md").read_text(encoding="utf-8")
                self.assertIn("Sprint Neo (neo-pro)", sprint)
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
