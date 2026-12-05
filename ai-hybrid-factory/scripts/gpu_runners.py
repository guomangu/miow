#!/usr/bin/env python3
"""Execution bornee (killpg), isolation DB/Redis sans su, PolicyGuard et StuckDetector."""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO

from gpu_context import urlopen_no_proxy

SECRET_TOKEN_RE = re.compile(
    r"(?:"
    r"sk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}"
    r"|ghp_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|AIza[0-9A-Za-z_-]{20,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r")"
)
SYNC_HTTP_RE = re.compile(
    r"\b(?:fetch|axios(?:\.(?:get|post|put|patch|delete|request))?|urllib\.request\.urlopen|http\.request|https\.request)\s*\("
)
UNSAFE_CODE_RE = re.compile(r"(?:\bsql\.raw\s*\(|(?<!\.)\beval\s*\(|\bnew\s+Function\s*\()")
VITEST_LOAD_RE = re.compile(r"\b(?:import\s*(?:\(\s*)?|require\s*\(\s*)['\"]vitest(?:/[^'\"]*)?['\"]")
DANGEROUS_SH_RE = re.compile(
    r"(?:\|\s*head\b|rm\s+-rf\s+/\s|:\(\)\s*\{|\bsed\s+-i(?:\s|$)|(?:curl|wget)[^|\n]*\|\s*(?:ba)?sh\b|\bchmod\s+777\b)"
)
BASH_TRAP31_RE = re.compile(r"^[^#\n]*&&[^#\n]*\n\s*\}", re.MULTILINE)


def _terminate_proc_group(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    if os.name != "nt":
        try:
            pgid = os.getpgid(proc.pid)
            os.killpg(pgid, signal.SIGTERM)
            proc.wait(timeout=1.5)
            return
        except Exception:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except Exception:
                pass
    try:
        proc.kill()
    except Exception:
        pass


def run_cmd(
    cmd: list[str],
    cwd: Path,
    env: dict[str, str],
    timeout_sec: int,
    label: str,
) -> tuple[bool, str]:
    """Execute une commande dans son propre groupe de processus avec teardown complet sur timeout."""
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=(os.name != "nt"),
        )
    except OSError as exc:
        return False, f"[{label}] Erreur lancement : {exc}"

    try:
        stdout, stderr = proc.communicate(timeout=timeout_sec)
        output = ((stdout or "") + "\n" + (stderr or "")).strip()
        if proc.returncode != 0:
            return False, f"[{label}]\n{output}".strip()
        return True, output
    except subprocess.TimeoutExpired:
        _terminate_proc_group(proc)
        try:
            stdout, stderr = proc.communicate(timeout=2)
        except Exception:
            stdout, stderr = "", ""
        partial = ((stdout or "") + "\n" + (stderr or "")).strip()
        return False, f"[{label}] TIMEOUT apres {timeout_sec}s (groupe processus tue).\n{partial[-1500:]}".strip()


def has_node_deps(workdir: Path, pkg_dir: Path) -> bool:
    return (pkg_dir / "node_modules").exists() or (workdir / "node_modules").exists()


class SandboxInfraError(RuntimeError):
    """Erreur d'infrastructure sandbox : aucun token GPU ne doit etre consomme."""


@dataclass
class BaselineResult:
    ok: bool
    skipped: bool = False
    reason: str = ""
    output: str = ""
    missing_binaries: list[str] = field(default_factory=list)


PROTECTED_SANDBOX_PATHS = (
    "packages/shared-db",
    "harvester/src/db",
    "harvester/shared-db",
    "backend/src/db/schema.ts",
    "backend/src/db/schema",
    "package-lock.json",
)


def build_deterministic_path(sandbox_root: Path, base_env: dict[str, str] | None = None) -> str:
    """Construit un PATH deterministe independant du PATH herite de Vast.ai."""
    bin_dirs = [
        sandbox_root / "node_modules" / ".bin",
        sandbox_root / "backend" / "node_modules" / ".bin",
        sandbox_root / "frontend" / "node_modules" / ".bin",
        sandbox_root / "harvester" / "node_modules" / ".bin",
        Path("/usr/local/bin"),
        Path("/usr/bin"),
        Path("/bin"),
    ]
    seen: list[str] = []
    for p in bin_dirs:
        if p.exists() and str(p) not in seen:
            seen.append(str(p))
    inherited = (base_env or os.environ).get("PATH", "")
    parts = [*seen, *[p for p in inherited.split(os.pathsep) if p and p not in seen]]
    return os.pathsep.join(parts)


def _protected_targets(sandbox_root: Path) -> list[Path]:
    targets: list[Path] = []
    for rel in PROTECTED_SANDBOX_PATHS:
        p = sandbox_root / rel
        if p.exists():
            targets.append(p)
    return targets


def lock_protected_paths(sandbox_root: Path) -> list[tuple[Path, int]]:
    """Retire le bit d'ecriture (chmod a-w) des chemins partages proteges."""
    locked: list[tuple[Path, int]] = []
    for base in _protected_targets(sandbox_root):
        candidates = [base]
        if base.is_dir() and not base.is_symlink():
            candidates.extend(p for p in base.rglob("*") if not p.is_symlink())
        for p in candidates:
            try:
                mode = p.stat().st_mode
                p.chmod(mode & ~0o222)
                locked.append((p, mode))
            except OSError:
                continue
    return locked


def unlock_protected_paths(locked: list[tuple[Path, int]]) -> None:
    for p, mode in reversed(locked):
        try:
            p.chmod(mode | 0o200)
        except OSError:
            continue


