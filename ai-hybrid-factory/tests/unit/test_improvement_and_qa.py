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
        elif self.path == "/ux-issues":
            inputs = "".join(f'<input type="text" placeholder="Champ {i}">' for i in range(9))
            nav = "<nav>" + "".join(f'<a href="/p{i}">Tab {i}</a>' for i in range(6)) + '<a href="/icon"><svg></svg></a></nav>'
            body = (
                "<!doctype html><html><head><title>UX Test</title>"
                '<meta name="viewport" content="width=device-width, initial-scale=1"></head>'
                f"<body><h1>Form</h1>{nav}<form>{inputs}<button>Valider</button></form><marquee>Promo</marquee></body></html>"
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

    def test_import_based_coverage_and_multiaxis_competitor_dedup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            (workdir / "backend" / "src").mkdir(parents=True)
            (workdir / "tests" / "unit").mkdir(parents=True)
            (workdir / "config").mkdir()
            (workdir / "backend" / "src" / "covered.ts").write_text("export const ok = 1\n", encoding="utf-8")
            (workdir / "backend" / "src" / "uncovered.ts").write_text("export const miss = 1\n", encoding="utf-8")
            # Exceed 3000 chars before importing covered.ts to verify full-file scan
            padding = "// pad\n" * 600
            (workdir / "tests" / "unit" / "full.test.ts").write_text(
                padding + "import { ok } from '../../backend/src/covered.js'\n", encoding="utf-8"
            )
            audit = improvement_loop.audit_internal_codebase(workdir)
            titles = [c.title for c in audit]
            self.assertFalse(any("src/covered.ts" in t for t in titles))
            self.assertTrue(any("src/uncovered.ts" in t for t in titles))

            comp = workdir / "comp_mit"
            (comp / "tests").mkdir(parents=True)
            (comp / "LICENSE").write_text("MIT License", encoding="utf-8")
            (comp / ".pre-commit-config.yaml").write_text("repos: []\n", encoding="utf-8")
            (comp / "Makefile").write_text("test:\n\techo ok\n", encoding="utf-8")
            (comp / "src" / "components").mkdir(parents=True)
            (comp / "playwright").mkdir()
            (comp / "src" / "adapters").mkdir(parents=True)
            (comp / "openapi.json").write_text("{}", encoding="utf-8")
            harvested = improvement_loop.harvest_competitors(
                str(comp), known_titles={"[Harvest comp_mit] Adopter bonnes pratiques CI/Tests"}
            )
            h_titles = [h.title for h in harvested]
            h_cats = {h.category for h in harvested}
            self.assertFalse(any("CI/Tests" in t for t in h_titles))
            self.assertTrue(any("pre-commit" in t for t in h_titles))
            self.assertTrue(any("Makefile/CLI" in t for t in h_titles))
            self.assertIn("competitive-ui", h_cats)
            self.assertIn("competitive-ux-workflows", h_cats)
            self.assertIn("competitive-integrations", h_cats)
            self.assertIn("competitive-concepts-features", h_cats)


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

            ux_bad = visual_qa_probe.audit_route(base_url, "/ux-issues")
            ux_cats = {d.category for d in ux_bad.defects}
            self.assertIn("ux-nav-overload", ux_cats)
            self.assertIn("ux-nav-icon-only", ux_cats)
            self.assertIn("ux-cta-vague", ux_cats)
            self.assertIn("ux-memory-label", ux_cats)
            self.assertIn("ux-form-wall", ux_cats)
            self.assertIn("ux-sensory-motion", ux_cats)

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

                # BrowserOS JSON ingestion + CSR shell classification
                browseros_json = workdir / "logs" / "browseros_results.json"
                browseros_json.write_text(
                    json.dumps([
                        {
                            "route": "/valid",
                            "url": f"{base_url}/valid",
                            "viewports": [
                                {"label": "mobile", "diagnostics": {"defects": [{"type": "console-error", "severity": "high", "detail": "TypeError x"}]}}
                            ],
                        }
                    ]),
                    encoding="utf-8",
                )
                rc2 = visual_qa_probe.main(
                    ["--url", base_url, "--routes", "/valid", "--workdir", str(workdir), "--no-wait", "--ingest-browseros", str(browseros_json)]
                )
                self.assertEqual(rc2, 0)
                qa_data = json.loads((workdir / "logs" / "localhost_qa.json").read_text(encoding="utf-8"))
                self.assertTrue(qa_data.get("browseros_ingested"))
                self.assertTrue(any(d["category"] == "browseros-console-error" for d in qa_data["route_audits"][0]["defects"]))
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
