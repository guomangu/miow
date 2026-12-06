#!/usr/bin/env python3
"""Orchestrateur multi-agent Contract-First, KV-cache prefixe, inspection et transactions."""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from gpu_context import (
    SHARED_SYSTEM_PREFIX,
    build_shared_prefix,
    chat_completion,
    collect_scoped_context,
    compute_prefix_hash,
    inspect_requested_context,
    record_gpu_memory,
    recent_failure_lessons,
    resolve_llm_endpoint,
    urlopen_no_proxy,
)
from gpu_planner import audit_diff_with_qa, plan_micro_sprint
from gpu_runners import (
    StuckDetector,
    cleanup_isolated_worker_env,
    format_structured_errors,
    lock_protected_paths,
    parse_node_test_errors,
    parse_tsc_errors,
    prepare_isolated_worker_env,
    run_scoped_checks,
    unlock_protected_paths,
    verify_sandbox_baseline,
)
from gpu_transactions import (
    commit_verified_worker,
    compute_workspace_diff,
    create_worker_worktree,
    ensure_sprint_branch,
    git_transactions_enabled,
    has_uncommitted_changes,
    link_node_modules,
    merge_worker_outputs_incremental,
    merge_worker_outputs_transactional,
    prune_worktrees,
    remove_worker_worktree,
    reset_sprint_branches,
    rollback_workspace,
    snapshot_workspace,
)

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

SCOPE_HINTS = {
    "backend": "backend/src/cms/ai/openapi-paths.ts (première édition obligatoire), backend/src/lib/env.ts, backend/tests/",
    "harvester": "harvester/src/core/job-backoff.ts (nouveau, première édition obligatoire), harvester/src/core/webhook-delivery.ts, harvester/tests/ ; imports DB: utiliser `../db/schema.js` tel quel et ne jamais modifier `harvester/src/db/schema.ts`.",
    "frontend": "frontend/src/cms/studio/advanced-section.tsx (nouveau, première édition obligatoire, <=60 lignes), frontend/src/cms/studio/form-field.tsx, frontend/src/cms/studio/confirm-action.ts, frontend/tests/",
    "packages": "packages/cli/ (première édition obligatoire), packages/expo-sdui/",
}

# Alias retrocompatibles
_snapshot_files = snapshot_workspace


TARGET_FILE_RE = re.compile(r"`?((?:backend|harvester|frontend|packages)/[A-Za-z0-9_./\-]+\.(?:ts|tsx|js|mjs|json|css|md|sql))`?")


def _extract_target_files(goal: str, scope: tuple[str, ...], limit: int = 4) -> list[str]:
    hits: list[str] = []
    for match in TARGET_FILE_RE.findall(goal or ""):
        rel = match.strip().lstrip("./")
        if any(rel == s or rel.startswith(s + "/") for s in scope) and rel not in hits:
            hits.append(rel)
        if len(hits) >= limit:
            break
    return hits


def _derive_allowed_paths(task: dict[str, Any], scope: tuple[str, ...]) -> list[str]:
    explicit = task.get("allowed_paths")
    if isinstance(explicit, list) and explicit:
        return [str(p) for p in explicit if str(p).strip()]
    return [f"{s}/**" for s in scope]


def _qa_fix_allowed_paths(worker: str, changed_files: list[str]) -> list[str]:
    """Autorise une correction QA ciblee et un module source voisin si le refactor en cree un."""
    allowed: set[str] = {f"{worker}/tests/**", "tests/unit/**"}
    for changed in changed_files:
        rel = str(changed).removeprefix("deleted:").strip()
        if not rel.startswith(f"{worker}/"):
            continue
        allowed.add(rel)
        suffix = Path(rel).suffix
        parent = str(Path(rel).parent)
        if suffix and parent != worker:
            allowed.add(f"{parent}/*{suffix}")
    return sorted(allowed)


def _qa_outcome_verified(initial: dict[str, Any], post_fix: dict[str, Any] | None = None) -> bool:
    """Un sprint est publiable seulement si l'audit initial ou son re-audit approuve le diff."""
    return bool(initial.get("approved")) or bool(post_fix and post_fix.get("approved"))


def _llm_endpoint_ready(api_url: str, style: str, timeout_sec: float = 3.0) -> tuple[bool, str]:
    """Sonde l'API du modele avant de consommer un micro-sprint et ses workers."""
    base = api_url.rstrip("/")
    if style == "ollama":
        probe_url = f"{base}/api/tags"
    else:
        probe_url = f"{base}/models" if base.endswith("/v1") else f"{base}/v1/models"
    try:
        with urlopen_no_proxy(probe_url, timeout=timeout_sec) as response:
            if response.status >= 400:
                return False, f"HTTP {response.status} sur {probe_url}"
        return True, ""
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return False, f"{probe_url}: {str(exc)[:240]}"


def _wait_for_llm_endpoint(
    api_url: str,
    style: str,
    timeout_sec: int,
    log_fn: Callable[[str], None],
    *,
    probe_fn: Callable[[str, str], tuple[bool, str]] | None = None,
    sleep_fn: Callable[[float], None] | None = None,
) -> tuple[bool, str]:
    """Attend une relance bornée du serveur d'inférence après une coupure brève."""
    probe = probe_fn or _llm_endpoint_ready
    sleep = sleep_fn or time.sleep
    deadline = time.monotonic() + max(0, timeout_sec)
    attempt = 0
    while True:
        ready, error = probe(api_url, style)
        if ready:
            return True, ""
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False, error
        attempt += 1
        log_fn(f"API LLM indisponible ({error}); attente de reprise {attempt} (max {timeout_sec}s)")
        sleep(min(3.0, remaining))


def _preinject_target_files(workdir: Path, target_files: list[str], max_chars: int = 12000) -> str:
    chunks: list[str] = []
    used = 0
    for rel in target_files:
        p = workdir / rel
        if not p.exists() or not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")[:6000]
        block = f"=== TARGET_FILE: {rel} (contenu integral pre-injecte) ===\n{text}\n"
        if used + len(block) > max_chars:
            break
        chunks.append(block)
        used += len(block)
    return "\n".join(chunks)


def _edit_size_guidance(sandbox: Path, target_files: list[str]) -> str:
    """Indique au worker quand une reecriture complete sera rejetee par l'anti-troncature."""
    notes: list[str] = []
    for rel in target_files:
        path = sandbox / rel
        if not path.is_file():
            continue
        try:
            lines = len(path.read_text(encoding="utf-8", errors="ignore").splitlines())
        except OSError:
            continue
        if lines > 20:
            notes.append(
                f"`{rel}` contient {lines} lignes : reecriture complete risquee/rejetee par anti-troncature; "
                "utilise une edition search/replace exacte, conserve les exports et extrais un helper si la modularisation est demandee."
            )
    if not notes:
        return ""
    return "=== CONTRAINTES DE TAILLE DES FICHIERS EXISTANTS ===\n" + "\n".join(notes)