def verify_sandbox_baseline(
    sandbox_root: Path,
    workspace_name: str,
    env: dict[str, str] | None = None,
    timeout_sec: int = 120,
) -> BaselineResult:
    """Pre-Flight : verifie les binaires, le typecheck et les tests existants du worktree."""
    ws_dir = sandbox_root / workspace_name
    if not ws_dir.is_dir() or not (ws_dir / "tsconfig.json").exists():
        return BaselineResult(True, skipped=True, reason="workspace sans tsconfig (baseline ignoree)")
    if not has_node_deps(sandbox_root, ws_dir):
        return BaselineResult(True, skipped=True, reason="node_modules absents (baseline ignoree en mode leger)")
    use_env = env or {**os.environ, "PATH": build_deterministic_path(sandbox_root, os.environ)}
    required = ["node", "npm", "tsc"]
    pkg_file = ws_dir / "package.json"
    pkg_text = pkg_file.read_text(encoding="utf-8", errors="ignore") if pkg_file.exists() else ""
    try:
        package_scripts = (json.loads(pkg_text).get("scripts") or {}) if pkg_text else {}
    except (json.JSONDecodeError, AttributeError):
        return BaselineResult(False, reason=f"package.json invalide: {pkg_file}")
    if "vitest" in pkg_text or any((ws_dir / n).exists() for n in ("vitest.config.ts", "vitest.config.js", "vitest.config.mjs")):
        required.append("vitest")
    if "tsx" in pkg_text:
        required.append("tsx")
    missing = [b for b in required if shutil.which(b, path=use_env.get("PATH")) is None]
    if missing:
        return BaselineResult(False, reason=f"binaires introuvables: {', '.join(missing)}", missing_binaries=missing)
    ok, out = run_tsc_checked(sandbox_root, workspace_name, use_env, timeout_sec)
    if not ok:
        return BaselineResult(False, reason="tsc baseline en echec", output=out)
    tests_dir = ws_dir / "tests"
    if tests_dir.is_dir() and "test" in package_scripts:
        tests_ok, tests_out = run_cmd(
            ["npm", "test"], ws_dir, use_env, timeout_sec, f"baseline-tests:{workspace_name}"
        )
        if not tests_ok:
            return BaselineResult(False, reason="tests baseline en echec", output=tests_out)
    return BaselineResult(True, output=out)


def assert_sandbox_baseline(sandbox_root: Path, workspace_name: str, env: dict[str, str] | None = None) -> BaselineResult:
    result = verify_sandbox_baseline(sandbox_root, workspace_name, env)
    if not result.ok:
        raise SandboxInfraError(f"Pre-Flight Baseline KO ({workspace_name}): {result.reason}\n{result.output[-1200:]}")
    return result


TSC_ERROR_RE = re.compile(r"^(?P<file>[^\(\n]+)\((?P<line>\d+),(?P<col>\d+)\): error (?P<code>TS\d+): (?P<msg>.+)$", re.MULTILINE)


def parse_tsc_errors(output: str, max_errors: int = 5) -> list[dict[str, str | int]]:
    """Extrait les 5 premieres erreurs tsc exactes (fichier, ligne, code, message)."""
    errors: list[dict[str, str | int]] = []
    for match in TSC_ERROR_RE.finditer(output or ""):
        errors.append(
            {
                "file": match.group("file").strip(),
                "line": int(match.group("line")),
                "column": int(match.group("col")),
                "code": match.group("code"),
                "message": match.group("msg").strip(),
            }
        )
        if len(errors) >= max_errors:
            break
    return errors


def parse_vitest_json(report_path: Path, max_errors: int = 5) -> list[dict[str, str]]:
    """Extrait les tests Vitest en echec depuis `--reporter=json --outputFile`."""
    if not report_path.exists():
        return []
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
    except Exception:
        return []
    errors: list[dict[str, str]] = []
    for suite in data.get("testResults", []) if isinstance(data, dict) else []:
        test_file = str(suite.get("name") or suite.get("testFilePath") or "")
        assertions = suite.get("assertionResults") or []
        for assertion in assertions:
            if str(assertion.get("status", "")).lower() != "failed":
                continue
            failure = assertion.get("failureMessages") or []
            first = str(failure[0]).splitlines()[0] if failure else "test en echec"
            errors.append(
                {
                    "test_file": test_file,
                    "full_name": str(assertion.get("fullName") or assertion.get("title") or ""),
                    "message": first.strip(),
                }
            )
            if len(errors) >= max_errors:
                return errors
        if not assertions and str(suite.get("status", "")).lower() == "failed":
            # Vitest JSON : l'erreur de collecte (import/syntaxe) est dans `message`.
            failure = suite.get("failureMessages") or ([suite["message"]] if suite.get("message") else [])
            first = str(failure[0]).strip().splitlines()[0] if failure and str(failure[0]).strip() else "suite en echec"
            errors.append({"test_file": test_file, "full_name": "", "message": first.strip()})
            if len(errors) >= max_errors:
                break
    return errors


NODE_NOT_OK_RE = re.compile(r"^not ok \d+ - (?P<name>.+)$", re.MULTILINE)


_YAML_KEY_RE = re.compile(r"^[A-Za-z_]+:(\s|$)")


