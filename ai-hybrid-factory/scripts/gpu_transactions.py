#!/usr/bin/env python3
"""Transactions sans .git (snapshots/rollback) et merge Git incremental par worker."""

from __future__ import annotations

import difflib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

SNAPSHOT_DIRS = (
    "backend",
    "harvester",
    "frontend",
    "packages",
    "infra",
    "database",
    "e2e",
    "tests",
    "docs",
    "fixtures",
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

MERGE_ORDER = ("shared-db", "backend", "harvester", "frontend", "packages")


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
    collisions = [f"{rel} (conflit entre {', '.join(owners[rel])})" for rel in sorted(conflicting_paths)]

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


def _git(workdir: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(workdir), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def is_git_worktree(workdir: Path) -> bool:
    try:
        return _git(workdir, "rev-parse", "--is-inside-work-tree", check=False).returncode == 0
    except Exception:
        return False


def git_transactions_enabled(workdir: Path) -> bool:
    if os.environ.get("GPU_GIT_WORKTREES", "auto").strip().lower() in {"0", "false", "off"}:
        return False
    return is_git_worktree(workdir)


def has_uncommitted_changes(workdir: Path) -> bool:
    """Vrai uniquement si des fichiers **suivis** divergent du commit.

    Les artefacts non suivis (logs/, output/, data/, .env) ne doivent pas
    desactiver l'isolation worktree : sinon le pipeline retombe en mode
    fallback et un echec global annule le travail valide des workers.
    """
    if not is_git_worktree(workdir):
        return False
    status = _git(workdir, "status", "--porcelain", "--untracked-files=no", check=False)
    # Les .pyc regeneres a chaque import et les metadata .factory-* synchronisees par l'hote
    # ne doivent pas desactiver l'isolation worktree.
    ignored_prefixes = (".factory-scripts/", ".factory-docs/")
    dirty = [
        line
        for line in status.stdout.splitlines()
        if "__pycache__" not in line
        and not line.rstrip().endswith(".pyc")
        and not any(line[3:].strip().startswith(pref) for pref in ignored_prefixes)
    ]
    return bool(dirty)


def reset_sprint_branches(workdir: Path) -> None:
    """Nettoie les branches sprint/* et worker/* d'un cycle precedent (session chaude).

    Sans cela, un cycle chaud reutilise `sprint/1` du cycle precedent et ramene
    le workspace en arriere lors du `git checkout sprint/1`.
    """
    if not is_git_worktree(workdir):
        return
    prune_worktrees(workdir)
    if _git(workdir, "rev-parse", "--verify", "--quiet", "HEAD", check=False).returncode != 0:
        return
    _git(workdir, "checkout", "-B", "master", "HEAD", check=False)
    refs = _git(workdir, "for-each-ref", "--format=%(refname:short)", "refs/heads/sprint", "refs/heads/worker", check=False)
    for branch in refs.stdout.splitlines():
        name = branch.strip()
        if name and name != "master":
            _git(workdir, "branch", "-D", name, check=False)


def ensure_sprint_branch(workdir: Path, sprint_id: str) -> str:
    """Cree (ou reutilise) la branche d'integration sprint/<id> sans perdre le travail local."""
    branch = f"sprint/{sprint_id}"
    exists = _git(workdir, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", check=False).returncode == 0
    if not exists:
        _git(workdir, "branch", branch, "HEAD")
    return branch


def _workers_ordered(workers: list[str]) -> list[str]:
    known = [w for w in MERGE_ORDER if w in workers]
    return known + sorted(w for w in workers if w not in known)


def _write_global_fail(log_dir: Path, sprint_id: str, worker: str, error: str) -> Path:
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / f"global_fail_{sprint_id}_{worker}.json"
    path.write_text(
        json.dumps(
            {
                "sprint": sprint_id,
                "worker": worker,
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "error": error[-8000:],
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def _export_verified_patch(workdir: Path, artifacts_dir: Path, sprint_id: str, worker: str) -> Path:
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    patch_path = artifacts_dir / f"{stamp}_{sprint_id}_{worker}.patch"
    proc = _git(workdir, "format-patch", "-1", "HEAD", "--stdout", check=False)
    patch_path.write_text(proc.stdout or "", encoding="utf-8")
    return patch_path


def _export_working_patch(workdir: Path, artifacts_dir: Path, sprint_id: str, worker: str) -> Path:
    """Archive le diff du worker AVANT validation globale (conserve meme si revert)."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    patch_path = artifacts_dir / f"{stamp}_{sprint_id}_{worker}_worktree.patch"
    _git(
        workdir,
        "add",
        "-N",
        "-A",
        "--",
        ".",
        ":!.env",
        ":!.vast_remote_env",
        ":!.vast_remote_app.env",
        ":!logs",
        ":!.factory_artifacts",
        check=False,
    )
    try:
        proc = _git(workdir, "diff", "--binary", check=False)
        patch_path.write_text(proc.stdout or "", encoding="utf-8")
    finally:
        _git(workdir, "reset", "-q", check=False)
    return patch_path


def commit_verified_worker(
    workdir: Path,
    sprint_id: str,
    worker: str,
    summary: str = "",
    artifacts_dir: Path | None = None,
) -> dict[str, str] | None:
    """Commit atomique + tag verified/<sprint>/<worker> + export .patch hors rollback."""
    if not is_git_worktree(workdir):
        return None
    status = _git(workdir, "status", "--porcelain", check=False)
    if status.returncode != 0 or not status.stdout.strip():
        return None
    if _git(workdir, "config", "user.name", check=False).stdout.strip() == "":
        _git(workdir, "config", "user.name", "ai-hybrid-factory", check=False)
    if _git(workdir, "config", "user.email", check=False).stdout.strip() == "":
        _git(workdir, "config", "user.email", "factory@localhost", check=False)
    _git(
        workdir,
        "add",
        "-A",
        "--",
        ".",
        ":!.env",
        ":!.vast_remote_env",
        ":!.vast_remote_app.env",
        ":!logs",
        ":!.factory_artifacts",
        check=False,
    )
    msg = f"feat(worker-{worker}): {(summary or 'verified increment').strip()[:120]} [sprint-{sprint_id} verified]"
    commit = _git(workdir, "commit", "-q", "-m", msg, check=False)
    if commit.returncode != 0 and "nothing to commit" not in (commit.stdout + commit.stderr).lower():
        return None
    tag = f"verified/{sprint_id}/{worker}"
    _git(workdir, "tag", "-f", tag, "HEAD", check=False)
    artifacts = artifacts_dir or (workdir / ".factory_artifacts" / "verified")
    patch = _export_verified_patch(workdir, artifacts, sprint_id, worker)
    head = _git(workdir, "rev-parse", "HEAD", check=False).stdout.strip()
    return {"worker": worker, "tag": tag, "patch": str(patch), "commit": head}


def merge_worker_outputs_incremental(
    workdir: Path,
    sprint_id: str,
    worker_results: list[dict[str, Any]],
    validate_fn: Callable[[], tuple[bool, str]],
    log_dir: Path | None = None,
    summary: str = "",
) -> dict[str, Any]:
    """Merge worker par worker : si la suite globale casse, revert chirurgical du seul fautif.

    Le tag verified/<sprint>/<worker> et le .patch sont conserves meme en cas de revert.
    """
    log_path = log_dir or (workdir / "logs")
    passing = [r for r in worker_results if r.get("passed") and r.get("staged_files")]
    workers = _workers_ordered([str(r.get("worker", "unknown")) for r in passing])
    by_worker = {str(r.get("worker", "unknown")): r for r in passing}
    merged_workers: list[str] = []
    failed_workers: list[str] = []
    merged_files: list[str] = []
    failures: list[dict[str, str]] = []

    if not git_transactions_enabled(workdir):
        merged, collisions, rejected = merge_worker_outputs_transactional(workdir, worker_results)
        ok, out = validate_fn()
        if not ok:
            rollback_workspace(workdir, snapshot_workspace(workdir), merged)
            collisions = [*collisions, f"global verification failed: {out[-1000:]}"]
        return {
            "merged": merged,
            "merged_workers": [] if not ok else sorted(by_worker),
            "failed_workers": [] if ok else sorted(by_worker),
            "failures": [] if ok else [{"worker": "*", "error": out}],
            "collisions": collisions,
            "rejected": rejected,
        }

    ensure_sprint_branch(workdir, sprint_id)
    _git(workdir, "checkout", f"sprint/{sprint_id}", check=False)
    for worker in workers:
        res = by_worker[worker]
        pre_snap = snapshot_workspace(workdir)
        staged = res.get("staged_files", {})
        touched: list[str] = []
        for rel, content in staged.items():
            if Path(rel).is_absolute() or ".." in Path(rel).parts:
                continue
            dest = (workdir / rel).resolve()
            try:
                dest.relative_to(workdir.resolve())
            except ValueError:
                continue
            if content is None:
                dest.unlink(missing_ok=True)
                touched.append(f"deleted:{rel}")
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(content, encoding="utf-8")
                touched.append(rel)
        artifacts_dir = workdir / ".factory_artifacts" / "verified"
        _export_working_patch(workdir, artifacts_dir, sprint_id, worker)
        ok, out = validate_fn()
        if ok:
            checkpoint = commit_verified_worker(workdir, sprint_id, worker, summary or res.get("last_error", ""))
            merged_workers.append(worker)
            merged_files.extend(touched)
            if checkpoint is None:
                failures.append({"worker": worker, "error": "commit verified impossible (aucun changement Git)"})
            continue

        _write_global_fail(log_path, sprint_id, worker, out)
        rollback_workspace(workdir, pre_snap, touched)
        failed_workers.append(worker)
        failures.append({"worker": worker, "error": out[-4000:]})

    return {
        "merged": sorted(set(merged_files)),
        "merged_workers": merged_workers,
        "failed_workers": failed_workers,
        "failures": failures,
        "collisions": [],
        "rejected": [str(r.get("worker")) for r in worker_results if not r.get("passed")],
    }


def worktrees_root(workdir: Path) -> Path:
    return Path(os.environ.get("FACTORY_WORKTREES_DIR", "/tmp/factory_worktrees"))


def create_worker_worktree(workdir: Path, sprint_id: str, worker: str) -> Path:
    """Cree un git worktree isole pour un worker sur la branche worker/<sprint>/<worker>."""
    branch = f"worker/{sprint_id}/{worker}"
    path = worktrees_root(workdir) / f"{sprint_id}_{worker}"
    if path.exists():
        # Retirer l'entree Git avant d'effacer le dossier; sinon l'admin worktree garde
        # un chemin enregistre et le prochain `worktree add` echoue.
        _git(workdir, "worktree", "remove", "--force", str(path), check=False)
        shutil.rmtree(path, ignore_errors=True)
    prune_worktrees(workdir)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        _git(workdir, "worktree", "add", "-f", "-B", branch, str(path), f"sprint/{sprint_id}")
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or str(exc)).strip()
        raise RuntimeError(f"git worktree add ({branch}) a echoue: {detail}") from exc
    shared = path / "harvester" / "shared-db"
    if (path / "harvester" / "src" / "db").exists():
        if shared.is_symlink() and not shared.exists():
            shared.unlink()  # symlink cassé recopie par le worktree
        if not shared.exists() and not shared.is_symlink():
            shared.parent.mkdir(parents=True, exist_ok=True)
            shared.symlink_to("../backend/src/db")
    return path


WORKSPACE_DIRS = ("backend", "harvester", "frontend", "packages")


def link_node_modules(workdir: Path, worktree: Path, scope: tuple[str, ...] = ()) -> None:
    """Lie les node_modules en lecture seule pour demarrer sans npm ci.

    Tous les workspaces sont lies, pas seulement ``scope`` : le schema partage
    (``harvester/shared-db`` -> ``backend/src/db``) importe des dependances
    resolues depuis ``backend/node_modules``. Ne lier que le workspace courant
    casse cette resolution dans le worktree (drizzle-orm introuvable).
    """
    rels: list[Path] = [Path(".")]
    for name in WORKSPACE_DIRS:
        rels.append(Path(name))
    # Workspaces imbriques (ex. packages/shared-db) : on suit un niveau.
    for parent in list(rels):
        base = workdir / parent
        if base.is_dir():
            for child in sorted(base.iterdir()):
                if child.is_dir() and (child / "node_modules").exists():
                    rels.append(parent / child.name)
    for rel in rels:
        src = workdir / rel / "node_modules"
        if not src.exists():
            continue
        dest = worktree / rel / "node_modules"
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            dest.symlink_to(src.resolve())


def remove_worker_worktree(workdir: Path, worktree: Path) -> None:
    _git(workdir, "worktree", "remove", "--force", str(worktree), check=False)
    shutil.rmtree(worktree, ignore_errors=True)


def prune_worktrees(workdir: Path) -> None:
    _git(workdir, "worktree", "prune", check=False)


def list_worktrees(workdir: Path) -> list[str]:
    proc = _git(workdir, "worktree", "list", "--porcelain", check=False)
    return [line.removeprefix("worktree ") for line in proc.stdout.splitlines() if line.startswith("worktree ")]
