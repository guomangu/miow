#!/usr/bin/env python3
"""Carte structurelle par graphe d'imports et PageRank (Aider clean-room sans Tree-sitter)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

TS_SYMBOL_RE = re.compile(
    r"^\s*export\s+(?:default\s+)?(?:async\s+)?(?:function|class|interface|type|enum|const)\s+([A-Za-z_][A-Za-z0-9_]*)"
)
TS_DEFAULT_FUNC_RE = re.compile(r"^\s*export\s+default\s+function\s+([A-Za-z_][A-Za-z0-9_]*)")
DRIZZLE_TABLE_RE = re.compile(r"\bexport\s+const\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*pgTable\(")
HONO_ROUTE_RE = re.compile(r"\b(?:app|router)\.(get|post|put|patch|delete)\(\s*['\"]([^'\"]+)['\"]")
SH_FUNC_RE = re.compile(r"^\s*(?:function\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\(\)\s*\{")
TS_IMPORT_RE = re.compile(r"""(?:from\s+['"]([^'"]+)['"]|import\s*\(\s*['"]([^'"]+)['"]\s*\)|require\(\s*['"]([^'"]+)['"]\s*\))""")
PY_IMPORT_RE = re.compile(r"^\s*(?:from\s+([A-Za-z0-9_.]+)\s+import|import\s+([A-Za-z0-9_., ]+))", re.MULTILINE)


def _extract_py_symbols(text: str) -> list[str]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    syms: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = [n.name for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))][:5]
            suffix = f"({', '.join(methods)})" if methods else ""
            syms.append(f"class {node.name}{suffix}")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = [a.arg for a in node.args.args if a.arg != "self"][:4]
            syms.append(f"def {node.name}({', '.join(args)})")
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id.isupper() and len(syms) < 14:
                    syms.append(tgt.id)
    return syms


def _extract_ts_symbols(text: str) -> list[str]:
    syms: list[str] = []
    seen: set[str] = set()
    for line in text.splitlines():
        for regex in (DRIZZLE_TABLE_RE, TS_DEFAULT_FUNC_RE, TS_SYMBOL_RE):
            m = regex.match(line)
            if m and m.group(1) not in seen:
                label = f"table {m.group(1)}" if regex is DRIZZLE_TABLE_RE else m.group(1)
                syms.append(label)
                seen.add(m.group(1))
                break
    for method, route in HONO_ROUTE_RE.findall(text):
        tag = f"{method.upper()} {route}"
        if tag not in seen:
            syms.append(tag)
            seen.add(tag)
    return syms


def _extract_sh_symbols(text: str) -> list[str]:
    return [m.group(1) + "()" for line in text.splitlines() if (m := SH_FUNC_RE.match(line))]


def extract_file_symbols(path: Path) -> list[str]:
    """Extrait les symboles exportes/cles d'un fichier Python, TypeScript ou Bash."""
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return []
    suffix = path.suffix.lower()
    if suffix == ".py":
        return _extract_py_symbols(text)
    if suffix in {".ts", ".tsx", ".mjs", ".js"}:
        return _extract_ts_symbols(text)
    if suffix == ".sh":
        return _extract_sh_symbols(text)
    return []


def _resolve_import_targets(src_rel: str, text: str, known_rels: set[str], by_stem: dict[str, list[str]]) -> set[str]:
    targets: set[str] = set()
    src_dir = Path(src_rel).parent

    for g1, g2, g3 in TS_IMPORT_RE.findall(text):
        spec = (g1 or g2 or g3).strip()
        if not spec.startswith("."):
            continue
        clean = spec
        for ext in (".js", ".mjs", ".ts", ".tsx"):
            if clean.endswith(ext):
                clean = clean[: -len(ext)]
                break
        base = (src_dir / clean).as_posix()
        # Normaliser .. sans acceder au disque
        norm_parts: list[str] = []
        for part in base.split("/"):
            if part in ("", "."):
                continue
            if part == ".." and norm_parts:
                norm_parts.pop()
            elif part != "..":
                norm_parts.append(part)
        norm_base = "/".join(norm_parts)
        for cand_ext in (".ts", ".tsx", ".mjs", ".js", "/index.ts", "/index.tsx"):
            cand = norm_base + cand_ext
            if cand in known_rels and cand != src_rel:
                targets.add(cand)

    for from_mod, imp_mods in PY_IMPORT_RE.findall(text):
        mods = [from_mod] if from_mod else [m.strip().split(" as ")[0] for m in imp_mods.split(",")]
        for mod in mods:
            leaf = mod.strip().lstrip(".").split(".")[-1]
            for cand in by_stem.get(leaf, []):
                if cand != src_rel:
                    targets.add(cand)
    return targets