def _yaml_block_lines(following: list[str], max_lines: int = 6) -> list[str]:
    """Lignes d'un scalaire de bloc YAML (`|-`) : s'arrete a la prochaine cle de meme niveau."""
    out: list[str] = []
    base: int | None = None
    for raw in following:
        text = raw.lstrip("# ").rstrip() if raw.lstrip().startswith("#") else raw.rstrip()
        stripped = text.strip()
        if stripped in {"...", "---"}:
            break
        if not stripped:
            continue
        indent = len(text) - len(text.lstrip())
        if base is None:
            base = indent
        if indent < base or (indent == base and _YAML_KEY_RE.match(stripped)):
            break
        out.append(stripped[:200])
        if len(out) >= max_lines:
            break
    return out


def parse_node_test_errors(output: str, max_errors: int = 5) -> list[dict[str, str]]:
    """Parse le TAP de `tsx --test` / node:test (fichier + symptome reel).

    Le diagnostic utile est dans le bloc YAML *apres* la ligne `not ok`
    (`error:`, `code:`, `location:`), pas seulement avant.
    """
    lines = (output or "").splitlines()
    errors: list[dict[str, str]] = []
    seen: set[str] = set()
    for idx, line in enumerate(lines):
        match = NODE_NOT_OK_RE.match(line.strip())
        if not match:
            continue
        name = match.group("name").strip()
        if name in seen:
            continue
        seen.add(name)
        context: list[str] = []
        location = ""
        window = lines[idx + 1 : idx + 16]
        for pos, nxt in enumerate(window):
            clean = nxt.strip().lstrip("# ").strip()
            if clean.startswith("location:"):
                location = clean.split("location:", 1)[1].strip().strip("'\"")
            elif clean.startswith("error:") and clean.rstrip().endswith(("|-", "|", "|+")):
                # Bloc YAML multi-lignes : le vrai message (assertion, diff) suit, indente.
                block = _yaml_block_lines(window[pos + 1 :])
                context.append("error: " + (" ".join(block)[:300] if block else clean))
            elif clean.startswith(("error:", "code:", "stack:", "failureType:")):
                context.append(clean)
        pre: list[str] = []
        for prev in lines[max(0, idx - 14) : idx]:
            clean = prev.lstrip("# ").strip()
            if clean and ("Error" in clean or "import" in clean):
                pre.append(clean)
        # Une erreur concrete avant (SyntaxError, module introuvable) prime sur
        # le generique `error: 'test failed'` du bloc TAP.
        if pre:
            message = " | ".join(pre[-2:] + context[:1])
        else:
            message = " | ".join(context[-3:]) or "test en echec"
        test_file = location.rsplit(":", 2)[0] if location else name
        errors.append(
            {
                "test_file": test_file,
                "full_name": name,
                "message": message[:500],
            }
        )
        if len(errors) >= max_errors:
            break
    return errors


GENERIC_NODE_MESSAGES = ("test failed", "ERR_TEST_FAILURE", "test en echec", "testCodeFailure")
_EXCERPT_RE = re.compile(
    r"(Error|AssertionError|expected|actual|assert|not ok|Timeout|timed out|ECONN|does not exist|"
    r"Cannot find|is not a function|undefined|\bat .+\.(?:ts|js|mjs):\d+)",
    re.IGNORECASE,
)


def node_errors_are_generic(node_errors: list[dict[str, str]]) -> bool:
    """Vrai si aucun diagnostic concret (assertion, import, timeout) n'a pu etre extrait du TAP."""
    if not node_errors:
        return False
    for err in node_errors:
        msg = str(err.get("message", ""))
        stripped = msg
        for token in GENERIC_NODE_MESSAGES:
            stripped = stripped.replace(token, "")
        stripped = re.sub(r"(failureType|error|code):|[\s|'\\\"]+", "", stripped)
        if stripped:
            return False
    return True


def extract_failure_excerpt(output: str, max_lines: int = 40) -> str:
    """Extrait brut des lignes diagnostiques du TAP (evite le `error: 'test failed'` aveugle)."""
    picked: list[str] = []
    for line in (output or "").splitlines():
        text = line.strip().lstrip("# ").strip()
        if not text or text.startswith(("ok ", "duration_ms", "type:")):
            continue
        if _EXCERPT_RE.search(text) and text not in picked:
            picked.append(text[:300])
        if len(picked) >= max_lines:
            break
    return "\n".join(picked)


VITEST_NOISE = (
    "npm error", "json report written", "(!)", "configloader", "esm syntax in a file",
    "vite config uses", "cjs build of vite", "deprecated", "npm warn", "npm notice",
)


def vitest_failure_summary(output: str) -> str:
    """Resume un echec Vitest sans rapport JSON : ignore le bruit, garde la cause reelle."""
    lines = [ln.strip() for ln in (output or "").splitlines() if ln.strip()]
    useful = [ln for ln in lines if not any(n in ln.lower() for n in VITEST_NOISE)]
    excerpt = extract_failure_excerpt("\n".join(useful), max_lines=12)
    if excerpt:
        return excerpt.replace("\n", " | ")
    return " | ".join(useful[-6:]) or "vitest a echoue sans rapport JSON exploitable"


def run_vitest_json(
    workdir: Path,
    workspace_name: str,
    env: dict[str, str],
    timeout_sec: int = 120,
) -> tuple[bool, str, list[dict[str, str]]]:
    """Execute Vitest avec rapport JSON exploitable (jamais seulement `npm error`)."""
    with tempfile.TemporaryDirectory(prefix="vitest_report_") as tmp:
        report = Path(tmp) / "vitest-report.json"
        ok, out = run_cmd(
            [
                "npm",
                "--workspace",
                workspace_name,
                "exec",
                "--",
                "vitest",
                "run",
                "--reporter=json",
                f"--outputFile={report}",
            ],
            workdir,
            env,
            timeout_sec,
            f"vitest:{workspace_name}",
        )
        errors = parse_vitest_json(report)
        if errors:
            return False, "\n".join(f"{e['test_file']} :: {e['full_name']} -> {e['message']}" for e in errors), errors
        if not ok:
            first = vitest_failure_summary(out)
            errors = [{"test_file": f"vitest:{workspace_name}", "full_name": "", "message": first[:500]}]
            return False, f"vitest:{workspace_name} -> {first[:500]}", errors
        return ok, out, errors


