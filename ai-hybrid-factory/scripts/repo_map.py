#!/usr/bin/env python3
"""Carte structurelle legere (Repo Map type Aider sans dependance Tree-sitter)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

TS_SYMBOL_RE = re.compile(
    r"^\s*export\s+(?:async\s+)?(?:function|class|interface|type|const)\s+([A-Za-z_][A-Za-z0-9_]*)"
)
HONO_ROUTE_RE = re.compile(r"\b(?:app|router)\.(get|post|put|patch|delete)\(\s*['\"]([^'\"]+)['\"]")
SH_FUNC_RE = re.compile(r"^\s*(?:function\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\(\)\s*\{")
IMPORT_RE = re.compile(r"(?:from\s+['\"]([^'\"]+)['\"]|^\s*(?:from|import)\s+([A-Za-z0-9_.]+))", re.MULTILINE)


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
    return syms


def _extract_ts_symbols(text: str) -> list[str]:
    syms: list[str] = []
    for line in text.splitlines():
        m = TS_SYMBOL_RE.match(line)
        if m:
            syms.append(m.group(1))
    for method, route in HONO_ROUTE_RE.findall(text):
        syms.append(f"{method.upper()} {route}")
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


def build_repo_map(
    workdir: Path,
    target_dirs: tuple[str, ...],
    ignore_dirs: set[str] | None = None,
    max_chars: int = 4500,
) -> str:
    """Genere un Repo Map classe par importance (references croisees) sous contrainte de tokens."""
    ignored = ignore_dirs or {".git", "node_modules", "dist", ".expo", "__pycache__", ".pytest_cache", "data", "logs"}
    candidates: list[tuple[Path, str, list[str]]] = []
    all_imports_blob: list[str] = []

    for d in target_dirs:
        base = workdir / d
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_symlink() or not p.is_file():
                continue
            if any(part in ignored for part in p.parts):
                continue
            if p.suffix.lower() not in {".py", ".ts", ".tsx", ".mjs", ".sh"}:
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            all_imports_blob.extend(m[0] or m[1] for m in IMPORT_RE.findall(text))
            syms = extract_file_symbols(p)
            if syms:
                candidates.append((p, str(p.relative_to(workdir)), syms))

    ref_text = "\n".join(all_imports_blob)
    scored: list[tuple[int, str, list[str]]] = []
    for p, rel, syms in candidates:
        stem = p.stem
        score = ref_text.count(stem)
        if any(k in rel for k in ("schema.", "openapi.", "app.", "base-adapter.", "queue-manager.")):
            score += 5
        scored.append((score, rel, syms))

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
