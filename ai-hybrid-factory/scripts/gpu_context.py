#!/usr/bin/env python3
"""Gestion chirurgicale du contexte, KV-cache prefixe, inspection a la demande et auto-detection LLM."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from env_loader import resolve_doc_file  # noqa: E402
from repo_map import build_repo_map, resolve_related_files  # noqa: E402

_MEMORY_LOCK = threading.Lock()

PROXY_ENV_VARS = ("http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")

API_CHEATSHEETS = """=== API_CHEATSHEETS (Context7 Local) ===
- Hono ^4.13: `new Hono()`, `c.req.query()`, `c.req.param()`, `c.req.json()`, `c.json(data, 202)` (jamais d'HTTP externe synchrone).
- Zod ^4.6: `z.object({...})`, `Schema.parse(raw)` -> ZodError interceptee par `registerErrorHandlers`.
- Drizzle ^0.45: `getDb().insert(tbl).values({...}).onConflictDoUpdate({ target, set })`, PostGIS `ST_SetSRID(ST_MakePoint(lng, lat), 4326)`.
- BullMQ ^5.81: `queue.add(name, data, { jobId })` / `queue.addBulk(...)`; `BaseAdapter` supporte `execute()` et `executeBatch?()`.
- Frontend Expo ~57: fichiers <= 100 lignes, `Theme` (`src/constants/theme.ts`), `agentProps(action, context, busy)` + `emitAgentEvent(action, status, context, msg)`.
"""

SHARED_SYSTEM_PREFIX = (
    "Tu es un ingenieur logiciel senior et architecte UX/UI sur GPU dedie (ex. RTX 5090 / 3090). "
    "Respecte strictement 01_WHITE_PAPER.md, 03_CULTURE_COPIER_ET_FAIRE_MIEUX.md, 04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md, "
    "05_ARCHITECTURE.md, docs/openapi.json et backend/src/db/schema.ts. "
    "Doctrine Anti-Akira ('Faire Mieux'): meme si tu integres de nombreuses fonctionnalites ou des modes opposes issus de concurrents, "
    "ne cree JAMAIS de boule hétérogene ni de menus/boutons redondants : unifie via point d'entree unique + boutons segmentes + divulgation "
    "progressive en 3 strates (Essentiel / Personnalisation / Expert), groupement fractal <= 3-5 controles par carte, navigation chronologique "
    "<= 5 entrees (icone+libelle), labels permanents (jamais placeholder seul), boutons Verbe+Objet sans jargon, 5 etats UI (vide, chargement, "
    "partiel, ideal, erreur recuperable), cibles >= 44x44px, contrastes WCAG AA, auto-sauvegarde & Annuler, A >= 5 et zero bloat. "
    "Travaille uniquement dans ton scope autorise, JAMAIS dans src/ ni harvester/shared-db/. "
    "Phase 1 (Deduction): analyse la cause racine dans `diagnosis`. "
    "Phase 2 (Action): reponds UNIQUEMENT en JSON valide de la forme: "
    '{"diagnosis": "...", "summary": "...", "done": false, '
    '"read_files": [{"path": "...", "start": 1, "end": 120}], "grep": "", '
    '"edits": [{"path": "...", "search": "...", "replace": "..."}], '
    '"files": [{"path": "...", "content": "..."}], "delete": []}. '
    "Si un fichier utile manque (OMITTED_FOR_BUDGET ou TRONQUE), remplis d'abord `read_files`/`grep` sans edits. "
    "IMPÉRATIF DE PRODUCTION : au maximum 2 tours d'inspection (read_files/grep) par worker. "
    "Dès le 2e tour, tu DOIS inclure au moins une édition réelle (`edits` ou `files`) non vide ; "
    "un plan sans édition après inspection est invalide. Si l'objectif est vaste, commence par la plus "
    "petite brique concrète (1 fichier ou 1 test), puis itère. "
    "Prefere 'edits' (remplacement exact, `search` d'au moins 40 caractères copié du contexte) et des fichiers applicatifs <= 100 lignes."
)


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
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        parsed = json.loads(cleaned[start : end + 1])
        if isinstance(parsed, dict):
            return parsed
    raise ValueError("La reponse JSON doit etre un objet")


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
    max_retries: int = 2,
    max_tokens: int = 4096,
) -> dict[str, Any] | None:
    """Interroge Ollama (/api/chat) ou vLLM/OpenAI (/v1/chat/completions) avec retries et suivi tokens."""
    base = api_url.rstrip("/")

    def _send(use_style: str, use_model: str) -> dict[str, Any]:
        if use_style == "openai":
            endpoint = base if base.endswith("/chat/completions") else f"{base}/v1/chat/completions"
            payload: dict[str, Any] = {
                "model": use_model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "response_format": {"type": "json_object"},
                "messages": messages,
            }
        else:
            endpoint = f"{base}/api/chat"
            payload = {
                "model": use_model,
                "stream": False,
                "format": "json",
                "options": {"temperature": temperature, "num_ctx": num_ctx, "num_predict": max_tokens},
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

    for attempt in range(max_retries + 1):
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
            if code in {429, 502, 503, 504} and attempt < max_retries:
                time.sleep(0.4 * (2**attempt))
                continue
            return None
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt < max_retries:
                time.sleep(0.4 * (2**attempt))
                continue
            return None
        except (KeyError, IndexError, json.JSONDecodeError, ValueError):
            return None
    return None


def load_gpu_memory(workdir: Path) -> dict[str, Any]:
    mem_path = workdir / "logs" / "gpu_memory.json"
    default: dict[str, Any] = {
        "completed_sprints": [],
        "condensed_history": "",
        "failed_attempts": [],
        "notes": [],
        "kv_prefix_hash": "",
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
    kv_prefix_hash: str | None = None,
) -> None:
    """Enregistre la memoire inter-sprints avec condensation auto (OpenHands Condenser) et suivi tokens."""
    with _MEMORY_LOCK:
        mem = load_gpu_memory(workdir)
        keep_sprints = max(1, int(os.environ.get("GPU_CONDENSER_KEEP_SPRINTS", "6")))
        if sprint_summary:
            mem["completed_sprints"].append(
                {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "summary": sprint_summary[:240]}
            )
            if len(mem["completed_sprints"]) > keep_sprints:
                evicted = mem["completed_sprints"][:-keep_sprints]
                mem["completed_sprints"] = mem["completed_sprints"][-keep_sprints:]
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
        if kv_prefix_hash:
            mem["kv_prefix_hash"] = kv_prefix_hash[:16]
        if token_delta:
            tu = mem.setdefault("token_usage", {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})
            tu["calls"] = int(tu.get("calls", 0)) + 1
            tu["prompt_tokens"] = int(tu.get("prompt_tokens", 0)) + max(0, int(token_delta[0]))
            tu["completion_tokens"] = int(tu.get("completion_tokens", 0)) + max(0, int(token_delta[1]))
        mem_path = workdir / "logs" / "gpu_memory.json"
        mem_path.parent.mkdir(parents=True, exist_ok=True)
        mem_path.write_text(json.dumps(mem, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _extract_error_paths(workdir: Path, text: str) -> list[Path]:
    hits: list[Path] = []
    root = workdir.resolve()
    for match in re.findall(r"([A-Za-z0-9_./-]+\.(?:ts|tsx|py|mjs|sh|sql|json))", text or ""):
        cand = (workdir / match).resolve()
        try:
            cand.relative_to(root)
        except ValueError:
            continue
        if cand.exists() and cand.is_file() and cand not in hits:
            hits.append(cand)
    return hits


def _resolve_factory_doc(workdir: Path, filename: str) -> Path:
    docs_env = os.environ.get("FACTORY_DOCS_DIR", "").strip()
    if docs_env:
        cand = resolve_doc_file(Path(docs_env), filename)
        if cand.exists() and cand.is_file():
            return cand
    return resolve_doc_file(workdir / "docs", filename)


def build_shared_prefix(workdir: Path, max_chars: int = 16000) -> str:
    """Prefixe commun deterministe et immuable (optimise pour le KV-cache prefixe entre workers)."""
    culture_doc = _resolve_factory_doc(workdir, "CULTURE_COPIER_ET_FAIRE_MIEUX.md")
    if not culture_doc.exists():
        alt_culture = workdir.parent / "culture_et_protocole_copier_et_faire_mieux.md"
        if alt_culture.exists():
            culture_doc = alt_culture

    white_paper = _resolve_factory_doc(workdir, "WHITE_PAPER.md")
    ux_guide = _resolve_factory_doc(workdir, "GUIDE_UX_UI_TDAH_ZERO_FRICTION.md")
    arch_doc = _resolve_factory_doc(workdir, "ARCHITECTURE.md")
    fixed_paths: list[tuple[Path, int]] = [
        (white_paper, 2400),
        (culture_doc, 2600),
        (ux_guide, 2600),
        (arch_doc, 2400),
        (workdir / "docs" / "openapi.json", 2600),
        (workdir / "backend" / "src" / "db" / "schema.ts", 2200),
    ]
    if (workdir / "docs" / "00_sommaire.md").exists() or not white_paper.exists():
        fixed_paths.extend(
            [
                (workdir / "docs" / "00_sommaire.md", 2200),
                (workdir / "docs" / "02_regles_ia_pieges.md", 2000),
                (workdir / "docs" / "13_plan_audit_phases.md", 1600),
                (workdir / "docs" / "14_ux_tdah_zero_friction.md", 1800),
            ]
        )
    parts = [API_CHEATSHEETS]
    subject = os.environ.get("PROJECT_SUBJECT", "").strip()
    if subject:
        parts.append(f"=== PROJECT_SUBJECT ===\n{subject[:400]}\n")
    used = sum(len(p) for p in parts)
    for path, cap in fixed_paths:
        if not path.exists() or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")[:cap]
        try:
            label = str(path.relative_to(workdir))
        except ValueError:
            label = path.name
        block = f"=== CONTRACT: {label} ===\n{text}\n"
        if used + len(block) > max_chars:
            continue
        parts.append(block)
        used += len(block)
    return "\n".join(parts)


def compute_prefix_hash(prefix: str) -> str:
    return hashlib.sha256(prefix.encode("utf-8")).hexdigest()[:16]


def inspect_requested_context(
    workdir: Path,
    plan: dict[str, Any],
    allowed_dirs: tuple[str, ...] | None = None,
    max_chars: int = 6000,
) -> str:
    """Execute une lecture ciblee `read_files` ou `grep` demandee par l'agent avant d'editer."""
    root = workdir.resolve()
    read_reqs = plan.get("read_files") or []
    grep_term = str(plan.get("grep", "")).strip()
    if not read_reqs and not grep_term:
        return ""

    out_chunks: list[str] = ["=== INSPECTION_RESULTS ==="]
    used = len(out_chunks[0]) + 1

    if isinstance(read_reqs, list):
        for req in read_reqs[:4]:
            if isinstance(req, dict):
                rel = str(req.get("path", "")).strip()
                start = max(1, int(req.get("start", 1) or 1))
                end = max(start, min(start + 150, int(req.get("end", start + 120) or (start + 120))))
            else:
                rel, start, end = str(req).strip(), 1, 120
            if not rel or rel.startswith("/") or ".." in Path(rel).parts or Path(rel).name == ".env":
                continue
            target = (workdir / rel).resolve()
            try:
                target.relative_to(root)
            except ValueError:
                continue
            if not target.exists() or not target.is_file():
                continue
            lines = target.read_text(encoding="utf-8", errors="ignore").splitlines()
            snippet = "\n".join(f"{idx}: {lines[idx - 1]}" for idx in range(start, min(len(lines), end) + 1))
            block = f"--- READ {rel} (L{start}-L{min(len(lines), end)}) ---\n{snippet}"
            if used + len(block) <= max_chars:
                out_chunks.append(block)
                used += len(block)

    if grep_term and len(grep_term) >= 2:
        search_dirs = allowed_dirs or ("backend", "harvester", "frontend", "scripts", "tests")
        hits: list[str] = []
        for sub in search_dirs:
            base = workdir / sub
            if not base.exists():
                continue
            for p in sorted(base.rglob("*")):
                if p.is_symlink() or not p.is_file() or any(part in {"node_modules", "dist", ".git", ".expo"} for part in p.parts):
                    continue
                if p.suffix.lower() not in {".ts", ".tsx", ".py", ".mjs", ".js", ".sh", ".sql", ".json"}:
                    continue
                for idx, ln in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
                    if grep_term in ln:
                        hits.append(f"{p.relative_to(workdir)}:{idx}: {ln.strip()[:140]}")
                        if len(hits) >= 25:
                            break
                if len(hits) >= 25:
                    break
        if hits:
            block = f"--- GREP '{grep_term}' ---\n" + "\n".join(hits)
            if used + len(block) <= max_chars:
                out_chunks.append(block)

    return "\n".join(out_chunks) if len(out_chunks) > 1 else ""


def collect_scoped_context(
    workdir: Path,
    allowed_dirs: tuple[str, ...],
    last_error: str = "",
    max_chars: int = 48000,
    ignore_dirs: set[str] | None = None,
) -> tuple[str, list[str]]:
    """Assemble un contexte KV-cache-first ordonne par pertinence (erreurs + graphe d'imports + scope)."""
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

    prefix_cap = min(int(os.environ.get("GPU_PREFIX_MAX_CHARS", "16000")), max_chars // 2)
    prefix = build_shared_prefix(workdir, max_chars=prefix_cap)
    repo_map_txt = build_repo_map(workdir, allowed_dirs, ignore_dirs=ignored, max_chars=min(4500, max_chars // 8))
    mem = load_gpu_memory(workdir)
    mem_block = "=== GPU_MEMORY ===\n" + json.dumps(mem, ensure_ascii=False)[:3000] + "\n"
    header = "=== REPO_FILES ===\n" + ("\n".join(inventory) if inventory else "(vide)") + "\n"

    sprint_path = _resolve_factory_doc(workdir, "NEXT_SPRINT.md")
    sprint_txt = sprint_path.read_text(encoding="utf-8", errors="ignore") if sprint_path.exists() else ""
    error_seeds = _extract_error_paths(workdir, last_error)
    sprint_seeds = _extract_error_paths(workdir, sprint_txt)
    related = resolve_related_files(workdir, [*error_seeds, *sprint_seeds], ("tests/unit", *allowed_dirs), ignore_dirs=ignored)

    priority_files = [
        sprint_path,
        _resolve_factory_doc(workdir, "VISUAL_DEFECTS_REPORT.md"),
        *error_seeds,
        *related,
        *sprint_seeds,
        *(workdir / d / "README.md" for d in allowed_dirs),
        workdir / "fixtures" / "example" / "sample_response.json",
    ]

    seen: set[Path] = set()
    ordered: list[Path] = []
    for p in [*priority_files, *scope_files]:
        rp = p.resolve()
        if rp not in seen and rp.exists() and rp.is_file():
            seen.add(rp)
            ordered.append(p)

    # Prefix immuable en tete pour maximiser le KV-cache hit rate (vLLM / Ollama NUM_PARALLEL)
    chunks = [prefix, repo_map_txt, mem_block, header]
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
            excerpt += f"\n# ... [TRONQUE: {len(text)} chars ; utiliser 'read_files' ou 'edits' cible]"
        block = f"=== FILE: {rel} ===\n{excerpt}\n"
        if used + len(block) > max_chars:
            skipped.append(rel)
            continue
        chunks.append(block)
        used += len(block)

    if skipped:
        chunks.append(f"=== OMITTED_FOR_BUDGET ===\n{', '.join(skipped)}\n")
    return "\n".join(chunks), skipped