def format_structured_errors(
    tsc_errors: list[dict[str, str | int]],
    vitest_errors: list[dict[str, str]],
) -> str:
    lines: list[str] = []
    for err in tsc_errors:
        lines.append(f"{err['file']}({err['line']},{err['column']}): {err['code']} {err['message']}")
    for err in vitest_errors:
        lines.append(f"{err['test_file']} :: {err['full_name']} -> {err['message']}")
    return "\n".join(lines)


def wait_http_ok(
    url: str,
    timeout_sec: float = 12.0,
    proc: subprocess.Popen[str] | None = None,
) -> bool:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None:
            return False
        try:
            with urlopen_no_proxy(url, timeout=1.5) as resp:
                if resp.status < 500:
                    return True
        except Exception:
            time.sleep(0.25)
    return False


def spawn_ephemeral_services(
    workdir: Path,
    env: dict[str, str],
    log_dir: Path,
) -> tuple[list[subprocess.Popen[str]], list[Path], list[IO[str]]]:
    """Demarre mock/backend/harvester avec fail-fast et capture des stack traces runtime."""
    procs: list[subprocess.Popen[str]] = []
    log_paths: list[Path] = []
    handles: list[IO[str]] = []
    log_dir.mkdir(parents=True, exist_ok=True)
    svc_env = dict(env)
    svc_env.setdefault("CMS_MEDIA_DIR", str(log_dir / "ephemeral_media"))
    svc_env.setdefault("AUTH_SECRET", "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef")
    Path(svc_env["CMS_MEDIA_DIR"]).mkdir(parents=True, exist_ok=True)

    def _launch(name: str, cmd: list[str], cwd: Path, health_url: str, wait_s: float) -> None:
        lp = log_dir / f"ephemeral_{name}.log"
        fh = lp.open("w", encoding="utf-8")
        handles.append(fh)
        log_paths.append(lp)
        proc = subprocess.Popen(
            cmd,
            cwd=cwd,
            env=svc_env,
            stdout=fh,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=(os.name != "nt"),
        )
        procs.append(proc)
        if not wait_http_ok(health_url, wait_s, proc=proc):
            fh.flush()
            if proc.poll() is not None:
                with lp.open("a", encoding="utf-8") as append_fh:
                    append_fh.write(f"\n[{name}] arret premature code={proc.returncode}\n")

    mock_port = env.get("MOCK_API_PORT", "3999")
    mock_server = workdir / "tests" / "mocks" / "external_api_server.mjs"
    if mock_server.exists() and shutil.which("node"):
        _launch("mock", ["node", str(mock_server)], workdir, f"http://127.0.0.1:{mock_port}/health", 5.0)

    backend_dir = workdir / "backend"
    if (backend_dir / "src" / "index.ts").exists() and has_node_deps(workdir, backend_dir) and shutil.which("pg_isready"):
        if subprocess.run(["pg_isready", "-h", "127.0.0.1", "-p", env.get("DB_PORT", "5432")], capture_output=True).returncode == 0:
            _launch(
                "backend",
                ["npx", "tsx", "src/index.ts"],
                backend_dir,
                f"http://127.0.0.1:{env.get('API_PORT', '3000')}/health",
                8.0,
            )

    harvester_dir = workdir / "harvester"
    if (harvester_dir / "src" / "index.ts").exists() and has_node_deps(workdir, harvester_dir) and shutil.which("redis-cli"):
        if subprocess.run(["redis-cli", "-h", "127.0.0.1", "-p", env.get("REDIS_PORT", "6379"), "ping"], capture_output=True).returncode == 0:
            _launch(
                "harvester",
                ["npx", "tsx", "src/index.ts"],
                harvester_dir,
                f"http://127.0.0.1:{env.get('HARVESTER_PORT', '3001')}/health",
                8.0,
            )

    return procs, log_paths, handles


def stop_processes(procs: list[subprocess.Popen[str]], handles: list[IO[str]] | None = None) -> None:
    for proc in reversed(procs):
        if proc.poll() is None:
            _terminate_proc_group(proc)
    for proc in reversed(procs):
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            _terminate_proc_group(proc)
    for fh in handles or []:
        try:
            fh.close()
        except Exception:
            pass


def read_runtime_logs_tail(log_paths: list[Path], max_lines: int = 35) -> str:
    """Extrait les dernieres lignes des logs runtime (stack traces Hono/Harvester)."""
    blocks: list[str] = []
    for lp in log_paths:
        if not lp.exists():
            continue
        lines = lp.read_text(encoding="utf-8", errors="ignore").splitlines()
        if lines:
            tail = "\n".join(lines[-max_lines:])
            blocks.append(f"=== RUNTIME_LOG: {lp.name} ===\n{tail}")
    return "\n".join(blocks)


def _replace_db_in_url(db_url: str, new_db: str) -> str:
    parsed = urllib.parse.urlparse(db_url)
    if not parsed.scheme:
        return db_url
    return urllib.parse.urlunparse(parsed._replace(path=f"/{new_db}"))


