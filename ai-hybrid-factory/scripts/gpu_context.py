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

# Schema contractuel P0-1 : le modele ne peut produire que des editions completes
# (Full-File Rewrite) ou des suppressions explicites. `minItems: 1` empeche les
# reponses vides (`changed=0`) en phase d'edition.
WORKER_PLAN_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["summary", "edits", "deletes"],
    "properties": {
        "summary": {"type": "string", "minLength": 5},
        "edits": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["path", "mode", "content"],
                "properties": {
                    "path": {"type": "string", "minLength": 1},
                    "mode": {"type": "string", "enum": ["replace_file", "create_file"]},
                    "content": {"type": "string", "minLength": 1},
                },
            },
        },
        "deletes": {"type": "array", "items": {"type": "string"}},
    },
}

# Schema transmis au moteur d'inference : il ajoute les champs d'inspection
# (read_files/grep) et les variantes Search/Replace historiques, tout en gardant
# `additionalProperties: false` pour interdire les cles hallucinees.
WORKER_ENGINE_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["summary"],
    "properties": {
        "diagnosis": {"type": "string"},
        "summary": {"type": "string", "minLength": 1},
        "done": {"type": "boolean"},
        "read_files": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["path"],
                "properties": {
                    "path": {"type": "string", "minLength": 1},
                    "start": {"type": "integer", "minimum": 1},
                    "end": {"type": "integer", "minimum": 1},
                },
            },
        },
        "grep": {"type": "string"},
        "edits": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["path"],
                "properties": {
                    "path": {"type": "string", "minLength": 1},
                    "mode": {"type": "string", "enum": ["replace_file", "create_file"]},
                    "content": {"type": "string"},
                    "search": {"type": "string"},
                    "replace": {"type": "string"},
                    "allow_shrink": {"type": "boolean"},
                },
            },
        },
        "deletes": {"type": "array", "items": {"type": "string"}},
        "files": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["path", "content"],
                "properties": {
                    "path": {"type": "string", "minLength": 1},
                    "content": {"type": "string"},
                    "allow_shrink": {"type": "boolean"},
                },
            },
        },
    },
}

_PLAN_ALLOWED_KEYS = {
    "diagnosis",
    "summary",
    "done",
    "read_files",
    "grep",
    "edits",
    "deletes",
    "delete",  # alias historique fusionne dans deletes par normalize_plan
    "files",  # alias historique normalise par apply_plan_with_rollback
}
_EDIT_ALLOWED_KEYS = {"path", "mode", "content", "search", "replace", "allow_shrink"}
_FILE_ALLOWED_KEYS = {"path", "content", "allow_shrink"}

