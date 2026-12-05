#!/usr/bin/env python3
"""Diagnostics de tests : un echec generique `test failed` doit exposer sa cause reelle."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import gpu_runners  # noqa: E402

GENERIC = {
    "test_file": "tests/a.test.ts",
    "full_name": "tests/a.test.ts",
    "message": "failureType: 'testCodeFailure' | error: 'test failed' | code: 'ERR_TEST_FAILURE'",
}


class GenericNodeErrorTests(unittest.TestCase):
    def test_generic_message_detected(self) -> None:
        self.assertTrue(gpu_runners.node_errors_are_generic([GENERIC]))

    def test_concrete_message_not_generic(self) -> None:
        concrete = {**GENERIC, "message": "SyntaxError: does not provide an export named 'x'"}
        self.assertFalse(gpu_runners.node_errors_are_generic([concrete]))
        self.assertFalse(gpu_runners.node_errors_are_generic([]))

    def test_excerpt_keeps_assertion_and_location(self) -> None:
        tap = "not ok 1 - a\n  error: 'test failed'\n    AssertionError: expected 3 to equal 4\n    at file:///x/a.test.ts:12:5\nok 2 - b\n"
        excerpt = gpu_runners.extract_failure_excerpt(tap)
        self.assertIn("AssertionError: expected 3 to equal 4", excerpt)
        self.assertIn("a.test.ts:12:5", excerpt)
        self.assertNotIn("ok 2", excerpt)

    def test_nested_subtest_failure_exposes_child_assertion(self) -> None:
        tap = (
            "# Subtest: webhook worker\n"
            "    # Subtest: retries with bounded delay\n"
            "    not ok 1 - retries with bounded delay\n"
            "      failureType: 'testCodeFailure'\n"
            "      error: |-\n"
            "        AssertionError: expected 120000 to equal 90000\n"
            "        at file:///repo/worker.test.ts:18:7\n"
            "      code: 'ERR_ASSERTION'\n"
            "not ok 1 - webhook worker\n"
            "  failureType: 'subtestsFailed'\n"
            "  error: '1 subtest failed'\n"
        )
        errors = gpu_runners.parse_node_test_errors(tap)
        self.assertGreaterEqual(len(errors), 2)
        self.assertTrue(any("retries with bounded delay" in e["full_name"] for e in errors))
        self.assertIn("AssertionError: expected 120000 to equal 90000", gpu_runners.extract_failure_excerpt(tap))

    def test_failure_summary_prefers_assertion_over_tap_parent(self) -> None:
        import gpu_multiagent

        summary = gpu_multiagent._worker_failure_summary(
            "not ok 1 - webhook worker\nerror: '1 subtest failed'\n"
            "AssertionError: expected 120000 to equal 90000"
        )
        self.assertIn("AssertionError", summary)
        self.assertNotIn("not ok", summary)


class VitestSummaryTests(unittest.TestCase):
    def test_noise_is_filtered_and_cause_kept(self) -> None:
        out = (
            "JSON report written to /tmp/x/vitest-report.json\n"
            "(!) Your Vite config uses features unsupported by `configLoader: 'native'`\n"
            "Error: Failed to resolve import \"@/missing\" from src/a.tsx\n"
        )
        summary = gpu_runners.vitest_failure_summary(out)
        self.assertIn("Failed to resolve import", summary)
        self.assertNotIn("JSON report", summary)

    def test_only_noise_has_fallback(self) -> None:
        self.assertTrue(gpu_runners.vitest_failure_summary("JSON report written to x\n"))


class VitestSuiteMessageTests(unittest.TestCase):
    def test_collection_error_message_is_reported(self) -> None:
        import json
        import tempfile

        report = {"testResults": [{"name": "a.test.tsx", "status": "failed", "assertionResults": [],
                                   "message": "Failed to resolve import \"./missing\"\n at x"}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r.json"
            path.write_text(json.dumps(report))
            errors = gpu_runners.parse_vitest_json(path)
        self.assertEqual(len(errors), 1)
        self.assertIn("Failed to resolve import", errors[0]["message"])


class YamlBlockErrorTests(unittest.TestCase):
    def test_block_scalar_message_is_captured(self) -> None:
        tap = (
            "    not ok 1 - retry si HTTP 500\n"
            "      ---\n"
            "      duration_ms: 1.2\n"
            "      failureType: 'testCodeFailure'\n"
            "      error: |-\n"
            "        Expected values to be strictly equal:\n"
            "        \n"
            "        200 !== 500\n"
            "      code: 'ERR_ASSERTION'\n"
            "      ...\n"
        )
        errors = gpu_runners.parse_node_test_errors(tap)
        self.assertEqual(len(errors), 1)
        self.assertIn("strictly equal", errors[0]["message"])
        self.assertFalse(gpu_runners.node_errors_are_generic(errors))


if __name__ == "__main__":
    unittest.main()
