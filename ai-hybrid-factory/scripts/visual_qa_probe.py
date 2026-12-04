#!/usr/bin/env python3
"""Sonde locale HTTP/HTML et generateur de manifeste BrowserOS neo pour QA visuelle."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from env_loader import load_factory_env, resolve_doc_file  # noqa: E402
from gpu_context import urlopen_no_proxy  # noqa: E402

TEMPLATE_LEAK_RE = re.compile(r"\{\{[^}]+\}\}")
AUTO_START_MARKER = "<!-- AUTO-LOCALHOST-QA-START -->"
AUTO_END_MARKER = "<!-- AUTO-LOCALHOST-QA-END -->"


@dataclass
class Defect:
    route: str
    category: str
    severity: str
    detail: str


@dataclass
class RouteAudit:
    route: str
    url: str
    status: int | None
    content_type: str
    elapsed_ms: int
    title: str = ""
    has_viewport: bool = False
    h1_count: int = 0
    assets_checked: int = 0
    agent_actions: int = 0
    defects: list[Defect] = field(default_factory=list)


class HtmlDefectParser(HTMLParser):
    """Analyse statique legere du HTML pour reperer les defauts visuels/structurels evidents."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.skip_text_depth = 0
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.has_viewport = False
        self.h1_count = 0
        self.images_without_alt: list[str] = []
        self.images_empty_src: int = 0
        self.local_assets: list[str] = []
        self.agent_actions: int = 0
        self.has_csr_root: bool = False
        self.has_script_src: bool = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if attr_map.get("data-agent-action", "").strip():
            self.agent_actions += 1
        tag_l = tag.lower()
        if tag_l == "div" and attr_map.get("id", "").strip() in {"root", "app", "__next"}:
            self.has_csr_root = True
        if tag_l == "title":
            self.in_title = True
        elif tag_l in {"script", "style", "noscript"}:
            self.skip_text_depth += 1
        elif tag_l == "meta" and attr_map.get("name", "").lower() == "viewport":
            if attr_map.get("content", "").strip():
                self.has_viewport = True
        elif tag_l == "h1":
            self.h1_count += 1
        elif tag_l == "img":
            src = attr_map.get("src", "").strip()
            alt = attr_map.get("alt")
            if not src:
                self.images_empty_src += 1
            elif not src.startswith("data:"):
                self.local_assets.append(src)
            if alt is None or not alt.strip():
                self.images_without_alt.append(src or "(sans src)")
        elif tag_l == "link":
            rel = attr_map.get("rel", "").lower()
            href = attr_map.get("href", "").strip()
            if href and ("stylesheet" in rel or "icon" in rel):
                self.local_assets.append(href)

        if tag_l == "script":
            src = attr_map.get("src", "").strip()
            if src:
                self.has_script_src = True
                self.local_assets.append(src)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "title":
            self.in_title = False
        elif tag_l in {"script", "style", "noscript"} and self.skip_text_depth > 0:
            self.skip_text_depth -= 1

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        elif self.skip_text_depth == 0:
            stripped = data.strip()
            if stripped:
                self.text_parts.append(stripped)

    @property
    def title(self) -> str:
        return " ".join(self.title_parts).strip()

    @property
    def visible_text(self) -> str:
        return " ".join(self.text_parts)


def wait_for_localhost(base_url: str, timeout_sec: int) -> tuple[bool, str]:
    """Attend qu'une URL localhost reponde en HTTP (< 500)."""
    deadline = time.monotonic() + max(timeout_sec, 1)
    last_err = "aucune reponse"
    while time.monotonic() < deadline:
        try:
            req = urllib.request.Request(base_url, method="GET")
            with urlopen_no_proxy(req, timeout=3) as resp:
                return True, f"HTTP {resp.status}"
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            if code < 500:
                return True, f"HTTP {code}"
            last_err = f"HTTP {code}"
        except Exception as exc:
            last_err = str(exc)
        time.sleep(1)
    return False, last_err


def _is_same_origin(base_url: str, candidate_url: str) -> bool:
    base = urllib.parse.urlparse(base_url)
    cand = urllib.parse.urlparse(candidate_url)
    return (cand.scheme, cand.netloc) == (base.scheme, base.netloc)


def _check_asset_status(asset_url: str) -> int | None:
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(asset_url, method=method)
        try:
            with urlopen_no_proxy(req, timeout=4) as resp:
                return resp.status
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            if code == 405 and method == "HEAD":
                continue
            return code
        except Exception:
            return None
    return None


