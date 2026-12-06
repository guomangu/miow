#!/usr/bin/env python3
"""Tests unitaires pour le moteur multi-agent GPU (gpu_context, gpu_runners, gpu_planner, gpu_multiagent)."""

from __future__ import annotations

import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import gpu_context  # noqa: E402
import gpu_dev_loop  # noqa: E402
import gpu_multiagent  # noqa: E402
import gpu_planner  # noqa: E402
import gpu_runners  # noqa: E402
import gpu_transactions  # noqa: E402
import repo_map  # noqa: E402


class _MultiRoleMockServer(http.server.BaseHTTPRequestHandler):
    tags_models: list[str] = ["qwen2.5-coder:32b"]
    lock = threading.Lock()
    chat_calls: list[str] = []
    recorded_messages: list[list[dict[str, str]]] = []
    fail_qa_audit: bool = False
    inspect_first: bool = False

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/tags":
            payload = {"models": [{"name": m} for m in type(self).tags_models]}
        elif self.path == "/v1/models":
            payload = {"data": [{"id": m} for m in type(self).tags_models]}
        else:
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        req = json.loads(self.rfile.read(length).decode("utf-8"))
        msgs = req.get("messages", [{}])
        sys_msg = msgs[0].get("content", "")
        usr_msg = msgs[1].get("content", "") if len(msgs) > 1 else ""
        combined = f"{sys_msg}\n{usr_msg}"

        with type(self).lock:
            type(self).chat_calls.append(sys_msg[:40])
            type(self).recorded_messages.append(msgs)
            call_count = len(type(self).chat_calls)

        if "GPU Sprint Planner" in sys_msg:
            if call_count <= 2:
                reply = {
                    "diagnosis": "Creer un helper pur dans backend et frontend",
                    "done": False,
                    "sprint_title": "Micro-sprint parallelise",
                    "contract_goal": "",
                    "tasks": [
                        {"worker": "backend", "scope": ["backend"], "goal": "Creer backend/src/ping.py"},
                        {"worker": "frontend", "scope": ["frontend"], "goal": "Creer frontend/src/ping.py"},
                    ],
                }
            else:
                reply = {"diagnosis": "Tout est complet", "done": True, "sprint_title": "Fin", "contract_goal": "", "tasks": []}
        elif "Senior QA & Security Auditor" in sys_msg:
            if type(self).fail_qa_audit:
                reply = {"approved": False, "summary": "Defaut QA simule", "defects": [{"worker": "backend", "severity": "high", "file": "backend/src/ping.py", "detail": "Manque docstring"}]}
            else:
                reply = {"approved": True, "summary": "Diff conforme et propre", "defects": []}
        elif "Worker `backend`" in combined:
            if type(self).inspect_first and "INSPECTION_RESULTS" not in combined:
                reply = {"diagnosis": "Lire schema avant edit", "read_files": [{"path": "docs/WHITE_PAPER.md", "start": 1, "end": 5}]}
            else:
                reply = {
                    "diagnosis": "Ajout backend/src/ping.py",
                    "summary": "Backend ping OK",
                    "done": True,
                    "files": [{"path": "backend/src/ping.py", "content": "def ping() -> str:\n    return 'pong'\n"}],
                }
        elif "Worker `frontend`" in combined:
            reply = {
                "diagnosis": "Ajout frontend/src/ping.py",
                "summary": "Frontend ping OK",
                "done": True,
                "files": [{"path": "frontend/src/ping.py", "content": "def ui_ping() -> str:\n    return 'ui-pong'\n"}],
            }
        else:
            reply = {"diagnosis": "noop", "summary": "noop", "done": True, "edits": [], "files": []}

        body = json.dumps({"message": {"content": json.dumps(reply)}}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class GpuMultiAgentTests(unittest.TestCase):
    def test_llm_health_probe_selects_api_by_engine_and_reports_down_state(self) -> None:
        response = mock.MagicMock()
        response.__enter__.return_value.status = 200
        with mock.patch.object(gpu_multiagent, "urlopen_no_proxy", return_value=response) as probe:
            self.assertEqual(gpu_multiagent._llm_endpoint_ready("http://127.0.0.1:11434", "ollama"), (True, ""))
            self.assertEqual(gpu_multiagent._llm_endpoint_ready("http://127.0.0.1:8000/v1", "openai"), (True, ""))
        self.assertEqual(probe.call_args_list[0].args[0], "http://127.0.0.1:11434/api/tags")
        self.assertEqual(probe.call_args_list[1].args[0], "http://127.0.0.1:8000/v1/models")

        with mock.patch.object(gpu_multiagent, "urlopen_no_proxy", side_effect=OSError("connection refused")):
            ready, reason = gpu_multiagent._llm_endpoint_ready("http://127.0.0.1:11434", "ollama")
        self.assertFalse(ready)
        self.assertIn("connection refused", reason)

    def test_llm_endpoint_wait_allows_watchdog_restart_within_bound(self) -> None:
        now = [0.0]
        probes = [0]
        messages: list[str] = []

        def probe(_url: str, _style: str) -> tuple[bool, str]:
            probes[0] += 1
            if probes[0] < 7:
                return False, "connection refused"
            return True, ""

        def sleep(seconds: float) -> None:
            now[0] += seconds

        with mock.patch.object(gpu_multiagent.time, "monotonic", side_effect=lambda: now[0]):
            ready, reason = gpu_multiagent._wait_for_llm_endpoint(
                "http://127.0.0.1:11434", "ollama", 30, messages.append,
                probe_fn=probe, sleep_fn=sleep,
            )

        self.assertTrue(ready)
        self.assertEqual(reason, "")
        self.assertEqual(probes[0], 7)
        self.assertEqual(now[0], 18.0)
        self.assertEqual(len(messages), 6)

    def test_worker_failure_summary_prefers_root_cause_over_code_context(self) -> None:
        error = (
            "STUCK_WARNING: meme erreur\n"
            "  error: res.ok ? null : `HTTP ${res.status}`,\n"
            "Error [ERR_MODULE_NOT_FOUND]: Cannot find package 'vitest' imported from tests/a.test.ts"
        )
        self.assertIn("Cannot find package 'vitest'", gpu_multiagent._worker_failure_summary(error))

    def test_worker_failure_summary_reports_policy_guard_directly(self) -> None:
        error = "STUCK_WARNING: meme erreur\nINTERDIT : mode replace_file sur ce fichier. Utilise search/replace."
        self.assertTrue(gpu_multiagent._worker_failure_summary(error).startswith("INTERDIT :"))

    def test_worker_failure_summary_ignores_nonfatal_vite_hint_for_empty_edit(self) -> None:
        error = "Vite config warning\nSet `VITE_CONFIG_NATIVE_IGNORE_WARNING=true` to suppress this warning."
        summary = gpu_multiagent._worker_failure_summary(error, "write_first")
        self.assertIn("Contrat Write-First viole", summary)
        self.assertNotIn("VITE_CONFIG_NATIVE_IGNORE_WARNING", summary)

    def test_qa_fix_allows_only_changed_files_and_typed_siblings(self) -> None:
        allowed = gpu_multiagent._qa_fix_allowed_paths(
            "harvester", ["harvester/src/core/webhook-delivery.ts", "backend/src/lib/retry.ts"]
        )
        self.assertIn("harvester/src/core/webhook-delivery.ts", allowed)
        self.assertIn("harvester/src/core/*.ts", allowed)
        self.assertIn("harvester/tests/**", allowed)
        self.assertNotIn("backend/src/lib/retry.ts", allowed)
        self.assertFalse(any(path == "harvester/**" for path in allowed))
        self.assertTrue(gpu_dev_loop._matches_allowed_path("harvester/src/core/log-backup.ts", allowed))
        self.assertFalse(gpu_dev_loop._matches_allowed_path("harvester/src/other/log-backup.ts", allowed))

    def test_qa_rejection_requires_cycle_to_remain_unverified(self) -> None:
        self.assertFalse(gpu_multiagent._qa_outcome_verified({"approved": False}))
        self.assertTrue(gpu_multiagent._qa_outcome_verified({"approved": False}, {"approved": True}))
        self.assertTrue(gpu_multiagent._qa_outcome_verified({"approved": True}, {"approved": False}))

    def test_failure_learning_classifies_errors_and_blocks_baseline_retry(self) -> None:
        imported = gpu_multiagent._failure_learning(
            "backend", "scoped_checks", "Error [ERR_MODULE_NOT_FOUND]: Cannot find package 'vitest'"
        )
        self.assertEqual(imported["category"], "test_runner_mismatch")
        self.assertTrue(imported["retryable"])
        self.assertIn("node:test", imported["remediation"])
        imported_again = gpu_multiagent._failure_learning(
            "backend", "scoped_checks",
            "Error [ERR_MODULE_NOT_FOUND]: Cannot find package 'vitest' imported from /tmp/factory_wt_991/backend/tests/a.test.ts:18:4",
        )
        imported_first = gpu_multiagent._failure_learning(
            "backend", "scoped_checks",
            "Error [ERR_MODULE_NOT_FOUND]: Cannot find package 'vitest' imported from /tmp/factory_wt_12/backend/tests/a.test.ts:8:2",
        )
        self.assertEqual(imported_first["signature"], imported_again["signature"])
        baseline = gpu_multiagent._failure_learning("backend", "infra_baseline", "tsc missing")
        self.assertFalse(baseline["retryable"])
        feedback = gpu_multiagent._retry_feedback(imported)
        self.assertIn(imported["signature"], feedback)
        self.assertIn(imported["remediation"], feedback)

    def test_failure_learning_gives_actionable_feedback_for_root_causes(self) -> None:
        api_break = gpu_multiagent._failure_learning(
            "harvester", "apply", "Rollback: Export(s) requis importe(s) ailleurs supprimes: retryDelayMs"
        )
        self.assertEqual(api_break["category"], "public_api_break")
        self.assertIn("conserver les exports", api_break["remediation"])

        default_import = gpu_multiagent._failure_learning(
            "frontend", "scoped_checks",
            'src/app/_layout.tsx(11,10): error TS2614: Module "expo-router/head" has no exported member "Head". Did you mean to use "import Head from \'expo-router/head\'" instead?',
        )
        self.assertEqual(default_import["category"], "invalid_import_or_export")
        self.assertIn("import par defaut", default_import["remediation"])

        syntax = gpu_multiagent._failure_learning(
            "frontend", "scoped_checks", "src/app/login.tsx(59,3): error TS1109: Expression expected"
        )
        self.assertEqual(syntax["category"], "typescript_syntax_error")
        self.assertIn("premiere erreur TypeScript/JSX", syntax["remediation"])

    def test_blocked_qa_patch_is_suppressed_even_with_unmerged_sandbox_diff(self) -> None:
        blocked = {
            "passed": False,
            "changed": ["frontend/src/app/login.tsx"],
            "last_error": "Rollback apres erreur : Bloc 'search' introuvable dans frontend/src/app/login.tsx",
        }
        self.assertTrue(gpu_multiagent._should_suppress_qa_failure("apply", blocked))
        self.assertFalse(gpu_multiagent._should_suppress_qa_failure("apply", {**blocked, "passed": True}))
        self.assertFalse(gpu_multiagent._should_suppress_qa_failure(
            "apply", {**blocked, "last_error": "test de composant en echec"}
        ))
        self.assertTrue(gpu_multiagent._should_suppress_qa_failure(
            "write_first", {"passed": False, "changed": [], "last_error": "identique au fichier source"}
        ))
        self.assertFalse(gpu_multiagent._should_suppress_qa_failure(
            "write_first", {"passed": False, "changed": ["frontend/src/app/login.tsx"], "last_error": "identique au fichier source"}
        ))

    def test_approved_qa_task_is_suppressed_only_for_a_merged_worker(self) -> None:
        task = {
            "worker": "frontend",
            "qa_defect_keys": ["defect-key"],
            "qa_report_timestamp": "2026-12-06T00:00:00Z",
        }
        event = gpu_multiagent._qa_resolution_event(task, ["frontend/src/app/login.tsx"])
        self.assertIsNotNone(event)
        self.assertTrue(event["suppress_qa_for_report"])
        self.assertEqual(event["qa_defect_keys"], ["defect-key"])
        self.assertIsNone(gpu_multiagent._qa_resolution_event(task, ["backend/src/health.ts"]))
        self.assertIsNone(gpu_multiagent._qa_resolution_event({"worker": "frontend"}, ["frontend/src/app/login.tsx"]))

    def test_final_verification_failure_is_logged_and_preserved_in_result(self) -> None:
        logs: list[str] = []
        result = gpu_multiagent._final_session_result(
            False,
            "frontend typecheck failed: TS2307 missing module",
            False,
            "Sprint passe",
            ["frontend/src/app/login.tsx"],
            logs.append,
        )
        self.assertEqual(result[0], 1)
        self.assertEqual(result[1], ["frontend/src/app/login.tsx"])
        self.assertIn("TS2307", result[2])
        self.assertTrue(any("TS2307" in line for line in logs))

        rewrite = gpu_multiagent._failure_learning(
            "frontend", "apply", "INTERDIT : mode replace_file sur ce fichier; utilise search/replace"
        )
        self.assertEqual(rewrite["category"], "unsafe_large_rewrite")

    def test_structured_failure_memory_returns_worker_scoped_lessons(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wd = Path(tmp)
            event = gpu_multiagent._failure_learning("harvester", "scoped_checks", "not ok 1 - jitter")
            gpu_context.record_gpu_memory(wd, failure_event=event)
            self.assertIn("jitter", gpu_context.recent_failure_lessons(wd, "harvester"))
            self.assertEqual(gpu_context.recent_failure_lessons(wd, "frontend"), "")

    def test_existing_large_targets_get_patch_guidance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "backend" / "src" / "router.ts"
            target.parent.mkdir(parents=True)
            target.write_text("\n".join(f"line {i}" for i in range(40)), encoding="utf-8")
            guidance = gpu_multiagent._edit_size_guidance(root, ["backend/src/router.ts"])
            self.assertIn("40 lignes", guidance)
            self.assertIn("search/replace", guidance)

    def test_blocked_large_rewrite_feedback_includes_file_and_edit_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = Path(tmp) / "sandbox"
            sandbox.mkdir()
            target = sandbox / "frontend" / "src" / "form-field.tsx"
            target.parent.mkdir(parents=True)
            source = "\n".join(f"const line{i} = {i};" for i in range(30))
            target.write_text(source, encoding="utf-8")
            feedback = gpu_multiagent._blocked_rewrite_feedback(
                sandbox,
                "Reecriture complete interdite pour frontend/src/form-field.tsx (30 lignes > 20)",
            )
            outside = Path(tmp) / "private.ts"
            outside.write_text("never expose this content", encoding="utf-8")
            traversal_feedback = gpu_multiagent._blocked_rewrite_feedback(
                sandbox,
                "Reecriture complete interdite pour ../private.ts (30 lignes > 20)",
            )

        self.assertIn("edits[]", feedback)
        self.assertIn("40 caractères", feedback)
        self.assertIn("N'envoie pas ce fichier dans `files`", feedback)
        self.assertIn(source[:80], feedback)
        self.assertNotIn("never expose this content", traversal_feedback)

    def test_worker_prompt_forbids_full_rewrite_of_existing_files_over_20_lines(self) -> None:
        messages = gpu_multiagent.build_worker_messages(
            "frontend", ("frontend",), "Corriger le composant", "", "", 1, 3
        )
        prompt = "\n".join(message["content"] for message in messages)
        self.assertIn("plus de 20 lignes", prompt)
        self.assertIn("les champs `search` et `replace`", prompt)
        self.assertIn("sans champ `mode`", prompt)
        self.assertIn("n'ajoute pas `mode=search_replace` (absent du schema)", prompt.lower())
        self.assertNotIn("FULL_REWRITE_MAX_LINES (150) : reecriture complete", prompt)
        self.assertIn("au moins 40 caracteres", prompt)
        self.assertIn("`replace_file` et `files` sont interdits", prompt)
        self.assertIn("`create_file` est reserve a un chemin qui n'existe pas encore", prompt)
        self.assertIn("ne renvoie jamais un fichier existant", prompt)
        self.assertIn("choisis une autre petite correction", prompt)

    def test_harvester_worker_prompt_requires_deterministic_jitter_tests(self) -> None:
        messages = gpu_multiagent.build_worker_messages(
            "harvester", ("harvester",), "Ajouter le backoff", "", "", 1, 3
        )
        prompt = "\n".join(message["content"] for message in messages)
        self.assertIn("injecte une source aleatoire deterministe", prompt)
        self.assertIn("plafond final inclus", prompt)

    def test_worker_prompt_requires_existing_test_imports(self) -> None:
        messages = gpu_multiagent.build_worker_messages(
            "backend", ("backend",), "Ajouter tests", "", "", 1, 3
        )
        prompt = "\n".join(message["content"] for message in messages)
        self.assertIn("modules et les exports existent dans ce worktree", prompt)

    def test_context_surgery_memory_proxy_and_model_detection(self) -> None:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MultiRoleMockServer)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        old_proxy = os.environ.get("http_proxy")
        try:
            os.environ["http_proxy"] = "socks5://127.0.0.1:9999"
            style, model = gpu_context.resolve_llm_endpoint(
                f"http://127.0.0.1:{port}",
                "missing-model",
                style="auto",
                fallbacks_csv="other,qwen2.5-coder:32b",
            )
            self.assertEqual(style, "ollama")
            self.assertEqual(model, "qwen2.5-coder:32b")

            gpu_context.strip_loopback_proxies()
            self.assertNotIn("http_proxy", os.environ)

            with tempfile.TemporaryDirectory() as tmp:
                wd = Path(tmp)
                (wd / "docs").mkdir()
                (wd / "backend" / "src").mkdir(parents=True)
                (wd / "docs" / "WHITE_PAPER.md").write_text("# Vision\nLocal-First", encoding="utf-8")
                (wd / "docs" / "CULTURE_COPIER_ET_FAIRE_MIEUX.md").write_text("# Protocole Copier et Faire Mieux\nS = I * A / E\n", encoding="utf-8")
                (wd / "backend" / "src" / "target.py").write_text("x = 1\n", encoding="utf-8")
                gpu_context.record_gpu_memory(wd, sprint_summary="Sprint 1 OK", failed_attempt="Eviter sleep")

                ctx, _ = gpu_context.collect_scoped_context(wd, ("backend",), last_error="Erreur dans backend/src/target.py")
                self.assertIn("API_CHEATSHEETS", ctx)
                self.assertIn("WHITE_PAPER.md", ctx)
                self.assertIn("CULTURE_COPIER_ET_FAIRE_MIEUX.md", ctx)
                self.assertIn("Sprint 1 OK", ctx)
                self.assertIn("backend/src/target.py", ctx)
                self.assertEqual(gpu_dev_loop._parse_duration_sec("26m", 60), 1560)
                self.assertEqual(gpu_dev_loop._parse_duration_sec("2h", 60), 7200)
        finally:
            if old_proxy is not None:
                os.environ["http_proxy"] = old_proxy
            server.shutdown()
            server.server_close()

    def test_runners_timeout_difflib_isolation_and_static_qa(self) -> None:
        ok, out = gpu_runners.run_cmd(
            [sys.executable, "-c", "import time; time.sleep(3)"],
            Path("."),
            os.environ.copy(),
            timeout_sec=1,
            label="sleep-test",
        )
        self.assertFalse(ok)
        self.assertIn("TIMEOUT", out)

        hint = gpu_runners.format_search_miss_feedback("backend/a.ts", "const a = 1\nconst helloWorld = 42\nconst b = 2\n", "const helloWrld = 42")
        self.assertIn("helloWorld", hint)

        iso1 = gpu_runners.prepare_isolated_worker_env({"REDIS_URL": "redis://127.0.0.1:6379"}, "backend", 1)
        iso2 = gpu_runners.prepare_isolated_worker_env({"REDIS_URL": "redis://127.0.0.1:6379"}, "frontend", 2)
        self.assertNotEqual(iso1["REDIS_URL"], iso2["REDIS_URL"])

        with tempfile.TemporaryDirectory() as tmp:
            wd = Path(tmp)
            (wd / "frontend").mkdir()
            (wd / "frontend" / "leak.ts").write_text('const k = "EXPO_PUBLIC_SECRET_KEY"\n', encoding="utf-8")
            (wd / "frontend" / "big.ts").write_text("\n".join("export const x = 1" for _ in range(110)), encoding="utf-8")
            defects = gpu_planner._static_qa_checks(wd, ["frontend/leak.ts", "frontend/big.ts"], max_file_lines=100)
            self.assertEqual(len(defects), 2)
            self.assertEqual(defects[0]["severity"], "critical")

    def test_parallel_multiagent_session_end_to_end(self) -> None:
        _MultiRoleMockServer.chat_calls = []
        _MultiRoleMockServer.recorded_messages = []
        _MultiRoleMockServer.fail_qa_audit = False
        _MultiRoleMockServer.inspect_first = True
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MultiRoleMockServer)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                wd = Path(tmp)
                for sub in ("docs", "backend/src", "harvester/src", "frontend/src", "tests/unit"):
                    (wd / sub).mkdir(parents=True)
                (wd / "docs" / "WHITE_PAPER.md").write_text("# Vision\nLocal-First", encoding="utf-8")
                (wd / "docs" / "NEXT_SPRINT.md").write_text("Creer ping backend et frontend\n", encoding="utf-8")

                rc, changed, note = gpu_multiagent.run_multiagent_session(
                    workdir=wd,
                    base_env={
                        "OLLAMA_NUM_CTX": "8192",
                        "GPU_MAX_MICRO_SPRINTS": "3",
                        "GPU_WORKERS": "3",
                        "GPU_QA_AUDITOR": "true",
                    },
                    api_url=f"http://127.0.0.1:{port}",
                    configured_model="qwen2.5-coder:32b",
                    existing_tests=set(),
                    apply_fn=gpu_dev_loop.apply_plan_with_rollback,
                    full_verify_fn=lambda: (True, "OK"),
                    log_fn=lambda _msg: None,
                    soft_deadline=1e18,
                )
                self.assertEqual(rc, 0, note)
                self.assertIn("backend/src/ping.py", changed)
                self.assertIn("frontend/src/ping.py", changed)
                self.assertTrue((wd / "backend" / "src" / "ping.py").exists())
                self.assertTrue((wd / "frontend" / "src" / "ping.py").exists())
                self.assertTrue((wd / "logs" / "qa_feedback.md").exists())
                mem = gpu_context.load_gpu_memory(wd)
                self.assertTrue(len(mem.get("kv_prefix_hash", "")) == 16)

                # Verifier KV-cache prefix sharing identique entre workers backend & frontend
                worker_msgs = [m for m in _MultiRoleMockServer.recorded_messages if "ACTIVE_TASK" in (m[1].get("content", "") if len(m) > 1 else "")]
                self.assertGreaterEqual(len(worker_msgs), 2)
                self.assertEqual(worker_msgs[0][0]["content"], worker_msgs[1][0]["content"])
                self.assertTrue(worker_msgs[0][1]["content"].startswith("=== API_CHEATSHEETS"))
        finally:
            _MultiRoleMockServer.inspect_first = False
            server.shutdown()
            server.server_close()

    def test_planner_rejects_factory_operations_for_product_workers(self) -> None:
        invalid_plan = {
            "diagnosis": "Preflight Vast",
            "done": False,
            "sprint_title": "Preflight RTX 3090",
            "contract_goal": "",
            "tasks": [
                {
                    "worker": "backend",
                    "scope": ["backend"],
                    "goal": "Valider le préflight réseau sur l'instance RTX 3090",
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            wd = Path(tmp)
            (wd / "backend").mkdir()
            (wd / "docs").mkdir()
            (wd / "docs" / "NEXT_SPRINT.md").write_text(
                "Objectifs backend pour le produit.\n", encoding="utf-8"
            )
            with mock.patch.object(gpu_planner, "chat_completion", return_value=invalid_plan) as completion:
                plan = gpu_planner.plan_micro_sprint(
                    wd,
                    "http://127.0.0.1:11434",
                    "mock",
                    sprint_index=1,
                    remaining_sec=120,
                )

        self.assertTrue(gpu_planner._is_factory_operation_goal(invalid_plan["tasks"][0]["goal"]))
        self.assertFalse(plan["done"])
        self.assertEqual(len(plan["tasks"]), 1)
        self.assertTrue(plan["tasks"][0]["goal"].startswith("Choisir une modification de produit"))
        self.assertNotIn("preflight", plan["tasks"][0]["goal"].lower())
        self.assertIn("Vast.ai", completion.call_args.kwargs["messages"][0]["content"])

    def test_deadline_after_sprint_still_runs_final_verification(self) -> None:
        now = [10.0]
        verify_calls = 0

        def fake_worker(_wd, task, _idx, *_args, **_kwargs):
            now[0] = 20.0
            rel = "backend/src/deadline.py"
            return {
                "worker": str(task["worker"]),
                "scope": ("backend",),
                "passed": True,
                "failure_stage": "",
                "changed": [rel],
                "staged_files": {rel: "def deadline_check() -> bool:\n    return True\n"},
                "last_error": "",
            }

        def verify() -> tuple[bool, str]:
            nonlocal verify_calls
            verify_calls += 1
            return True, "OK"

        with tempfile.TemporaryDirectory() as tmp:
            wd = Path(tmp)
            (wd / "backend" / "src").mkdir(parents=True)
            (wd / "docs").mkdir()
            with (
                mock.patch.object(gpu_multiagent, "resolve_llm_endpoint", return_value=("ollama", "mock")),
                mock.patch.object(gpu_multiagent, "_wait_for_llm_endpoint", return_value=(True, "")),
                mock.patch.object(
                    gpu_multiagent,
                    "plan_micro_sprint",
                    return_value={
                        "sprint_title": "Sprint avant deadline",
                        "done": False,
                        "contract_goal": "",
                        "tasks": [{"worker": "backend", "scope": ["backend"], "goal": "Ajouter le fichier"}],
                    },
                ) as planner,
                mock.patch.object(gpu_multiagent, "_run_worker_task", side_effect=fake_worker),
                mock.patch.object(gpu_multiagent.time, "monotonic", side_effect=lambda: now[0]),
            ):
                rc, changed, note = gpu_multiagent.run_multiagent_session(
                    workdir=wd,
                    base_env={
                        "GPU_MAX_MICRO_SPRINTS": "3",
                        "GPU_WORKERS": "1",
                        "GPU_QA_AUDITOR": "false",
                        "GPU_ITERATIVE_EXPANSION": "false",
                        "GPU_WORKER_FAILURE_RETRY_LIMIT": "0",
                    },
                    api_url="http://127.0.0.1:11434",
                    configured_model="mock",
                    existing_tests=set(),
                    apply_fn=gpu_dev_loop.apply_plan_with_rollback,
                    full_verify_fn=verify,
                    log_fn=lambda _msg: None,
                    soft_deadline=15.0,
                )

        self.assertEqual(rc, 0, note)
        self.assertIn("backend/src/deadline.py", changed)
        self.assertEqual(verify_calls, 2, "Sprint validation plus mandatory final validation")
        planner.assert_called_once()

    def test_deadline_during_planning_skips_unstarted_worker(self) -> None:
        now = [10.0]
        verify_calls = 0

        def fake_plan(*_args, **_kwargs):
            now[0] = 20.0
            return {
                "sprint_title": "Sprint planifie trop tard",
                "done": False,
                "contract_goal": "",
                "tasks": [{"worker": "backend", "scope": ["backend"], "goal": "Ajouter le fichier"}],
            }

        def verify() -> tuple[bool, str]:
            nonlocal verify_calls
            verify_calls += 1
            return True, "OK"

        with tempfile.TemporaryDirectory() as tmp:
            wd = Path(tmp)
            (wd / "backend" / "src").mkdir(parents=True)
            (wd / "docs").mkdir()
            with (
                mock.patch.object(gpu_multiagent, "resolve_llm_endpoint", return_value=("ollama", "mock")),
                mock.patch.object(gpu_multiagent, "_wait_for_llm_endpoint", return_value=(True, "")),
                mock.patch.object(gpu_multiagent, "plan_micro_sprint", side_effect=fake_plan) as planner,
                mock.patch.object(gpu_multiagent, "_run_worker_task") as worker,
                mock.patch.object(gpu_multiagent.time, "monotonic", side_effect=lambda: now[0]),
            ):
                rc, changed, note = gpu_multiagent.run_multiagent_session(
                    workdir=wd,
                    base_env={
                        "GPU_MAX_MICRO_SPRINTS": "3",
                        "GPU_WORKERS": "1",
                        "GPU_QA_AUDITOR": "false",
                        "GPU_ITERATIVE_EXPANSION": "false",
                    },
                    api_url="http://127.0.0.1:11434",
                    configured_model="mock",
                    existing_tests=set(),
                    apply_fn=gpu_dev_loop.apply_plan_with_rollback,
                    full_verify_fn=verify,
                    log_fn=lambda _msg: None,
                    soft_deadline=15.0,
                )

        self.assertEqual(rc, 0, note)
        self.assertEqual(changed, [])
        self.assertEqual(verify_calls, 1, "Final verification runs even when planning consumed the remaining time")
        planner.assert_called_once()
        worker.assert_not_called()

    def test_failed_worker_retries_once_with_prior_diagnostic(self) -> None:
        _MultiRoleMockServer.chat_calls = []
        _MultiRoleMockServer.recorded_messages = []
        _MultiRoleMockServer.fail_qa_audit = False
        _MultiRoleMockServer.inspect_first = False
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MultiRoleMockServer)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        calls: list[tuple[str, str]] = []

        def fake_worker(_wd, task, _idx, *_args, **_kwargs):
            worker = str(task["worker"])
            goal = str(task["goal"])
            calls.append((worker, goal))
            if worker == "backend" and len([c for c in calls if c[0] == "backend"]) == 1:
                return {"worker": worker, "scope": ("backend",), "passed": False, "failure_stage": "scoped_checks",
                        "changed": [], "staged_files": {}, "last_error": "not ok 1 - assertion mismatch"}
            rel = f"{worker}/src/retry.py"
            return {"worker": worker, "scope": (worker,), "passed": True, "failure_stage": "", "changed": [rel],
                    "staged_files": {rel: f"# {worker} verified\n"}, "last_error": ""}

        try:
            with tempfile.TemporaryDirectory() as tmp:
                wd = Path(tmp)
                for sub in ("docs", "backend/src", "harvester/src", "frontend/src", "tests/unit"):
                    (wd / sub).mkdir(parents=True)
                (wd / "docs" / "WHITE_PAPER.md").write_text("# Vision", encoding="utf-8")
                (wd / "docs" / "NEXT_SPRINT.md").write_text("Ajouter un helper et tests", encoding="utf-8")
                with mock.patch.object(gpu_multiagent, "_run_worker_task", side_effect=fake_worker):
                    rc, changed, note = gpu_multiagent.run_multiagent_session(
                        workdir=wd,
                        base_env={"OLLAMA_NUM_CTX": "8192", "GPU_MAX_MICRO_SPRINTS": "1", "GPU_WORKERS": "3",
                                  "GPU_QA_AUDITOR": "false", "GPU_ITERATIVE_EXPANSION": "false",
                                  "GPU_WORKER_FAILURE_RETRY_LIMIT": "1"},
                        api_url=f"http://127.0.0.1:{port}", configured_model="qwen2.5-coder:32b",
                        existing_tests=set(), apply_fn=gpu_dev_loop.apply_plan_with_rollback,
                        full_verify_fn=lambda: (True, "OK"), log_fn=lambda _msg: None, soft_deadline=1e18,
                    )
                backend_calls = [goal for worker, goal in calls if worker == "backend"]
                self.assertEqual(len(backend_calls), 2, backend_calls)
                self.assertIn("Echec precedent diagnostique", backend_calls[1])
                self.assertIn("signature", backend_calls[1])
                self.assertEqual(rc, 0, note)
                self.assertIn("backend/src/retry.py", changed)
                events = gpu_context.load_gpu_memory(wd).get("failure_events", [])
                self.assertEqual(events[0]["category"], "scoped_check_failure")
        finally:
            server.shutdown()
            server.server_close()

    def test_transactions_rollback_collisions_and_qa_blocking(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wd = Path(tmp)
            (wd / "backend" / "src" / "db").mkdir(parents=True)
            orig = wd / "backend" / "src" / "existing.ts"
            orig.write_text("export const v = 1\n", encoding="utf-8")
            snap = gpu_transactions.snapshot_workspace(wd)

            # Reject failed workers & detect cross-worker collisions
            merged, collisions, rejected = gpu_transactions.merge_worker_outputs_transactional(
                wd,
                [
                    {"worker": "w1", "passed": True, "staged_files": {"backend/src/existing.ts": "export const v = 2\n", "backend/src/new.ts": "x\n"}},
                    {"worker": "w2", "passed": True, "staged_files": {"backend/src/existing.ts": "export const v = 3\n"}},
                    {"worker": "w3", "passed": False, "staged_files": {"backend/src/bad.ts": "broken\n"}},
                ],
            )
            self.assertIn("w3", rejected)
            self.assertEqual(len(collisions), 1)
            self.assertIn("backend/src/existing.ts", collisions[0])
            self.assertEqual(merged, ["backend/src/new.ts"])
            self.assertFalse((wd / "backend" / "src" / "bad.ts").exists())

            # Rollback restores existing and removes created files
            gpu_transactions.rollback_workspace(wd, snap, merged)
            self.assertFalse((wd / "backend" / "src" / "new.ts").exists())
            self.assertEqual(orig.read_text(encoding="utf-8"), "export const v = 1\n")

            # PolicyGuard étendu + Trap #31 + sql.raw + sed -i
            self.assertFalse(gpu_runners.check_policy_guard("backend/src/db/repo.ts", "await fetch('https://x.test')")[0])
            self.assertFalse(gpu_runners.check_policy_guard("backend/src/db/repo.ts", "sql.raw('SELECT 1')")[0])
            self.assertFalse(gpu_runners.check_policy_guard("backend/a.ts", 'const k = "AKIA1234567890ABCDEF"')[0])
            self.assertFalse(gpu_runners.check_policy_guard("scripts/x.sh", "sed -i 's/a/b/' f.txt")[0])
            self.assertFalse(gpu_runners.check_policy_guard("scripts/x.sh", "foo() {\n  do_a && do_b\n}\n")[0])

            # QA static audit blocks high/critical even when LLM endpoint is down
            (wd / "backend" / "src" / "routes").mkdir(parents=True)
            (wd / "backend" / "src" / "routes" / "secret.ts").write_text("router.get('/api/secret', () => {})\n", encoding="utf-8")
            (wd / "docs").mkdir()
            (wd / "docs" / "openapi.json").write_text('{"openapi":"3.1.0","paths":{}}', encoding="utf-8")
            qa = gpu_planner.audit_diff_with_qa(
                wd,
                ["backend/src/routes/secret.ts"],
                "+router.get('/api/secret')",
                "",
                "http://127.0.0.1:9",
                "missing",
            )
            self.assertFalse(qa["approved"])
            self.assertTrue(any("openapi.json" in d["detail"] for d in qa["defects"]))

            # Static UX TDAH-Friendly QA checks on frontend TSX
            (wd / "frontend" / "src").mkdir(parents=True)
            bad_tsx = wd / "frontend" / "src" / "FormWall.tsx"
            bad_tsx.write_text(
                "export function FormWall() {\n"
                + "".join("  <TextInput />\n" for _ in range(9))
                + "  return <button style={{ textAlign: 'justify' }}>Valider</button>\n}\n",
                encoding="utf-8",
            )
            ux_static = gpu_planner._static_qa_checks(wd, ["frontend/src/FormWall.tsx"], 100)
            ux_details = " ".join(d["detail"] for d in ux_static)
            self.assertIn("Verbe + Objet", ux_details)
            self.assertIn("Mur de champs", ux_details)
            self.assertIn("Texte justifie", ux_details)

            (wd / "docs" / "04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md").write_text("# UX TDAH Guide\nGroupement Fractal\n", encoding="utf-8")
            prefix = gpu_context.build_shared_prefix(wd, max_chars=16000)
            self.assertIn("04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md", prefix)
            self.assertIn("Anti-Akira", gpu_context.SHARED_SYSTEM_PREFIX)

    def test_repo_map_flexible_edit_policy_guard_stuck_and_condenser(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wd = Path(tmp)
            (wd / "backend" / "src" / "routes").mkdir(parents=True)
            (wd / "backend" / "src" / "db").mkdir(parents=True)
            (wd / "backend" / "src" / "db" / "schema.ts").write_text(
                "export const locations = {}\n", encoding="utf-8"
            )
            (wd / "backend" / "src" / "routes" / "health.ts").write_text(
                "import { locations } from '../db/schema.js'\nexport function makeRouter() {}\nrouter.get('/health', () => {})\n",
                encoding="utf-8",
            )
            rmap = repo_map.build_repo_map(wd, ("backend",))
            self.assertIn("REPO_MAP (Symbols)", rmap)
            self.assertIn("locations", rmap)
            self.assertIn("GET /health", rmap)

            # Inspection a la demande (read_files + grep + blocage traversal/.env)
            (wd / ".env").write_text("SECRET=top\n", encoding="utf-8")
            insp = gpu_context.inspect_requested_context(
                wd,
                {
                    "read_files": [{"path": "backend/src/routes/health.ts", "start": 1, "end": 3}, {"path": ".env", "start": 1, "end": 5}],
                    "grep": "makeRouter",
                },
                allowed_dirs=("backend",),
            )
            self.assertIn("makeRouter", insp)
            self.assertNotIn("SECRET=top", insp)

            for i in range(8):
                gpu_context.record_gpu_memory(wd, sprint_summary=f"Sprint {i}", token_delta=(100, 50))
            mem = gpu_context.load_gpu_memory(wd)
            self.assertEqual(len(mem["completed_sprints"]), 6)
            self.assertIn("Sprint 0", mem["condensed_history"])
            self.assertEqual(mem["token_usage"]["calls"], 8)
            self.assertEqual(mem["token_usage"]["prompt_tokens"], 800)

        # Flexible edit: rejects ambiguous match, succeeds with trimmed whitespace tolerance
        ambig = "const x = 1\nconst x = 1\n"
        with self.assertRaises(ValueError) as ctx:
            gpu_runners.apply_flexible_edit("a.ts", ambig, "const x = 1", "const x = 2")
        self.assertIn("ambigu", str(ctx.exception))

        spaced = "function ok() {\n  return 1  \n}\n"
        patched = gpu_runners.apply_flexible_edit("a.ts", spaced, "function ok() {\n  return 1\n}", "function ok() {\n  return 2\n}")
        self.assertIn("return 2", patched)

        # PolicyGuard: blocks secret, sync fetch in backend/src/routes/, and | head in .sh
        self.assertFalse(gpu_runners.check_policy_guard("backend/a.ts", 'const s = "ghp_1234567890123456789012345"')[0])
        self.assertFalse(gpu_runners.check_policy_guard("backend/src/routes/foo.ts", "await fetch('https://x.test')")[0])
        self.assertTrue(gpu_runners.check_policy_guard("backend/src/cms/ai/embeddings.ts", "await fetch('http://127.0.0.1:11434/api/embed')")[0])
        self.assertTrue(gpu_runners.check_policy_guard("backend/src/lib/rate-limit.ts", "await redis.eval(SCRIPT, 1)")[0])
        self.assertFalse(gpu_runners.check_policy_guard("backend/src/lib/bad.ts", "eval('1+1')")[0])
        self.assertFalse(gpu_runners.check_policy_guard("scripts/a.sh", "ls | head -n 5")[0])
        self.assertTrue(gpu_runners.check_policy_guard("harvester/src/http.ts", "await fetch('https://x.test')")[0])
        self.assertFalse(gpu_runners.check_policy_guard(
            "tests/job-backoff.test.ts", "import('vitest')", workspace_scope=("harvester",)
        )[0])
        self.assertFalse(gpu_runners.check_policy_guard(
            "harvester/tests/job-backoff.test.ts", "require('vitest')"
        )[0])
        self.assertTrue(gpu_runners.check_policy_guard(
            "frontend/tests/home.test.tsx", "import { it } from 'vitest'", workspace_scope=("frontend",)
        )[0])

        # StuckDetector: detects same error repeated even with non-empty changed_files
        det = gpu_runners.StuckDetector(limit=3)
        with tempfile.TemporaryDirectory() as tmp2:
            w2 = Path(tmp2)
            (w2 / "a.ts").write_text("v1", encoding="utf-8")
            self.assertFalse(det.observe(w2, ["a.ts"], False, "TypeError at 10ms")[0])
            (w2 / "a.ts").write_text("v2", encoding="utf-8")
            stuck2, _, hint2 = det.observe(w2, ["a.ts"], False, "TypeError at 25ms")
            self.assertFalse(stuck2)
            self.assertIn("STUCK_WARNING", hint2)
            (w2 / "a.ts").write_text("v3", encoding="utf-8")
            stuck3, reason3, _ = det.observe(w2, ["a.ts"], False, "TypeError at 44ms")
            self.assertTrue(stuck3)
            self.assertIn("stalled_same_error", reason3)

    def test_cross_os_common_helpers_and_portable_lock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env_f = root / ".env"
            env_f.write_text("A=1\nAUTH_SECRET=old\n", encoding="utf-8")
            lock_f = root / "test.lock"
            cmd = f"""
source "{SCRIPTS_DIR / 'common.sh'}"
update_env_var "AUTH_SECRET" "new_val" "{env_f}"
update_env_var "NEW_VAR" "ok" "{env_f}"
acquire_portable_lock "{lock_f}"
os_name="$(detect_os_family)"
release_portable_lock
printf '%s' "$os_name"
"""
            proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertIn(proc.stdout.strip(), {"fedora", "debian", "macos", "windows", "linux-other", "unknown"})
            txt = env_f.read_text(encoding="utf-8")
            self.assertIn("AUTH_SECRET=new_val", txt)
            self.assertIn("NEW_VAR=ok", txt)


if __name__ == "__main__":
    unittest.main(verbosity=2)
