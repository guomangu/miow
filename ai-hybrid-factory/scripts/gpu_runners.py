#!/usr/bin/env python3
"""Execution bornee par timeouts, capture de logs runtime, isolation DB/Redis et aide patch."""

from __future__ import annotations

import difflib
import hashlib
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path
from typing import IO

from gpu_context import urlopen_no_proxy

SECRET_TOKEN_RE = re.compile(
    r"(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)
SYNC_HTTP_RE = re.compile(r"\b(?:fetch|axios|urllib\.request\.urlopen|http\.request|https\.request)\s*\(")
DANGEROUS_SH_RE = re.compile(r"(?:\|\s*head\b|rm\s+-rf\s+/\s|:\(\)\s*\{)")


def run_cmd(
    cmd: list[str],
    cwd: Path,
    env: dict[str, str],
    timeout_sec: int,
    label: str,
) -> tuple[bool, str]:
    """Execute une commande avec timeout strict et retour d'erreur exploitable par l'agent."""
    try:
        proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout_sec)
        output = (proc.stdout + "\n" + proc.stderr).strip()
        if proc.returncode != 0:
            return False, f"[{label}]\n{output}".strip()
        return True, output
    except subprocess.TimeoutExpired as exc:
        partial = ((exc.stdout or "") if isinstance(exc.stdout, str) else "") + "\n" + (
            (exc.stderr or "") if isinstance(exc.stderr, str) else ""
        )
        return False, f"[{label}] TIMEOUT apres {timeout_sec}s (verifier boucle/socket ouvert).\n{partial[-1500:]}".strip()


def has_node_deps(workdir: Path, pkg_dir: Path) -> bool:
    return (pkg_dir / "node_modules").exists() or (workdir / "node_modules").exists()


def wait_http_ok(url: str, timeout_sec: float = 12.0) -> bool:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        try:
            with urlopen_no_proxy(url, timeout=1.5) as resp:
                if resp.status < 500:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def spawn_ephemeral_services(
    workdir: Path,
    env: dict[str, str],
    log_dir: Path,
) -> tuple[list[subprocess.Popen[str]], list[Path], list[IO[str]]]:
    """Demarre mock/backend/harvester en capturant leurs stack traces runtime dans logs/."""
    procs: list[subprocess.Popen[str]] = []
    log_paths: list[Path] = []
    handles: list[IO[str]] = []
    log_dir.mkdir(parents=True, exist_ok=True)

    def _launch(name: str, cmd: list[str], cwd: Path, health_url: str, wait_s: float) -> None:
        lp = log_dir / f"ephemeral_{name}.log"
        fh = lp.open("w", encoding="utf-8")
        handles.append(fh)
        log_paths.append(lp)
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT, text=True)
        procs.append(proc)
        wait_http_ok(health_url, wait_s)

    mock_server = workdir / "tests" / "mocks" / "external_api_server.mjs"
    if mock_server.exists() and shutil.which("node"):
        _launch("mock", ["node", str(mock_server)], workdir, "http://127.0.0.1:3999/health", 5.0)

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
            proc.terminate()
    for proc in reversed(procs):
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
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


def prepare_isolated_worker_env(
    base_env: dict[str, str],
    worker_name: str,
    worker_idx: int,
) -> dict[str, str]:
    """Isole Redis DB et base PostgreSQL par worker pour execution parallele sans collision."""
    env = dict(base_env)
    redis_url = env.get("REDIS_URL", "redis://127.0.0.1:6379")
    r_parsed = urllib.parse.urlparse(redis_url)
    if r_parsed.scheme:
        env["REDIS_URL"] = urllib.parse.urlunparse(r_parsed._replace(path=f"/{(worker_idx % 14) + 1}"))

    safe_name = re.sub(r"[^a-z0-9_]", "_", worker_name.lower())
    db_name = f"factory_wt_{safe_name}"
    if shutil.which("psql") and shutil.which("pg_isready"):
        pg = subprocess.run(["pg_isready", "-h", "127.0.0.1", "-p", env.get("DB_PORT", "5432")], capture_output=True)
        if pg.returncode == 0:
            base_db = env.get("POSTGRES_DB", "universal_db")
            pg_user = env.get("POSTGRES_USER", "postgres")
            subprocess.run(
                ["su", "-", pg_user, "-c", f"psql -c 'DROP DATABASE IF EXISTS {db_name};'"],
                capture_output=True,
            )
            created = subprocess.run(
                ["su", "-", pg_user, "-c", f"psql -c 'CREATE DATABASE {db_name} TEMPLATE {base_db};'"],
                capture_output=True,
            )
            if created.returncode == 0 and "DATABASE_URL" in env:
                env["POSTGRES_DB"] = db_name
                env["DATABASE_URL"] = _replace_db_in_url(env["DATABASE_URL"], db_name)
    return env


def run_scoped_checks(
    workdir: Path,
    workspaces: tuple[str, ...],
    env: dict[str, str],
    cmd_timeout: int = 90,
) -> tuple[bool, str]:
    """Validation rapide ciblee par workspace (tsc + tests du scope, sans build Expo complet)."""
    outputs: list[str] = []
    ok = True
    for ws in workspaces:
        ws_dir = workdir / ws
        if (ws_dir / "tsconfig.json").exists() and has_node_deps(workdir, ws_dir):
            tc_ok, tc_out = run_cmd(["npx", "tsc", "--noEmit"], ws_dir, env, cmd_timeout, f"tsc:{ws}")
            if tc_out:
                outputs.append(tc_out)
            if not tc_ok:
                ok = False

    unit_dir = workdir / "tests" / "unit"
    if unit_dir.exists():
        ts_tests = sorted(
            p
            for p in list(unit_dir.rglob("*.test.ts")) + list(unit_dir.rglob("*.test.mts"))
            if any(ws in str(p) for ws in workspaces) or "monorepo" in p.name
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


def check_policy_guard(rel_path: str, content: str) -> tuple[bool, str]:
    """Garde-fou temps reel (type Goose) bloquant secrets, HTTP synchrone backend/ et pieges Bash."""
    if SECRET_TOKEN_RE.search(content):
        return False, f"PolicyGuard : secret ou cle privee detectee dans {rel_path}"
    norm = rel_path.replace("\\", "/")
    if norm.startswith("backend/src/routes/") and SYNC_HTTP_RE.search(content):
        return False, f"PolicyGuard : appel HTTP externe synchrone interdit dans {rel_path} (pousser en BullMQ 202)"
    if norm.endswith(".sh") and DANGEROUS_SH_RE.search(content):
        return False, f"PolicyGuard : construction shell dangereuse ou interdite (`| head` / `rm -rf /`) dans {rel_path}"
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
            return True, f"stalled_oscillation (ping-pong sur etats deja vus)", ""

        hint = ""
        if self.error_streak == self.limit - 1 or self.oscillation_hits >= 1:
            hint = "STUCK_WARNING: les tentatives precedentes repetent la meme erreur/etat ; change d'approche."
        return False, "", hint
