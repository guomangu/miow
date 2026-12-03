#!/usr/bin/env python3
"""Gestion chirurgicale du contexte, auto-detection LLM (Ollama/vLLM), memoires et sans proxy loopback."""

from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from repo_map import build_repo_map

_MEMORY_LOCK = threading.Lock()

PROXY_ENV_VARS = ("http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")

API_CHEATSHEETS = """=== API_CHEATSHEETS (Context7 Local) ===
- Hono ^4.13: `new Hono()`, `c.req.query()`, `c.req.param()`, `c.req.json()`, `c.json(data, 202)` (jamais d'HTTP externe synchrone).
- Zod ^4.6: `z.object({...})`, `Schema.parse(raw)` -> ZodError interceptee par `registerErrorHandlers`.
- Drizzle ^0.45: `getDb().insert(tbl).values({...}).onConflictDoUpdate({ target, set })`, PostGIS `ST_SetSRID(ST_MakePoint(lng, lat), 4326)`.
- BullMQ ^5.81: `queue.add(name, data, { jobId })` / `queue.addBulk(...)`; `BaseAdapter` supporte `execute()` et `executeBatch?()`.
- Frontend Expo ~57: fichiers <= 100 lignes, `Theme` (`src/constants/theme.ts`), `agentProps(action, context, busy)` + `emitAgentEvent(action, status, context, msg)`.
"""


def strip_loopback_proxies() -> None:
    """Supprime les variables proxy systeme pour eviter les plantages sur 127.0.0.1/localhost."""
    for var in PROXY_ENV_VARS:
        os.environ.pop(var, None)


def is_loopback_url(url: str) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host in {"127.0.0.1", "localhost", "::1"}


def urlopen_no_proxy(req: urllib.request.Request | str, timeout: float = 10.0):
    """Execute une requete HTTP sans passer par un proxy systeme pour les endpoints locaux."""
    url = req.full_url if isinstance(req, urllib.request.Request) else req
    if is_loopback_url(url):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return opener.open(req, timeout=timeout)
    return urllib.request.urlopen(req, timeout=timeout)


def extract_json_payload(raw_text: str) -> dict[str, Any]:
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


def _probe_models(url: str, timeout: float = 2.0) -> list[str]:
    try:
        with urlopen_no_proxy(url, timeout=timeout) as resp:
            if resp.status >= 400:
                return []
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return []
    if isinstance(data, dict) and isinstance(data.get("models"), list):
        return [str(m.get("name") or m.get("model") or "") for m in data["models"] if m]
    if isinstance(data, dict) and isinstance(data.get("data"), list):
        return [str(m.get("id") or "") for m in data["data"] if m]
    return []


def resolve_llm_endpoint(
    api_url: str,
    configured_model: str,
    style: str = "auto",
    fallbacks_csv: str = "",
) -> tuple[str, str]:
    """Detecte automatiquement le style d'API (ollama/openai) et le modele disponible."""
    base = api_url.rstrip("/")
    req_style = style.strip().lower() or "auto"
    fallbacks = [m.strip() for m in fallbacks_csv.split(",") if m.strip()]

    ollama_models = _probe_models(f"{base}/api/tags") if req_style in {"auto", "ollama"} else []
    openai_models = _probe_models(f"{base}/v1/models") if req_style in {"auto", "openai"} and not ollama_models else []

    if req_style == "auto":
        resolved_style = "openai" if (openai_models and not ollama_models) else "ollama"
    else:
        resolved_style = req_style

    available = [m for m in (ollama_models or openai_models) if m]
    if not available:
        return resolved_style, configured_model

    for candidate in [configured_model, *fallbacks]:
        if not candidate:
            continue
        if candidate in available:
            return resolved_style, candidate
        if ":" not in candidate and f"{candidate}:latest" in available:
            return resolved_style, f"{candidate}:latest"
        prefix_hit = next((m for m in available if m.startswith(candidate)), None)
        if prefix_hit:
            return resolved_style, prefix_hit

    return resolved_style, available[0]


