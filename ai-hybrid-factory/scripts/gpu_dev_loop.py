#!/usr/bin/env python3
"""Boucle de developpement autonome sur GPU RTX 3090/4090 (Mono-loop & Multi-Agent Contract-First)."""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from env_loader import resolve_doc_file  # noqa: E402
from gpu_context import (  # noqa: E402
    SHARED_SYSTEM_PREFIX,
    chat_completion,
    collect_scoped_context,
    inspect_requested_context,
    record_gpu_memory,
    strip_loopback_proxies,
)
from gpu_runners import (  # noqa: E402
    StuckDetector,
    apply_flexible_edit,
    check_policy_guard,
    format_structured_errors,
    has_node_deps,
    parse_tsc_errors,
    read_runtime_logs_tail,
    run_cmd,
    run_tsc_checked,
    run_vitest_json,
    spawn_ephemeral_services,
    stop_processes,
    verify_sandbox_baseline,
    verify_shared_db_exports,
)

strip_loopback_proxies()

WORKDIR = Path(os.environ.get("WORKDIR", "/workspace")).resolve()
MAX_LOOP_ITER = int(os.environ.get("MAX_LOOP_ITER", "10"))
CYCLE_DURATION_MIN = int(os.environ.get("CYCLE_DURATION_MIN", "30"))
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL") or os.environ.get("MODEL_NAME", "qwen3-coder:30b")
OLLAMA_API_URL = os.environ.get("OLLAMA_API_URL", "http://127.0.0.1:11434").rstrip("/")
LOCAL_LLM_STYLE = os.environ.get("LOCAL_LLM_STYLE", "auto")
OLLAMA_FALLBACK_MODELS = os.environ.get("OLLAMA_FALLBACK_MODELS", "")
OLLAMA_NUM_CTX = int(os.environ.get("OLLAMA_NUM_CTX", "16384"))
OLLAMA_TEMPERATURE = float(os.environ.get("OLLAMA_TEMPERATURE", "0.1"))
LLM_TIMEOUT_SEC = int(os.environ.get("GPU_LLM_TIMEOUT_SEC", "180"))
CMD_TIMEOUT_SEC = int(os.environ.get("GPU_COMMAND_TIMEOUT_SEC", "90"))
BUILD_TIMEOUT_SEC = int(os.environ.get("GPU_BUILD_TIMEOUT_SEC", "240"))
CONTEXT_MAX_CHARS = int(os.environ.get("GPU_CONTEXT_MAX_CHARS", "48000"))
PROTECT_TESTS = os.environ.get("GPU_PROTECT_TESTS", "true").lower() == "true"
ALLOW_NEW_TESTS = os.environ.get("GPU_ALLOW_NEW_TESTS", "true").lower() == "true"
MULTIAGENT_ENABLED = os.environ.get("GPU_MULTIAGENT_ENABLED", "false").lower() == "true"
FORCE_MULTIAGENT = os.environ.get("GPU_FORCE_MULTIAGENT", "false").lower() == "true"

LOG_DIR = WORKDIR / "logs"
LOG_FILE = LOG_DIR / "gpu_dev_loop.log"
SUMMARY_FILE = LOG_DIR / "gpu_cycle_summary.json"

ALLOWED_TOP_DIRS = (
    "frontend",
    "backend",
    "harvester",
    "packages",
    "infra",
    "database",
    "e2e",
    "containers",
    "bootstrap",
    "control-plane",
    "templates",
    "mcp-server",
    "fossbilling",
    "config",
)
PROTECTED_PATHS = (
    "packages/shared-db",
    "harvester/src/db",
    "harvester/shared-db",
    "backend/src/db/schema.ts",
    "backend/src/db/schema",
    "package-lock.json",
)

IGNORE_DIRS = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    "node_modules",
    ".venv",
    ".expo",
    "dist",
    "data",
    "logs",
    ".logs",
    "outputs_ia",
}