def audit_route(base_url: str, route: str, max_assets: int = 20) -> RouteAudit:
    """Inspecte une route HTTP locale et detecte les defauts HTML/assets initiaux."""
    normalized_route = route if route.startswith("/") else f"/{route}"
    full_url = urllib.parse.urljoin(base_url.rstrip("/") + "/", normalized_route.lstrip("/"))
    t0 = time.monotonic()
    status: int | None = None
    content_type = ""
    body = ""

    try:
        with urlopen_no_proxy(full_url, timeout=8) as resp:
            status = resp.status
            content_type = resp.headers.get("Content-Type", "")
            raw = resp.read(512_000)
            body = raw.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        status = exc.code
        content_type = exc.headers.get("Content-Type", "") if exc.headers else ""
        exc.close()
    except Exception as exc:
        elapsed = int((time.monotonic() - t0) * 1000)
        return RouteAudit(
            route=normalized_route,
            url=full_url,
            status=None,
            content_type="",
            elapsed_ms=elapsed,
            defects=[
                Defect(
                    route=normalized_route,
                    category="http-unreachable",
                    severity="critical",
                    detail=f"Route inaccessible : {exc}",
                )
            ],
        )

    elapsed = int((time.monotonic() - t0) * 1000)
    audit = RouteAudit(
        route=normalized_route,
        url=full_url,
        status=status,
        content_type=content_type,
        elapsed_ms=elapsed,
    )

    if status is not None and status >= 400:
        audit.defects.append(
            Defect(
                route=normalized_route,
                category="http-error",
                severity="critical",
                detail=f"Statut HTTP inattendu : {status}",
            )
        )
        return audit

    if "html" not in content_type.lower() and "<html" not in body.lower():
        return audit

    parser = HtmlDefectParser()
    parser.feed(body)
    parser.close()

    audit.title = parser.title
    audit.has_viewport = parser.has_viewport
    audit.h1_count = parser.h1_count
    audit.agent_actions = parser.agent_actions

    if not parser.title:
        audit.defects.append(
            Defect(normalized_route, "meta-title", "medium", "Balise <title> absente ou vide")
        )
    if not parser.has_viewport:
        audit.defects.append(
            Defect(normalized_route, "viewport", "high", 'Balise <meta name="viewport"> absente')
        )
    if parser.h1_count == 0:
        audit.defects.append(
            Defect(normalized_route, "hierarchy", "low", "Aucun titre principal <h1> detecte")
        )
    if parser.images_empty_src > 0:
        audit.defects.append(
            Defect(
                normalized_route,
                "broken-image",
                "high",
                f"{parser.images_empty_src} balise(s) <img> sans attribut src",
            )
        )
    if parser.images_without_alt:
        audit.defects.append(
            Defect(
                normalized_route,
                "a11y-alt",
                "low",
                f"{len(parser.images_without_alt)} image(s) sans texte alternatif alt",
            )
        )
    if not parser.visible_text.strip():
        if parser.has_csr_root and parser.has_script_src:
            audit.defects.append(
                Defect(
                    normalized_route,
                    "csr-shell",
                    "low",
                    "Coquille CSR JS detectee (verification runtime BrowserOS/headless recommandee)",
                )
            )
        else:
            audit.defects.append(
                Defect(
                    normalized_route,
                    "empty-render",
                    "high",
                    "Aucun texte visible dans le HTML initial (verifier rendu CSR/JS dans BrowserOS)",
                )
            )
    leaks = TEMPLATE_LEAK_RE.findall(parser.visible_text)
    if leaks:
        sample = ", ".join(sorted(set(leaks))[:5])
        audit.defects.append(
            Defect(
                normalized_route,
                "template-leak",
                "high",
                f"Placeholders non rendus detectes : {sample}",
            )
        )

    seen_assets: set[str] = set()
    for raw_ref in parser.local_assets:
        resolved = urllib.parse.urljoin(full_url, raw_ref)
        if not _is_same_origin(base_url, resolved) or resolved in seen_assets:
            continue
        seen_assets.add(resolved)
        if len(seen_assets) > max_assets:
            break
        code = _check_asset_status(resolved)
        audit.assets_checked += 1
        if code is None or code >= 400:
            audit.defects.append(
                Defect(
                    normalized_route,
                    "broken-asset",
                    "high",
                    f"Asset local inaccessible ({code or 'erreur reseau'}) : {raw_ref}",
                )
            )

    return audit


