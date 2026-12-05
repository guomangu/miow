#!/usr/bin/env python3
"""Moteur d'iteration d'amelioration constante (« Copier et Faire Mieux »)."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from env_loader import load_factory_env, resolve_doc_file  # noqa: E402

PERMISSIVE_LICENSES = {"MIT", "BSD", "BSD-2-CLAUSE", "BSD-3-CLAUSE", "APACHE-2.0", "ISC", "UNLICENSE"}
RESTRICTIVE_COPYLEFT = {"GPL", "GPL-2.0", "GPL-3.0", "AGPL", "AGPL-3.0", "SSPL"}

AUTO_START = "<!-- AUTO-IMPROVEMENT-SYNC-START -->"
AUTO_END = "<!-- AUTO-IMPROVEMENT-SYNC-END -->"

SEVERITY_SCORES = {
    "critical": (10, 9, 2),
    "high": (8, 9, 2),
    "medium": (6, 8, 2),
    "low": (4, 7, 1),
}

CODE_ROOTS = ("backend", "harvester", "frontend", "packages", "control-plane", "mcp-server", "bootstrap", "fossbilling")
IGNORE_PARTS = {"node_modules", "dist", ".expo", "__pycache__", ".pytest_cache", ".venv", "shared-db", "migrations"}
TEST_PARTS = {"test", "tests", "__tests__"}
CODE_SUFFIXES = {".py", ".ts", ".tsx", ".mjs", ".php"}


@dataclass
class CandidateImprovement:
    title: str
    source: str
    how_better: str
    impact: int
    dna_alignment: int
    effort: int
    source_license: str = "MIT"
    category: str = "architecture"
    notes: str = ""
    score: float = field(init=False)
    accepted: bool = field(init=False)
    rejection_reason: str = field(init=False)
    license_notice: str = field(init=False)

    def evaluate(self, min_dna_align: int = 5, target_license: str = "MIT") -> None:
        for val_name, val in (
            ("impact", self.impact),
            ("dna_alignment", self.dna_alignment),
            ("effort", self.effort),
        ):
            if not 1 <= int(val) <= 10:
                raise ValueError(f"{val_name} doit etre compris entre 1 et 10 (recu : {val})")

        self.score = round((self.impact * self.dna_alignment) / self.effort, 2)
        clean_room_only, notice = check_license_compatibility(self.source_license, target_license)
        self.license_notice = notice

        if self.dna_alignment < min_dna_align:
            self.accepted = False
            self.rejection_reason = f"Alignement ADN insuffisant (A={self.dna_alignment} < {min_dna_align})"
        else:
            self.accepted = True
            self.rejection_reason = "Clean-room uniquement (licence restrictive)" if clean_room_only else ""

    def __post_init__(self) -> None:
        self.evaluate()


def check_license_compatibility(source_license: str, target_license: str = "MIT") -> tuple[bool, str]:
    """Verifie la compatibilite de licence open source selon le protocole."""
    src = source_license.strip().upper()
    dst = target_license.strip().upper()
    if any(src.startswith(prefix) for prefix in RESTRICTIVE_COPYLEFT) and dst in PERMISSIVE_LICENSES:
        return (
            True,
            f"Garde-fou licence ({source_license} -> {target_license}) : inspiration conceptuelle seule, reecriture integrale de zero obligatoire.",
        )
    return False, f"Licence compatible ({source_license} -> {target_license})"


def prioritize_candidates(
    candidates: Iterable[CandidateImprovement],
    min_dna_align: int = 5,
    target_license: str = "MIT",
) -> tuple[list[CandidateImprovement], list[CandidateImprovement]]:
    """Evalue, filtre (A >= min_dna_align) et trie les ameliorations par score S decroissant."""
    accepted: list[CandidateImprovement] = []
    rejected: list[CandidateImprovement] = []
    for item in candidates:
        item.evaluate(min_dna_align=min_dna_align, target_license=target_license)
        if item.accepted:
            accepted.append(item)
        else:
            rejected.append(item)
    accepted.sort(key=lambda c: (-c.score, -c.impact, c.effort, c.title.lower()))
    return accepted, rejected


def load_visual_defect_candidates(qa_json_path: Path) -> list[CandidateImprovement]:
    """Transforme les defauts detectes sur localhost/BrowserOS en candidats d'amelioration."""
    if not qa_json_path.exists():
        return []
    try:
        data = json.loads(qa_json_path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[improvement-loop] Impossible de lire {qa_json_path}: {exc}", file=sys.stderr)
        return []

    items: list[CandidateImprovement] = []
    for route_audit in data.get("route_audits", []):
        for defect in route_audit.get("defects", []):
            sev = str(defect.get("severity", "medium")).lower()
            impact, align, effort = SEVERITY_SCORES.get(sev, (6, 8, 2))
            route = defect.get("route", "/")
            cat = defect.get("category", "visual")
            detail = defect.get("detail", "")
            items.append(
                CandidateImprovement(
                    title=f"[QA Localhost {route}] Corriger {cat}",
                    source="Audit BrowserOS / Sonde Localhost",
                    how_better=f"{detail} — corriger a la source + ajouter assertion de non-regression",
                    impact=impact,
                    dna_alignment=align,
                    effort=effort,
                    source_license="INTERNAL",
                    category="visual-qa",
                )
            )
    return items


def _collect_tested_targets(workdir: Path) -> tuple[set[str], set[str]]:
    """Extrait les chemins et modules reellement importes/testes dans tests/ (lecture integrale)."""
    tested_rels: set[str] = set()
    tested_modules: set[str] = set()
    import_re = re.compile(
        r"""(?:from\s+['"]([^'"]+)['"]|import\s+([A-Za-z0-9_./-]+)|from\s+([A-Za-z0-9_.]+)\s+import|require\(\s*['"]([^'"]+)['"]\s*\))"""
    )

    test_dirs = [
        workdir / "tests" / "unit",
        workdir / "tests" / "integration",
        workdir / "backend" / "tests",
        workdir / "harvester" / "tests",
        workdir / "frontend" / "tests",
        workdir / "e2e" / "specs",
    ]
    pkgs_dir = workdir / "packages"
    if pkgs_dir.is_dir():
        for pkg in pkgs_dir.iterdir():
            if (pkg / "tests").is_dir():
                test_dirs.append(pkg / "tests")

    for tdir in test_dirs:
        if not tdir.exists():
            continue
        for p in tdir.rglob("*"):
            if not p.is_file() or p.suffix not in {".py", ".ts", ".tsx", ".mts", ".mjs", ".js"}:
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            for g1, g2, g3, g4 in import_re.findall(text):
                raw = (g1 or g2 or g3 or g4).strip()
                if not raw:
                    continue
                clean = raw.replace("\\", "/")
                for ext in (".js", ".mjs", ".ts", ".tsx", ".py"):
                    if clean.endswith(ext):
                        clean = clean[: -len(ext)]
                leaf = clean.split("/")[-1].split(".")[-1]
                if leaf:
                    tested_modules.add(leaf)
                if "/" in clean:
                    tested_rels.add(clean.lstrip("./"))
            for token in re.findall(r"\b([A-Za-z0-9_-]{3,})\.(?:ts|tsx|py|mjs)\b", text):
                tested_modules.add(token)
    return tested_rels, tested_modules


def audit_internal_codebase(workdir: Path, max_file_lines: int = 100) -> list[CandidateImprovement]:
    """Phase 1 : Audit interne exact des workspaces, scripts/ et couverture de tests par imports."""
    items: list[CandidateImprovement] = []
    tested_rels, tested_modules = _collect_tested_targets(workdir)

    for root_name in CODE_ROOTS:
        root_dir = workdir / root_name
        if not root_dir.exists():
            continue
        if root_name in {"backend", "harvester", "frontend"} and not (root_dir / "README.md").exists():
            items.append(
                CandidateImprovement(
                    title=f"[Audit Interne] Ajouter README.md dans {root_name}/",
                    source="Audit Interne (Phase 1)",
                    how_better=f"Documenter role, dependances et commandes dans {root_name}/README.md",
                    impact=5,
                    dna_alignment=9,
                    effort=1,
                    source_license="INTERNAL",
                    category="dx",
                )
            )
        for code_file in sorted(root_dir.rglob("*")):
            if code_file.is_symlink() or not code_file.is_file():
                continue
            if any(part in IGNORE_PARTS for part in code_file.parts):
                continue
            if _is_test_artifact(code_file):
                continue
            if code_file.suffix not in CODE_SUFFIXES or code_file.name in {"__init__.py", "index.ts", "_layout.tsx"}:
                continue
            rel = code_file.relative_to(workdir)
            rel_no_ext = rel.with_suffix("").as_posix()
            stem = code_file.stem
            raw_code = code_file.read_text(encoding="utf-8", errors="ignore")
            lines = raw_code.splitlines()
            is_tested = stem in tested_modules or any(rel_no_ext.endswith(tr) for tr in tested_rels)
            if root_name == "frontend" and code_file.suffix in {".tsx", ".jsx"}:
                fields_n = len(re.findall(r"<(?:TextInput|input|select|textarea)\b", raw_code))
                grouped_n = len(re.findall(r"(?:fieldset|section|role=['\"](?:group|region)['\"]|<Card|AtomicActionCard)", raw_code, re.IGNORECASE))
                if fields_n > 8 and grouped_n == 0:
                    items.append(
                        CandidateImprovement(
                            title=f"[Audit UX TDAH-Friendly] Grouper les champs de {rel} (mur de {fields_n} entrees)",
                            source="Audit Interne UX (Chapitre 4 §2)",
                            how_better="Appliquer le groupement fractal en 3 niveaux (<=3-5 controles/carte) et la divulgation 3 strates",
                            impact=8,
                            dna_alignment=9,
                            effort=2,
                            source_license="INTERNAL",
                            category="ux-tdah-harmonization",
                        )
                    )
            if not is_tested:
                items.append(
                    CandidateImprovement(
                        title=f"[Audit Interne] Ajouter tests unitaires pour {rel}",
                        source="Audit Interne (Phase 1)",
                        how_better=f"Couvrir {rel} dans tests/unit/",
                        impact=8,
                        dna_alignment=9,
                        effort=2,
                        source_license="INTERNAL",
                        category="quality",
                    )
                )
            if len(lines) > max_file_lines:
                items.append(
                    CandidateImprovement(
                        title=f"[Audit Interne] Decouper {rel} ({len(lines)} lignes)",
                        source="Audit Interne (Phase 1)",
                        how_better=f"Extraire des helpers SRP pour rester <= {max_file_lines} lignes",
                        impact=6,
                        dna_alignment=8,
                        effort=4,
                        source_license="INTERNAL",
                        category="architecture",
                    )
                )

    scripts_dir = workdir / "scripts"
    if scripts_dir.exists():
        for script_file in sorted(scripts_dir.iterdir()):
            if script_file.is_file() and script_file.suffix in {".py", ".sh", ".mjs"}:
                lines = script_file.read_text(encoding="utf-8", errors="ignore").splitlines()
                if len(lines) > max_file_lines * 2:
                    rel = script_file.relative_to(workdir)
                    items.append(
                        CandidateImprovement(
                            title=f"[Audit Scripts] Modulariser {rel} ({len(lines)} lignes)",
                            source="Audit Interne (Phase 1)",
                            how_better="Extraire des modules specialises pour reduire le contexte LLM",
                            impact=5,
                            dna_alignment=8,
                            effort=4,
                            source_license="INTERNAL",
                            category="architecture",
                        )
                    )
    return items


def _is_test_artifact(path: Path) -> bool:
    """Exclut les tests de l'audit applicatif (ils ne sont ni cibles de tests ni modules produit)."""
    name = path.name.lower()
    return (
        any(part.lower() in TEST_PARTS for part in path.parts)
        or name.startswith("test_")
        or bool(re.search(r"(?:[._-](?:test|spec))\.(?:py|ts|tsx|mjs|php)$", name))
    )


def _detect_local_license(repo_dir: Path) -> str:
    for name in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
        lic = repo_dir / name
        if lic.exists():
            head = lic.read_text(encoding="utf-8", errors="ignore")[:1000].upper()
            if "AGPL" in head:
                return "AGPL-3.0"
            if "GNU GENERAL PUBLIC LICENSE" in head or "GPL" in head:
                return "GPL-3.0"
            if "APACHE" in head:
                return "Apache-2.0"
            if "MIT" in head:
                return "MIT"
            if "BSD" in head:
                return "BSD-3-Clause"
    return "UNKNOWN"


def _extract_topic_keywords(workdir: Path, env: dict[str, str]) -> set[str]:
    """Extrait les mots-cles metier depuis PROJECT_SUBJECT et docs/WHITE_PAPER.md."""
    raw = env.get("PROJECT_SUBJECT", "")
    for rel in ("docs/01_WHITE_PAPER.md", "docs/WHITE_PAPER.md", "docs/04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md", "docs/00_sommaire.md", "docs/14_ux_tdah_zero_friction.md", "README.md"):
        doc = workdir / rel
        if doc.exists():
            raw += "\n" + doc.read_text(encoding="utf-8", errors="ignore")[:2500]
    stop = {"pour", "dans", "avec", "sans", "plus", "tout", "tous", "cette", "plateforme", "build", "using"}
    tokens = {t.lower() for t in re.findall(r"[A-Za-z0-9_-]{4,}", raw) if t.lower() not in stop}
    return tokens


def _topic_alignment_bonus(text: str, topic_keywords: set[str] | None, base_align: int) -> int:
    if not topic_keywords:
        return base_align
    lower = text.lower()
    hits = sum(1 for kw in topic_keywords if kw in lower)
    return min(10, base_align + (1 if hits >= 2 else 0))


def _analyze_local_competitor_axes(
    local_path: Path,
    topic_keywords: set[str] | None = None,
) -> list[tuple[str, str, str, int, int, int]]:
    """Disseque un depot concurrent local selon les 10 facettes du protocole Copier et Faire Mieux."""
    findings: list[tuple[str, str, str, int, int, int]] = []
    readme_txt = ""
    for name in ("README.md", "readme.md"):
        if (local_path / name).exists():
            readme_txt = (local_path / name).read_text(encoding="utf-8", errors="ignore")[:3000]
            break

    def _has_any(paths: tuple[str, ...]) -> bool:
        return any((local_path / rel).exists() for rel in paths)

    if _has_any((".github/workflows", "tests")):
        findings.append(
            (
                "quality",
                f"[Harvest {local_path.name}] Adopter bonnes pratiques CI/Tests",
                "Reecrire de zero des checks CI/tests unitaires sans dependance superflue",
                7,
                _topic_alignment_bonus(readme_txt, topic_keywords, 8),
                3,
            )
        )
    if _has_any((".pre-commit-config.yaml", "ruff.toml", "eslint.config.js")):
        findings.append(
            (
                "robustness",
                f"[Harvest {local_path.name}] Renforcer lint/policy statique pre-commit",
                "Integrer les regles critiques dans PolicyGuard sans alourdir la stack",
                7,
                _topic_alignment_bonus(readme_txt, topic_keywords, 9),
                2,
            )
        )
    if _has_any(("docs/05_ARCHITECTURE.md", "docs/04_ARCHITECTURE.md", "docs/ARCHITECTURE.md", "CONTRIBUTING.md", "Makefile")):
        findings.append(
            (
                "dx",
                f"[Harvest {local_path.name}] Ameliorer DX et ergonomie Makefile/CLI",
                "Exposer des cibles deterministes et des exemples d'usage clairs",
                6,
                _topic_alignment_bonus(readme_txt, topic_keywords, 8),
                2,
            )
        )
    if _has_any(("src/theme", "src/components", "frontend/src/components", "design-system", "tailwind.config.js", "tailwind.config.ts")):
        findings.append(
            (
                "ui",
                f"[Harvest {local_path.name}] Transmuter patterns UI & Design System de la niche",
                "Adapter hierarchie visuelle, contrastes, tokens et etats vides/erreur en composants atomiques <= 100 lignes",
                8,
                _topic_alignment_bonus(readme_txt, topic_keywords, 8),
                3,
            )
        )
    if _has_any(("e2e", "playwright", "cypress", "src/flows", "src/workflows", "src/onboarding")):
        findings.append(
            (
                "ux-workflows",
                f"[Harvest {local_path.name}] Ameliorer UX & workflows utilisateurs bout-en-bout",
                "Simplifier les parcours critiques, la reprise hors-ligne/erreur et la verification BrowserOS interactive",
                8,
                _topic_alignment_bonus(readme_txt, topic_keywords, 9),
                3,
            )
        )
    if _has_any(("src/adapters", "src/integrations", "src/connectors", "src/providers", "adapters", "integrations", "webhooks")):
        findings.append(
            (
                "integrations",
                f"[Harvest {local_path.name}] Enrichir connexions services tiers & adaptateurs",
                "Encapsuler de nouvelles integrations de la niche derriere des adaptateurs asynchrones (202 Accepted, retries, Zero-Secret)",
                8,
                _topic_alignment_bonus(readme_txt, topic_keywords, 8),
                3,
            )
        )
    if _has_any(("openapi.json", "openapi.yaml", "schema.prisma", "src/domain", "src/models", "docs/01_WHITE_PAPER.md", "docs/WHITE_PAPER.md")):
        findings.append(
            (
                "concepts-features",
                f"[Harvest {local_path.name}] Enrichir concepts metier & categories fonctionnelles",
                "Integrer les entites et categories fonctionnelles manquantes en restant strictement aligne sur WHITE_PAPER.md",
                8,
                _topic_alignment_bonus(readme_txt, topic_keywords, 8),
                3,
            )
        )
    return findings


def harvest_competitors(
    repos_raw: str,
    known_titles: set[str] | None = None,
    topic_keywords: set[str] | None = None,
) -> list[CandidateImprovement]:
    """Phase 2 : Extraction concurrentielle multi-axes depuis COMPETITOR_REPOS avec deduplication et sujet."""
    items: list[CandidateImprovement] = []
    seen = {t.strip().lower() for t in (known_titles or set()) if t.strip()}
    entries = [r.strip() for r in repos_raw.replace(",", " ").split() if r.strip()]
    for entry in entries[:10]:
        local_path = Path(entry)
        if local_path.exists() and local_path.is_dir():
            lic = _detect_local_license(local_path)
            for cat, title, how_better, imp, align, eff in _analyze_local_competitor_axes(local_path, topic_keywords):
                if title.lower() in seen:
                    continue
                seen.add(title.lower())
                items.append(
                    CandidateImprovement(
                        title=title,
                        source=str(local_path),
                        how_better=how_better,
                        impact=imp,
                        dna_alignment=align,
                        effort=eff,
                        source_license=lic,
                        category=f"competitive-{cat}",
                    )
                )
        elif "github.com/" in entry:
            slug = entry.rstrip("/").split("github.com/", 1)[-1]
            parts = slug.split("/")
            if len(parts) >= 2:
                api_url = f"https://api.github.com/repos/{parts[0]}/{parts[1]}"
                try:
                    req = urllib.request.Request(api_url, headers={"Accept": "application/vnd.github+json"})
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        meta = json.loads(resp.read().decode("utf-8"))
                    lic = (meta.get("license") or {}).get("spdx_id") or "UNKNOWN"
                    desc = meta.get("description") or "patterns architecture et DX"
                    align = _topic_alignment_bonus(desc, topic_keywords, 7)
                    title = f"[Harvest {parts[1]}] Evaluer patterns DX/Robustesse"
                    if title.lower() not in seen:
                        seen.add(title.lower())
                        items.append(
                            CandidateImprovement(
                                title=title,
                                source=entry,
                                how_better=f"Transmuter de zero les bonnes idees ({desc[:80]}) dans notre stack",
                                impact=6,
                                dna_alignment=align,
                                effort=4,
                                source_license=lic,
                                category="competitive-harvest",
                            )
                        )
                except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
                    continue
    return items


def load_implemented_titles(candidates_path: Path) -> set[str]:
    """Retourne les titres deja implementes/clotures pour eviter les doublons."""
    if not candidates_path.exists():
        return set()
    try:
        raw = json.loads(candidates_path.read_text(encoding="utf-8"))
    except Exception:
        return set()
    entries = raw if isinstance(raw, list) else raw.get("candidates", [])
    return {
        str(e.get("title", "")).strip()
        for e in entries
        if str(e.get("status", "open")).strip().lower() in {"done", "implemented", "closed"}
    }


def load_json_candidates(candidates_path: Path) -> list[CandidateImprovement]:
    """Charge des candidats d'amelioration depuis config/improvement_candidates.json si present."""
    if not candidates_path.exists():
        return []
    try:
        raw = json.loads(candidates_path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[improvement-loop] Fichier candidats invalide ({candidates_path}): {exc}", file=sys.stderr)
        return []
    result: list[CandidateImprovement] = []
    for entry in raw if isinstance(raw, list) else raw.get("candidates", []):
        if str(entry.get("status", "open")).strip().lower() in {"done", "implemented", "closed"}:
            continue
        result.append(
            CandidateImprovement(
                title=str(entry["title"]),
                source=str(entry.get("source", "Benchmark concurrent")),
                how_better=str(entry.get("how_better", "Simplifier et unifier dans notre architecture")),
                impact=int(entry["impact"]),
                dna_alignment=int(entry["dna_alignment"]),
                effort=int(entry["effort"]),
                source_license=str(entry.get("source_license", "MIT")),
                category=str(entry.get("category", "architecture")),
                notes=str(entry.get("notes", "")),
            )
        )
    return result


def render_audit_sync_block(
    accepted: list[CandidateImprovement],
    rejected: list[CandidateImprovement],
    localhost_status: str,
) -> str:
    """Genere le tableau priorise au format du protocole Copier et Faire Mieux."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    lines = [
        AUTO_START,
        f"## Synthese d'Iteration Continue (Mise a jour : {now})",
        "",
        f"- **Etat QA Localhost / BrowserOS :** {localhost_status}",
        f"- **Ameliorations retenues :** {len(accepted)} | **Rejetees (A < 5) :** {len(rejected)}",
        "",
        "### Plan d'Amelioration Priorise (« Faire Mieux »)",
        "",
        "| Priorite | Amelioration / Correction | Source d'inspiration | Comment nous allons faire mieux | Score ($S$) | Garde-fou |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    if accepted:
        for idx, item in enumerate(accepted, start=1):
            guard = item.rejection_reason or item.license_notice
            lines.append(
                f"| {idx} | {item.title} | {item.source} (`{item.source_license}`) | {item.how_better} | **{item.score:.2f}** (I={item.impact}, A={item.dna_alignment}, E={item.effort}) | {guard} |"
            )
    else:
        lines.append(
            "| - | *Aucun candidat ouvert* | - | *Lancer un audit BrowserOS ou renseigner `config/improvement_candidates.json`* | - | - |"
        )

    if rejected:
        lines.extend(["", "### Idees Rejetees (Regle d'Or de l'ADN / No Bloat)", ""])
        for item in rejected:
            lines.append(
                f"- **{item.title}** ({item.source}) — *{item.rejection_reason}* (S={item.score:.2f})"
            )

    lines.extend(["", "### Prochaine Action Immediate", ""])
    if accepted:
        top = accepted[0]
        lines.append(
            f"**Priorite #1 (S={top.score:.2f}) :** {top.title} — {top.how_better}"
        )
    else:
        lines.append(
            "Verifier le rendu localhost avec BrowserOS neo (`scripts/browseros_visual_probe.js`) puis completer le prochain cycle."
        )
    lines.append(AUTO_END)
    return "\n".join(lines)


def sync_audit_markdown(
    audit_path: Path,
    accepted: list[CandidateImprovement],
    rejected: list[CandidateImprovement],
    localhost_status: str,
) -> None:
    """Met a jour docs/IMPROVEMENT_AUDIT.md tout en preservant le diagnostic manuel."""
    block = render_audit_sync_block(accepted, rejected, localhost_status)
    if audit_path.exists():
        content = audit_path.read_text(encoding="utf-8")
        if AUTO_START in content and AUTO_END in content:
            before, rest = content.split(AUTO_START, 1)
            _, after = rest.split(AUTO_END, 1)
            audit_path.write_text(before + block + after, encoding="utf-8")
            return
        audit_path.write_text(content.rstrip() + "\n\n" + block + "\n", encoding="utf-8")
        return

    audit_path.parent.mkdir(parents=True, exist_ok=True)
    template = (
        "# Chapitre 7 — Cycle d'Amélioration Constante : Protocole « Copier et Faire Mieux »\n\n"
        "Référence : [`03_CULTURE_COPIER_ET_FAIRE_MIEUX.md`](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md) & [`04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md`](./04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md)\n\n"
        "### 1. Diagnostic de Notre Projet Actuel\n"
        "* **Identite & Forces a preserver :** Monorepo cible / projet configure (`TARGET_PROJECT_DIR`), securite Zero-Secret on GPU, execution Podman/Docker, ergonomie TDAH-Friendly & coherence Anti-Akira.\n"
        "* **Defauts & Manques critiques identifies :**\n"
        "  * Consulter [`09_CYCLE_REPORT.md`](./09_CYCLE_REPORT.md) (integration reelle) et [`10_VISUAL_DEFECTS_REPORT.md`](./10_VISUAL_DEFECTS_REPORT.md) (defauts visuels & 10 tests UX TDAH-Friendly sur localhost).\n\n"
        "### 2. Synthese des Meilleures Qualites Concurrentes de la Niche (Harvesting Multi-Facettes)\n"
        "* *(Completer lors de chaque analyse de concurrents de la meme niche sur les 10 facettes : Concepts & Modele Mental, Categories de Fonctionnalites, UI & Design System, UX & Micro-Interactions, Workflows Utilisateurs E2E, Connexions Services Tiers, Architecture & Modularite, Robustesse & Securite, Performance, Qualite/DX/Tests — en verifiant la licence open source.)*\n\n"
        f"{block}\n"
    )
    audit_path.write_text(template, encoding="utf-8")


def append_sprint_priorities(sprint_path: Path, accepted: list[CandidateImprovement], top_n: int = 3) -> None:
    """Injecte ou met a jour les taches prioritaires dans docs/NEXT_SPRINT.md."""
    marker_start = "<!-- AUTO-IMPROVEMENT-SPRINT-START -->"
    marker_end = "<!-- AUTO-IMPROVEMENT-SPRINT-END -->"
    lines = [
        marker_start,
        "## Ameliorations & Corrections Prioritaires (Cycle « Copier et Faire Mieux »)",
        "",
    ]
    if accepted:
        for idx, item in enumerate(accepted[:top_n], start=1):
            lines.append(f"{idx}. **{item.title}** (Score S={item.score:.2f}) : {item.how_better}")
    else:
        lines.append("1. Aucun defaut critique en attente ; poursuivre la validation BrowserOS et les tests d'integration.")
    lines.append(marker_end)
    block = "\n".join(lines)

    if sprint_path.exists():
        content = sprint_path.read_text(encoding="utf-8")
        if marker_start in content and marker_end in content:
            before, rest = content.split(marker_start, 1)
            _, after = rest.split(marker_end, 1)
            sprint_path.write_text(before + block + after, encoding="utf-8")
            return
        sprint_path.write_text(content.rstrip() + "\n\n" + block + "\n", encoding="utf-8")
    else:
        sprint_path.parent.mkdir(parents=True, exist_ok=True)
        sprint_path.write_text("# Prochain sprint (30 min)\n\n" + block + "\n", encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Boucle d'amelioration constante (Copier et Faire Mieux)")
    parser.add_argument("--workdir", default=os.environ.get("FACTORY_DIR", "."))
    parser.add_argument("--factory-dir", default=None)
    parser.add_argument("--min-dna-align", type=int, default=None)
    parser.add_argument("--license", default=None)
    parser.add_argument("--sync", action="store_true", help="Synchronise docs/IMPROVEMENT_AUDIT.md")
    parser.add_argument("--update-sprint", action="store_true", help="Met aussi a jour docs/NEXT_SPRINT.md")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    workdir = Path(args.workdir).resolve()
    factory_dir = Path(args.factory_dir).resolve() if args.factory_dir else workdir
    env = load_factory_env(factory_dir)
    min_dna_align = (
        args.min_dna_align
        if args.min_dna_align is not None
        else int(env.get("IMPROVEMENT_MIN_DNA_ALIGN", "5"))
    )
    project_license = args.license or env.get("PROJECT_LICENSE", "MIT")

    qa_json = factory_dir / "logs" / "localhost_qa.json"
    candidates_json = factory_dir / "config" / "improvement_candidates.json"
    audit_md = resolve_doc_file(factory_dir / "docs", "IMPROVEMENT_AUDIT.md", for_write=True)
    sprint_md = resolve_doc_file(factory_dir / "docs", "NEXT_SPRINT.md", for_write=True)

    localhost_status = "Non execute"
    if qa_json.exists():
        try:
            localhost_status = json.loads(qa_json.read_text(encoding="utf-8")).get("localhost_status", "Inconnu")
        except Exception:
            localhost_status = "Rapport QA illisible"

    known_titles = load_implemented_titles(candidates_json)
    topic_keywords = _extract_topic_keywords(workdir, env)
    candidates = (
        load_visual_defect_candidates(qa_json)
        + audit_internal_codebase(workdir, max_file_lines=int(env.get("GPU_MAX_FILE_LINES", "100")))
        + harvest_competitors(env.get("COMPETITOR_REPOS", ""), known_titles=known_titles, topic_keywords=topic_keywords)
        + load_json_candidates(candidates_json)
    )
    accepted, rejected = prioritize_candidates(
        candidates,
        min_dna_align=min_dna_align,
        target_license=project_license,
    )

    if args.sync or not audit_md.exists():
        sync_audit_markdown(audit_md, accepted, rejected, localhost_status)
    if args.update_sprint:
        append_sprint_priorities(sprint_md, accepted)

    print(
        f"[improvement-loop] retenues={len(accepted)} rejetees={len(rejected)} top={accepted[0].title if accepted else 'aucune'}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
