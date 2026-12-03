#!/usr/bin/env python3
"""Orchestrateur multi-agent Contract-First & sandboxes paralleles sur GPU."""

from __future__ import annotations

import concurrent.futures
import difflib
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from gpu_context import (
    chat_completion,
    collect_scoped_context,
    record_gpu_memory,
    resolve_llm_endpoint,
)
from gpu_planner import audit_diff_with_qa, plan_micro_sprint
from gpu_runners import StuckDetector, prepare_isolated_worker_env, run_scoped_checks

COPY_IGNORE = shutil.ignore_patterns(
    ".git",
    "node_modules",
    "dist",
    ".expo",
    "__pycache__",
    ".pytest_cache",
    "data",
    "logs",
    ".logs",
    "outputs_ia",
)


def _snapshot_files(workdir: Path, dirs: tuple[str, ...]) -> dict[str, str]:
    snap: dict[str, str] = {}
    for d in dirs:
        base = workdir / d
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_symlink() or not p.is_file():
                continue
            if any(part in {"node_modules", "dist", ".expo", "__pycache__", ".logs", "logs"} for part in p.parts):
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


def _create_shadow_sandbox(workdir: Path, sandbox: Path, scope: tuple[str, ...]) -> None:
    sandbox.mkdir(parents=True, exist_ok=True)
    for sub in ("docs", "fixtures", "tests", *scope):
        src = workdir / sub
        if src.exists():
            shutil.copytree(src, sandbox / sub, ignore=COPY_IGNORE, symlinks=True, dirs_exist_ok=True)
    if "harvester" in scope and (workdir / "backend" / "src" / "db").exists():
        (sandbox / "backend" / "src").mkdir(parents=True, exist_ok=True)
        shutil.copytree(workdir / "backend" / "src" / "db", sandbox / "backend" / "src" / "db", ignore=COPY_IGNORE, dirs_exist_ok=True)
        lnk = sandbox / "harvester" / "shared-db"
        if not lnk.is_symlink():
            if lnk.exists():
                shutil.rmtree(lnk, ignore_errors=True)
            lnk.symlink_to("../backend/src/db")
    for fname in ("package.json", "tsconfig.json", ".env"):
        src_f = workdir / fname
        if src_f.exists():
            shutil.copy2(src_f, sandbox / fname)
    for nm_parent in (workdir, *(workdir / s for s in scope)):
        nm = nm_parent / "node_modules"
        if nm.exists():
            rel = nm_parent.relative_to(workdir)
            dest_nm = (sandbox / rel / "node_modules") if str(rel) != "." else (sandbox / "node_modules")
            dest_nm.parent.mkdir(parents=True, exist_ok=True)
            if not dest_nm.exists():
                dest_nm.symlink_to(nm.resolve())


def _run_worker_task(
    workdir: Path,
    task: dict[str, Any],
    worker_idx: int,
    base_env: dict[str, str],
    api_url: str,
    model: str,
    style: str,
    existing_tests: set[str],
    apply_fn: Any,
    max_iter: int = 4,
    num_ctx: int = 16384,
    timeout_sec: int = 180,
    cmd_timeout: int = 90,
) -> dict[str, Any]:
    worker_name = str(task["worker"])
    scope = tuple(task["scope"])
    goal = str(task["goal"])

    with tempfile.TemporaryDirectory(prefix=f"gpu_wt_{worker_name}_") as tmp:
        sandbox = Path(tmp)
        _create_shadow_sandbox(workdir, sandbox, scope)
        worker_env = prepare_isolated_worker_env(base_env, worker_name, worker_idx)
        last_error = f"Objectif worker `{worker_name}` : {goal}"
        changed_all: list[str] = []
        passed = False
        detector = StuckDetector(limit=3)

        for it in range(1, max_iter + 1):
            ctx_text, _ = collect_scoped_context(sandbox, scope, last_error)
            sys_prompt = (
                f"Tu es le Worker `{worker_name}` (scope exclusif: {', '.join(scope)}). "
                "Phase 1: remplis `diagnosis` avant de coder. Phase 2: produis `edits` (preferes) ou `files`. "
                "Respecte fichiers <= 100 lignes et contrats dans docs/openapi.json & backend/src/db/schema.ts. "
                "Reponds UNIQUEMENT en JSON valide: "
                '{"diagnosis": "...", "summary": "...", "done": false, "edits": [...], "files": [...], "delete": []}.'
            )
            usr_prompt = f"Iteration {it}/{max_iter} | Worker={worker_name}\nObjectif: {goal}\nFeedback precedent:\n{last_error[-3000:]}\n\n{ctx_text}"
            plan = chat_completion(
                api_url=api_url,
                model=model,
                messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": usr_prompt}],
                temperature=0.1,
                num_ctx=num_ctx,
                timeout_sec=timeout_sec,
                style=style,
                usage_workdir=workdir,
            )
            if not plan:
                last_error = "Reponse LLM invalide ou timeout."
                continue

            ok_apply, changed, note = apply_fn(plan, existing_tests, target_workdir=sandbox, allowed_roots=scope)
            if not ok_apply:
                stuck, reason, hint = detector.observe(sandbox, [], False, note)
                last_error = f"{hint}\n{note}".strip()
                if stuck:
                    last_error = f"{reason}: {last_error}"
                    break
                continue
            changed_all.extend(changed)

            chk_ok, chk_out = run_scoped_checks(sandbox, scope, worker_env, cmd_timeout=cmd_timeout)
            if chk_ok and (plan.get("done") or changed):
                passed = True
                break
            stuck, reason, hint = detector.observe(sandbox, changed, chk_ok, chk_out)
            last_error = "\n".join(p for p in (hint, note, chk_out) if p).strip()
            if stuck:
                last_error = f"{reason}: {last_error}"
                break

        staged_files: dict[str, str | None] = {}
        for rel in set(changed_all):
            if rel.startswith("deleted:"):
                clean = rel.removeprefix("deleted:")
                staged_files[clean] = None
            else:
                p = sandbox / rel
                if p.exists() and p.is_file():
                    staged_files[rel] = p.read_text(encoding="utf-8")

        return {
            "worker": worker_name,
            "scope": scope,
            "passed": passed,
            "changed": sorted(set(changed_all)),
            "staged_files": staged_files,
            "last_error": last_error[-1200:],
        }