def _pg_tcp_params(env: dict[str, str]) -> tuple[str, str, str, str, str]:
    parsed = urllib.parse.urlparse(env.get("DATABASE_URL", ""))
    host = parsed.hostname or env.get("DB_HOST", "127.0.0.1")
    port = str(parsed.port or env.get("DB_PORT", "5432"))
    user = urllib.parse.unquote(parsed.username) if parsed.username else env.get("POSTGRES_USER", "postgres")
    password = urllib.parse.unquote(parsed.password) if parsed.password else env.get("POSTGRES_PASSWORD", "postgres_password")
    base_db = (parsed.path.lstrip("/") if parsed.path else "") or env.get("POSTGRES_DB", "universal_db")
    return host, port, user, password, base_db


def _run_psql(host: str, port: str, user: str, password: str, db: str, sql_stmt: str) -> subprocess.CompletedProcess[str]:
    pg_env = os.environ.copy()
    if password:
        pg_env["PGPASSWORD"] = password
    return subprocess.run(
        ["psql", "-h", host, "-p", port, "-U", user, "-d", db, "-v", "ON_ERROR_STOP=1", "-c", sql_stmt],
        env=pg_env,
        capture_output=True,
        text=True,
    )


def prepare_isolated_worker_env(
    base_env: dict[str, str],
    worker_name: str,
    worker_idx: int,
    sandbox_root: Path | None = None,
) -> dict[str, str]:
    """Isole Redis DB / PostgreSQL et construit un PATH de binaires deterministe."""
    env = {**os.environ, **base_env}
    if sandbox_root is not None:
        env["PATH"] = build_deterministic_path(sandbox_root, env)
    redis_url = env.get("REDIS_URL", "redis://127.0.0.1:6379")
    r_parsed = urllib.parse.urlparse(redis_url)
    if r_parsed.scheme:
        env["REDIS_URL"] = urllib.parse.urlunparse(r_parsed._replace(path=f"/{(worker_idx % 14) + 1}"))

    safe_name = re.sub(r"[^a-z0-9_]", "_", worker_name.lower())
    db_name = f"factory_wt_{safe_name}"
    host, port, user, password, base_db = _pg_tcp_params(env)

    if shutil.which("psql") and shutil.which("pg_isready"):
        pg = subprocess.run(["pg_isready", "-h", host, "-p", port], capture_output=True)
        if pg.returncode == 0:
            _run_psql(host, port, user, password, "postgres", f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE);')
            created = _run_psql(host, port, user, password, "postgres", f'CREATE DATABASE "{db_name}" TEMPLATE "{base_db}";')
            if created.returncode != 0:
                _run_psql(
                    host,
                    port,
                    user,
                    password,
                    "postgres",
                    f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{base_db}' AND pid <> pg_backend_pid();",
                )
                created = _run_psql(host, port, user, password, "postgres", f'CREATE DATABASE "{db_name}" TEMPLATE "{base_db}";')
            if created.returncode != 0:
                created = _run_psql(host, port, user, password, "postgres", f'CREATE DATABASE "{db_name}";')
                if created.returncode == 0:
                    _run_psql(host, port, user, password, db_name, "CREATE EXTENSION IF NOT EXISTS postgis;")
            if created.returncode == 0:
                env["POSTGRES_DB"] = db_name
                if "DATABASE_URL" in env:
                    env["DATABASE_URL"] = _replace_db_in_url(env["DATABASE_URL"], db_name)
    return env


def cleanup_isolated_worker_env(worker_env: dict[str, str]) -> None:
    """Supprime proprement la base temporaire `factory_wt_*` a la fin du worker."""
    db_name = worker_env.get("POSTGRES_DB", "")
    if not db_name.startswith("factory_wt_") or not shutil.which("psql"):
        return
    host, port, user, password, _ = _pg_tcp_params(worker_env)
    _run_psql(host, port, user, password, "postgres", f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE);')


def run_tsc_checked(
    workdir: Path,
    workspace_name: str,
    env: dict[str, str],
    timeout_sec: int = 120,
) -> tuple[bool, str]:
    """tsc via npm workspace, avec repli local hors monorepo npm.

    Le PATH doit inclure les ``node_modules/.bin`` du workspace : sur un hote
    distant, ``npm --workspace ... exec -- tsc`` ne les injecte pas toujours
    (symptome observe : ``sh: 1: tsc: not found`` dans la verification globale).
    """
    env = {**env, "PATH": build_deterministic_path(workdir, env)}
    ok, out = run_cmd(
        ["npm", "--workspace", workspace_name, "exec", "--", "tsc", "--noEmit", "--pretty", "false"],
        workdir,
        env,
        timeout_sec,
        f"tsc:{workspace_name}",
    )
    if ok:
        return ok, out
    lowered = out.lower()
    if any(k in lowered for k in ("no workspaces", "unknown workspace", "workspace not found", "could not determine executable")):
        return run_cmd(
            ["npx", "tsc", "--noEmit", "--pretty", "false"],
            workdir / workspace_name,
            env,
            timeout_sec,
            f"tsc-local:{workspace_name}",
        )
    return ok, out