def chat_completion(
    api_url: str,
    model: str,
    messages: list[dict[str, str]],
    temperature: float = 0.1,
    num_ctx: int = 16384,
    timeout_sec: int = 180,
    style: str = "ollama",
    fallbacks_csv: str = "",
    usage_workdir: Path | None = None,
) -> dict[str, Any] | None:
    """Interroge Ollama (/api/chat) ou vLLM/OpenAI (/v1/chat/completions) avec bascule auto et suivi tokens."""
    base = api_url.rstrip("/")

    def _send(use_style: str, use_model: str) -> dict[str, Any]:
        if use_style == "openai":
            endpoint = base if base.endswith("/chat/completions") else f"{base}/v1/chat/completions"
            payload: dict[str, Any] = {
                "model": use_model,
                "temperature": temperature,
                "response_format": {"type": "json_object"},
                "messages": messages,
            }
        else:
            endpoint = f"{base}/api/chat"
            payload = {
                "model": use_model,
                "stream": False,
                "format": "json",
                "options": {"temperature": temperature, "num_ctx": num_ctx},
                "messages": messages,
            }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen_no_proxy(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if usage_workdir is not None:
            usage = data.get("usage") if use_style == "openai" else {}
            p_tok = int((usage or {}).get("prompt_tokens") or data.get("prompt_eval_count") or 0)
            c_tok = int((usage or {}).get("completion_tokens") or data.get("eval_count") or 0)
            if p_tok or c_tok:
                record_gpu_memory(usage_workdir, token_delta=(p_tok, c_tok))
        content = data["choices"][0]["message"]["content"] if use_style == "openai" else data.get("message", {}).get("content", "")
        return extract_json_payload(content)

    try:
        return _send(style, model)
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.close()
        if code in {400, 404}:
            fb_style, fb_model = resolve_llm_endpoint(base, model, style="auto", fallbacks_csv=fallbacks_csv)
            if (fb_style, fb_model) != (style, model):
                try:
                    return _send(fb_style, fb_model)
                except Exception:
                    return None
        return None
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError, ValueError, OSError):
        return None