def log(message: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    print(line, flush=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def _parse_env_file() -> dict[str, str]:
    from env_loader import load_factory_env  # noqa: E402

    return load_factory_env(WORKDIR)


def _parse_duration_sec(raw: str, fallback_sec: int) -> int:
    val = (raw or "").strip().lower()
    if not val or val == "auto":
        return fallback_sec
    try:
        if val.endswith("h"):
            return int(val[:-1]) * 3600
        if val.endswith("m"):
            return int(val[:-1]) * 60
        if val.endswith("s"):
            return int(val[:-1])
        return int(val)
    except ValueError:
        return fallback_sec


def _gpu_soft_budget_seconds(
    env_cfg: dict[str, str],
    runtime_env: dict[str, str] | None = None,
    now_epoch: float | None = None,
) -> tuple[int, int, int, int]:
    """Calcule le budget workers en privilegiant les limites runtime du superviseur."""
    runtime = os.environ if runtime_env is None else runtime_env
    cycle_min = int(runtime.get("CYCLE_DURATION_MIN", env_cfg.get("CYCLE_DURATION_MIN", str(CYCLE_DURATION_MIN))))
    fallback = max(cycle_min * 60 - 240, 120)
    configured_timeout = runtime.get("CYCLE_TIMEOUT_GPU") or env_cfg.get("CYCLE_TIMEOUT_GPU", "")
    configured_budget = _parse_duration_sec(configured_timeout, fallback)
    margin = max(0, int(runtime.get("GPU_DEADLINE_MARGIN_SEC", env_cfg.get("GPU_DEADLINE_MARGIN_SEC", "90"))))

    effective_budget = configured_budget
    wall_deadline = runtime.get("GPU_TASK_WALL_DEADLINE_EPOCH", "").strip()
    if wall_deadline:
        try:
            wall_remaining = max(0, int(float(wall_deadline) - (time.time() if now_epoch is None else now_epoch)))
        except ValueError:
            wall_remaining = 0
        effective_budget = min(configured_budget, wall_remaining)

    return configured_budget, effective_budget, margin, max(0, effective_budget - margin)


def _step_typecheck(env: dict[str, str]) -> tuple[bool, list[str]]:
    outputs: list[str] = []
    ok = True
    for ws in ("backend", "harvester", "frontend"):
        ws_dir = WORKDIR / ws
        if (ws_dir / "tsconfig.json").exists() and has_node_deps(WORKDIR, ws_dir):
            tc_ok, tc_out = run_tsc_checked(WORKDIR, ws, env, CMD_TIMEOUT_SEC)
            if not tc_ok:
                ok = False
                errors = parse_tsc_errors(tc_out)
                outputs.append(format_structured_errors(errors, []) if errors else tc_out)
    return ok, outputs


def _step_sync_sql(env: dict[str, str]) -> tuple[bool, list[str]]:
    backend_dir = WORKDIR / "backend"
    if not (backend_dir / "src" / "db").exists() or not has_node_deps(WORKDIR, backend_dir):
        return True, []
    if not shutil.which("pg_isready"):
        return True, []
    pg = subprocess.run(["pg_isready", "-h", "127.0.0.1", "-p", env.get("DB_PORT", "5432")], capture_output=True)
    if pg.returncode != 0:
        return True, ["[sql] PostgreSQL non actif (synchronisation SQL ignoree)"]

    if (WORKDIR / "node_modules" / ".bin" / "drizzle-kit").exists() or (backend_dir / "node_modules" / ".bin" / "drizzle-kit").exists():
        cmd, cwd = ["npx", "--workspace=backend", "drizzle-kit", "push", "--force"], WORKDIR
    elif (backend_dir / "src" / "db" / "migrate.ts").exists():
        cmd, cwd = [
            "npx",
            "tsx",
            "-e",
            "import * as m from './src/db/migrate.ts'; import { closeDb } from './src/db/client.ts'; (async () => { if (typeof m.runMigrations === 'function') { await m.runMigrations(); } if (typeof closeDb === 'function') { await closeDb(); } })();",
        ], backend_dir
    else:
        return True, []

    sql_ok, sql_out = run_cmd(cmd, cwd, env, CMD_TIMEOUT_SEC, "sql")
    return sql_ok, ([sql_out] if not sql_ok else [])


def _has_npm_script(pkg_json: Path, script_name: str) -> bool:
    if not pkg_json.exists():
        return False
    try:
        data = json.loads(pkg_json.read_text(encoding="utf-8"))
        return script_name in (data.get("scripts") or {})
    except Exception:
        return False


def _step_unit_tests(env: dict[str, str]) -> tuple[bool, list[str]]:
    unit_dir = WORKDIR / "tests" / "unit"
    outputs: list[str] = []
    overall_ok = True

    required_exports = [x for x in str(env.get("SHARED_DB_REQUIRED_EXPORTS", "")).split(",") if x.strip()]
    contract_ok, contract_msg = verify_shared_db_exports(WORKDIR, required_exports)
    if not contract_ok:
        overall_ok = False
        outputs.append(contract_msg)

    if unit_dir.exists():
        py_tests = sorted(p for p in unit_dir.glob("test_*.py") if p.is_file())
        if py_tests:
            if subprocess.run([sys.executable, "-c", "import pytest"], capture_output=True).returncode == 0:
                py_cmd = [sys.executable, "-m", "pytest", "tests/unit", "-q"]
            else:
                py_cmd = [sys.executable, "-m", "unittest", "discover", "-s", "tests/unit", "-p", "test_*.py", "-v"]
            py_ok, py_out = run_cmd(py_cmd, WORKDIR, env, CMD_TIMEOUT_SEC, "py-unit")
            if py_out:
                outputs.append(py_out)
            if not py_ok:
                overall_ok = False

        ts_tests = sorted(list(unit_dir.rglob("*.test.ts")) + list(unit_dir.rglob("*.test.mts")) + list(unit_dir.rglob("*.test.mjs")))
        if ts_tests and shutil.which("npx") and has_node_deps(WORKDIR, WORKDIR / "backend"):
            ts_ok, ts_out = run_cmd(["npx", "tsx", "--test", *[str(p) for p in ts_tests]], WORKDIR, env, CMD_TIMEOUT_SEC, "ts-unit")
            if ts_out:
                outputs.append(ts_out)
            if not ts_ok:
                overall_ok = False

        for item in sorted(unit_dir.iterdir()):
            if item.is_file() and os.access(item, os.X_OK) and not item.name.endswith((".py", ".ts", ".mts", ".mjs")):
                sh_ok, sh_out = run_cmd([str(item)], WORKDIR, env, CMD_TIMEOUT_SEC, f"bin:{item.name}")
                if sh_out:
                    outputs.append(sh_out)
                if not sh_ok:
                    overall_ok = False

    if shutil.which("npm"):
        for ws in ("backend", "harvester", "frontend"):
            ws_dir = WORKDIR / ws
            if (ws_dir / "tests").is_dir() and has_node_deps(WORKDIR, ws_dir) and _has_npm_script(ws_dir / "package.json", "test"):
                has_vitest = any(
                    (ws_dir / name).exists() for name in ("vitest.config.ts", "vitest.config.js", "vitest.config.mjs")
                )
                if has_vitest:
                    ws_ok, ws_out, _ = run_vitest_json(WORKDIR, ws, env, CMD_TIMEOUT_SEC)
                else:
                    ws_ok, ws_out = run_cmd(
                        ["npm", "test", "--workspace", ws], WORKDIR, env, CMD_TIMEOUT_SEC, f"test:{ws}"
                    )
                if ws_out:
                    outputs.append(ws_out)
                if not ws_ok:
                    overall_ok = False
        root_pkg = WORKDIR / "package.json"
        for extra_script in ("test:cli", "test:sdui"):
            if _has_npm_script(root_pkg, extra_script) and has_node_deps(WORKDIR, WORKDIR):
                ex_ok, ex_out = run_cmd(["npm", "run", extra_script], WORKDIR, env, CMD_TIMEOUT_SEC, extra_script)
                if ex_out:
                    outputs.append(ex_out)
                if not ex_ok:
                    overall_ok = False

    return overall_ok, [o for o in outputs if o] or ["Aucun test unitaire execute"]


def _step_frontend_build(env: dict[str, str]) -> tuple[bool, list[str]]:
    fe_dir = WORKDIR / "frontend"
    dist_dir = fe_dir / "dist"
    has_expo = (fe_dir / "node_modules" / ".bin" / "expo").exists() or (WORKDIR / "node_modules" / ".bin" / "expo").exists()
    if not (fe_dir / "package.json").exists() or not has_expo:
        return True, []
    try:
        fe_ok, fe_out = run_cmd(["npm", "run", "build", "-w", "frontend"], WORKDIR, env, BUILD_TIMEOUT_SEC, "expo-build")
        return fe_ok, ([fe_out] if not fe_ok else [])
    finally:
        shutil.rmtree(dist_dir, ignore_errors=True)


def run_unit_tests() -> tuple[bool, str]:
    """Pipeline de verification en 5 etapes (TS, SQL/PostGIS, Mocks/Services + Logs, Tests unitaires, Build Expo)."""
    env = _parse_env_file()
    # PATH deterministe : les binaires tsc/tsx/vitest vivent dans node_modules/.bin,
    # pas dans le PATH systeme de l'hote distant.
    from gpu_runners import build_deterministic_path  # noqa: E402

    env["PATH"] = build_deterministic_path(WORKDIR, env)
    all_outputs: list[str] = []

    tc_ok, tc_out = _step_typecheck(env)
    all_outputs.extend(tc_out)
    if not tc_ok:
        return False, "\n".join(all_outputs)

    sql_ok, sql_out = _step_sync_sql(env)
    all_outputs.extend(sql_out)
    if not sql_ok:
        return False, "\n".join(all_outputs)

    procs, log_paths, handles = [], [], []
    try:
        procs, log_paths, handles = spawn_ephemeral_services(WORKDIR, env, LOG_DIR)
        tests_ok, tests_out = _step_unit_tests(env)
        all_outputs.extend(tests_out)
        if not tests_ok:
            runtime_tail = read_runtime_logs_tail(log_paths)
            if runtime_tail:
                all_outputs.append(runtime_tail)
    finally:
        stop_processes(procs, handles)

    if not tests_ok:
        return False, "\n".join(all_outputs)

    build_ok, build_out = _step_frontend_build(env)
    all_outputs.extend(build_out)
    return build_ok, "\n".join(o for o in all_outputs if o).strip() or "Pipeline de verification OK"


def collect_context_snapshot(last_error: str = "", max_chars: int = CONTEXT_MAX_CHARS) -> str:
    """Rassemble un contexte KV-cache-first borne et chirurgical (jamais src/)."""
    text, skipped = collect_scoped_context(
        WORKDIR,
        ALLOWED_TOP_DIRS,
        last_error=last_error,
        max_chars=max_chars,
        ignore_dirs=IGNORE_DIRS,
    )
    if skipped:
        log(f"Contexte borne a {max_chars} chars : fichiers omis ({len(skipped)}) : {', '.join(skipped[:8])}")
    return text


def call_ollama_coder(
    context_text: str,
    last_error: str,
    iteration: int,
    allow_edit_existing_tests: set[str],
    inspection_notes: str = "",
) -> dict | None:
    """Interroge Ollama/vLLM avec prefixe KV partage + Phase 1 Deduction -> Phase 2 Action."""
    style = "openai" if LOCAL_LLM_STYLE.strip().lower() == "openai" else "ollama"
    tail_parts = [
        f"=== ACTIVE_TASK ===",
        f"Iteration {iteration}/{MAX_LOOP_ITER}.",
        f"Tests preexistants proteges (interdits en modification/suppression) : {sorted(allow_edit_existing_tests)}",
    ]
    if inspection_notes:
        tail_parts.append(inspection_notes[-6000:])
    tail_parts.append(f"Derniere sortie de tests / erreurs :\n{last_error[-3500:]}")
    user_prompt = f"{context_text}\n\n" + "\n\n".join(tail_parts)
    plan = chat_completion(
        api_url=OLLAMA_API_URL,
        model=OLLAMA_MODEL,
        messages=[{"role": "system", "content": SHARED_SYSTEM_PREFIX}, {"role": "user", "content": user_prompt}],
        temperature=OLLAMA_TEMPERATURE,
        num_ctx=OLLAMA_NUM_CTX,
        timeout_sec=LLM_TIMEOUT_SEC,
        style=style,
        fallbacks_csv=OLLAMA_FALLBACK_MODELS,
        usage_workdir=WORKDIR,
        max_tokens=int(os.environ.get("GPU_MAX_OUTPUT_TOKENS", "12000")),
        write_required=iteration > 1,
        allow_inspection=iteration == 1,
        allow_empty_write=True,
        worker_name="monoloop",
        sprint_id=f"cycle{os.environ.get('CYCLE_COUNT', '0')}",
    )
    if plan is None:
        log("Appel LLM indisponible ou JSON invalide")
    return plan


def _norm_rel(rel_path: str) -> str:
    rel = Path(rel_path).as_posix()
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def _is_protected_path(rel_path: str) -> bool:
    rel = _norm_rel(rel_path)
    for blocked in PROTECTED_PATHS:
        blocked_norm = blocked.rstrip("/")
        if rel == blocked_norm or rel.startswith(blocked_norm + "/"):
            return True
    return False


def _matches_allowed_path(rel_path: str, allowed_paths: list[str] | tuple[str, ...] | None) -> bool:
    if allowed_paths is None:
        return True
    rel = _norm_rel(rel_path)
    for raw in allowed_paths:
        pattern = _norm_rel(str(raw))
        if not pattern:
            continue
        if pattern.endswith("/**"):
            prefix = pattern[:-3].rstrip("/")
            if rel == prefix or rel.startswith(prefix + "/"):
                return True
        elif pattern.endswith("/*"):
            prefix = pattern[:-2].rstrip("/")
            if rel.startswith(prefix + "/") and "/" not in rel[len(prefix) + 1 :]:
                return True
        elif pattern == rel:
            return True
        elif any(ch in pattern for ch in "*?[") and fnmatch.fnmatch(rel, pattern):
            return True
    return False


def _is_safe_target(
    rel_path: str,
    existing_tests: set[str],
    allowed_roots: tuple[str, ...] | None = None,
    allowed_paths: list[str] | tuple[str, ...] | None = None,
    protected_paths: tuple[str, ...] | None = None,
    allow_protected: bool = False,
) -> tuple[bool, str]:
    norm = Path(rel_path)
    if norm.is_absolute() or ".." in norm.parts:
        return False, f"Chemin hors sandbox refuse : {rel_path}"
    if _is_protected_path(rel_path) and not allow_protected:
        return False, f"Chemin protege (schema partage/lockfile) : {rel_path}"
    if not _matches_allowed_path(rel_path, allowed_paths):
        return False, f"Chemin hors allowed_paths pour ce worker : {rel_path}"
    top = norm.parts[0] if norm.parts else ""
    roots = allowed_roots if allowed_roots is not None else ALLOWED_TOP_DIRS
    if top == "harvester" and len(norm.parts) >= 2 and norm.parts[1] == "shared-db":
        return False, f"Lien symbolique shared-db protege (editer backend/src/db/) : {rel_path}"
    if top == "harvester" and len(norm.parts) >= 3 and norm.parts[1] == "src" and norm.parts[2] == "db":
        return False, f"Schema partage harvester protege (editer backend/src/db/) : {rel_path}"
    is_test_path = (
        (len(norm.parts) >= 2 and norm.parts[0] == "tests" and bool({"backend", "harvester", "frontend"}.intersection(roots)))
        or
        (len(norm.parts) >= 2 and norm.parts[0] == "tests" and norm.parts[1] == "unit")
        or (len(norm.parts) >= 2 and norm.parts[0] in {"backend", "harvester", "frontend"} and norm.parts[1] == "tests")
        or (len(norm.parts) >= 3 and norm.parts[0] == "packages" and norm.parts[2] == "tests")
    )
    if is_test_path:
        if PROTECT_TESTS and str(norm) in existing_tests:
            return False, f"Modification de test preexistant bloquee (GPU_PROTECT_TESTS=true) : {rel_path}"
        if not ALLOW_NEW_TESTS and str(norm) not in existing_tests:
            return False, f"Creation de nouveau test bloquee : {rel_path}"
        return True, ""
    if top in roots:
        return True, ""
    return False, f"Repertoire cible interdit : {rel_path}"


def _validate_syntax(path: Path) -> tuple[bool, str]:
    suffix = path.suffix.lower()
    if suffix == ".py":
        return run_cmd([sys.executable, "-m", "py_compile", str(path)], path.parent, os.environ.copy(), 20, "py_compile")
    if suffix == ".sh":
        return run_cmd(["bash", "-n", str(path)], path.parent, os.environ.copy(), 20, "bash -n")
    if suffix in {".mjs", ".js"} and shutil.which("node"):
        return run_cmd(["node", "--check", str(path)], path.parent, os.environ.copy(), 20, "node --check")
    if suffix == ".php" and shutil.which("php"):
        return run_cmd(["php", "-l", str(path)], path.parent, os.environ.copy(), 20, "php -l")
    if suffix == ".json":
        try:
            json.loads(path.read_text(encoding="utf-8"))
            return True, ""
        except Exception as exc:
            return False, str(exc)
    return True, ""


_TS_EXPORT_DECL_RE = re.compile(
    r"^\s*export\s+(?:async\s+)?(?:function|const|let|var|class|interface|type|enum)\s+([A-Za-z_][A-Za-z0-9_]*)\b",
    re.MULTILINE,
)
_TS_EXPORT_BRACE_RE = re.compile(r"^\s*export\s+(?:type\s+)?\{([^}]+)\}", re.MULTILINE)


def _extract_ts_exports(text: str) -> set[str]:
    names = set(_TS_EXPORT_DECL_RE.findall(text or ""))
    for block in _TS_EXPORT_BRACE_RE.findall(text or ""):
        for part in block.split(","):
            item = part.strip()
            if not item:
                continue
            item = re.sub(r"^type\s+", "", item)
            if " as " in item:
                item = item.split(" as ", 1)[1].strip()
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", item):
                names.add(item)
    return names


def _check_required_exports_preserved(root: Path, rel: str, current: str, updated: str) -> None:
    """Empeche un worker de casser un import existant (ex. retryDelayMs, AuthDeps) lors d'un refactor."""
    dropped = sorted(_extract_ts_exports(current) - _extract_ts_exports(updated))
    if not dropped:
        return
    stem = Path(rel).stem
    top = Path(rel).parts[0] if Path(rel).parts else ""
    search_root = (root / top) if top in {"backend", "harvester", "frontend", "packages"} and (root / top).is_dir() else root
    referenced: set[str] = set()
    for p in search_root.rglob("*"):
        if not p.is_file() or p.suffix not in {".ts", ".tsx", ".js", ".mjs"}:
            continue
        if any(part in {"node_modules", "dist", ".git", ".expo"} for part in p.parts):
            continue
        if p.resolve() == (root / rel).resolve():
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if stem not in txt:
            continue
        for sym in dropped:
            if re.search(rf"\b{re.escape(sym)}\b", txt):
                referenced.add(sym)
    if referenced:
        missing = ", ".join(sorted(referenced))
        raise ValueError(
            f"Export(s) requis importe(s) ailleurs supprime(s) dans {rel} : {missing}. "
            f"Conserve-les ou re-exporte-les (`export {{ {missing} }} from './...'`)."
        )


def _validate_written_content(
    rel: str,
    content: str,
    current: str | None = None,
    *,
    is_full_rewrite: bool = True,
    allow_shrink: bool = False,
    root: Path | None = None,
) -> None:
    """Rejette les stubs contenant le chemin en ligne 1, les troncatures et les exports supprimes."""
    suffix = Path(rel).suffix.lower()
    if suffix in {".ts", ".tsx", ".js", ".mjs", ".py", ".sh", ".css", ".json"}:
        first_line = next((ln.strip() for ln in content.splitlines() if ln.strip()), "")
        if first_line in {rel, rel.replace("/", " "), Path(rel).name}:
            raise ValueError(
                f"Contenu invalide dans {rel} : la ligne 1 contient le chemin du fichier ('{first_line}') au lieu du code."
            )
    if is_full_rewrite:
        max_rewrite_lines = max(1, int(os.environ.get("FULL_REWRITE_MAX_LINES", "150")))
        content_lines = len(content.splitlines())
        if content_lines > max_rewrite_lines:
            raise ValueError(
                f"Reecriture complete de {rel} trop longue ({content_lines} lignes > {max_rewrite_lines})"
            )
        if current is not None:
            existing_lines = len(current.splitlines())
            if existing_lines > 20:
                raise ValueError(
                    f"Reecriture complete interdite pour {rel} ({existing_lines} lignes > 20) : utiliser 'search'/'replace'"
                )
        if current is not None and not allow_shrink:
            ratio = len(content) / max(len(current), 1)
            if len(current) >= 200 and ratio < 0.2:
                raise ValueError(
                    f"Reecriture suspecte ({rel} reduit de {len(current)} a {len(content)} chars) : utiliser 'search'/'replace'"
                )
    if root is not None and current is not None and suffix in {".ts", ".tsx", ".js", ".mjs"}:
        _check_required_exports_preserved(root, rel, current, content)


def apply_plan_with_rollback(
    plan: dict,
    existing_tests: set[str],
    target_workdir: Path | None = None,
    allowed_roots: tuple[str, ...] | None = None,
    allowed_paths: list[str] | tuple[str, ...] | None = None,
    allow_protected: bool = False,
) -> tuple[bool, list[str], str]:
    """Applique edits/files atomiquement avec garde anti-troncature, indice difflib, syntaxe et rollback."""
    root = (target_workdir or WORKDIR).resolve()
    backups: dict[Path, str | None] = {}
    changed_files: list[str] = []
    rejected_msgs: list[str] = []

    def _patch_path(patch: dict) -> str:
        for key in ("path", "file", "filename", "rel_path", "target", "name"):
            value = patch.get(key)
            if value:
                return str(value).strip()
        return ""

    try:
        edits = plan.get("edits", [])
        if isinstance(edits, dict):
            edits = [edits]
        for patch in edits:
            if not isinstance(patch, dict):
                rejected_msgs.append("Entree edit invalide (objet attendu)")
                continue
            rel = _patch_path(patch)
            search = str(patch.get("search", ""))
            replace = str(patch.get("replace", patch.get("content", "")))
            ok, reason = _is_safe_target(
                rel,
                existing_tests,
                allowed_roots=allowed_roots,
                allowed_paths=allowed_paths,
                allow_protected=allow_protected,
            )
            if not ok:
                rejected_msgs.append(reason)
                continue
            target = (root / rel).resolve()
            if not target.exists():
                if not replace.strip():
                    rejected_msgs.append(f"Cible introuvable pour edit : {rel}")
                    continue
                _validate_written_content(rel, replace, None, is_full_rewrite=True)
                pol_ok, pol_reason = check_policy_guard(rel, replace, workspace_scope=allowed_roots or ())
                if not pol_ok:
                    raise ValueError(pol_reason)
                backups.setdefault(target, None)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(replace, encoding="utf-8")
                syn_ok, syn_err = _validate_syntax(target)
                if not syn_ok:
                    raise SyntaxError(f"Erreur syntaxe dans {rel}: {syn_err}")
                changed_files.append(rel)
                continue
            current = target.read_text(encoding="utf-8")
            if len(current.splitlines()) > 20 and search.strip():
                if len(search) < 40:
                    raise ValueError(f"Bloc 'search' trop court pour {rel} : 40 caracteres minimum")
            if not search.strip():
                if not replace.strip():
                    rejected_msgs.append(f"Bloc 'search' vide sans remplacement : {rel}")
                    continue
                updated = replace
            else:
                try:
                    updated = apply_flexible_edit(rel, current, search, replace)
                except Exception as exc:
                    rejected_msgs.append(f"{rel}: {exc}")
                    continue
            _validate_written_content(
                rel,
                updated,
                current,
                is_full_rewrite=not search.strip(),
                allow_shrink=bool(patch.get("allow_shrink", False)),
                root=root,
            )
            pol_ok, pol_reason = check_policy_guard(rel, updated, workspace_scope=allowed_roots or ())
            if not pol_ok:
                raise ValueError(pol_reason)
            backups.setdefault(target, current)
            target.write_text(updated, encoding="utf-8")
            syn_ok, syn_err = _validate_syntax(target)
            if not syn_ok:
                raise SyntaxError(f"Erreur syntaxe dans {rel}: {syn_err}")
            changed_files.append(rel)

        files = plan.get("files", [])
        if isinstance(files, dict):
            files = [files]
        for entry in files:
            if not isinstance(entry, dict):
                rejected_msgs.append("Entree file invalide (objet attendu)")
                continue
            rel = _patch_path(entry)
            content = str(entry.get("content", entry.get("replace", "")))
            allow_shrink = bool(entry.get("allow_shrink", False))
            ok, reason = _is_safe_target(
                rel,
                existing_tests,
                allowed_roots=allowed_roots,
                allowed_paths=allowed_paths,
                allow_protected=allow_protected,
            )
            if not ok:
                rejected_msgs.append(reason)
                continue
            pol_ok, pol_reason = check_policy_guard(rel, content, workspace_scope=allowed_roots or ())
            if not pol_ok:
                raise ValueError(pol_reason)
            target = (root / rel).resolve()
            old_text = target.read_text(encoding="utf-8") if target.exists() else None
            _validate_written_content(rel, content, old_text, is_full_rewrite=True, allow_shrink=allow_shrink, root=root)
            backups.setdefault(target, old_text)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            if rel.endswith((".py", ".sh")):
                target.chmod(0o755)
            syn_ok, syn_err = _validate_syntax(target)
            if not syn_ok:
                raise SyntaxError(f"Erreur syntaxe dans {rel}: {syn_err}")
            changed_files.append(rel)

        for rel in plan.get("deletes", plan.get("delete", [])):
            rel_s = _patch_path(rel) if isinstance(rel, dict) else str(rel).strip()
            ok, reason = _is_safe_target(
                rel_s,
                existing_tests,
                allowed_roots=allowed_roots,
                allowed_paths=allowed_paths,
                allow_protected=allow_protected,
            )
            if not ok or rel_s in existing_tests:
                rejected_msgs.append(reason or f"Suppression refusee : {rel_s}")
                continue
            target = (root / rel_s).resolve()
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

    return True, changed_files, "; ".join(rejected_msgs)


def _write_summary(status: str, iterations: int, changed: list[str], note: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    SUMMARY_FILE.write_text(
        json.dumps(
            {
                "status": status,
                "model": OLLAMA_MODEL,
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
    env_cfg = _parse_env_file()
    configured_budget, effective_budget, margin_sec, worker_budget = _gpu_soft_budget_seconds(env_cfg)
    soft_deadline = start_ts + worker_budget
    log(
        f"Budget workers: configure={configured_budget}s, restant_global={effective_budget}s, "
        f"marge={margin_sec}s, fenetre_soft={worker_budget}s"
    )
    if worker_budget < 60:
        note = f"Fenetre worker insuffisante apres la marge de securite ({worker_budget}s)."
        log(note)
        _write_summary("timeout_soft", 0, [], note)
        return 1

    test_roots = [
        WORKDIR / "tests" / "unit",
        WORKDIR / "backend" / "tests",
        WORKDIR / "harvester" / "tests",
        WORKDIR / "frontend" / "tests",
    ]
    pkgs_dir = WORKDIR / "packages"
    if pkgs_dir.is_dir():
        for pkg in pkgs_dir.iterdir():
            if (pkg / "tests").is_dir():
                test_roots.append(pkg / "tests")
    existing_tests: set[str] = set()
    for tdir in test_roots:
        if tdir.exists():
            existing_tests.update(
                str(p.relative_to(WORKDIR)) for p in tdir.rglob("*") if p.is_file() and p.name != ".gitkeep"
            )

    active_domains = [d for d in ("backend", "harvester", "frontend", "control-plane", "mcp-server") if (WORKDIR / d).is_dir()]
    if MULTIAGENT_ENABLED and (FORCE_MULTIAGENT or len(active_domains) >= 2):
        from gpu_multiagent import run_multiagent_session  # noqa: E402

        rc, changed, note = run_multiagent_session(
            workdir=WORKDIR,
            base_env=env_cfg,
            api_url=OLLAMA_API_URL,
            configured_model=OLLAMA_MODEL,
            existing_tests=existing_tests,
            apply_fn=apply_plan_with_rollback,
            full_verify_fn=run_unit_tests,
            log_fn=log,
            soft_deadline=soft_deadline,
        )
        _write_summary("success" if rc == 0 else "multiagent_incomplete", 1, changed, note)
        return rc

    log(f"Demarrage boucle GPU ({OLLAMA_MODEL}, ctx={OLLAMA_NUM_CTX}, max_iter={MAX_LOOP_ITER})")
    for ws in ("backend", "harvester", "frontend"):
        baseline = verify_sandbox_baseline(WORKDIR, ws, env_cfg)
        if not baseline.ok:
            log(f"Pre-Flight Baseline KO pour {ws} : {baseline.reason}")
            _write_summary("infra_error", 0, [], f"{baseline.reason}\n{baseline.output[-1500:]}")
            return 1
    last_error = "Premier passage : implementer docs/NEXT_SPRINT.md et valider les 5 etapes."
    all_changed: list[str] = []
    detector = StuckDetector(limit=3)
    inspection_notes = ""
    inspect_used = 0

    for iteration in range(1, MAX_LOOP_ITER + 1):
        if time.monotonic() >= soft_deadline:
            log("Marge temporelle atteinte avant expiration du verrou GPU : arret propre")
            _write_summary("timeout_soft", iteration - 1, all_changed, last_error[-500:])
            return 1

        ok, output = run_unit_tests()
        log(f"Iteration {iteration}/{MAX_LOOP_ITER} : verifications={'OK' if ok else 'ECHEC'}")

        docs_env = Path(os.environ.get("FACTORY_DOCS_DIR", str(WORKDIR / "docs")))
        if ok and not resolve_doc_file(WORKDIR / "docs", "NEXT_SPRINT.md").exists() and not resolve_doc_file(docs_env, "NEXT_SPRINT.md").exists():
            _write_summary("success", iteration, all_changed, "Verifications initiales OK")
            return 0

        err_for_ctx = output if not ok else last_error
        context_text = collect_context_snapshot(last_error=err_for_ctx)
        plan = call_ollama_coder(context_text, err_for_ctx, iteration, existing_tests, inspection_notes=inspection_notes)
        if plan is None:
            if ok:
                log("Verifications deja OK et Ollama indisponible : fin propre")
                _write_summary("tests_ok_no_llm", iteration, all_changed, "Ollama indisponible")
                return 0
            last_error = output
            time.sleep(2)
            continue

        has_edits = bool(plan.get("edits") or plan.get("files") or plan.get("deletes") or plan.get("delete"))
        if not has_edits and (plan.get("read_files") or plan.get("grep")) and inspect_used < 2:
            insp = inspect_requested_context(WORKDIR, plan, allowed_dirs=("tests/unit", *ALLOWED_TOP_DIRS))
            if insp:
                inspect_used += 1
                inspection_notes = insp
                log(f"Inspection ciblee #{inspect_used} executee avant edition")
                continue

        log(f"Plan LLM recu : {plan.get('summary', '')}")
        applied, changed, note = apply_plan_with_rollback(
            plan,
            existing_tests,
            allow_protected=os.environ.get("GPU_ALLOW_SCHEMA_EDIT", "false").lower() == "true",
        )
        all_changed.extend(changed)
        if not applied:
            record_gpu_memory(WORKDIR, failed_attempt=note)
            stuck, stuck_reason, hint = detector.observe(WORKDIR, [], False, note)
            last_error = f"{hint}\n{note}".strip()
            log(note)
            if stuck:
                log(f"Arret anticipe ({stuck_reason})")
                _write_summary(stuck_reason.split()[0], iteration, all_changed, last_error[-500:])
                return 1
            continue

        post_ok, post_output = run_unit_tests()
        if post_ok and (plan.get("done") or (not changed and all_changed)):
            record_gpu_memory(WORKDIR, sprint_summary=str(plan.get("summary", "Validation OK")))
            log("Pipeline 5 etapes valide et sprint confirme termine par l'agent GPU")
            _write_summary("success", iteration, all_changed, plan.get("summary", ""))
            return 0
        stuck, stuck_reason, hint = detector.observe(WORKDIR, changed, post_ok, post_output)
        if stuck:
            log(f"Arret anticipe : {stuck_reason}")
            _write_summary(stuck_reason.split()[0], iteration, all_changed, post_output[-500:])
            return 1
        last_error = "\n".join(p for p in (hint, note, post_output) if p).strip()

    log("Nombre max d'iterations atteint")
    _write_summary("max_iter", MAX_LOOP_ITER, all_changed, last_error[-500:])
    return 1


if __name__ == "__main__":
    sys.exit(main())
