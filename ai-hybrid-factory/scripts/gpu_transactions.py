#!/usr/bin/env python3
"""Gestion transactionnelle sans .git : snapshots, detection de conflits et rollback multi-agent."""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Any

SNAPSHOT_DIRS = (
    "backend",
    "harvester",
    "frontend",
    "packages",
    "infra",
    "database",
    "e2e",
    "tests/unit",
    "control-plane",
    "mcp-server",
    "bootstrap",
    "fossbilling",
    "containers",
    "templates",
    "config",
)
IGNORED_PARTS = {
    "node_modules",
    "dist",
    ".expo",
    "__pycache__",
    ".pytest_cache",
    ".logs",
    "logs",
    "data",
    ".git",
    ".venv",
    "shared-db",
}


def snapshot_workspace(workdir: Path, dirs: tuple[str, ...] = SNAPSHOT_DIRS) -> dict[str, str]:
    """Capture l'etat texte complet des repertoires de travail avant un micro-sprint."""
    snap: dict[str, str] = {}
    for d in dirs:
        base = workdir / d
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_symlink() or not p.is_file():
                continue
            if any(part in IGNORED_PARTS for part in p.parts):
                continue
            try:
                snap[str(p.relative_to(workdir))] = p.read_text(encoding="utf-8")
            except Exception:
                continue
    return snap


def compute_workspace_diff(before: dict[str, str], workdir: Path, changed_files: list[str]) -> str:
    """Genere un diff unifie sans dependre de .git (compatible rsync GPU)."""
    chunks: list[str] = []
    for rel in sorted(set(changed_files)):
        clean_rel = rel.removeprefix("deleted:")
        old_lines = before.get(clean_rel, "").splitlines(keepends=True)
        target = workdir / clean_rel
        new_lines = target.read_text(encoding="utf-8", errors="ignore").splitlines(keepends=True) if target.exists() else []
        diff = "".join(difflib.unified_diff(old_lines, new_lines, fromfile=f"a/{clean_rel}", tofile=f"b/{clean_rel}"))
        if diff:
            chunks.append(diff)
    return "\n".join(chunks)


def merge_worker_outputs_transactional(
    workdir: Path,
    worker_results: list[dict[str, Any]],
    allow_failed: bool = False,
) -> tuple[list[str], list[str], list[str]]:
    """Fusionne uniquement les workers valides et refuse les collisions inter-workers."""
    rejected_workers: list[str] = []
    passing: list[dict[str, Any]] = []
    owners: dict[str, list[str]] = {}

    for res in worker_results:
        worker_name = str(res.get("worker", "unknown"))
        if not res.get("passed") and not allow_failed:
            if res.get("staged_files"):
                rejected_workers.append(worker_name)
            continue
        passing.append(res)
        for rel in res.get("staged_files", {}):
            owners.setdefault(rel, []).append(worker_name)

    conflicting_paths = {rel for rel, ws in owners.items() if len(ws) > 1}
    collisions = [
        f"{rel} (conflit entre {', '.join(owners[rel])})"
        for rel in sorted(conflicting_paths)
    ]

    merged: list[str] = []
    root = workdir.resolve()
    for res in passing:
        for rel, content in res.get("staged_files", {}).items():
            if rel in conflicting_paths:
                continue
            dest = (root / rel).resolve()
            try:
                dest.relative_to(root)
            except ValueError:
                continue
            if content is None:
                dest.unlink(missing_ok=True)
                merged.append(f"deleted:{rel}")
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(content, encoding="utf-8")
                if rel.endswith((".py", ".sh")):
                    dest.chmod(0o755)
                merged.append(rel)

    return sorted(set(merged)), collisions, rejected_workers


def rollback_workspace(workdir: Path, pre_snap: dict[str, str], touched_files: list[str]) -> list[str]:
    """Restaure exactement le snapshot pre-sprint apres echec de verification ou QA."""
    restored: list[str] = []
    root = workdir.resolve()
    candidates = {rel.removeprefix("deleted:") for rel in touched_files} | set(pre_snap.keys())
    for rel in sorted(candidates):
        target = (root / rel).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            continue
        if rel in pre_snap:
            original = pre_snap[rel]
            current = target.read_text(encoding="utf-8", errors="ignore") if target.exists() else None
            if current != original:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(original, encoding="utf-8")
                if rel.endswith((".py", ".sh")):
                    target.chmod(0o755)
                restored.append(rel)
        elif rel in {t.removeprefix("deleted:") for t in touched_files} and target.exists():
            target.unlink(missing_ok=True)
            restored.append(f"removed:{rel}")
    return restored
