#!/usr/bin/env python3
"""Boucle de developpement autonome rapide et fiable sur GPU (RTX 3090 / Ollama)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

WORKDIR = Path(os.environ.get("WORKDIR", "/workspace")).resolve()
MAX_LOOP_ITER = int(os.environ.get("MAX_LOOP_ITER", "10"))
CYCLE_DURATION_MIN = int(os.environ.get("CYCLE_DURATION_MIN", "30"))
MODEL_NAME = os.environ.get("MODEL_NAME", "qwen2.5-coder:14b")
OLLAMA_API_URL = os.environ.get("OLLAMA_API_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_NUM_CTX = int(os.environ.get("OLLAMA_NUM_CTX", "16384"))
OLLAMA_TEMPERATURE = float(os.environ.get("OLLAMA_TEMPERATURE", "0.1"))
LLM_TIMEOUT_SEC = int(os.environ.get("GPU_LLM_TIMEOUT_SEC", "180"))
CONTEXT_MAX_CHARS = int(os.environ.get("GPU_CONTEXT_MAX_CHARS", "48000"))
PROTECT_TESTS = os.environ.get("GPU_PROTECT_TESTS", "true").lower() == "true"
ALLOW_NEW_TESTS = os.environ.get("GPU_ALLOW_NEW_TESTS", "true").lower() == "true"

LOG_DIR = WORKDIR / "logs"
LOG_FILE = LOG_DIR / "gpu_dev_loop.log"
SUMMARY_FILE = LOG_DIR / "gpu_cycle_summary.json"

IGNORE_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "logs", "outputs_ia"}


def log(message: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    print(line, flush=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def run_unit_tests() -> tuple[bool, str]:
    """Execute les tests unitaires (pytest, unittest discover, ou scripts executables)."""
    unit_dir = WORKDIR / "tests" / "unit"
    if not unit_dir.exists():
        return True, "Aucun dossier tests/unit"

    if subprocess.run([sys.executable, "-c", "import pytest"], capture_output=True).returncode == 0:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/unit", "-q"],
            cwd=WORKDIR,
            capture_output=True,
            text=True,
        )
        return proc.returncode == 0, proc.stdout + proc.stderr

    py_tests = sorted(p for p in unit_dir.glob("test_*.py") if p.is_file())
    outputs: list[str] = []
    overall_ok = True
    if py_tests:
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests/unit", "-p", "test_*.py", "-v"],
            cwd=WORKDIR,
            capture_output=True,
            text=True,
        )
        outputs.append(proc.stdout + proc.stderr)
        if proc.returncode != 0:
            overall_ok = False

    for item in sorted(unit_dir.iterdir()):
        if item.is_file() and os.access(item, os.X_OK) and not item.name.endswith(".py"):
            proc = subprocess.run([str(item)], cwd=WORKDIR, capture_output=True, text=True)
            outputs.append(proc.stdout + proc.stderr)
            if proc.returncode != 0:
                overall_ok = False

    return overall_ok, "\n".join(outputs).strip() or "Aucun test unitaire execute"


def collect_context_snapshot(max_chars: int = CONTEXT_MAX_CHARS) -> str:
    """Rassemble un contexte borne avec inventaire complet et avertissement si troncature."""
    priority_files = [
        WORKDIR / "docs" / "NEXT_SPRINT.md",
        WORKDIR / "docs" / "VISUAL_DEFECTS_REPORT.md",
        WORKDIR / "fixtures" / "sample_api_response.json",
    ]
    repo_files: list[Path] = []
    for sub in ("tests/unit", "src"):
        base = WORKDIR / sub
        if base.exists():
            for p in sorted(base.rglob("*")):
                if p.is_file() and not any(part in IGNORE_DIRS for part in p.parts) and p.name != ".gitkeep":
                    repo_files.append(p)

    all_candidates = priority_files + repo_files
    inventory = [str(p.relative_to(WORKDIR)) for p in repo_files]
    header = "=== REPO_FILES ===\n" + ("\n".join(inventory) if inventory else "(vide)") + "\n"
    chunks: list[str] = [header]
    used = len(header)
    skipped: list[str] = []

    for path in all_candidates:
        if not path.exists() or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            continue
        rel = str(path.relative_to(WORKDIR))
        excerpt = text[:8000]
        if len(text) > 8000:
            excerpt += f"\n# ... [TRONQUE: {len(text)} chars au total ; utiliser 'edits' cible]"
        block = f"=== FILE: {rel} ===\n{excerpt}\n"
        if used + len(block) > max_chars:
            skipped.append(rel)
            continue
        chunks.append(block)
        used += len(block)

    if skipped:
        log(f"Contexte borne a {max_chars} chars : fichiers omis ({len(skipped)}) : {', '.join(skipped[:8])}")
        chunks.append(f"=== OMITTED_FOR_BUDGET ===\n{', '.join(skipped)}\n")
    return "\n".join(chunks)


def _extract_json_payload(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("La reponse JSON doit etre un objet")
    return parsed


def call_ollama_coder(
    context_text: str,
    last_error: str,
    iteration: int,
    allow_edit_existing_tests: set[str],
) -> dict | None:
    """Interroge Ollama /api/chat et renvoie un plan d'edition JSON structure."""
    system_prompt = (
        "Tu es un ingenieur logiciel senior sur GPU RTX 3090. "
        "Implemente strictement les objectifs de docs/NEXT_SPRINT.md, ajoute des tests unitaires dans tests/unit/test_*.py si besoin, "
        "et corrige les erreurs de tests. "
        "Reponds UNIQUEMENT en JSON valide de la forme: "
        '{"summary": "...", "done": false, "edits": [{"path": "src/...", "search": "...", "replace": "..."}], '
        '"files": [{"path": "src/...", "content": "..."}], "delete": []}. '
        "Prefere 'edits' (remplacement exact) pour modifier un fichier existant long sans rien supprimer par accident. "
        "Ne mets done=true que lorsque l'implementation et les tests unitaires couvrent tout le sprint."
    )
    user_prompt = (
        f"Iteration {iteration}/{MAX_LOOP_ITER}.\n"
        f"Tests preexistants proteges (interdits en modification/suppression) : {sorted(allow_edit_existing_tests)}\n\n"
        f"Derniere sortie de tests / erreurs :\n{last_error[-3500:]}\n\n"
        f"Contexte du depot :\n{context_text}"
    )
    payload = {
        "model": MODEL_NAME,
        "stream": False,
        "format": "json",
        "options": {"temperature": OLLAMA_TEMPERATURE, "num_ctx": OLLAMA_NUM_CTX},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        f"{OLLAMA_API_URL}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=LLM_TIMEOUT_SEC) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data.get("message", {}).get("content", "")
        return _extract_json_payload(content)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        log(f"Appel Ollama indisponible ou invalide : {exc}")
        return None


def _is_safe_target(rel_path: str, existing_tests: set[str]) -> tuple[bool, str]:
    norm = Path(rel_path)
    if norm.is_absolute() or ".." in norm.parts:
        return False, f"Chemin hors sandbox refuse : {rel_path}"
    top = norm.parts[0] if norm.parts else ""
    if top == "src":
        return True, ""
    if len(norm.parts) >= 2 and norm.parts[0] == "tests" and norm.parts[1] == "unit":
        if PROTECT_TESTS and str(norm) in existing_tests:
            return False, f"Modification de test preexistant bloquee (GPU_PROTECT_TESTS=true) : {rel_path}"
        if not ALLOW_NEW_TESTS and str(norm) not in existing_tests:
            return False, f"Creation de nouveau test bloquee : {rel_path}"
        return True, ""
    return False, f"Repertoire cible interdit : {rel_path}"


def _validate_syntax(path: Path) -> tuple[bool, str]:
    suffix = path.suffix.lower()
    if suffix == ".py":
        proc = subprocess.run([sys.executable, "-m", "py_compile", str(path)], capture_output=True, text=True)
        return proc.returncode == 0, proc.stderr
    if suffix == ".sh":
        proc = subprocess.run(["bash", "-n", str(path)], capture_output=True, text=True)
        return proc.returncode == 0, proc.stderr
    if suffix == ".json":
        try:
            json.loads(path.read_text(encoding="utf-8"))
            return True, ""
        except Exception as exc:
            return False, str(exc)
    return True, ""


def apply_plan_with_rollback(plan: dict, existing_tests: set[str]) -> tuple[bool, list[str], str]:
    """Applique edits/files atomiquement avec garde anti-troncature, syntaxe et rollback."""
    backups: dict[Path, str | None] = {}
    changed_files: list[str] = []
    rejected_msgs: list[str] = []

    try:
        for patch in plan.get("edits", []):
            rel = str(patch.get("path", "")).strip()
            search = str(patch.get("search", ""))
            replace = str(patch.get("replace", ""))
            ok, reason = _is_safe_target(rel, existing_tests)
            if not ok:
                rejected_msgs.append(reason)
                continue
            target = (WORKDIR / rel).resolve()
            if not target.exists():
                raise FileNotFoundError(f"Cible introuvable pour edit : {rel}")
            current = target.read_text(encoding="utf-8")
            if not search or search not in current:
                raise ValueError(f"Bloc 'search' introuvable dans {rel}")
            backups.setdefault(target, current)
            target.write_text(current.replace(search, replace, 1), encoding="utf-8")
            syn_ok, syn_err = _validate_syntax(target)
            if not syn_ok:
                raise SyntaxError(f"Erreur syntaxe dans {rel}: {syn_err}")
            changed_files.append(rel)

        for entry in plan.get("files", []):
            rel = str(entry.get("path", "")).strip()
            content = str(entry.get("content", ""))
            allow_shrink = bool(entry.get("allow_shrink", False))
            ok, reason = _is_safe_target(rel, existing_tests)
            if not ok:
                rejected_msgs.append(reason)
                continue
            target = (WORKDIR / rel).resolve()
            old_text = target.read_text(encoding="utf-8") if target.exists() else None
            if (
                old_text is not None
                and not allow_shrink
                and len(old_text.splitlines()) > 20
                and len(content) < int(len(old_text) * 0.45)
            ):
                raise ValueError(
                    f"Reecriture suspecte ({rel} reduit de {len(old_text)} a {len(content)} chars) : utiliser 'edits' ou allow_shrink=true"
                )
            backups.setdefault(target, old_text)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            if rel.endswith((".py", ".sh")):
                target.chmod(0o755)
            syn_ok, syn_err = _validate_syntax(target)
            if not syn_ok:
                raise SyntaxError(f"Erreur syntaxe dans {rel}: {syn_err}")
            changed_files.append(rel)

        for rel in plan.get("delete", []):
            rel_s = str(rel).strip()
            ok, reason = _is_safe_target(rel_s, existing_tests)
            if not ok or rel_s in existing_tests:
                rejected_msgs.append(reason or f"Suppression refusee : {rel_s}")
                continue
            target = (WORKDIR / rel_s).resolve()
            if target.exists():
                backups.setdefault(target, target.read_text(encoding="utf-8"))
                target.unlink()
                changed_files.append(f"deleted:{rel_s}")
    except Exception as exc:
        for path, old_content in backups.items():
            if old_content is None:
                path.unlink(missing_ok=True)
            else:
                path.write_text(old_content, encoding="utf-8")
        return False, [], f"Rollback apres erreur : {exc}"

    note = "; ".join(rejected_msgs)
    return True, changed_files, note


def _write_summary(status: str, iterations: int, changed: list[str], note: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    SUMMARY_FILE.write_text(
        json.dumps(
            {
                "status": status,
                "model": MODEL_NAME,
                "iterations": iterations,
                "changed_files": sorted(set(changed)),
                "note": note,
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    start_ts = time.monotonic()
    soft_deadline = start_ts + max(CYCLE_DURATION_MIN * 60 - 60, 60)

    unit_dir = WORKDIR / "tests" / "unit"
    existing_tests = (
        {str(p.relative_to(WORKDIR)) for p in unit_dir.rglob("*") if p.is_file() and p.name != ".gitkeep"}
        if unit_dir.exists()
        else set()
    )

    log(f"Demarrage boucle GPU ({MODEL_NAME}, ctx={OLLAMA_NUM_CTX}, max_iter={MAX_LOOP_ITER})")
    last_error = "Premier passage : implementer docs/NEXT_SPRINT.md et verifier les tests."
    all_changed: list[str] = []
    noop_fail_streak = 0

    for iteration in range(1, MAX_LOOP_ITER + 1):
        if time.monotonic() >= soft_deadline:
            log("Marge temporelle atteinte avant expiration du verrou GPU : arret propre")
            _write_summary("timeout_soft", iteration - 1, all_changed, last_error[-500:])
            return 1

        ok, output = run_unit_tests()
        log(f"Iteration {iteration}/{MAX_LOOP_ITER} : tests={'OK' if ok else 'ECHEC'}")

        if ok and not (WORKDIR / "docs" / "NEXT_SPRINT.md").exists():
            _write_summary("success", iteration, all_changed, "Tests initiaux OK")
            return 0

        context_text = collect_context_snapshot()
        plan = call_ollama_coder(context_text, output if not ok else last_error, iteration, existing_tests)
        if plan is None:
            if ok:
                log("Tests deja OK et Ollama indisponible : fin propre")
                _write_summary("tests_ok_no_llm", iteration, all_changed, "Ollama indisponible")
                return 0
            last_error = output
            time.sleep(2)
            continue

        log(f"Plan LLM recu : {plan.get('summary', '')}")
        applied, changed, note = apply_plan_with_rollback(plan, existing_tests)
        all_changed.extend(changed)
        if not applied:
            last_error = note
            log(note)
            continue

        post_ok, post_output = run_unit_tests()
        if post_ok and (plan.get("done") or (not changed and all_changed)):
            log("Tests unitaires valides et sprint confirme termine par l'agent GPU")
            _write_summary("success", iteration, all_changed, plan.get("summary", ""))
            return 0
        if not changed and not post_ok:
            noop_fail_streak += 1
            if noop_fail_streak >= 3:
                log("Arret anticipe : 3 iterations consecutives sans modification ni progression")
                _write_summary("stalled_noop", iteration, all_changed, post_output[-500:])
                return 1
        else:
            noop_fail_streak = 0
        last_error = (note + "\n" + post_output).strip()

    log("Nombre max d'iterations atteint")
    _write_summary("max_iter", MAX_LOOP_ITER, all_changed, last_error[-500:])
    return 1


if __name__ == "__main__":
    sys.exit(main())