def render_browseros_probe_script(
    template_path: Path,
    base_url: str,
    routes: list[str],
    viewports: list[str],
) -> str:
    """Genere une version prete a executer de browseros_visual_probe.js selon .env."""
    if not template_path.exists():
        return ""
    text = template_path.read_text(encoding="utf-8")
    vp_objs = []
    for raw in viewports:
        if "x" in raw.lower():
            w_s, h_s = raw.lower().split("x", 1)
            if w_s.isdigit() and h_s.isdigit():
                w, h = int(w_s), int(h_s)
                vp_objs.append(
                    {
                        "label": "mobile" if w <= 600 else "desktop",
                        "width": w,
                        "height": h,
                        "mobile": w <= 600,
                    }
                )
    if not vp_objs:
        vp_objs = [{"label": "desktop", "width": 1440, "height": 900, "mobile": False}]

    text = re.sub(r'const BASE_URL = ".*?";', f"const BASE_URL = {json.dumps(base_url)};", text, count=1)
    text = re.sub(r"const ROUTES = \[.*?\];", f"const ROUTES = {json.dumps(routes)};", text, count=1)
    text = re.sub(
        r"const VIEWPORTS = \[.*?\];",
        f"const VIEWPORTS = {json.dumps(vp_objs)};",
        text,
        count=1,
        flags=re.DOTALL,
    )
    return text


def build_browseros_manifest(
    base_url: str,
    routes: Iterable[str],
    viewports: Iterable[str],
    session_name: str,
    probe_script: str,
) -> dict:
    """Genere le manifeste d'execution pour BrowserOS neo MCP."""
    route_list = [r if r.startswith("/") else f"/{r}" for r in routes if r.strip()]
    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "session": {
            "name": session_name,
            "category": "testing-and-qa",
            "summary": "Localhost launch and visual/interactive QA via BrowserOS neo",
        },
        "target": {
            "base_url": base_url,
            "routes": route_list,
            "viewports": [v.strip() for v in viewports if v.strip()],
        },
        "mcp_workflow": [
            "1. Appeler browseros-neo:name_session avec session.name et category='testing-and-qa'.",
            "2. Executer scripts/browseros_visual_probe.js via browseros-neo:run en adaptant BASE_URL et ROUTES.",
            "3. Inspecter les captures (page.screenshot) en desktop (1440x900) et mobile (390x844), ainsi que les refs interactifs (page.snapshot / page.click / page.fill).",
            "4. Documenter tout defaut visuel manque (alignement, contraste, debordement, etats vides/erreur) dans docs/VISUAL_DEFECTS_REPORT.md.",
            "5. Scorer les corrections/ameliorations dans docs/IMPROVEMENT_AUDIT.md selon S = (I * A) / E puis alimenter docs/NEXT_SPRINT.md.",
        ],
        "probe_script": probe_script,
    }