def _resolve_reexport_targets(source: Path, text: str) -> list[Path]:
    """Fichiers cibles des `export * from` / `export {..} from` d'un barrel TypeScript."""
    targets: list[Path] = []
    pattern = re.compile(r"export\s*(?:\*|\{[^}]*\})\s*from\s*['\"]([^'\"]+)['\"]")
    for spec in pattern.findall(text):
        if not spec.startswith("."):
            continue
        raw = (source.parent / spec).resolve()
        candidates = [raw]
        if raw.suffix == ".js":
            candidates += [raw.with_suffix(".ts"), raw.with_suffix(".tsx")]
        for cand in candidates:
            if cand.is_file():
                targets.append(cand)
                break
        else:
            # `./schema.js` peut designer un dossier `schema/index.ts`.
            idx = raw.parent / raw.stem
            for cand in (idx / "index.ts", idx / "index.tsx"):
                if cand.is_file():
                    targets.append(cand)
                    break
    return targets


def _collect_schema_text(schema_file: Path, seen: set[Path] | None = None, depth: int = 0) -> str:
    """Texte du schema + de ses barrels re-exportes (profondeur bornee, cycles coupes)."""
    seen = seen if seen is not None else set()
    if schema_file in seen or depth > 6:
        return ""
    seen.add(schema_file)
    text = schema_file.read_text(encoding="utf-8", errors="ignore")
    parts = [text]
    for target in _resolve_reexport_targets(schema_file, text):
        parts.append(_collect_schema_text(target, seen, depth + 1))
    return "\n".join(parts)


def verify_shared_db_exports(
    workdir: Path,
    required_exports: list[str] | tuple[str, ...] | None = None,
) -> tuple[bool, str]:
    """Contrat des exports du schema partage, en suivant les barrels `export * from`."""
    candidates = [
        workdir / "packages" / "shared-db" / "src" / "index.ts",
        workdir / "packages" / "shared-db" / "index.ts",
        workdir / "harvester" / "src" / "db" / "schema.ts",
        workdir / "harvester" / "shared-db" / "schema.ts",
        workdir / "backend" / "src" / "db" / "schema.ts",
    ]
    schema_file = next((p for p in candidates if p.exists() and p.is_file()), None)
    if schema_file is None:
        return True, ""
    required = [str(x).strip() for x in (required_exports or []) if str(x).strip()]
    if not required:
        return True, ""
    text = _collect_schema_text(schema_file)
    missing = [
        name
        for name in required
        if not re.search(
            rf"\b(?:export\s+(?:const|let|var|function|class|type|interface)\s+{re.escape(name)}\b|export\s*\{{[^}}]*\b{re.escape(name)}\b)",
            text,
        )
    ]
    if missing:
        return False, f"Contrat shared-db casse ({schema_file.name}) : exports manquants {', '.join(missing)}"
    return True, ""


def run_scoped_checks(
    workdir: Path,
    workspaces: tuple[str, ...],
    env: dict[str, str],
    cmd_timeout: int = 90,
) -> tuple[bool, str]:
    """Validation rapide ciblee par workspace (tsc + schema SQL isole + tests du scope)."""
    outputs: list[str] = []
    ok = True
    for ws in workspaces:
        ws_dir = workdir / ws
        if (ws_dir / "tsconfig.json").exists() and has_node_deps(workdir, ws_dir):
            tc_ok, tc_out = run_tsc_checked(workdir, ws, env, cmd_timeout)
            if tc_out:
                errors = parse_tsc_errors(tc_out)
                outputs.append(format_structured_errors(errors, []) if errors else tc_out)
            if not tc_ok:
                ok = False

    backend_dir = workdir / "backend"
    if any(w in {"backend", "contract"} for w in workspaces) and (backend_dir / "src" / "db").exists() and has_node_deps(workdir, backend_dir):
        if shutil.which("pg_isready"):
            host, port, _, _, _ = _pg_tcp_params(env)
            if subprocess.run(["pg_isready", "-h", host, "-p", port], capture_output=True).returncode == 0:
                if (workdir / "node_modules" / ".bin" / "drizzle-kit").exists() or (backend_dir / "node_modules" / ".bin" / "drizzle-kit").exists():
                    sql_ok, sql_out = run_cmd(["npx", "--workspace=backend", "drizzle-kit", "push", "--force"], workdir, env, cmd_timeout, "sql:scope")
                    if not sql_ok:
                        ok = False
                        outputs.append(sql_out)
                elif (backend_dir / "src" / "db" / "migrate.ts").exists():
                    sql_ok, sql_out = run_cmd(
                        [
                            "npx",
                            "tsx",
                            "-e",
                            "import * as m from './src/db/migrate.ts'; import { closeDb } from './src/db/client.ts'; (async () => { if (typeof m.runMigrations === 'function') { await m.runMigrations(); } if (typeof closeDb === 'function') { await closeDb(); } })();",
                        ],
                        backend_dir,
                        env,
                        cmd_timeout,
                        "sql:scope",
                    )
                    if not sql_ok:
                        ok = False
                        outputs.append(sql_out)

    if shutil.which("npm"):
        for ws in workspaces:
            ws_dir = workdir / ws
            pkg = ws_dir / "package.json"
            if (ws_dir / "tests").is_dir() and has_node_deps(workdir, ws_dir) and pkg.exists():
                try:
                    scripts = json.loads(pkg.read_text(encoding="utf-8")).get("scripts") or {}
                except Exception:
                    scripts = {}
                if "test" in scripts:
                    has_vitest = any((ws_dir / name).exists() for name in ("vitest.config.ts", "vitest.config.js", "vitest.config.mjs"))
                    if has_vitest:
                        ws_ok, ws_out, _ = run_vitest_json(workdir, ws, env, cmd_timeout)
                    else:
                        ws_ok, ws_out = run_cmd(["npm", "test", "--workspace", ws], workdir, env, cmd_timeout, f"ws-test:{ws}")
                    if ws_out:
                        node_errors = parse_node_test_errors(ws_out) if not has_vitest else []
                        summary = format_structured_errors([], node_errors) if node_errors else ws_out
                        if node_errors and node_errors_are_generic(node_errors):
                            excerpt = extract_failure_excerpt(ws_out)
                            if excerpt:
                                summary += "\n=== EXTRAIT DIAGNOSTIC BRUT (cause reelle) ===\n" + excerpt
                            # Le TAP parent peut ne contenir que "2 subtests failed" dans le resume.
                            # Conserve aussi le flux brut pour retrouver les assertions imbriquees.
                            summary += "\n=== TAP BRUT (diagnostic imbrique) ===\n" + ws_out[-8000:]
                        outputs.append(summary)
                    if not ws_ok:
                        ok = False
        if "packages" in workspaces and (workdir / "package.json").exists() and has_node_deps(workdir, workdir):
            try:
                root_scripts = json.loads((workdir / "package.json").read_text(encoding="utf-8")).get("scripts") or {}
            except Exception:
                root_scripts = {}
            for extra_script in ("test:cli", "test:sdui"):
                if extra_script in root_scripts:
                    ex_ok, ex_out = run_cmd(["npm", "run", extra_script], workdir, env, cmd_timeout, extra_script)
                    if ex_out:
                        outputs.append(ex_out)
                    if not ex_ok:
                        ok = False

    required_exports = [x for x in str(env.get("SHARED_DB_REQUIRED_EXPORTS", "")).split(",") if x.strip()]
    contract_ok, contract_msg = verify_shared_db_exports(workdir, required_exports)
    if not contract_ok:
        ok = False
        outputs.append(contract_msg)

    unit_dir = workdir / "tests" / "unit"
    if unit_dir.exists():
        ts_tests = sorted(
            p
            for p in list(unit_dir.rglob("*.test.ts")) + list(unit_dir.rglob("*.test.mts"))
            if any(ws in str(p) for ws in workspaces) or "monorepo" in p.name or "contracts" in p.name
        )
        if ts_tests and shutil.which("npx") and has_node_deps(workdir, workdir / "backend"):
            ts_ok, ts_out = run_cmd(
                ["npx", "tsx", "--test", *[str(p) for p in ts_tests]],
                workdir,
                env,
                cmd_timeout,
                "tsx-test",
            )
            if ts_out:
                outputs.append(ts_out)
            if not ts_ok:
                ok = False

        py_tests = sorted(unit_dir.glob("test_*.py"))
        if py_tests and any(ws in {"scripts", "control-plane", "mcp-server"} for ws in workspaces):
            py_ok, py_out = run_cmd(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests/unit", "-p", "test_*.py", "-q"],
                workdir,
                env,
                cmd_timeout,
                "py-unit",
            )
            if py_out:
                outputs.append(py_out)
            if not py_ok:
                ok = False

    return ok, "\n".join(o for o in outputs if o).strip() or "Verifications ciblees OK"