def _compute_pagerank(nodes: list[str], edges: dict[str, set[str]], iterations: int = 5) -> dict[str, float]:
    n = len(nodes)
    if n == 0:
        return {}
    damping = 0.85
    ranks = {u: 1.0 / n for u in nodes}
    inbound: dict[str, list[str]] = {u: [] for u in nodes}
    for u, targets in edges.items():
        for v in targets:
            if v in inbound:
                inbound[v].append(u)
    for _ in range(iterations):
        next_ranks: dict[str, float] = {}
        for u in nodes:
            in_sum = sum(ranks[src] / max(1, len(edges[src])) for src in inbound[u])
            next_ranks[u] = (1.0 - damping) / n + damping * in_sum
        ranks = next_ranks
    return ranks


def resolve_related_files(
    workdir: Path,
    seed_files: list[Path],
    target_dirs: tuple[str, ...],
    ignore_dirs: set[str] | None = None,
) -> list[Path]:
    """Retourne les fichiers directement importes par `seed_files` pour classement du contexte."""
    ignored = ignore_dirs or {".git", "node_modules", "dist", ".expo", "__pycache__", ".pytest_cache", "data", "logs"}
    all_files: list[str] = []
    by_stem: dict[str, list[str]] = {}
    for d in target_dirs:
        base = workdir / d
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_symlink() or not p.is_file() or any(part in ignored for part in p.parts):
                continue
            if p.suffix.lower() not in {".py", ".ts", ".tsx", ".mjs", ".js", ".sh"}:
                continue
            rel = p.relative_to(workdir).as_posix()
            all_files.append(rel)
            by_stem.setdefault(p.stem, []).append(rel)

    known = set(all_files)
    related: list[Path] = []
    seen: set[str] = set()
    for sf in seed_files:
        try:
            rel = sf.resolve().relative_to(workdir.resolve()).as_posix()
            text = sf.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for target in sorted(_resolve_import_targets(rel, text, known, by_stem)):
            if target not in seen:
                seen.add(target)
                related.append(workdir / target)
    return related


def build_repo_map(
    workdir: Path,
    target_dirs: tuple[str, ...],
    ignore_dirs: set[str] | None = None,
    max_chars: int = 4500,
) -> str:
    """Genere un Repo Map classe par centralite de graphe d'imports (PageRank) sous contrainte de tokens."""
    ignored = ignore_dirs or {".git", "node_modules", "dist", ".expo", "__pycache__", ".pytest_cache", "data", "logs"}
    file_texts: dict[str, str] = {}
    file_syms: dict[str, list[str]] = {}
    by_stem: dict[str, list[str]] = {}

    for d in target_dirs:
        base = workdir / d
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_symlink() or not p.is_file():
                continue
            if any(part in ignored for part in p.parts):
                continue
            if p.suffix.lower() not in {".py", ".ts", ".tsx", ".mjs", ".js", ".sh"}:
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            rel = p.relative_to(workdir).as_posix()
            file_texts[rel] = text
            by_stem.setdefault(p.stem, []).append(rel)
            syms = extract_file_symbols(p)
            if syms:
                file_syms[rel] = syms

    known = set(file_texts.keys())
    edges = {rel: _resolve_import_targets(rel, txt, known, by_stem) for rel, txt in file_texts.items()}
    ranks = _compute_pagerank(list(known), edges)

    scored: list[tuple[float, str, list[str]]] = []
    for rel, syms in file_syms.items():
        boost = 0.25 if any(k in rel for k in ("schema.", "openapi.", "app.", "base-adapter.", "queue-manager.")) else 0.0
        scored.append((ranks.get(rel, 0.0) + boost, rel, syms))

    scored.sort(key=lambda item: (-item[0], item[1]))
    lines = ["=== REPO_MAP (Symbols) ==="]
    used = len(lines[0]) + 1
    for _score, rel, syms in scored:
        entry = f"- {rel}: {', '.join(syms[:10])}"
        if used + len(entry) + 1 > max_chars:
            lines.append("- ... (carte tronquee)")
            break
        lines.append(entry)
        used += len(entry) + 1
    return "\n".join(lines) + "\n"