API_CHEATSHEETS = """=== API_CHEATSHEETS (Context7 Local) ===
- Hono ^4.13: `new Hono()`, `c.req.query()`, `c.req.param()`, `c.req.json()`, `c.json(data, 202)` (jamais d'HTTP externe synchrone).
- Zod ^4.6: `z.object({...})`, `Schema.parse(raw)` -> ZodError interceptee par `registerErrorHandlers`.
- Drizzle ^0.45: `getDb().insert(tbl).values({...}).onConflictDoUpdate({ target, set })`, PostGIS `ST_SetSRID(ST_MakePoint(lng, lat), 4326)`.
- BullMQ ^5.81: `queue.add(name, data, { jobId })` / `queue.addBulk(...)`; `BaseAdapter` supporte `execute()` et `executeBatch?()`.
- Tests Node (`backend/tests/`, `harvester/tests/`): `import { describe, it } from 'node:test'` + `import assert from 'node:assert/strict'` (JAMAIS `vitest`, reserve a `frontend/tests/`).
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
    "Phase 2 (Action): reponds UNIQUEMENT en JSON valide conforme au schema du moteur : "
    '{"diagnosis": "...", "summary": "...", "done": false, '
    '"read_files": [{"path": "...", "start": 1, "end": 120}], "grep": "", '
    '"edits": [{"path": "...", "search": "bloc exact existant", "replace": "..."}] ou '
    '[{"path": "...", "mode": "create_file", "content": "..."}], "deletes": []}. '
    "Fichier existant de plus de 20 lignes : utilise uniquement `edits[].search` + `edits[].replace`, "
    "avec un bloc source distinctif d'au moins 40 caracteres; le moteur peut normaliser les espaces/indentations "
    "si une seule occurrence correspond. N'ajoute pas `mode=search_replace` (absent du schema), "
    "et ne remplace pas le fichier entier. `create_file` est reserve a un nouveau chemin; "
    "une reecriture complete d'un fichier existant est reservee aux fichiers de 20 lignes ou moins. "
    "Si un fichier utile manque (OMITTED_FOR_BUDGET ou TRONQUE), remplis d'abord `read_files`/`grep` sans edits. "
    "IMPÉRATIF DE PRODUCTION : au maximum 2 tours d'inspection (read_files/grep) par worker. "
    "Dès le 2e tour, tu DOIS inclure au moins une édition réelle non vide ; "
    "un plan sans édition après inspection est invalide. Si l'objectif est vaste, commence par la plus "
    "petite brique concrète (1 fichier ou 1 test), puis itère. "
    "Tous les fichiers applicatifs restent <= 100 lignes (helpers/styles extraits). "
    "Maximum 2 fichiers modifies par reponse pour eviter toute troncature JSON ; "
    "ne reduis jamais un fichier existant de plus de 45% (garde anti-troncature) : utilise search/replace cible."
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


def validate_worker_plan(
    plan: Any,
    write_required: bool = True,
    allow_inspection: bool = True,
) -> tuple[bool, str]:
    """Valide strictement un plan (sous-ensemble JSON Schema, sans dependance externe).

    Retourne (ok, message). Le message est vide si le plan est conforme.
    """
    if not isinstance(plan, dict):
        return False, "le plan doit etre un objet JSON"
    unknown = sorted(set(plan) - _PLAN_ALLOWED_KEYS)
    if unknown:
        return False, f"cles inconnues: {', '.join(unknown)}"

    summary = plan.get("summary")
    edits = plan.get("edits", [])
    deletes = plan.get("deletes", plan.get("delete", []))
    files = plan.get("files", [])
    read_files = plan.get("read_files", [])
    grep_term = plan.get("grep", "")
    has_inspection = bool(read_files) or bool(str(grep_term or "").strip())

    if summary is None and not (allow_inspection and has_inspection):
        return False, "cle 'summary' manquante"
    if summary is not None and not isinstance(summary, str):
        return False, "'summary' doit etre une chaine"
    if isinstance(summary, str) and summary and len(summary.strip()) < 5 and write_required:
        return False, "'summary' doit contenir au moins 5 caracteres"

    if not isinstance(edits, list):
        return False, "'edits' doit etre un tableau (pas un objet)"
    for idx, item in enumerate(edits):
        if not isinstance(item, dict):
            return False, f"edits[{idx}] doit etre un objet"
        extra = sorted(set(item) - _EDIT_ALLOWED_KEYS)
        if extra:
            return False, f"edits[{idx}] cles inconnues: {', '.join(extra)}"
        path = item.get("path")
        if not isinstance(path, str) or not path.strip():
            return False, f"edits[{idx}] manque la cle 'path'"
        mode = item.get("mode")
        if mode is not None and mode not in {"replace_file", "create_file"}:
            return False, f"edits[{idx}] mode invalide: {mode!r}"
        content = item.get("content")
        search = item.get("search")
        replace = item.get("replace")
        if content is not None:
            if not isinstance(content, str) or not content.strip():
                return False, f"edits[{idx}] 'content' doit etre une chaine non vide"
        elif search is None or replace is None:
            return False, f"edits[{idx}] doit fournir 'content' ou ('search' + 'replace')"
        elif not isinstance(search, str) or not isinstance(replace, str):
            return False, f"edits[{idx}] 'search'/'replace' doivent etre des chaines"

    if not isinstance(deletes, list) or any(not isinstance(d, str) for d in deletes):
        return False, "'deletes' doit etre un tableau de chaines"

    if not isinstance(files, list):
        return False, "'files' doit etre un tableau"
    for idx, item in enumerate(files):
        if not isinstance(item, dict):
            return False, f"files[{idx}] doit etre un objet"
        extra = sorted(set(item) - _FILE_ALLOWED_KEYS)
        if extra:
            return False, f"files[{idx}] cles inconnues: {', '.join(extra)}"
        if not isinstance(item.get("path"), str) or not item.get("path", "").strip():
            return False, f"files[{idx}] manque la cle 'path'"
        if not isinstance(item.get("content"), str) or not item.get("content", "").strip():
            return False, f"files[{idx}] manque la cle 'content'"

    if read_files and not isinstance(read_files, list):
        return False, "'read_files' doit etre un tableau"

    has_write = bool(edits) or bool(files) or bool(deletes)
    if write_required and not has_write:
        if not (allow_inspection and has_inspection):
            return False, "plan sans edition: 'edits'/'files' doit contenir au moins une entree"
    return True, ""


def dump_bad_json(
    workdir: Path,
    raw_text: str,
    *,
    sprint_id: str = "sprint",
    worker_name: str = "worker",
    model: str = "",
    finish_reason: str = "",
    token_count: int = 0,
    validation_error: str = "",
) -> Path:
    """Ecrit la reponse brute complete dans logs/bad_json/ pour un diagnostic machine."""
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    safe_sprint = re.sub(r"[^A-Za-z0-9_.-]", "_", sprint_id or "sprint")
    safe_worker = re.sub(r"[^A-Za-z0-9_.-]", "_", worker_name or "worker")
    out_dir = workdir / "logs" / "bad_json"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{safe_sprint}_{safe_worker}_{stamp}.raw.txt"
    header = {
        "sprint": sprint_id,
        "worker": worker_name,
        "model": model,
        "finish_reason": finish_reason,
        "token_count": token_count,
        "validation_error": validation_error,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    path.write_text(
        "=== METADATA ===\n"
        + json.dumps(header, ensure_ascii=False, indent=2)
        + "\n=== RAW_RESPONSE ===\n"
        + (raw_text or "")
        + "\n",
        encoding="utf-8",
    )
    return path


def normalize_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Normalise les variantes JSON du modele (edit/edits, path/file, content/replace)."""
    if not isinstance(plan, dict):
        return plan
    edits = plan.get("edits")
    if edits is None:
        edits = plan.get("edit")
    if isinstance(edits, dict):
        single_keys = {"path", "file", "filename", "rel_path", "target", "content", "search", "replace"}
        if any(k in edits for k in single_keys):
            edits = [edits]
        else:
            edits = [{"path": str(path), **spec} for path, spec in edits.items() if isinstance(spec, dict)]
    if isinstance(edits, list):
        normalized: list[dict[str, Any]] = []
        for item in edits:
            if not isinstance(item, dict):
                continue
            item = dict(item)
            if not item.get("path"):
                for key in ("file", "filename", "rel_path", "target", "name"):
                    if item.get(key):
                        item["path"] = item[key]
                        break
            if not item.get("replace") and item.get("content"):
                item["replace"] = item["content"]
            if item.get("content") and not item.get("mode"):
                item["mode"] = "create_file" if item.get("search") == "" else "replace_file"
            item.setdefault("search", "")
            normalized.append(item)
        plan["edits"] = normalized
    files = plan.get("files")
    if files is None:
        files = plan.get("file")
    if isinstance(files, dict):
        if any(k in files for k in ("path", "file", "filename", "content")):
            files = [files]
        else:
            files = [{"path": str(path), **spec} for path, spec in files.items() if isinstance(spec, dict)]
    if isinstance(files, list):
        normalized_files: list[dict[str, Any]] = []
        for item in files:
            if not isinstance(item, dict):
                continue
            item = dict(item)
            if not item.get("path"):
                for key in ("file", "filename", "rel_path", "target", "name"):
                    if item.get(key):
                        item["path"] = item[key]
                        break
            normalized_files.append(item)
        plan["files"] = normalized_files
    if isinstance(plan.get("delete"), str):
        plan["delete"] = [plan["delete"]]
    if isinstance(plan.get("delete"), list):
        merged_deletes = list(plan.get("deletes") or []) + [str(x) for x in plan["delete"]]
        plan["deletes"] = merged_deletes
        plan.pop("delete", None)
    return plan