def format_search_miss_feedback(rel_path: str, current_text: str, search_block: str) -> str:
    """Genere un indice precis avec numeros de lignes quand 'search' est introuvable."""
    lines = current_text.splitlines()
    first_needle = next((ln.strip() for ln in search_block.splitlines() if ln.strip()), "")
    if not first_needle:
        return f"Bloc 'search' vide dans {rel_path}"

    matches = difflib.get_close_matches(first_needle, [ln.strip() for ln in lines], n=2, cutoff=0.45)
    hints: list[str] = []
    if matches:
        for idx, line in enumerate(lines, start=1):
            if line.strip() == matches[0]:
                start = max(1, idx - 3)
                end = min(len(lines), idx + 5)
                snippet = "\n".join(f"{n}: {lines[n - 1]}" for n in range(start, end + 1))
                hints.append(f"Extrait reel proche dans {rel_path} (L{start}-L{end}):\n{snippet}")
                break
    else:
        head = "\n".join(f"{i}: {ln}" for i, ln in enumerate(lines[:15], start=1))
        hints.append(f"Debut reel de {rel_path}:\n{head}")
    return f"Bloc 'search' introuvable dans {rel_path}.\n" + "\n".join(hints)


def apply_flexible_edit(rel_path: str, current_text: str, search_block: str, replace_block: str) -> str:
    """Applique un edit sans ambiguite (rejet si >1 occurrence, fallback tolerant espaces)."""
    if not search_block:
        raise ValueError(f"Bloc 'search' vide dans {rel_path}")

    occurrences = current_text.count(search_block)
    if occurrences > 1:
        line_nums = [
            str(current_text[: m.start()].count("\n") + 1)
            for m in re.finditer(re.escape(search_block), current_text)
        ]
        raise ValueError(
            f"Bloc 'search' ambigu dans {rel_path} ({occurrences} occurrences aux lignes {', '.join(line_nums)}) : elargir le contexte."
        )
    if occurrences == 1:
        return current_text.replace(search_block, replace_block, 1)

    src_lines = current_text.splitlines(keepends=True)
    needle_norm = [ln.strip() for ln in search_block.splitlines()]
    if not any(needle_norm):
        raise ValueError(format_search_miss_feedback(rel_path, current_text, search_block))

    n_len = len(needle_norm)
    hits: list[int] = []
    for i in range(len(src_lines) - n_len + 1):
        window = [src_lines[i + j].strip() for j in range(n_len)]
        if window == needle_norm:
            hits.append(i)

    if len(hits) > 1:
        lines_str = ", ".join(str(idx + 1) for idx in hits)
        raise ValueError(f"Bloc 'search' ambigu apres normalisation d'espaces dans {rel_path} (lignes {lines_str}).")
    if len(hits) == 1:
        idx = hits[0]
        trailing = "\n" if current_text.endswith("\n") else ""
        rep_lines = [ln + "\n" for ln in replace_block.splitlines()]
        if replace_block and not replace_block.endswith("\n") and not (idx + n_len < len(src_lines)):
            rep_lines[-1] = rep_lines[-1].rstrip("\n")
        merged = "".join(src_lines[:idx]) + "".join(rep_lines) + "".join(src_lines[idx + n_len :])
        if trailing and not merged.endswith("\n"):
            merged += "\n"
        return merged

    raise ValueError(format_search_miss_feedback(rel_path, current_text, search_block))