def render_auto_block(summary: dict) -> str:
    """Construit la section auto-generee pour docs/VISUAL_DEFECTS_REPORT.md."""
    lines = [
        AUTO_START_MARKER,
        f"## Etat Localhost & Sonde Automatique ({summary['checked_at']})",
        "",
        f"- **URL cible :** `{summary['base_url']}`",
        f"- **Disponibilite localhost :** {summary['localhost_status']}",
        f"- **Routes testees :** {', '.join('`' + r + '`' for r in summary['routes'])}",
        f"- **Viewports BrowserOS cibles :** {', '.join('`' + v + '`' for v in summary['viewports'])}",
        f"- **Defauts automatiques detectes :** {summary['total_defects']}",
        "",
        "| Route | Statut HTTP | Temps (ms) | Assets verifies | Defauts detectes |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for route_info in summary["route_audits"]:
        status = route_info["status"] if route_info["status"] is not None else "ERR"
        count = len(route_info["defects"])
        lines.append(
            f"| `{route_info['route']}` | {status} | {route_info['elapsed_ms']} | {route_info['assets_checked']} | {count} |"
        )
    if summary["total_defects"] > 0:
        lines.extend(
            [
                "",
                "### Defauts detectes par la sonde localhost",
                "",
                "| ID | Route | Categorie | Severite | Detail |",
                "| :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        idx = 1
        for route_info in summary["route_audits"]:
            for d in route_info["defects"]:
                lines.append(
                    f"| AUTO-{idx:02d} | `{d['route']}` | `{d['category']}` | {d['severity']} | {d['detail']} |"
                )
                idx += 1
    lines.append(AUTO_END_MARKER)
    return "\n".join(lines)


def update_visual_report(report_path: Path, summary: dict) -> None:
    """Met a jour la section auto-generee de VISUAL_DEFECTS_REPORT.md sans ecraser l'audit BrowserOS."""
    auto_block = render_auto_block(summary)
    if report_path.exists():
        content = report_path.read_text(encoding="utf-8")
        if AUTO_START_MARKER in content and AUTO_END_MARKER in content:
            before, rest = content.split(AUTO_START_MARKER, 1)
            _, after = rest.split(AUTO_END_MARKER, 1)
            report_path.write_text(before + auto_block + after, encoding="utf-8")
            return
        report_path.write_text(content.rstrip() + "\n\n" + auto_block + "\n", encoding="utf-8")
        return

    report_path.parent.mkdir(parents=True, exist_ok=True)
    initial = (
        "# Rapport des Defauts Visuels & QA BrowserOS (Localhost)\n\n"
        "Document vivant recensant les essais interactifs sur localhost via BrowserOS neo, "
        "les defauts visuels manques, les captures et les corrections planifiees.\n\n"
        f"{auto_block}\n\n"
        "## Audit Visuel & Interactif BrowserOS neo (Desktop & Mobile)\n\n"
        "| ID | Route / Composant | Viewport | Severite | Defaut visuel manque | Preuve (Snapshot / Screenshot) | Correction proposee | Statut |\n"
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n"
        "| *Aucun* | - | - | - | *Lancer BrowserOS neo via `scripts/browseros_visual_probe.js`* | - | - | En attente |\n"
    )
    report_path.write_text(initial, encoding="utf-8")


def ingest_browseros_results(summary: dict, results_path: Path) -> int:
    """Fusionne les defauts runtime/visuels captures par browseros_visual_probe.js dans localhost_qa.json."""
    if not results_path.exists():
        return 0
    try:
        raw = json.loads(results_path.read_text(encoding="utf-8"))
    except Exception:
        return 0
    entries = raw if isinstance(raw, list) else raw.get("results", [])
    if not isinstance(entries, list):
        return 0

    by_route = {r["route"]: r for r in summary.get("route_audits", []) if isinstance(r, dict)}
    added = 0
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        route = str(entry.get("route") or "/")
        target_audit = by_route.get(route)
        if target_audit is None:
            target_audit = {
                "route": route,
                "url": str(entry.get("url") or summary.get("base_url", "")),
                "status": 200,
                "content_type": "text/html",
                "elapsed_ms": 0,
                "title": "",
                "has_viewport": True,
                "h1_count": 0,
                "assets_checked": 0,
                "agent_actions": 0,
                "defects": [],
            }
            summary.setdefault("route_audits", []).append(target_audit)
            by_route[route] = target_audit

        seen = {(d.get("category"), d.get("detail")) for d in target_audit["defects"]}
        for vp in entry.get("viewports", []):
            vp_label = str(vp.get("label", "desktop"))
            diag = vp.get("diagnostics") or {}
            for d in diag.get("defects", []):
                cat = f"browseros-{d.get('type', 'visual')}"
                sev = str(d.get("severity", "medium")).lower()
                detail = f"[{vp_label}] {d.get('detail', '')}".strip()
                if (cat, detail) not in seen and detail:
                    seen.add((cat, detail))
                    target_audit["defects"].append(
                        {"route": route, "category": cat, "severity": sev, "detail": detail}
                    )
                    added += 1

    summary["total_defects"] = sum(len(r.get("defects", [])) for r in summary.get("route_audits", []))
    summary["browseros_ingested"] = True
    return added


def run_headless_dom_check(summary: dict, base_url: str, routes: list[str]) -> int:
    """Fallback headless leger (chromium/google-chrome) pour verifier le rendu CSR si disponible."""
    browser_bin = next((shutil.which(b) for b in ("chromium", "chromium-browser", "google-chrome") if shutil.which(b)), None)
    if not browser_bin:
        return 0
    added = 0
    by_route = {r["route"]: r for r in summary.get("route_audits", []) if isinstance(r, dict)}
    for route in routes[:3]:
        norm = route if route.startswith("/") else f"/{route}"
        full_url = urllib.parse.urljoin(base_url.rstrip("/") + "/", norm.lstrip("/"))
        try:
            proc = subprocess.run(
                [browser_bin, "--headless", "--disable-gpu", "--no-sandbox", "--virtual-time-budget=2500", "--dump-dom", full_url],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if proc.returncode != 0 or not proc.stdout:
                continue
            parser = HtmlDefectParser()
            parser.feed(proc.stdout)
            parser.close()
            target = by_route.get(norm)
            if target is None:
                continue
            if not parser.visible_text.strip():
                target["defects"].append(
                    {"route": norm, "category": "headless-empty-dom", "severity": "high", "detail": "DOM rendu vide apres execution JS"}
                )
                added += 1
            elif re.search(r"\{\{[^}]+\}\}|\b(?:undefined|NaN)\b", parser.visible_text):
                target["defects"].append(
                    {"route": norm, "category": "headless-template-leak", "severity": "high", "detail": "Marqueur non rendu detecte apres hydratation CSR"}
                )
                added += 1
        except Exception:
            continue
    summary["total_defects"] = sum(len(r.get("defects", [])) for r in summary.get("route_audits", []))
    return added


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sonde QA localhost et manifeste BrowserOS neo")
    parser.add_argument("--url", default=None)
    parser.add_argument("--routes", default=None)
    parser.add_argument("--wait-sec", type=int, default=None)
    parser.add_argument("--viewports", default=None)
    parser.add_argument("--session-name", default=None)
    parser.add_argument("--workdir", default=os.environ.get("FACTORY_DIR", "."))
    parser.add_argument("--no-wait", action="store_true", help="Ne pas attendre si localhost est eteint")
    parser.add_argument("--ingest-browseros", default="", help="Chemin JSON des resultats BrowserOS a fusionner")
    parser.add_argument("--headless-check", action="store_true", help="Tenter une verification DOM headless si Chromium est installe")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    workdir = Path(args.workdir).resolve()
    env = load_factory_env(workdir)
    target_url = args.url or env.get("LOCALHOST_URL") or f"http://localhost:{env.get('PORT', '8081')}"
    routes_raw = args.routes if args.routes is not None else env.get("LOCALHOST_ROUTES", "/")
    wait_sec = args.wait_sec if args.wait_sec is not None else int(env.get("LOCALHOST_WAIT_SEC", "30"))
    max_assets = int(env.get("VISUAL_QA_MAX_ASSETS", "20"))
    viewports_raw = args.viewports if args.viewports is not None else env.get("BROWSEROS_VIEWPORTS", "1440x900 390x844")
    session_name = args.session_name or env.get("BROWSEROS_SESSION_NAME", "localhost visual qa")

    routes = [r for r in routes_raw.split() if r.strip()] or ["/"]
    viewports = [v for v in viewports_raw.split() if v.strip()] or ["1440x900", "390x844"]

    logs_dir = workdir / "logs"
    docs_dir = workdir / "docs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    ready, status_msg = wait_for_localhost(target_url, 1 if args.no_wait else wait_sec)
    route_audits: list[RouteAudit] = []
    if ready:
        for route in routes:
            route_audits.append(audit_route(target_url, route, max_assets=max_assets))

    total_defects = sum(len(r.defects) for r in route_audits)
    summary = {
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "base_url": target_url,
        "localhost_ready": ready,
        "localhost_status": f"Pret ({status_msg})" if ready else f"Indisponible ({status_msg})",
        "routes": routes,
        "viewports": viewports,
        "total_defects": total_defects,
        "route_audits": [
            {
                **asdict(r),
                "defects": [asdict(d) for d in r.defects],
            }
            for r in route_audits
        ],
    }

    if args.headless_check and ready:
        run_headless_dom_check(summary, target_url, routes)
    ingest_path = Path(args.ingest_browseros) if args.ingest_browseros else (logs_dir / "browseros_results.json")
    if ingest_path.exists():
        ingest_browseros_results(summary, ingest_path)

    json_out = logs_dir / "localhost_qa.json"
    json_out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    manifest = build_browseros_manifest(
        base_url=target_url,
        routes=routes,
        viewports=viewports,
        session_name=session_name,
        probe_script="logs/browseros_run_ready.js",
    )
    manifest_out = logs_dir / "browseros_audit_manifest.json"
    manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    probe_template = workdir / "scripts" / "browseros_visual_probe.js"
    rendered_probe = render_browseros_probe_script(probe_template, target_url, routes, viewports)
    if rendered_probe:
        (logs_dir / "browseros_run_ready.js").write_text(rendered_probe, encoding="utf-8")

    update_visual_report(resolve_doc_file(docs_dir, "VISUAL_DEFECTS_REPORT.md", for_write=True), summary)

    print(
        f"[visual-qa] {summary['localhost_status']} | routes={len(routes)} | defauts_auto={summary['total_defects']}"
    )
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())
