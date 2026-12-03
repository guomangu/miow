#!/usr/bin/env python3
"""Tests unitaires pour visual_qa_probe.py et improvement_loop.py."""

from __future__ import annotations

import http.server
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import improvement_loop  # noqa: E402
import visual_qa_probe  # noqa: E402


class _MockSiteHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/valid":
            body = (
                "<!doctype html><html><head><title>Site OK</title>"
                '<meta name="viewport" content="width=device-width, initial-scale=1">'
                "</head><body><h1>Bienvenue</h1>"
                '<img src="data:image/png;base64,AA==" alt="Logo">'
                "</body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/broken":
            body = (
                "<!doctype html><html><head></head><body>"
                "<p>Bonjour {{USER_NAME}}</p>"
                '<img src="/assets/missing.png">'
                "</body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def do_HEAD(self) -> None:  # noqa: N802
        self.send_response(404)
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class ImprovementLoopTests(unittest.TestCase):
    def test_score_dna_gate_and_ranking(self) -> None:
        c_low_dna = improvement_loop.CandidateImprovement(
            title="Feature lourde hors sujet",
            source="Concurrent A",
            how_better="Non retenue",
            impact=10,
            dna_alignment=4,
            effort=1,
        )
        c_high = improvement_loop.CandidateImprovement(
            title="Correction overflow mobile",
            source="BrowserOS QA",
            how_better="Corriger CSS flex-wrap",
            impact=9,
            dna_alignment=9,
            effort=2,
        )
        c_mid = improvement_loop.CandidateImprovement(
            title="Cache HTTP leger",
            source="Concurrent B",
            how_better="Utiliser lru_cache stdlib",
            impact=6,
            dna_alignment=8,
            effort=4,
        )

        accepted, rejected = improvement_loop.prioritize_candidates(
            [c_low_dna, c_mid, c_high], min_dna_align=5, target_license="MIT"
        )
        self.assertEqual([c.title for c in accepted], ["Correction overflow mobile", "Cache HTTP leger"])
        self.assertAlmostEqual(accepted[0].score, 40.5)
        self.assertAlmostEqual(accepted[1].score, 12.0)
        self.assertEqual([c.title for c in rejected], ["Feature lourde hors sujet"])
        self.assertIn("Alignement ADN insuffisant", rejected[0].rejection_reason)

    def test_license_guardrail_and_bounds(self) -> None:
        clean_room, notice = improvement_loop.check_license_compatibility("GPL-3.0", "MIT")
        self.assertTrue(clean_room)
        self.assertIn("reecriture integrale", notice)

        clean_room_ok, _ = improvement_loop.check_license_compatibility("Apache-2.0", "MIT")
        self.assertFalse(clean_room_ok)

        with self.assertRaises(ValueError):
            improvement_loop.CandidateImprovement(
                title="Invalide",
                source="X",
                how_better="Y",
                impact=11,
                dna_alignment=5,
                effort=1,
            )

    def test_sync_from_localhost_qa_updates_audit_and_sprint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            (workdir / "logs").mkdir()
            (workdir / "config").mkdir()
            (workdir / "docs").mkdir()

            qa_payload = {
                "localhost_status": "Pret (HTTP 200)",
                "route_audits": [
                    {
                        "route": "/",
                        "defects": [
                            {
                                "route": "/",
                                "category": "viewport",
                                "severity": "high",
                                "detail": "Balise viewport absente",
                            }
                        ],
                    }
                ],
            }
            (workdir / "logs" / "localhost_qa.json").write_text(
                json.dumps(qa_payload), encoding="utf-8"
            )
            (workdir / "docs" / "IMPROVEMENT_AUDIT.md").write_text(
                "# Audit\n\n<!-- AUTO-IMPROVEMENT-SYNC-START -->\nold\n<!-- AUTO-IMPROVEMENT-SYNC-END -->\n",
                encoding="utf-8",
            )

            rc = improvement_loop.main(["--workdir", str(workdir), "--sync", "--update-sprint"])
            self.assertEqual(rc, 0)

            audit_text = (workdir / "docs" / "IMPROVEMENT_AUDIT.md").read_text(encoding="utf-8")
            sprint_text = (workdir / "docs" / "NEXT_SPRINT.md").read_text(encoding="utf-8")
            self.assertIn("Corriger viewport", audit_text)
            self.assertIn("36.00", audit_text)
            self.assertIn("Corriger viewport", sprint_text)


class VisualQaProbeTests(unittest.TestCase):
    def test_probe_detects_defects_and_preserves_manual_section(self) -> None:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockSiteHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base_url = f"http://127.0.0.1:{port}"
            valid = visual_qa_probe.audit_route(base_url, "/valid")
            self.assertEqual(valid.status, 200)
            self.assertEqual(valid.defects, [])

            broken = visual_qa_probe.audit_route(base_url, "/broken")
            cats = {d.category for d in broken.defects}
            self.assertIn("meta-title", cats)
            self.assertIn("viewport", cats)
            self.assertIn("hierarchy", cats)
            self.assertIn("a11y-alt", cats)
            self.assertIn("template-leak", cats)
            self.assertIn("broken-asset", cats)

            with tempfile.TemporaryDirectory() as tmp:
                workdir = Path(tmp)
                (workdir / "docs").mkdir()
                report = workdir / "docs" / "VISUAL_DEFECTS_REPORT.md"
                report.write_text(
                    "# Titre\n\n<!-- AUTO-LOCALHOST-QA-START -->\nold\n<!-- AUTO-LOCALHOST-QA-END -->\n\n"
                    "## Audit Visuel & Interactif BrowserOS neo (Desktop & Mobile)\n"
                    "| MANUEL-01 | Bouton casse |\n",
                    encoding="utf-8",
                )
                rc = visual_qa_probe.main(
                    [
                        "--url",
                        base_url,
                        "--routes",
                        "/valid /broken",
                        "--workdir",
                        str(workdir),
                        "--no-wait",
                    ]
                )
                self.assertEqual(rc, 0)
                updated = report.read_text(encoding="utf-8")
                self.assertIn("MANUEL-01", updated)
                self.assertIn("AUTO-01", updated)
                self.assertTrue((workdir / "logs" / "browseros_audit_manifest.json").exists())
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