def check_policy_guard(
    rel_path: str,
    content: str,
    workspace_scope: tuple[str, ...] | list[str] = (),
) -> tuple[bool, str]:
    """Garde-fou temps reel multi-couches (secrets, HTTP synchrone backend/, SQL/eval, pieges Bash)."""
    if SECRET_TOKEN_RE.search(content):
        return False, f"PolicyGuard : secret ou cle privee detectee dans {rel_path}"
    norm = rel_path.replace("\\", "/")
    allowed_http_subpaths = ("backend/src/cms/ai/", "backend/src/cms/auth/", "backend/src/cms/media/")
    if norm.startswith("backend/src/") and not norm.startswith(allowed_http_subpaths) and SYNC_HTTP_RE.search(content):
        return False, f"PolicyGuard : appel HTTP externe synchrone interdit dans {rel_path} (pousser en BullMQ 202)"
    if norm.startswith(("backend/", "harvester/", "frontend/")) and UNSAFE_CODE_RE.search(content):
        return False, f"PolicyGuard : primitive dangereuse (`sql.raw`/`eval`/`new Function`) interdite dans {rel_path}"
    test_scopes = {"backend", "harvester"}.intersection(workspace_scope)
    scoped_node_test = norm.startswith("tests/") and bool(test_scopes)
    qualified_node_test = norm.startswith(("backend/tests/", "harvester/tests/"))
    if (qualified_node_test or scoped_node_test) and re.search(r"""\bfrom\s+['"]vitest['"]""", content):
        return False, f"PolicyGuard : {rel_path} ne doit pas importer 'vitest' ; utilise 'node:test' et 'node:assert/strict'"
    if (qualified_node_test or scoped_node_test) and VITEST_LOAD_RE.search(content):
        return False, f"PolicyGuard : {rel_path} ne doit pas charger 'vitest' ; utilise 'node:test' et 'node:assert/strict'"
    if norm.endswith(".sh"):
        if DANGEROUS_SH_RE.search(content):
            return False, f"PolicyGuard : construction shell dangereuse ou non portable (`sed -i` / `| head` / `rm -rf /`) dans {rel_path}"
        if BASH_TRAP31_RE.search(content):
            return False, f"PolicyGuard : piege Bash #31 (`A && B` en fin de fonction sous `set -e`) detecte dans {rel_path}"
    return True, ""


class StuckDetector:
    """Detecteur de boucle type OpenHands (noop, erreur identique ou oscillation ping-pong)."""

    def __init__(self, limit: int = 3) -> None:
        self.limit = max(2, limit)
        self.noop_streak = 0
        self.last_error_hash = ""
        self.error_streak = 0
        self.seen_states: set[str] = set()
        self.oscillation_hits = 0

    @staticmethod
    def _hash_error(error_text: str) -> str:
        norm = re.sub(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}Z?", "<TS>", error_text or "")
        norm = re.sub(r"\b\d+\s*ms\b", "<MS>", norm)
        return hashlib.sha256(norm.strip()[-1500:].encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _hash_workspace(workdir: Path, rel_paths: list[str]) -> str:
        h = hashlib.sha256()
        for rel in sorted(set(rel_paths)):
            p = workdir / rel.removeprefix("deleted:")
            h.update(rel.encode("utf-8"))
            if p.exists() and p.is_file():
                h.update(p.read_bytes())
        return h.hexdigest()[:16]

    def observe(self, workdir: Path, changed_files: list[str], ok: bool, error_text: str) -> tuple[bool, str, str]:
        """Retourne (is_stuck, reason, warning_hint)."""
        if ok:
            self.noop_streak = 0
            self.error_streak = 0
            return False, "", ""

        if not changed_files:
            self.noop_streak += 1
            if self.noop_streak >= self.limit:
                return True, f"stalled_noop ({self.noop_streak} iterations sans modification)", ""
        else:
            self.noop_streak = 0

        err_h = self._hash_error(error_text)
        if err_h == self.last_error_hash:
            self.error_streak += 1
        else:
            self.last_error_hash = err_h
            self.error_streak = 1

        if changed_files:
            state_h = self._hash_workspace(workdir, changed_files)
            if state_h in self.seen_states:
                self.oscillation_hits += 1
            else:
                self.seen_states.add(state_h)

        if self.error_streak >= self.limit:
            return True, f"stalled_same_error ({self.error_streak} echecs identiques sig={err_h})", ""
        if self.oscillation_hits >= self.limit:
            return True, "stalled_oscillation (ping-pong sur etats deja vus)", ""

        hint = ""
        if self.error_streak == self.limit - 1 or self.oscillation_hits >= 1:
            hint = "STUCK_WARNING: les tentatives precedentes repetent la meme erreur/etat ; change d'approche."
        return False, "", hint