def load_gpu_memory(workdir: Path) -> dict[str, Any]:
    mem_path = workdir / "logs" / "gpu_memory.json"
    default: dict[str, Any] = {
        "completed_sprints": [],
        "condensed_history": "",
        "failed_attempts": [],
        "notes": [],
        "token_usage": {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0},
    }
    if not mem_path.exists():
        return default
    try:
        loaded = json.loads(mem_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            return {**default, **loaded}
    except Exception:
        pass
    return default


def record_gpu_memory(
    workdir: Path,
    sprint_summary: str | None = None,
    failed_attempt: str | None = None,
    note: str | None = None,
    token_delta: tuple[int, int] | None = None,
) -> None:
    """Enregistre la memoire inter-sprints avec condensation auto (OpenHands Condenser) et suivi tokens."""
    with _MEMORY_LOCK:
        mem = load_gpu_memory(workdir)
        if sprint_summary:
            mem["completed_sprints"].append(
                {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "summary": sprint_summary[:240]}
            )
            if len(mem["completed_sprints"]) > 6:
                evicted = mem["completed_sprints"][:-6]
                mem["completed_sprints"] = mem["completed_sprints"][-6:]
                old_summaries = [e.get("summary", "") for e in evicted if e.get("summary")]
                prefix = (mem.get("condensed_history") or "").strip()
                merged = " | ".join(filter(None, [prefix, *old_summaries]))
                mem["condensed_history"] = merged[-1600:]
        if failed_attempt:
            mem["failed_attempts"].append(
                {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "detail": failed_attempt[:320]}
            )
            mem["failed_attempts"] = mem["failed_attempts"][-10:]
        if note and note not in mem["notes"]:
            mem["notes"].append(note[:240])
            mem["notes"] = mem["notes"][-15:]
        if token_delta:
            tu = mem.setdefault("token_usage", {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})
            tu["calls"] = int(tu.get("calls", 0)) + 1
            tu["prompt_tokens"] = int(tu.get("prompt_tokens", 0)) + max(0, int(token_delta[0]))
            tu["completion_tokens"] = int(tu.get("completion_tokens", 0)) + max(0, int(token_delta[1]))
        mem_path = workdir / "logs" / "gpu_memory.json"
        mem_path.parent.mkdir(parents=True, exist_ok=True)
        mem_path.write_text(json.dumps(mem, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _extract_error_paths(workdir: Path, last_error: str) -> list[Path]:
    hits: list[Path] = []
    for match in re.findall(r"([A-Za-z0-9_./-]+\.(?:ts|tsx|py|mjs|sh|sql|json))", last_error or ""):
        cand = (workdir / match).resolve()
        try:
            cand.relative_to(workdir.resolve())
        except ValueError:
            continue
        if cand.exists() and cand.is_file() and cand not in hits:
            hits.append(cand)
    return hits


def build_shared_prefix(workdir: Path, max_chars: int = 16000) -> str:
    """Prefixe commun deterministe (optimise pour le KV-cache prefixe entre workers)."""
    fixed_paths = [
        workdir / "docs" / "WHITE_PAPER.md",
        workdir / "docs" / "ARCHITECTURE.md",
        workdir / "docs" / "openapi.json",
        workdir / "backend" / "src" / "db" / "schema.ts",
    ]
    parts = [API_CHEATSHEETS]
    used = len(API_CHEATSHEETS)
    for path in fixed_paths:
        if not path.exists() or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")[:5000]
        block = f"=== CONTRACT: {path.relative_to(workdir)} ===\n{text}\n"
        if used + len(block) > max_chars:
            continue
        parts.append(block)
        used += len(block)
    return "\n".join(parts)


def collect_scoped_context(
    workdir: Path,
    allowed_dirs: tuple[str, ...],
    last_error: str = "",
    max_chars: int = 48000,
    ignore_dirs: set[str] | None = None,
) -> tuple[str, list[str]]:
    """Assemble un contexte borne par pertinence (contrats + erreurs + scope + memoire)."""
    ignored = ignore_dirs or {".git", "node_modules", "dist", ".expo", "__pycache__", ".pytest_cache", "data", "logs", ".logs"}
    inventory: list[str] = []
    scope_files: list[Path] = []

    for sub in ("tests/unit", *allowed_dirs):
        base = workdir / sub
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_symlink() or not p.is_file():
                continue
            if any(part in ignored for part in p.parts) or p.name == ".gitkeep":
                continue
            inventory.append(str(p.relative_to(workdir)))
            scope_files.append(p)

    prefix = build_shared_prefix(workdir, max_chars=min(16000, max_chars // 2))
    repo_map_txt = build_repo_map(workdir, allowed_dirs, ignore_dirs=ignored, max_chars=min(4500, max_chars // 8))
    mem = load_gpu_memory(workdir)
    mem_block = "=== GPU_MEMORY ===\n" + json.dumps(mem, ensure_ascii=False)[:3000] + "\n"
    header = "=== REPO_FILES ===\n" + ("\n".join(inventory) if inventory else "(vide)") + "\n"

    priority_files = [
        workdir / "docs" / "NEXT_SPRINT.md",
        workdir / "docs" / "VISUAL_DEFECTS_REPORT.md",
        *(workdir / d / "README.md" for d in allowed_dirs),
        *_extract_error_paths(workdir, last_error),
        workdir / "fixtures" / "example" / "sample_response.json",
    ]

    seen: set[Path] = set()
    ordered: list[Path] = []
    for p in [*priority_files, *scope_files]:
        rp = p.resolve()
        if rp not in seen and rp.exists() and rp.is_file():
            seen.add(rp)
            ordered.append(p)

    chunks = [prefix, repo_map_txt, header, mem_block]
    used = sum(len(c) for c in chunks)
    skipped: list[str] = []
    for path in ordered:
        try:
            rel = str(path.resolve().relative_to(workdir.resolve()))
            text = path.read_text(encoding="utf-8")
        except Exception:
            continue
        excerpt = text[:8000]
        if len(text) > 8000:
            excerpt += f"\n# ... [TRONQUE: {len(text)} chars ; utiliser 'edits' cible]"
        block = f"=== FILE: {rel} ===\n{excerpt}\n"
        if used + len(block) > max_chars:
            skipped.append(rel)
            continue
        chunks.append(block)
        used += len(block)

    if skipped:
        chunks.append(f"=== OMITTED_FOR_BUDGET ===\n{', '.join(skipped)}\n")
    return "\n".join(chunks), skipped