def _merge_worker_outputs(workdir: Path, worker_results: list[dict[str, Any]]) -> list[str]:
    merged: list[str] = []
    for res in worker_results:
        for rel, content in res["staged_files"].items():
            dest = (workdir / rel).resolve()
            if content is None:
                dest.unlink(missing_ok=True)
                merged.append(f"deleted:{rel}")
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(content, encoding="utf-8")
                if rel.endswith((".py", ".sh")):
                    dest.chmod(0o755)
                merged.append(rel)
    return sorted(set(merged))


def run_multiagent_session(
    workdir: Path,
    base_env: dict[str, str],
    api_url: str,
    configured_model: str,
    existing_tests: set[str],
    apply_fn: Any,
    full_verify_fn: Any,
    log_fn: Any,
    soft_deadline: float,
) -> tuple[int, list[str], str]:
    """Enchaine des micro-sprints autonomes Contract-First + parallelisme worktree + QA Auditor."""
    style, model = resolve_llm_endpoint(
        api_url,
        configured_model,
        style=base_env.get("LOCAL_LLM_STYLE", "auto"),
        fallbacks_csv=base_env.get("OLLAMA_FALLBACK_MODELS", ""),
    )
    max_sprints = int(base_env.get("GPU_MAX_MICRO_SPRINTS", "6"))
    max_workers = max(1, int(base_env.get("GPU_WORKERS", "3")))
    num_ctx = int(base_env.get("OLLAMA_NUM_CTX", "16384"))
    llm_timeout = int(base_env.get("GPU_LLM_TIMEOUT_SEC", "180"))
    cmd_timeout = int(base_env.get("GPU_COMMAND_TIMEOUT_SEC", "90"))
    use_qa = base_env.get("GPU_QA_AUDITOR", "true").lower() == "true"
    max_lines = int(base_env.get("GPU_MAX_FILE_LINES", "100"))

    all_changed: list[str] = []
    last_note = ""
    log_fn(f"Session multi-agent GPU demarree (style={style}, model={model}, workers={max_workers}, max_sprints={max_sprints})")

    for sprint_idx in range(1, max_sprints + 1):
        if time.monotonic() >= soft_deadline:
            return 1, all_changed, "Marge temporelle atteinte avant nouveau micro-sprint"

        sprint = plan_micro_sprint(workdir, api_url, model, style=style, num_ctx=num_ctx, timeout_sec=llm_timeout, sprint_index=sprint_idx)
        log_fn(f"[Sprint {sprint_idx}/{max_sprints}] {sprint['sprint_title']} (done={sprint['done']})")
        if sprint["done"] and not sprint["tasks"] and not sprint["contract_goal"]:
            ok_final, out_final = full_verify_fn()
            if ok_final:
                return 0, all_changed, "Tous les objectifs WHITE_PAPER / NEXT_SPRINT sont valides"
            sprint = {
                "sprint_title": "Correction erreurs pipeline",
                "contract_goal": "",
                "tasks": [{"worker": "backend", "scope": ["backend"], "goal": f"Corriger :\n{out_final[-1500:]}"}],
                "done": False,
            }

        pre_snap = _snapshot_files(workdir, ("backend", "harvester", "frontend"))
        sprint_changed: list[str] = []

        if sprint.get("contract_goal"):
            c_res = _run_worker_task(
                workdir,
                {"worker": "contract", "scope": ["backend"], "goal": sprint["contract_goal"]},
                0,
                base_env,
                api_url,
                model,
                style,
                existing_tests,
                apply_fn,
                max_iter=3,
                num_ctx=num_ctx,
                timeout_sec=llm_timeout,
                cmd_timeout=cmd_timeout,
            )
            sprint_changed.extend(_merge_worker_outputs(workdir, [c_res]))
            oa_script = workdir / "scripts" / "generate_openapi.mjs"
            if oa_script.exists():
                subprocess.run(["node", str(oa_script)], cwd=workdir, capture_output=True, timeout=30)

        tasks = sprint.get("tasks", [])[:max_workers]
        if tasks:
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(tasks), max_workers)) as pool:
                futures = [
                    pool.submit(
                        _run_worker_task,
                        workdir,
                        t,
                        idx + 1,
                        base_env,
                        api_url,
                        model,
                        style,
                        existing_tests,
                        apply_fn,
                        max_iter=4,
                        num_ctx=num_ctx,
                        timeout_sec=llm_timeout,
                        cmd_timeout=cmd_timeout,
                    )
                    for idx, t in enumerate(tasks)
                ]
                worker_results = [f.result() for f in futures]
            sprint_changed.extend(_merge_worker_outputs(workdir, worker_results))

        all_changed.extend(sprint_changed)
        ok_full, full_out = full_verify_fn()
        if not ok_full:
            record_gpu_memory(workdir, failed_attempt=f"Sprint {sprint_idx} echec verification: {full_out[-250:]}")
            last_note = full_out[-500:]
            log_fn(f"[Sprint {sprint_idx}] Verification globale en echec : tentative suivante")
            continue

        if use_qa and sprint_changed:
            diff_txt = compute_workspace_diff(pre_snap, workdir, sprint_changed)
            qa_res = audit_diff_with_qa(
                workdir,
                sprint_changed,
                diff_txt,
                full_out,
                api_url,
                model,
                style=style,
                num_ctx=num_ctx,
                timeout_sec=llm_timeout,
                max_file_lines=max_lines,
            )
            log_fn(f"[Sprint {sprint_idx}] QA Auditor : approved={qa_res['approved']} ({len(qa_res['defects'])} remarque(s))")
            if not qa_res["approved"] and qa_res["defects"]:
                defects_by_worker: dict[str, list[str]] = {}
                for d in qa_res["defects"]:
                    defects_by_worker.setdefault(d["worker"], []).append(f"[{d['severity']}] {d['file']}: {d['detail']}")
                fix_tasks = [
                    {"worker": w, "scope": [w], "goal": "Corriger retours QA:\n" + "\n".join(msgs)}
                    for w, msgs in defects_by_worker.items()
                    if (workdir / w).is_dir()
                ]
                if fix_tasks:
                    with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(fix_tasks), max_workers)) as pool:
                        fix_results = [
                            f.result()
                            for f in [
                                pool.submit(
                                    _run_worker_task,
                                    workdir,
                                    ft,
                                    i + 1,
                                    base_env,
                                    api_url,
                                    model,
                                    style,
                                    existing_tests,
                                    apply_fn,
                                    max_iter=2,
                                    num_ctx=num_ctx,
                                    timeout_sec=llm_timeout,
                                    cmd_timeout=cmd_timeout,
                                )
                                for i, ft in enumerate(fix_tasks)
                            ]
                        ]
                    merged_fix = _merge_worker_outputs(workdir, fix_results)
                    all_changed.extend(merged_fix)
                    if merged_fix:
                        post_ok, post_out = full_verify_fn()
                        if not post_ok:
                            record_gpu_memory(workdir, failed_attempt=f"Sprint {sprint_idx} echec post-QA: {post_out[-250:]}")
                            last_note = post_out[-500:]
                            continue

        if any(p.startswith("backend/") for p in sprint_changed):
            oa_script = workdir / "scripts" / "generate_openapi.mjs"
            if oa_script.exists():
                subprocess.run(["node", str(oa_script)], cwd=workdir, capture_output=True, timeout=30)

        record_gpu_memory(workdir, sprint_summary=f"{sprint['sprint_title']} ({len(sprint_changed)} fichiers)")
        last_note = sprint["sprint_title"]

    ok_end, out_end = full_verify_fn()
    return (0 if ok_end else 1), sorted(set(all_changed)), (last_note or out_end[-500:])