def extract_json_payload(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
        if isinstance(parsed, list):
            return {"edits": parsed}
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = cleaned[start : end + 1]
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
            if isinstance(parsed, list):
                return {"edits": parsed}
        except json.JSONDecodeError as exc:
            # Ollama peut produire l'echappement Python `\\'`, invalide en JSON.
            # Retire uniquement le dernier antislash des sequences impaires avant une apostrophe.
            repaired = re.sub(r"(?<!\\)((?:\\\\)*)\\'", lambda match: match.group(1) + "'", candidate)
            if repaired != candidate:
                try:
                    parsed = json.loads(repaired)
                    if isinstance(parsed, dict):
                        return parsed
                    if isinstance(parsed, list):
                        return {"edits": parsed}
                except json.JSONDecodeError as repaired_exc:
                    exc = repaired_exc
            print(
                f"[llm] JSON invalide (ligne {exc.lineno}, colonne {exc.colno}: {exc.msg})",
                flush=True,
            )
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


def _decorate_llm_messages(messages: list[dict[str, str]], full_rewrite_max_lines: int) -> list[dict[str, str]]:
    """Ajoute le contrat de sortie structuree en fin de prompt systeme (KV-cache preserve)."""
    if not messages:
        return messages
    contract = (
        "\n=== STRUCTURED_OUTPUT_CONTRACT ===\n"
        "Reponds uniquement avec un objet JSON conforme au schema fourni par le moteur.\n"
        f"Nouveau fichier : utilise `create_file` uniquement pour un chemin absent et reste sous {full_rewrite_max_lines} lignes.\n"
        "Fichiers existants de plus de 20 lignes : utilisez uniquement edits[].search et edits[].replace, "
        "avec un bloc source distinctif d'au moins 40 caracteres. Les espaces/indentations peuvent etre normalises "
        "par le moteur si une occurrence unique correspond; aucun mode=search_replace, replace_file ou files.\n"
        "`create_file` est reserve a un chemin absent; sur un fichier existant de 20 lignes ou moins, "
        "replace_file est possible en preservant son contenu utile. Respectez le schema JSON fourni.\n"
    )
    out = [dict(m) for m in messages]
    if out[0].get("role") == "system":
        out[0]["content"] = str(out[0].get("content", "")) + contract
    return out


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
    schema: dict[str, Any] | None = None,
    write_required: bool = False,
    allow_inspection: bool = True,
    validate_plan: bool = True,
    allow_empty_write: bool = False,
    worker_name: str = "worker",
    sprint_id: str = "sprint",
) -> dict[str, Any] | None:
    """Interroge Ollama ou vLLM/OpenAI avec Structured Outputs, validation et micro-retry."""
    base = api_url.rstrip("/")
    engine = os.environ.get("INFERENCE_ENGINE", "").strip().lower()
    if engine in {"vllm", "openai"}:
        style = "openai"
    elif engine == "ollama":
        style = "ollama"
    if schema is not None:
        active_schema = schema
    elif not validate_plan:
        active_schema = {}
    else:
        # Superset strict : Full-File Rewrite + Search/Replace cible, valide ensuite
        # par validate_worker_plan(write_required=...).
        active_schema = WORKER_ENGINE_JSON_SCHEMA
    full_rewrite_max_lines = int(os.environ.get("FULL_REWRITE_MAX_LINES", "150"))
    prepared_messages = (
        _decorate_llm_messages(messages, full_rewrite_max_lines) if validate_plan else messages
    )

    def _send(use_style: str, use_model: str, send_messages: list[dict[str, str]]) -> tuple[dict[str, Any], str, str, int]:
        if use_style == "openai":
            endpoint = base if base.endswith("/chat/completions") else f"{base}/v1/chat/completions"
            response_format: dict[str, Any] = (
                {
                    "type": "json_schema",
                    "json_schema": {"name": "worker_plan", "strict": True, "schema": active_schema},
                }
                if validate_plan
                else {"type": "json_object"}
            )
            payload: dict[str, Any] = {
                "model": use_model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "response_format": response_format,
                "messages": send_messages,
            }
        else:
            endpoint = f"{base}/api/chat"
            payload = {
                "model": use_model,
                "stream": False,
                "format": active_schema if validate_plan else "json",
                "options": {"temperature": temperature, "num_ctx": num_ctx, "num_predict": max_tokens},
                "messages": send_messages,
            }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        started = time.monotonic()
        with urlopen_no_proxy(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        latency_ms = int((time.monotonic() - started) * 1000)
        usage = data.get("usage") if use_style == "openai" else {}
        p_tok = int((usage or {}).get("prompt_tokens") or data.get("prompt_eval_count") or 0)
        c_tok = int((usage or {}).get("completion_tokens") or data.get("eval_count") or 0)
        if usage_workdir is not None and (p_tok or c_tok or latency_ms):
            record_gpu_memory(usage_workdir, token_delta=(p_tok, c_tok), latency_ms=latency_ms)
        if use_style == "openai":
            choice = (data.get("choices") or [{}])[0]
            content = (choice.get("message") or {}).get("content", "")
            finish = str(choice.get("finish_reason") or "")
        else:
            content = str(data.get("message", {}).get("content", ""))
            finish = str(data.get("done_reason") or "stop")
        return data, str(content), finish, p_tok + c_tok

    def _parse_and_validate(raw_content: str) -> tuple[dict[str, Any] | None, str, dict[str, Any] | None]:
        try:
            parsed = extract_json_payload(raw_content)
        except Exception as exc:
            return None, f"JSON invalide: {exc}", None
        if not validate_plan:
            return (parsed if isinstance(parsed, dict) else None), "", None
        plan = normalize_plan(parsed)
        ok, err = validate_worker_plan(plan, write_required=write_required, allow_inspection=allow_inspection)
        return (plan if ok else None), err, plan

    last_validation_error = ""
    repair_messages = prepared_messages
    repair_attempted = False
    for attempt in range(max_retries + 1):
        try:
            data, raw_content, finish_reason, token_count = _send(style, model, repair_messages)
            plan, validation_error, normalized_plan = _parse_and_validate(raw_content)
            if plan is not None:
                return plan
            if allow_empty_write and normalized_plan is not None and validation_error.startswith("plan sans edition"):
                return normalized_plan
            last_validation_error = validation_error or "plan non conforme"
            if usage_workdir is not None:
                dump_bad_json(
                    usage_workdir,
                    raw_content,
                    sprint_id=sprint_id,
                    worker_name=worker_name,
                    model=model,
                    finish_reason=finish_reason,
                    token_count=token_count,
                    validation_error=last_validation_error,
                )
            if not repair_attempted:
                repair_attempted = True
                short_task = ""
                for msg in reversed(prepared_messages):
                    if msg.get("role") == "user":
                        short_task = str(msg.get("content", ""))[-600:]
                        break
                repair_messages = [
                    {"role": "system", "content": str(prepared_messages[0].get("content", ""))},
                    {
                        "role": "user",
                        "content": (
                            f"Erreur schema: {last_validation_error}\n"
                            "Corrige uniquement le JSON et renvoie-le complet, sans texte autour.\n"
                            f"Rappel court de la tache: {short_task}"
                        ),
                    },
                ]
                continue
            return None
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            if code in {400, 404}:
                fb_style, fb_model = resolve_llm_endpoint(base, model, style="auto", fallbacks_csv=fallbacks_csv)
                if (fb_style, fb_model) != (style, model):
                    try:
                        _data, raw_content, finish_reason, token_count = _send(fb_style, fb_model, repair_messages)
                        plan, validation_error, _normalized = _parse_and_validate(raw_content)
                        if plan is not None:
                            return plan
                        if usage_workdir is not None:
                            dump_bad_json(
                                usage_workdir,
                                raw_content,
                                sprint_id=sprint_id,
                                worker_name=worker_name,
                                model=fb_model,
                                finish_reason=finish_reason,
                                token_count=token_count,
                                validation_error=validation_error,
                            )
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
        "failure_events": [],
        "notes": [],
        "kv_prefix_hash": "",
        "token_usage": {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "latency_ms": 0},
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
    failure_event: dict[str, Any] | None = None,
    note: str | None = None,
    token_delta: tuple[int, int] | None = None,
    latency_ms: int | None = None,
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
        if failure_event:
            events = mem.setdefault("failure_events", [])
            events.append({
                "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                **{k: v for k, v in failure_event.items() if k != "at"},
            })
            mem["failure_events"] = events[-30:]
        if note and note not in mem["notes"]:
            mem["notes"].append(note[:240])
            mem["notes"] = mem["notes"][-15:]
        if kv_prefix_hash:
            mem["kv_prefix_hash"] = kv_prefix_hash[:16]
        if token_delta or latency_ms is not None:
            tu = mem.setdefault(
                "token_usage", {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "latency_ms": 0}
            )
            if token_delta:
                tu["calls"] = int(tu.get("calls", 0)) + 1
                tu["prompt_tokens"] = int(tu.get("prompt_tokens", 0)) + max(0, int(token_delta[0]))
                tu["completion_tokens"] = int(tu.get("completion_tokens", 0)) + max(0, int(token_delta[1]))
            if latency_ms is not None:
                tu["latency_ms"] = int(tu.get("latency_ms", 0)) + max(0, int(latency_ms))
        mem_path = workdir / "logs" / "gpu_memory.json"
        mem_path.parent.mkdir(parents=True, exist_ok=True)
        mem_path.write_text(json.dumps(mem, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def recent_failure_lessons(workdir: Path, worker: str | None = None, limit: int = 4) -> str:
    """Retourne les causes et remediations recentes utiles au worker courant."""
    events = load_gpu_memory(workdir).get("failure_events", [])
    matches = [e for e in events if isinstance(e, dict) and (not worker or e.get("worker") in {worker, "*"})]
    if not matches:
        return ""
    lines = ["=== LECONS D'ECHECS PRECEDENTS (diagnostics verifies) ==="]
    for event in matches[-max(1, limit):]:
        cause = str(event.get("cause") or event.get("signature") or "cause inconnue")[:220]
        remedy = str(event.get("remediation") or "")[:240]
        lines.append(f"- {event.get('stage', 'stage inconnu')} / {cause}; remediation: {remedy or 'diagnostiquer avant de repeter'}")
    return "\n".join(lines)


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