def _dump_worker_error(
    workdir: Path,
    sprint_id: str,
    worker: str,
    stage: str,
    output: str,
) -> Path:
    """Artefact JSON structure pour toute erreur de compilation/test/application."""
    out_dir = workdir / "logs"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    path = out_dir / f"worker_error_{sprint_id}_{worker}_{stamp}.json"
    tsc_errors = parse_tsc_errors(output)
    if not tsc_errors and output:
        for m in re.finditer(r"^([^\s(]+)\((\d+),(\d+)\):\s+(TS\d+)\s+(.+)$", output, re.MULTILINE):
            tsc_errors.append(
                {
                    "file": m.group(1),
                    "line": int(m.group(2)),
                    "column": int(m.group(3)),
                    "code": m.group(4),
                    "message": m.group(5).strip(),
                }
            )
            if len(tsc_errors) >= 10:
                break
    node_errors = parse_node_test_errors(output)
    if not node_errors and output:
        for m in re.finditer(r"^([^\s].+?)\s+::\s+(.*?)\s+->\s+(.+)$", output, re.MULTILINE):
            node_errors.append(
                {
                    "test_file": m.group(1).strip(),
                    "full_name": m.group(2).strip(),
                    "message": m.group(3).strip()[:500],
                }
            )
            if len(node_errors) >= 5:
                break
    # La queue tronquee masque souvent les lignes `not ok` : on garde le log complet.
    full_log = path.with_suffix(".log")
    full_log.write_text(output or "", encoding="utf-8", errors="ignore")
    failing = [str(e.get("full_name") or e.get("test_file") or "") for e in node_errors]
    payload = {
        "sprint": sprint_id,
        "worker": worker,
        "stage": stage,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tsc_errors": tsc_errors,
        "node_test_errors": node_errors,
        "failing_tests": [x for x in failing if x],
        "vitest_errors": [],
        "full_log": str(full_log),
        "raw_output": (output or "")[-12000:],
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _repair_payload(sandbox: Path, check_output: str) -> str:
    tsc_errors = parse_tsc_errors(check_output)
    lines: list[str] = ["=== REPAIR_PAYLOAD (1 tour unique) ==="]
    for err in tsc_errors:
        rel = str(err.get("file", ""))
        line_no = int(err.get("line", 1) or 1)
        p = sandbox / rel
        ctx = ""
        if p.exists() and p.is_file():
            src = p.read_text(encoding="utf-8", errors="ignore").splitlines()
            start = max(1, line_no - 10)
            end = min(len(src), line_no + 10)
            ctx = "\n".join(f"{i}: {src[i - 1]}" for i in range(start, end + 1))
        lines.append(f"- {rel}:{line_no} {err.get('code')} {err.get('message')}\n{ctx}")
    lines.append(
        "Contrainte : conserve tout le contenu existant ; pour un fichier > 150 lignes ou une reduction > 45%, "
        "utilise exclusivement search/replace cible. Ne renvoie pas un fichier tronque."
    )
    node_errors = parse_node_test_errors(check_output)
    if node_errors:
        lines.append("=== TESTS NODE EN ECHEC ===")
        lines.extend(format_structured_errors([], node_errors).splitlines())
    if not tsc_errors and not node_errors:
        lines.extend((check_output or "").splitlines()[:30])
    symbols = set(re.findall(r"'([A-Za-z_][A-Za-z0-9_]*)'", check_output or ""))
    symbols.update(
        re.findall(r"\b(?:type|interface|const|function|class)\s+([A-Za-z_][A-Za-z0-9_]*)", check_output or "")
    )
    signatures: list[str] = []
    for p in sorted(sandbox.rglob("*.ts")):
        if any(part in {"node_modules", "dist", ".git"} for part in p.parts):
            continue
        try:
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.lstrip().startswith("export") and any(sym in line for sym in symbols):
                    signatures.append(f"{p.relative_to(sandbox)}: {line.strip()[:180]}")
                    if len(signatures) >= 20:
                        break
        except Exception:
            continue
        if len(signatures) >= 20:
            break
    if signatures:
        lines.append("=== SIGNATURES EXPORTEES REFERENCEES ===")
        lines.extend(signatures)
    return "\n".join(lines)


def _normalized_source(text: str) -> str:
    """Comparaison tolerante aux espaces de fin de ligne uniquement."""
    return "\n".join(line.rstrip() for line in text.splitlines()).strip()


def _effective_changes(sandbox: Path, workdir: Path, changed: list[str]) -> list[str]:
    """Filtre les ecritures identiques a la source (violation du contrat Write-First)."""
    effective: list[str] = []
    for rel in changed:
        clean = rel.removeprefix("deleted:")
        src = sandbox / clean
        orig = workdir / clean
        if rel.startswith("deleted:"):
            effective.append(rel)
            continue
        if not src.exists():
            continue
        if orig.exists() and src.is_file():
            if orig.read_bytes() == src.read_bytes():
                continue
            old = orig.read_text(encoding="utf-8", errors="ignore")
            new = src.read_text(encoding="utf-8", errors="ignore")
            # Un simple nettoyage d'espaces ne constitue pas une evolution.
            if _normalized_source(old) == _normalized_source(new):
                continue
        effective.append(rel)
    return effective


def _worker_failure_summary(error_text: str, stage: str = "") -> str:
    """Extrait la cause utile sans confondre une ligne de code avec un diagnostic."""
    patterns = (
        r"PolicyGuard\s*:\s*[^\n]+",
        r"INTERDIT\s*:\s*[^\n]+",
        r"Reecriture suspecte\s*\([^\n]+",
        r"Contrat Write-First viole\s*:\s*[^\n]+",
        r"Error \[ERR_MODULE_NOT_FOUND\]:[^\n]+",
        r"Error \[[A-Z0-9_]+\]:[^\n]+",
        r"[^\s:]+\.(?:tsx?|jsx?)\(\d+,\d+\):\s*TS\d{4}[^\n]*",
        r"\bTS\d{4}\b[^\n]*",
        r"error TS\d+:[^\n]+",
        r"Expected values to be (?:strictly )?deep-equal:[^\n]*",
        r"AssertionError:[^\n]+",
        r"ERR_ASSERTION[^\n]*",
        r"The expression evaluated to a falsy value:[^\n]*",
        r"not ok \d+ - [^\n]+",
        r"(?i:timeout)[^\n]*",
    )
    for pattern in patterns:
        match = re.search(pattern, error_text or "")
        if match:
            return match.group(0).strip()[:360]
    lines = [
        line.strip()
        for line in (error_text or "").splitlines()
        if line.strip()
        and "VITE_CONFIG_NATIVE_IGNORE_WARNING" not in line
        and "planned to become the default in a future major version of Vite" not in line
    ]
    if stage == "write_first":
        return "Contrat Write-First viole : aucune edition effective n'a ete produite."
    return (lines[-1] if lines else "Cause non detaillee")[:360]


def _failure_learning(worker: str, stage: str, error_text: str) -> dict[str, Any]:
    """Classifie un echec, produit une remediation concrete et une signature stable."""
    cause = _worker_failure_summary(error_text, stage)
    normalized = re.sub(r"\s+", " ", cause.lower()).strip()
    if "enoent" in normalized or "no such file or directory" in normalized:
        category, remediation = (
            "missing_worktree_path",
            "Le chemin manque dans le worktree isole. N'ajoute pas une dependance vers un autre depot ou vers la factory; "
            "base le changement sur les fichiers presents dans ce scope, puis corrige ou retire le test genere qui lit ce chemin absent.",
        )
    elif "expected values to be deep-equal" in normalized or "expected values to be strictly deep-equal" in normalized or "err_assertion" in normalized:
        category, remediation = (
            "behavioral_assertion_mismatch",
            "Le changement ne respecte pas un contrat verifie par les tests existants. Lis ensemble les valeurs attendue et obtenue; "
            "corrige le comportement de production, conserve les garanties de retry/securite et ne supprime ni n'affaiblis le test.",
        )
    elif "vitest" in normalized or "node:test" in normalized:
        category, remediation = "test_runner_mismatch", "reutiliser le runner configure du workspace (node:test pour backend/harvester); verifier imports et exports existants."
    elif "export(s) requis" in normalized or ("export" in normalized and "supprim" in normalized):
        category, remediation = "public_api_break", "conserver les exports publics existants; ajouter une implementation compatible sans supprimer ni renommer le symbole utilise par les tests ou appelants."
    elif "has no exported member" in normalized or "did you mean to use default import" in normalized:
        category, remediation = "invalid_import_or_export", "Le compilateur confirme que ce symbole n'est pas un export nomme; suivre sa suggestion d'import par defaut, verifier le typecheck, et conserver les exports publics existants du module."
    elif "err_module_not_found" in normalized or "cannot find package" in normalized or "does not provide an export" in normalized:
        category, remediation = "invalid_import_or_export", "verifier le package.json et les exports du worktree avant d'editer; ne pas inventer de chemin ni de symbole."
    elif "bloc 'search' introuvable" in normalized or "doit correspondre exactement" in normalized:
        category, remediation = "search_block_mismatch", "Recopier un bloc distinctif d'au moins 40 caracteres depuis TARGET_FILE; le validateur tolere uniquement l'indentation si l'occurrence reste unique, puis remplacer ce bloc exact."
    elif "reecriture complete interdite" in normalized or "reecriture suspecte" in normalized or "tronc" in normalized or "mode replace_file" in normalized:
        category, remediation = "unsafe_large_rewrite", "Pour un fichier existant de plus de 20 lignes, renvoyer uniquement edits[] avec path, search exact d'au moins 40 caracteres et replace local; n'utiliser ni files ni replace_file. Si aucun patch cible n'est sûr, choisir une autre correction autorisee."
    elif re.search(r"\bts\d{4}\b", normalized) or "unterminated string" in normalized or "unexpected token" in normalized:
        category, remediation = "typescript_syntax_error", "corriger la premiere erreur TypeScript/JSX indiquee, par search/replace local; verifier l'equilibre des balises et des guillemets sans reecrire le fichier entier."
    elif "write-first" in normalized or stage == "write_first":
        category, remediation = "empty_or_noop_edit", "faire une modification source reelle, cible et verifiable; comparer le diff avant de repondre."
    elif stage in {"scoped_checks", "repair_checks"}:
        category, remediation = "scoped_check_failure", "corriger l'assertion ou l'implementation a partir du premier diagnostic imbrique, puis relancer les checks du scope."
    elif "timeout" in normalized:
        category, remediation = "timeout", "reduire le lot a une modification atomique et respecter les limites de temps; ne pas repeter le meme appel bloque."
    else:
        category, remediation = "worker_failure", "diagnostiquer le log complet, changer d'approche et produire un diff minimal avant de relancer."
    signature_text = re.sub(r"/(?:tmp|var/tmp)/[^\s'\"`]+", "<temporary-path>", normalized)
    signature_text = re.sub(r":\d+:\d+\b", ":<line>:<column>", signature_text)
    signature = hashlib.sha256(f"{worker}|{stage}|{category}|{signature_text}".encode()).hexdigest()[:16]
    retryable = stage in {"worker_response", "llm_response", "write_first", "apply", "scoped_checks", "repair_checks", "repair_apply"}
    return {
        "worker": worker,
        "stage": stage,
        "category": category,
        "cause": cause,
        "signature": signature,
        "remediation": remediation,
        "retryable": retryable,
    }


def _retry_feedback(event: dict[str, Any]) -> str:
    return (
        "Echec precedent diagnostique (signature " + str(event.get("signature", "?")) + "): "
        + str(event.get("cause", "cause inconnue")) + "\n"
        + "Cause classee: " + str(event.get("category", "inconnue")) + ". Correction obligatoire: "
        + str(event.get("remediation", "diagnostiquer avant de repeter"))
        + "\nCette relance repart d'un sandbox propre. Ne reproduis pas l'approche fautive."
    )


def _blocked_rewrite_feedback(sandbox: Path, error_text: str) -> str:
    """Ajoute le fichier exact et le format de patch requis après un rejet de réécriture."""
    patterns = (
        r"Reecriture complete interdite pour ([^\s(]+)\s*\(",
        r"Reecriture suspecte \(([^\s]+) reduit",
    )
    rel = next((match.group(1) for pattern in patterns if (match := re.search(pattern, error_text))), "")
    if not rel:
        return ""
    source = sandbox / rel
    contents = ""
    safe_source = True
    try:
        source.resolve().relative_to(sandbox.resolve())
    except (OSError, RuntimeError, ValueError):
        safe_source = False
    if safe_source and source.exists() and source.is_file():
        contents = source.read_text(encoding="utf-8", errors="ignore")[:6000]
    feedback = [
        f"Fichier rejeté: {rel}. Réparation obligatoire: renvoie une entrée `edits[]` avec `path`, `search` et `replace`; `search` doit recopier exactement un bloc unique d'au moins 40 caractères, `replace` ne contient que la modification locale.",
        "N'envoie pas ce fichier dans `files` et n'utilise pas `replace_file`. Si aucune modification locale sûre ne répond à l'objectif, choisis une autre cible autorisée.",
    ]
    if contents:
        feedback.append(f"=== SOURCE DE {rel} ===\n{contents}")
    return "\n".join(feedback)


def _should_suppress_qa_failure(stage: str, result: dict[str, Any]) -> bool:
    """Stoppe la repetition d'un defaut QA dont le patch n'a pas passe les gardes."""
    if result.get("passed"):
        return False
    error_text = str(result.get("last_error", "")).lower()
    changed = result.get("changed") or []
    no_op_qa = (
        stage == "write_first"
        and "identique au fichier source" in error_text
        and not changed
    )
    blocked_markers = (
        "export(s) requis",
        "reecriture complete interdite",
        "bloc 'search' trop court",
        "bloc 'search' introuvable",
        "doit correspondre exactement",
    )
    blocked_qa_patch = stage == "apply" and any(marker in error_text for marker in blocked_markers)
    return no_op_qa or blocked_qa_patch


def _qa_resolution_event(task: dict[str, Any], changed: list[str]) -> dict[str, Any] | None:
    """Marque les défauts de la tâche QA comme traités après audit approuvé du worker fusionné."""
    keys = [key for key in task.get("qa_defect_keys", []) if isinstance(key, str)]
    worker = str(task.get("worker", ""))
    touched_workers = {str(rel).removeprefix("deleted:").split("/", 1)[0] for rel in changed}
    if not keys or worker not in touched_workers:
        return None
    return {
        "worker": worker,
        "stage": "qa_approved",
        "category": "qa_defect_resolved",
        "cause": "Le worker a fusionné un correctif approuvé par le QA Auditor.",
        "remediation": "Ne pas rejouer ce défaut pour le même rapport; une nouvelle empreinte QA peut le rouvrir.",
        "retryable": False,
        "qa_defect_keys": keys,
        "qa_report_timestamp": str(task.get("qa_report_timestamp", "")),
        "suppress_qa_for_report": True,
    }


def _final_session_result(
    ok: bool,
    output: str,
    qa_unverified: bool,
    last_note: str,
    changed: list[str],
    log_fn: Any,
) -> tuple[int, list[str], str]:
    if not ok:
        detail = (output or "Vérification finale sans sortie.")[-1200:]
        log_fn(f"Vérification globale finale en échec : {detail}")
    if qa_unverified:
        log_fn("Session incomplete : au moins un sprint conserve un audit QA non approuve")
    if not ok:
        note = (output or "Vérification globale finale en échec.")[-500:]
    elif qa_unverified:
        note = "Au moins un sprint conserve un audit QA non approuvé."
    else:
        note = last_note or output[-500:]
    return (0 if ok and not qa_unverified else 1), sorted(set(changed)), note


def _merge_worker_outputs(workdir: Path, worker_results: list[dict[str, Any]]) -> list[str]:
    merged, _collisions, _rejected = merge_worker_outputs_transactional(workdir, worker_results, allow_failed=True)
    return merged


def _create_shadow_sandbox(workdir: Path, sandbox: Path, scope: tuple[str, ...]) -> None:
    sandbox.mkdir(parents=True, exist_ok=True)
    for sub in ("docs", "fixtures", "tests", *scope):
        src = workdir / sub
        if src.exists():
            shutil.copytree(src, sandbox / sub, ignore=COPY_IGNORE, symlinks=True, dirs_exist_ok=True)
    if "harvester" in scope and (workdir / "backend" / "src" / "db").exists():
        (sandbox / "backend" / "src").mkdir(parents=True, exist_ok=True)
        shutil.copytree(workdir / "backend" / "src" / "db", sandbox / "backend" / "src" / "db", ignore=COPY_IGNORE, dirs_exist_ok=True)
        # Sans backend/package.json, tsx traite le schema comme CommonJS :
        # les `export *` ne reexportent alors que `default` (cmsMedia manquant).
        for meta in ("package.json", "tsconfig.json"):
            src_meta = workdir / "backend" / meta
            if src_meta.exists():
                shutil.copy2(src_meta, sandbox / "backend" / meta)
        lnk = sandbox / "harvester" / "shared-db"
        if not lnk.is_symlink():
            if lnk.exists():
                shutil.rmtree(lnk, ignore_errors=True)
            lnk.symlink_to("../backend/src/db")
    for fname in ("package.json", "package-lock.json", "tsconfig.json", ".env"):
        src_f = workdir / fname
        if src_f.exists():
            shutil.copy2(src_f, sandbox / fname)
    pkg_json = sandbox / "package.json"
    if pkg_json.exists():
        try:
            workspaces = json.loads(pkg_json.read_text(encoding="utf-8")).get("workspaces") or []
            for ws in workspaces:
                ws_str = str(ws).strip()
                if not ws_str or any(ch in ws_str for ch in "*?["):
                    continue
                (sandbox / ws_str).mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
    # Tous les workspaces presents sont lies : le schema partage vit dans
    # backend/src/db et importe drizzle-orm depuis backend/node_modules, meme
    # quand le worker courant est `harvester`.
    nm_parents = [workdir, *(workdir / s for s in scope)]
    for child in sorted(workdir.iterdir()):
        if child.is_dir() and (child / "node_modules").exists():
            nm_parents.append(child)
    linked: set[Path] = set()
    for nm_parent in nm_parents:
        nm = nm_parent / "node_modules"
        if not nm.exists():
            continue
        rel = nm_parent.relative_to(workdir)
        dest_nm = (sandbox / rel / "node_modules") if str(rel) != "." else (sandbox / "node_modules")
        if dest_nm in linked:
            continue
        linked.add(dest_nm)
        dest_nm.parent.mkdir(parents=True, exist_ok=True)
        if not dest_nm.exists() and not dest_nm.is_symlink():
            dest_nm.symlink_to(nm.resolve())
    root_nm = workdir / "node_modules"
    if root_nm.exists():
        for sub in scope:
            ws_dir = workdir / sub
            if not ws_dir.exists() or not ws_dir.is_dir():
                continue
            dest_nm = sandbox / sub / "node_modules"
            if not dest_nm.exists():
                dest_nm.parent.mkdir(parents=True, exist_ok=True)
                dest_nm.symlink_to(root_nm.resolve())


def build_worker_messages(
    worker_name: str,
    scope: tuple[str, ...],
    goal: str,
    ctx_text: str,
    last_error: str,
    iteration: int,
    max_iter: int,
    inspection_notes: str = "",
    preinjected: str = "",
) -> list[dict[str, str]]:
    """Construit un prompt KV-cache-first : prefixe immuable en tete, tache variable en fin."""
    tail_parts = [
        f"=== ACTIVE_TASK ===",
        f"Worker `{worker_name}` | Scope exclusif: {', '.join(scope)} | Iteration {iteration}/{max_iter}",
        f"Objectif: {goal}",
        "Contrat Write-First : au moins une edition reelle et differente du contenu source.",
        "Avant d'ajouter un import de test, verifie que les modules et les exports existent dans ce worktree; "
        "copie la convention d'un test deja vert et ne cree pas de stub pour cacher un import casse.",
        "Les tests et le code doivent utiliser uniquement des fichiers presents dans ce worktree. "
        "N'assume pas que les scripts de l'orchestrateur ou d'un autre depot sont copies ici; "
        "verifie chaque chemin cible avant de l'importer ou de le lire.",
        "Les tests existants definissent les contrats fonctionnels a conserver. Ne les supprime pas et n'en affaiblis pas les assertions pour faire passer un changement.",
        "Avant de soumettre `files` ou `edits`, compare chaque contenu au TARGET_FILE fourni; ne renvoie jamais un fichier existant dont le contenu est identique a la source.",
        "Si le feedback indique un diff vide, abandonne ces chemins sans recopier leur contenu et choisis une autre petite correction directement liee a l'objectif, avec un diff fonctionnel reel.",
        "Fichier existant de plus de 20 lignes : utilise exclusivement une entree `edits[]` avec les champs `search` et `replace`, un bloc source distinctif d'au moins 40 caracteres, sans champ `mode`; le validateur peut normaliser l'indentation si une occurrence unique correspond. `replace_file` et `files` sont interdits pour un fichier existant.",
        "`create_file` est reserve a un chemin qui n'existe pas encore. Pour un fichier existant de 20 lignes ou moins, une reecriture complete n'est permise que si tu conserves son contenu utile et ses exports.",
        "Maximum 2 fichiers modifies par reponse. Ne reduis jamais un fichier existant de plus de 45%.",
    ]
    if worker_name in {"backend", "harvester"}:
        tail_parts.append(
            "Tests TypeScript : utilise exclusivement `node:test` et `node:assert/strict` dans ce scope; "
            "`vitest` est interdit et bloque par PolicyGuard."
        )
    if worker_name == "harvester":
        tail_parts.append(
            "Tests de jitter/backoff : n'assertes jamais une plage etroite autour de `Math.random`; "
            "injecte une source aleatoire deterministe ou verifies toute la plage autorisee, plafond final inclus."
        )
    elif worker_name == "frontend":
        tail_parts.append("Tests frontend : suis le runner et les imports deja configures dans `frontend/package.json`.")
    if preinjected:
        tail_parts.append(preinjected)
    if inspection_notes:
        tail_parts.append(inspection_notes[-6000:])
    tail_parts.append(f"=== FEEDBACK_AND_ERRORS ===\n{last_error[-3000:]}")
    tail_parts.append(
        "=== PRODUCTION OBLIGATOIRE ===\n"
        "Tu dois produire au moins une édition réelle (`edits` ou `files`) non vide à cette itération. "
        "Pas de nouveau `read_files`/`grep` seul. Commence par la plus petite modification concrète utile."
    )
    user_prompt = ctx_text + "\n\n" + "\n".join(tail_parts)
    return [
        {"role": "system", "content": SHARED_SYSTEM_PREFIX},
        {"role": "user", "content": user_prompt},
    ]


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
    sprint_id: str = "sprint",
) -> dict[str, Any]:
    worker_name = str(task["worker"])
    scope = tuple(task["scope"])
    goal = str(task["goal"])
    allowed_paths = _derive_allowed_paths(task, scope)
    if task.get("allowed_paths"):
        goal = f"{goal}\nChemins autorises stricts (allowed_paths) : {', '.join(allowed_paths[:8])}"
    else:
        hint = SCOPE_HINTS.get(worker_name)
        if hint:
            goal = f"{goal}\nFichiers cibles prioritaires (chemins exacts) : {hint}"
    target_files = [str(p) for p in (task.get("target_files") or []) if str(p).strip()]
    if not target_files:
        target_files = _extract_target_files(goal, scope)
    if task.get("qa_defect"):
        explicit_files = [p for p in allowed_paths if not any(ch in p for ch in "*?[")]
        target_files = explicit_files[:4] or target_files
    if worker_name == "frontend" and not task.get("qa_defect"):
        target_files = target_files[:2]
    max_output_tokens = int(os.environ.get("GPU_MAX_OUTPUT_TOKENS", "12000"))
    if worker_name == "frontend" and not task.get("qa_defect"):
        explicit = [p for p in allowed_paths if not any(ch in p for ch in "*?[")]
        test_globs = [p for p in allowed_paths if p.startswith("frontend/tests/") or p.startswith("tests/unit/")]
        if explicit:
            allowed_paths = explicit[:2] + test_globs
    llm_calls = 0

    with tempfile.TemporaryDirectory(prefix=f"gpu_wt_{worker_name}_") as tmp:
        external_sandbox = str(task.get("worktree_path") or "").strip()
        sandbox = Path(external_sandbox) if external_sandbox else Path(tmp)
        if external_sandbox:
            sandbox.mkdir(parents=True, exist_ok=True)
            if (workdir / ".env").exists() and not (sandbox / ".env").exists():
                shutil.copy2(workdir / ".env", sandbox / ".env")
        else:
            _create_shadow_sandbox(workdir, sandbox, scope)
        worker_env = prepare_isolated_worker_env(base_env, worker_name, worker_idx, sandbox_root=sandbox)
        baseline = verify_sandbox_baseline(sandbox, worker_name, worker_env)
        if not baseline.ok:
            _dump_worker_error(workdir, sprint_id, worker_name, "infra_baseline", baseline.output or baseline.reason)
            cleanup_isolated_worker_env(worker_env)
            return {
                "worker": worker_name,
                "scope": scope,
                "passed": False,
                "status": "INFRA_ERROR",
                "failure_stage": "infra_baseline",
                "changed": [],
                "staged_files": {},
                "last_error": f"Pre-Flight Baseline KO : {baseline.reason}\n{baseline.output[-1200:]}",
                "llm_calls": 0,
            }
        locked = lock_protected_paths(sandbox)
        lessons = recent_failure_lessons(workdir, worker_name)
        last_error = f"Objectif worker `{worker_name}` : {goal}"
        if lessons:
            last_error += f"\n{lessons}"
        failure_stage = "worker_response"
        inspection_notes = ""
        inspect_used = 0
        changed_all: list[str] = []
        passed = False
        repair_used = False
        detector = StuckDetector(limit=3)
        preinjected = _preinject_target_files(sandbox, target_files)
        size_guidance = _edit_size_guidance(sandbox, target_files)
        if size_guidance:
            preinjected = f"{preinjected}\n{size_guidance}" if preinjected else size_guidance

        try:
            for it in range(1, max_iter + 1):
                ctx_text, _ = collect_scoped_context(sandbox, scope, last_error)
                messages = build_worker_messages(
                    worker_name=worker_name,
                    scope=scope,
                    goal=goal,
                    ctx_text=ctx_text,
                    last_error=last_error,
                    iteration=it,
                    max_iter=max_iter,
                    inspection_notes=inspection_notes,
                    preinjected=preinjected,
                )
                llm_calls += 1
                plan = chat_completion(
                    api_url=api_url,
                    model=model,
                    messages=messages,
                    temperature=0.1,
                    num_ctx=num_ctx,
                    timeout_sec=timeout_sec,
                    style=style,
                    usage_workdir=workdir,
                    max_tokens=max_output_tokens,
                    write_required=it > 1,
                    allow_inspection=it == 1,
                    allow_empty_write=False,
                    worker_name=worker_name,
                    sprint_id=sprint_id,
                )
                if not plan:
                    failure_stage = "llm_response"
                    last_error = "Reponse LLM invalide ou timeout."
                    continue

                has_edits = bool(plan.get("edits") or plan.get("files") or plan.get("deletes") or plan.get("delete"))
                if not has_edits and (plan.get("read_files") or plan.get("grep")) and inspect_used < 1:
                    insp = inspect_requested_context(sandbox, plan, allowed_dirs=("tests/unit", *scope), max_chars=12000)
                    if insp:
                        inspect_used += 1
                        inspection_notes = insp
                        continue
                if not has_edits and not (it == 1 and plan.get("done")):
                    failure_stage = "write_first"
                    msg = (
                        "Contrat Write-First viole : ton JSON ne contient aucune edition ('edits'/'files'/'deletes'). "
                        "Tu DOIS modifier ou creer au moins un fichier cible. Ne copie aucun fichier existant sans diff reel."
                    )
                    stuck, reason, hint = detector.observe(sandbox, [], False, msg)
                    last_error = f"{hint}\n{msg}".strip()
                    if stuck:
                        last_error = f"{reason}: {last_error}"
                        break
                    continue

                ok_apply, changed, note = apply_fn(
                    plan,
                    existing_tests,
                    target_workdir=sandbox,
                    allowed_roots=scope,
                    allowed_paths=allowed_paths,
                    allow_protected=(worker_name == "contract"),
                )
                if not ok_apply:
                    failure_stage = "apply"
                    _dump_worker_error(workdir, sprint_id, worker_name, "apply", note)
                    stuck, reason, hint = detector.observe(sandbox, [], False, note)
                    last_error = f"{hint}\n{note}".strip()
                    rewrite_feedback = _blocked_rewrite_feedback(sandbox, note)
                    if rewrite_feedback:
                        last_error = f"{last_error}\n{rewrite_feedback}".strip()
                    if stuck:
                        last_error = f"{reason}: {last_error}"
                        break
                    continue
                effective = _effective_changes(sandbox, workdir, changed)
                if changed and not effective:
                    failure_stage = "write_first"
                    unchanged_paths = ", ".join(str(path) for path in changed[:4]) or "cible non identifiee"
                    msg = (
                        "Contrat Write-First viole : le contenu produit est identique au fichier source "
                        f"pour {unchanged_paths}. Ne renvoie plus ces chemins via `files` ni leur contenu source. "
                        "Identifie une autre petite correction autorisee, liee a l'objectif, avec un diff fonctionnel reel; "
                        "n'ajoute pas de changement arbitraire."
                    )
                    def summarize_edits(items: Any) -> list[dict[str, Any]]:
                        if isinstance(items, dict):
                            items = [items]
                        summary = []
                        for item in items if isinstance(items, list) else []:
                            if not isinstance(item, dict):
                                continue
                            path = next((str(item.get(k, "")) for k in ("path", "file", "filename", "rel_path", "target") if item.get(k)), "")
                            summary.append({
                                "path": path[:180],
                                "mode": str(item.get("mode", ""))[:40],
                                "search_chars": len(str(item.get("search", ""))),
                                "replace_chars": len(str(item.get("replace", item.get("content", "")))),
                            })
                        return summary[:8]
                    plan_note = {
                        "diagnosis": str(plan.get("diagnosis", ""))[:240],
                        "edits": summarize_edits(plan.get("edits", [])),
                        "files": summarize_edits(plan.get("files", [])),
                    }
                    _dump_worker_error(
                        workdir,
                        sprint_id,
                        worker_name,
                        "write_first",
                        msg + "\nRejected plan summary: " + json.dumps(plan_note, ensure_ascii=False),
                    )
                    stuck, reason, hint = detector.observe(sandbox, [], False, msg)
                    prev = last_error[-1000:] if last_error and not last_error.startswith("Contrat Write-First") else ""
                    last_error = "\n".join(p for p in (hint, msg, prev) if p).strip()
                    if stuck:
                        last_error = f"{reason}: {last_error}"
                        break
                    continue
                changed_all.extend(effective)

                chk_ok, chk_out = run_scoped_checks(sandbox, scope, worker_env, cmd_timeout=cmd_timeout)
                if not chk_ok:
                    failure_stage = "scoped_checks"
                    _dump_worker_error(workdir, sprint_id, worker_name, "scoped_checks", chk_out)
                    try:
                        (workdir / "logs").mkdir(parents=True, exist_ok=True)
                        (workdir / "logs" / f"worker_plan_{sprint_id}_{worker_name}.json").write_text(
                            json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8"
                        )
                    except Exception:
                        pass
                if chk_ok and (plan.get("done") or effective):
                    passed = True
                    break

                if effective and not repair_used:
                    repair_used = True
                    repair_payload = _repair_payload(sandbox, chk_out)
                    llm_calls += 1
                    repair_plan = chat_completion(
                        api_url=api_url,
                        model=model,
                        messages=[
                            {"role": "system", "content": SHARED_SYSTEM_PREFIX},
                            {"role": "user", "content": repair_payload},
                        ],
                        temperature=0.05,
                        num_ctx=num_ctx,
                        timeout_sec=timeout_sec,
                        style=style,
                        usage_workdir=workdir,
                        max_tokens=max_output_tokens,
                        write_required=True,
                        allow_inspection=False,
                        worker_name=worker_name,
                        sprint_id=sprint_id,
                    )
                    if repair_plan:
                        rep_ok, rep_changed, rep_note = apply_fn(
                            repair_plan,
                            existing_tests,
                            target_workdir=sandbox,
                            allowed_roots=scope,
                            allowed_paths=allowed_paths,
                            allow_protected=(worker_name == "contract"),
                        )
                        if rep_ok:
                            rep_effective = _effective_changes(sandbox, workdir, rep_changed)
                            changed_all.extend(rep_effective)
                            re_ok, re_out = run_scoped_checks(sandbox, scope, worker_env, cmd_timeout=cmd_timeout)
                            if re_ok:
                                passed = True
                                break
                            failure_stage = "repair_checks"
                            chk_out = re_out
                        else:
                            failure_stage = "repair_apply"
                            chk_out = f"{rep_note}\n{chk_out}"

                stuck, reason, hint = detector.observe(sandbox, effective, chk_ok, chk_out)
                last_error = "\n".join(p for p in (hint, note, chk_out) if p).strip()
                if stuck:
                    last_error = f"{reason}: {last_error}"
                    break
        finally:
            unlock_protected_paths(locked)
            cleanup_isolated_worker_env(worker_env)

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
            "status": "VERIFIED" if passed else "FAILED",
            "failure_stage": "" if passed else failure_stage,
            "changed": sorted(set(changed_all)),
            "staged_files": staged_files,
            "last_error": last_error[-1200:],
            "llm_calls": llm_calls,
        }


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
    """Enchaine des micro-sprints transactionnels Contract-First + QA non contournable."""
    style, model = resolve_llm_endpoint(
        api_url,
        configured_model,
        style=base_env.get("LOCAL_LLM_STYLE", "auto"),
        fallbacks_csv=base_env.get("OLLAMA_FALLBACK_MODELS", ""),
    )
    max_sprints = int(base_env.get("GPU_MAX_MICRO_SPRINTS", "12"))
    max_workers = max(1, int(base_env.get("GPU_WORKERS", "1")))
    worker_max_iter = max(1, int(base_env.get("GPU_WORKER_MAX_ITER", "5")))
    qa_fix_iter = max(1, int(base_env.get("GPU_QA_FIX_ITER", "2")))
    iterative_expansion = base_env.get("GPU_ITERATIVE_EXPANSION", "true").lower() == "true"
    min_remaining_sec = int(base_env.get("GPU_MIN_REMAINING_SEC", "180"))
    num_ctx = int(base_env.get("OLLAMA_NUM_CTX", "16384"))
    llm_timeout = int(base_env.get("GPU_LLM_TIMEOUT_SEC", "180"))
    api_recovery_timeout = max(0, int(base_env.get("GPU_API_RECOVERY_TIMEOUT_SEC", "30")))
    cmd_timeout = int(base_env.get("GPU_COMMAND_TIMEOUT_SEC", "90"))
    use_qa = base_env.get("GPU_QA_AUDITOR", "true").lower() == "true"
    max_lines = int(base_env.get("GPU_MAX_FILE_LINES", "100"))

    prefix_hash = compute_prefix_hash(SHARED_SYSTEM_PREFIX + build_shared_prefix(workdir))
    record_gpu_memory(workdir, kv_prefix_hash=prefix_hash)

    all_changed: list[str] = []
    last_note = ""
    qa_unverified = False
    expansion_rounds = 0
    log_fn(f"Session multi-agent GPU demarree (style={style}, model={model}, workers={max_workers}, kv={prefix_hash})")
    if git_transactions_enabled(workdir) and not has_uncommitted_changes(workdir):
        reset_sprint_branches(workdir)

    for sprint_idx in range(1, max_sprints + 1):
        remaining_sec = int(soft_deadline - time.monotonic()) if soft_deadline < 1e15 else 1800
        if time.monotonic() >= soft_deadline:
            log_fn(
                f"[Session] Marge worker atteinte avant le micro-sprint {sprint_idx}; "
                "lancement de la vérification finale des changements déjà fusionnés"
            )
            break

        recovery_timeout = min(api_recovery_timeout, max(0, int(soft_deadline - time.monotonic())))
        ready, probe_error = _wait_for_llm_endpoint(
            api_url, style, recovery_timeout, log_fn
        )
        if not ready:
            failure = {
                "worker": "*",
                "stage": "inference_preflight",
                "category": "inference_unavailable",
                "cause": probe_error,
                "remediation": "redemarrer le moteur puis relancer le cycle; ne pas lancer de workers sans API LLM disponible",
                "retryable": False,
            }
            record_gpu_memory(
                workdir,
                failed_attempt=f"Sprint {sprint_idx} moteur d'inference indisponible: {probe_error}",
                failure_event=failure,
            )
            log_fn(f"[Session] Arret anticipe : API LLM indisponible ({probe_error})")
            return 1, sorted(set(all_changed)), f"API LLM indisponible avant sprint {sprint_idx}: {probe_error}"

        sprint = plan_micro_sprint(
            workdir,
            api_url,
            model,
            style=style,
            num_ctx=num_ctx,
            timeout_sec=llm_timeout,
            sprint_index=sprint_idx,
            remaining_sec=remaining_sec,
        )
        remaining_sec = int(soft_deadline - time.monotonic()) if soft_deadline < 1e15 else 1800
        log_fn(f"[Sprint {sprint_idx}/{max_sprints}] {sprint['sprint_title']} (done={sprint['done']})")
        if sprint["done"] and not sprint["tasks"] and not sprint["contract_goal"]:
            ok_final, out_final = full_verify_fn()
            if ok_final:
                if iterative_expansion and remaining_sec >= min_remaining_sec and expansion_rounds < 3 and sprint_idx < max_sprints:
                    expansion_rounds += 1
                    try:
                        import improvement_loop  # noqa: E402

                        docs_env = os.environ.get("FACTORY_DOCS_DIR", "").strip()
                        imp_args = ["--workdir", str(workdir), "--sync", "--update-sprint"]
                        if docs_env:
                            imp_args.extend(["--factory-dir", str(Path(docs_env).parent)])
                        improvement_loop.main(imp_args)
                    except Exception:
                        pass
                    exp_sprint = plan_micro_sprint(
                        workdir,
                        api_url,
                        model,
                        style=style,
                        num_ctx=num_ctx,
                        timeout_sec=llm_timeout,
                        sprint_index=sprint_idx,
                        remaining_sec=remaining_sec,
                        expansion_mode=True,
                    )
                    if not exp_sprint["done"] and (exp_sprint["tasks"] or exp_sprint["contract_goal"]):
                        sprint = exp_sprint
                        log_fn(f"[Sprint {sprint_idx}] Expansion iterative Akira #{expansion_rounds} : {sprint['sprint_title']}")
                    else:
                        return 0, sorted(set(all_changed)), "Tous les objectifs WHITE_PAPER / NEXT_SPRINT sont valides"
                else:
                    return 0, sorted(set(all_changed)), "Tous les objectifs WHITE_PAPER / NEXT_SPRINT sont valides"
            else:
                sprint = {
                    "sprint_title": "Correction erreurs pipeline",
                    "contract_goal": "",
                    "tasks": [{"worker": "backend", "scope": ["backend"], "goal": f"Corriger :\n{out_final[-1500:]}"}],
                    "done": False,
                }

        if time.monotonic() >= soft_deadline:
            log_fn(
                f"[Session] Marge worker atteinte pendant la planification du micro-sprint {sprint_idx}; "
                "sprint non demarre, lancement de la verification finale"
            )
            break

        pre_snap = snapshot_workspace(workdir)
        sprint_changed: list[str] = []
        incremental: dict[str, Any] | None = None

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
                sprint_id=f"sprint{sprint_idx}",
            )
            if not c_res["passed"]:
                record_gpu_memory(workdir, failed_attempt=f"Sprint {sprint_idx} Contract Gate echec: {c_res['last_error'][-220:]}")
                last_note = c_res["last_error"][-400:]
                log_fn(f"[Sprint {sprint_idx}] Contract Gate bloque : rollback avant execution parallele")
                continue
            c_merged, _, _ = merge_worker_outputs_transactional(workdir, [c_res])
            sprint_changed.extend(c_merged)
            oa_script = workdir / "scripts" / "generate_openapi.mjs"
            if oa_script.exists():
                oa_proc = subprocess.run(["node", str(oa_script)], cwd=workdir, capture_output=True, text=True, timeout=30)
                if oa_proc.returncode != 0:
                    rollback_workspace(workdir, pre_snap, sprint_changed)
                    record_gpu_memory(workdir, failed_attempt=f"Sprint {sprint_idx} generate_openapi echec: {oa_proc.stderr[-200:]}")
                    last_note = oa_proc.stderr[-400:] or "generate_openapi.mjs en echec"
                    continue

        tasks = sprint.get("tasks", [])[:max_workers]
        for task in tasks:
            goal = re.sub(r"\s+", " ", str(task.get("goal", ""))).strip()
            log_fn(f"[Sprint {sprint_idx}] Tache {task.get('worker', 'unknown')}: {goal[:180]}")
        worktree_paths: dict[str, Path] = {}
        if (
            tasks
            and git_transactions_enabled(workdir)
            and not has_uncommitted_changes(workdir)
            and base_env.get("GPU_GIT_WORKTREE_ISOLATION", "auto") != "false"
        ):
            try:
                ensure_sprint_branch(workdir, str(sprint_idx))
                for task in tasks:
                    worker = str(task["worker"])
                    wt = create_worker_worktree(workdir, str(sprint_idx), worker)
                    link_node_modules(workdir, wt, tuple(task.get("scope") or (worker,)))
                    task["worktree_path"] = str(wt)
                    worktree_paths[worker] = wt
                log_fn(f"[Sprint {sprint_idx}] Worktrees isoles : {', '.join(sorted(worktree_paths))}")
            except Exception as exc:
                log_fn(f"[Sprint {sprint_idx}] Worktrees indisponibles ({exc}) : fallback sandbox copie")
                for wt in worktree_paths.values():
                    remove_worker_worktree(workdir, wt)
                worktree_paths.clear()
                for task in tasks:
                    task.pop("worktree_path", None)
                prune_worktrees(workdir)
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
                        max_iter=worker_max_iter,
                        num_ctx=num_ctx,
                        timeout_sec=llm_timeout,
                        cmd_timeout=cmd_timeout,
                        sprint_id=f"sprint{sprint_idx}",
                    )
                    for idx, t in enumerate(tasks)
                ]
                try:
                    worker_results = [f.result() for f in futures]
                finally:
                    for wt in worktree_paths.values():
                        remove_worker_worktree(workdir, wt)
                    if worktree_paths:
                        prune_worktrees(workdir)
                    worktree_paths.clear()

            # Une relance par worker en echec : sandbox neuf, diagnostic memorise,
            # et uniquement si le temps restant permet encore une verification.
            retry_limit = min(1, max(0, int(base_env.get("GPU_WORKER_FAILURE_RETRY_LIMIT", "1"))))
            retry_budget_sec = max(60, min_remaining_sec // 2)
            for result_index, result in enumerate(worker_results):
                if retry_limit == 0 or result.get("passed"):
                    continue
                stage = str(result.get("failure_stage") or "unknown")
                if stage == "llm_response":
                    api_ready, api_error = _llm_endpoint_ready(api_url, style)
                    if not api_ready:
                        log_fn(
                            f"[Sprint {sprint_idx}] Relance worker ignoree : moteur d'inference indisponible "
                            f"({api_error}); les autres relances sont suspendues"
                        )
                        break
                event = _failure_learning(str(result.get("worker") or "unknown"), stage, str(result.get("last_error") or ""))
                record_gpu_memory(
                    workdir,
                    failed_attempt=f"Sprint {sprint_idx} {event['worker']} {event['category']}: {event['cause']}",
                    failure_event=event,
                )
                remaining_now = int(soft_deadline - time.monotonic()) if soft_deadline < 1e15 else 1800
                if not event["retryable"] or remaining_now < retry_budget_sec:
                    continue
                original_task = next((t for t in tasks if str(t.get("worker")) == event["worker"]), None)
                if not original_task:
                    continue
                retry_task = dict(original_task)
                retry_task.pop("worktree_path", None)
                retry_feedback = _retry_feedback(event)
                if event.get("category") == "empty_or_noop_edit":
                    retry_targets = [
                        str(path).strip()
                        for path in (original_task.get("target_files") or original_task.get("allowed_paths") or [])
                        if str(path).strip() and not any(ch in str(path) for ch in "*?[")
                    ]
                    retry_scope = original_task.get("scope", [])
                    if isinstance(retry_scope, str):
                        retry_scope = [retry_scope]
                    target_note = ", ".join(retry_targets[:4]) or ", ".join(retry_scope[:3])
                    retry_feedback += (
                        "\nPour cette relance, traite directement l'exigence ci-dessus dans les chemins autorises. "
                        f"Cibles prioritaires deja definies : {target_note}. "
                        "Le dernier resultat a remis un contenu identique; ne renvoie pas ce fichier sans changement utile."
                    )
                retry_task["goal"] = f"{retry_task.get('goal', '')}\n\n{retry_feedback}"
                log_fn(
                    f"[Sprint {sprint_idx}] Relance apprenante `{event['worker']}` "
                    f"(signature={event['signature']}, marge={remaining_now}s)"
                )
                retry_result = _run_worker_task(
                    workdir,
                    retry_task,
                    max_workers + result_index + 1,
                    base_env,
                    api_url,
                    model,
                    style,
                    existing_tests,
                    apply_fn,
                    max_iter=min(2, worker_max_iter),
                    num_ctx=num_ctx,
                    timeout_sec=llm_timeout,
                    cmd_timeout=cmd_timeout,
                    sprint_id=f"sprint{sprint_idx}_retry1",
                )
                retry_result["retry_of"] = event["signature"]
                retry_result["previous_failure"] = event
                worker_results[result_index] = retry_result
                if retry_result.get("passed"):
                    log_fn(f"[Sprint {sprint_idx}] Relance apprenante `{event['worker']}` reussie")
                else:
                    retry_stage = str(retry_result.get("failure_stage") or "unknown")
                    retry_event = _failure_learning(
                        str(retry_result.get("worker") or "unknown"),
                        retry_stage,
                        str(retry_result.get("last_error") or ""),
                    )
                    retry_event["retry_of"] = event["signature"]
                    record_gpu_memory(
                        workdir,
                        failed_attempt=f"Sprint {sprint_idx} relance {retry_event['worker']} {retry_event['category']}: {retry_event['cause']}",
                        failure_event=retry_event,
                    )
                    log_fn(f"[Sprint {sprint_idx}] Relance apprenante `{event['worker']}` en echec : {retry_event['cause']}")

            if git_transactions_enabled(workdir) and not has_uncommitted_changes(workdir):
                incremental = merge_worker_outputs_incremental(
                    workdir,
                    str(sprint_idx),
                    worker_results,
                    validate_fn=full_verify_fn,
                    log_dir=workdir / "logs",
                    summary=str(sprint.get("sprint_title", "")),
                )
                merged = incremental["merged"]
                collisions = incremental["collisions"]
                rejected = incremental["rejected"]
                for failure in incremental.get("failures", []):
                    log_fn(
                        f"[Sprint {sprint_idx}] Revert chirurgical `{failure.get('worker')}` "
                        f"(tag + patch conserves) : {str(failure.get('error', ''))[:500]}"
                    )
                log_fn(
                    f"[Sprint {sprint_idx}] Merge incremental : "
                    f"merges={incremental.get('merged_workers', [])} reverts={incremental.get('failed_workers', [])}"
                )
            else:
                merged, collisions, rejected = merge_worker_outputs_transactional(workdir, worker_results)
            for res in worker_results:
                if not res.get("passed"):
                    stage = str(res.get("failure_stage") or "unknown")
                    cause = _worker_failure_summary(str(res.get("last_error") or ""), stage)
                    log_fn(
                        f"[Sprint {sprint_idx}] Worker `{res.get('worker')}` echec "
                        f"(stage={stage}, changed={len(res.get('changed', []))}): {cause}"
                    )
                    task = next((t for t in tasks if str(t.get("worker")) == str(res.get("worker"))), None)
                    if _should_suppress_qa_failure(stage, res):
                        if task and task.get("qa_defect_keys"):
                            noop_event = _failure_learning(str(res.get("worker") or "unknown"), stage, str(res.get("last_error") or ""))
                            noop_event["qa_defect_keys"] = list(task["qa_defect_keys"])
                            noop_event["qa_report_timestamp"] = str(task.get("qa_report_timestamp", ""))
                            noop_event["suppress_qa_for_report"] = True
                            record_gpu_memory(
                                workdir,
                                failed_attempt=f"Sprint {sprint_idx} tache QA suspendue pour ce rapport apres patch rejete : {task.get('goal', '')[:180]}",
                                failure_event=noop_event,
                            )
                            log_fn(
                                f"[Sprint {sprint_idx}] Defauts QA exclus des prochains plans pour ce rapport "
                                "apres rejet du patch par une garde"
                            )
            if rejected:
                log_fn(f"[Sprint {sprint_idx}] Workers en echec ecartes du merge : {', '.join(rejected)}")
            if collisions:
                log_fn(f"[Sprint {sprint_idx}] Collisions detectees : {'; '.join(collisions)}")
                record_gpu_memory(workdir, failed_attempt=f"Sprint {sprint_idx} collisions: {'; '.join(collisions)}")
            sprint_changed.extend(merged)

        if not sprint_changed:
            rollback_workspace(workdir, pre_snap, sprint_changed)
            last_note = "Aucune modification valide produite"
            continue

        if incremental is not None:
            ok_full = not incremental.get("failed_workers")
            full_out = ""
            if not ok_full:
                record_gpu_memory(
                    workdir,
                    failed_attempt=f"Sprint {sprint_idx} revert chirurgical: {incremental.get('failed_workers')}",
                )
        else:
            ok_full, full_out = full_verify_fn()
        if not ok_full and incremental is None:
            rollback_workspace(workdir, pre_snap, sprint_changed)
            record_gpu_memory(workdir, failed_attempt=f"Sprint {sprint_idx} rollback echec verification: {full_out[-240:]}")
            last_note = full_out[-500:]
            log_fn(f"[Sprint {sprint_idx}] Verification globale en echec : workspace restaure au snapshot")
            continue

        sprint_qa_verified = True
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
            sprint_qa_verified = _qa_outcome_verified(qa_res)
            log_fn(f"[Sprint {sprint_idx}] QA Auditor : approved={qa_res['approved']} ({len(qa_res['defects'])} remarque(s))")
            if not qa_res["approved"] and qa_res["defects"]:
                touched_workers = {rel.removeprefix("deleted:").split("/", 1)[0] for rel in sprint_changed}
                defects_by_worker: dict[str, list[str]] = {}
                for d in qa_res["defects"]:
                    if d["worker"] in touched_workers:
                        defects_by_worker.setdefault(d["worker"], []).append(f"[{d['severity']}] {d['file']}: {d['detail']}")
                fix_tasks = [
                    {
                        "worker": w,
                        "scope": [w],
                        "goal": "Corriger retours QA:\n" + "\n".join(msgs),
                        "allowed_paths": _qa_fix_allowed_paths(w, sprint_changed),
                        "qa_defect": True,
                    }
                    for w, msgs in defects_by_worker.items()
                    if (workdir / w).is_dir()
                ]
                if fix_tasks:
                    pre_fix_snap = snapshot_workspace(workdir)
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
                                    max_iter=qa_fix_iter,
                                    num_ctx=num_ctx,
                                    timeout_sec=llm_timeout,
                                    cmd_timeout=cmd_timeout,
                                    sprint_id=f"sprint{sprint_idx}",
                                )
                                for i, ft in enumerate(fix_tasks)
                            ]
                        ]
                    merged_fix, fix_collisions, _ = merge_worker_outputs_transactional(workdir, fix_results)
                    if fix_collisions or not merged_fix:
                        rollback_workspace(workdir, pre_fix_snap, merged_fix)
                    else:
                        post_ok, post_out = full_verify_fn()
                        if not post_ok:
                            rollback_workspace(workdir, pre_fix_snap, merged_fix)
                            record_gpu_memory(workdir, failed_attempt=f"Sprint {sprint_idx} rollback post-QA: {post_out[-240:]}")
                            last_note = post_out[-500:]
                            continue
                        sprint_changed.extend(merged_fix)
                        # Re-audit post-fix pour valider la disparition effective des defauts QA
                        re_diff = compute_workspace_diff(pre_snap, workdir, sprint_changed)
                        re_qa = audit_diff_with_qa(
                            workdir,
                            sprint_changed,
                            re_diff,
                            post_out,
                            api_url,
                            model,
                            style=style,
                            num_ctx=num_ctx,
                            timeout_sec=llm_timeout,
                            max_file_lines=max_lines,
                        )
                        log_fn(f"[Sprint {sprint_idx}] Re-audit post-QA : approved={re_qa['approved']}")
                        if re_qa["approved"]:
                            sprint_qa_verified = True
                            if git_transactions_enabled(workdir):
                                commit_verified_worker(workdir, str(sprint_idx), "qa-fix", "QA post-merge fixes")
                        elif not re_qa["approved"]:
                            log_fn(
                                f"[Sprint {sprint_idx}] Corrections QA conservees pour la suite, "
                                "mais non marquees verified tant que l'audit reste en echec"
                            )

        if use_qa and sprint_changed and sprint_qa_verified:
            for task in tasks:
                resolved_event = _qa_resolution_event(task, sprint_changed)
                if resolved_event:
                    record_gpu_memory(
                        workdir,
                        sprint_summary=f"Sprint {sprint_idx} defauts QA resolus apres audit approuve",
                        failure_event=resolved_event,
                    )
                    log_fn(
                        f"[Sprint {sprint_idx}] Defauts QA marques traites pour ce rapport apres audit approuve"
                    )

        if use_qa and sprint_changed and not sprint_qa_verified:
            qa_unverified = True
            log_fn(f"[Sprint {sprint_idx}] Sprint non publie : l'audit QA final n'a pas approuve le diff")

        if any(p.startswith("backend/") for p in sprint_changed):
            oa_script = workdir / "scripts" / "generate_openapi.mjs"
            if oa_script.exists():
                subprocess.run(["node", str(oa_script)], cwd=workdir, capture_output=True, timeout=30)
                if git_transactions_enabled(workdir) and has_uncommitted_changes(workdir):
                    commit_verified_worker(workdir, str(sprint_idx), "openapi", "Sync docs/openapi.json")

        all_changed.extend(sprint_changed)
        record_gpu_memory(workdir, sprint_summary=f"{sprint['sprint_title']} ({len(set(sprint_changed))} fichiers)")
        last_note = sprint["sprint_title"]

    ok_end, out_end = full_verify_fn()
    return _final_session_result(ok_end, out_end, qa_unverified, last_note, all_changed, log_fn)
