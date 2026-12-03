#!/usr/bin/env python3
"""Concepteur documentaire hote (Antigravity + Gemini Neon en High) pour piloter le GPU."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from env_loader import load_factory_env  # noqa: E402
from gpu_context import urlopen_no_proxy  # noqa: E402

GEMINI_DEFAULT_BASE = "https://generativelanguage.googleapis.com/v1beta"

SYSTEM_PROMPT = (
    "Tu es l'architecte Antigravity utilisant le modele Gemini Neon en raisonnement High. "
    "Concois des plans de developpement et de corrections clairs, atomiques et testables dans NEXT_SPRINT.md "
    "pour qu'un agent rapide sur RTX 3090/4090 les implemente dans frontend/, backend/, harvester/ (ou dossiers iCMSVPS) et tests/unit/. "
    "Reponds UNIQUEMENT en JSON valide : "
    '{"next_sprint_md": "...", "architecture_note": "...", "done": false, "done_reason": "..."}.'
)


def _read_bounded(path: Path, limit: int = 8000) -> str:
    if not path.exists():
        return "(absent)"
    return path.read_text(encoding="utf-8")[:limit]


def _git_recent_diff(workdir: Path) -> str:
    proc = subprocess.run(["git", "status", "--short"], cwd=workdir, capture_output=True, text=True)
    diff = subprocess.run(["git", "diff", "--stat"], cwd=workdir, capture_output=True, text=True)
    return (proc.stdout + "\n" + diff.stdout).strip()[:3000]


def _extract_json(raw: str) -> dict:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def _has_real_files(directory: Path) -> bool:
    if not directory.exists():
        return False
    return any(p.is_file() and p.name != ".gitkeep" for p in directory.rglob("*"))


def _has_codebase_files(workdir: Path) -> bool:
    for sub in ("backend", "harvester", "frontend", "control-plane", "bootstrap", "mcp-server", "containers"):
        if _has_real_files(workdir / sub):
            return True
    return False


def _resolve_api_style(api_url: str, style_cfg: str) -> str:
    style = style_cfg.strip().lower()
    if style in {"gemini", "openai"}:
        return style
    if not api_url or "generativelanguage.googleapis.com" in api_url or ":generateContent" in api_url:
        return "gemini"
    return "openai"


def _call_gemini_native(api_url: str, api_key: str, model: str, effort: str, prompt_context: str, timeout_sec: int) -> dict | None:
    base = (api_url or GEMINI_DEFAULT_BASE).rstrip("/")
    endpoint = base if base.endswith(":generateContent") else f"{base}/models/{model}:generateContent"

    gen_cfg: dict = {
        "temperature": 0.2,
        "responseMimeType": "application/json",
    }
    if effort:
        gen_cfg["thinkingConfig"] = {"thinkingLevel": effort.upper()}

    def _send(cfg: dict) -> dict:
        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt_context}]}],
            "generationConfig": cfg,
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            method="POST",
        )
        with urlopen_no_proxy(req, timeout=timeout_sec) as resp:
            return json.loads(resp.read().decode("utf-8"))

    try:
        try:
            data = _send(gen_cfg)
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            if code == 400 and "thinkingConfig" in gen_cfg:
                fallback_cfg = {k: v for k, v in gen_cfg.items() if k != "thinkingConfig"}
                data = _send(fallback_cfg)
            else:
                raise
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict) and "text" in p)
        return _extract_json(text)
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError, OSError) as exc:
        print(f"[neo-planner] API Gemini Neon indisponible ({exc}), bascule en mode deterministe", file=sys.stderr)
        return None


def _call_openai_compat(api_url: str, api_key: str, model: str, effort: str, prompt_context: str, timeout_sec: int) -> dict | None:
    endpoint = api_url if api_url.endswith("/chat/completions") else f"{api_url}/chat/completions"
    payload: dict = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt_context},
        ],
    }
    if effort:
        payload["reasoning_effort"] = effort.lower()

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    try:
        with urlopen_no_proxy(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        return _extract_json(content)
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError, OSError) as exc:
        print(f"[neo-planner] API Neo indisponible ({exc}), bascule en mode deterministe", file=sys.stderr)
        return None


def call_neo_api(env: dict[str, str], prompt_context: str) -> tuple[dict | None, str]:
    """Interroge Gemini Neon (High) ou endpoint compatible configure dans .env."""
    api_url = env.get("NEO_API_URL", "").strip().rstrip("/")
    api_key = env.get("NEO_API_KEY", "").strip()
    neo_model = env.get("NEO_MODEL", "gemini-neon").strip() or "gemini-neon"
    effort = env.get("NEO_REASONING_EFFORT", "high").strip() or "high"
    timeout_sec = int(env.get("NEO_TIMEOUT_SEC", "120"))

    if not api_key or api_key.startswith("mock-"):
        return None, ""

    style = _resolve_api_style(api_url, env.get("NEO_API_STYLE", "auto"))
    fallback_models = [m.strip() for m in env.get("NEO_FALLBACK_MODELS", "").split(",") if m.strip()]
    for candidate_model in [neo_model, *fallback_models]:
        if style == "gemini":
            res = _call_gemini_native(api_url, api_key, candidate_model, effort, prompt_context, timeout_sec)
            if res is not None:
                return res, "gemini-neon-api"
        elif api_url:
            res = _call_openai_compat(api_url, api_key, candidate_model, effort, prompt_context, timeout_sec)
            if res is not None:
                return res, "neo-openai-api"
    return None, ""


def call_neo_cli(env: dict[str, str], context_file: Path) -> dict | None:
    """Execute optionnellement NEO_CLI_CMD si defini dans .env."""
    cmd = env.get("NEO_CLI_CMD", "").strip()
    if not cmd:
        return None
    timeout_sec = int(env.get("NEO_TIMEOUT_SEC", "120"))
    try:
        proc = subprocess.run(
            cmd.replace("{context}", str(context_file)),
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return _extract_json(proc.stdout)
    except Exception as exc:
        print(f"[neo-planner] NEO_CLI_CMD en echec ({exc}), bascule en mode deterministe", file=sys.stderr)
    return None


def build_deterministic_plan(workdir: Path, env: dict[str, str]) -> dict:
    """Genere un NEXT_SPRINT.md propre et exploitable sans API distante."""
    cycle_report = _read_bounded(workdir / "docs" / "CYCLE_REPORT.md", 3000)
    qa_json_path = workdir / "logs" / "localhost_qa.json"
    qa_fb_path = workdir / "logs" / "qa_feedback.md"
    gpu_summary_path = workdir / "logs" / "gpu_cycle_summary.json"
    audit_path = workdir / "docs" / "IMPROVEMENT_AUDIT.md"

    has_code = _has_codebase_files(workdir)
    has_tests = _has_real_files(workdir / "tests" / "unit")

    defects: list[str] = []
    if qa_json_path.exists():
        try:
            qa = json.loads(qa_json_path.read_text(encoding="utf-8"))
            for r in qa.get("route_audits", []):
                for d in r.get("defects", []):
                    defects.append(f"[{d.get('severity', 'medium')}] {d.get('route', '/')}: {d.get('detail', '')}")
        except Exception:
            pass

    qa_auditor_failed = False
    qa_auditor_items: list[str] = []
    if qa_fb_path.exists():
        fb_txt = qa_fb_path.read_text(encoding="utf-8", errors="ignore")
        if "CORRECTIONS REQUISES" in fb_txt:
            qa_auditor_failed = True
            for ln in fb_txt.splitlines():
                if ln.strip() and ln.strip()[0].isdigit():
                    qa_auditor_items.append(ln.strip())

    gpu_failed = False
    if gpu_summary_path.exists():
        try:
            gs = json.loads(gpu_summary_path.read_text(encoding="utf-8"))
            if gs.get("status") not in {"success", "tests_ok_no_llm", None}:
                gpu_failed = True
        except Exception:
            pass

    integration_failed = "Resultat global : ECHEC" in cycle_report
    top_action = ""
    if audit_path.exists():
        for line in audit_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("**Priorite #1"):
                top_action = line
                break

    objectives: list[str] = []
    if not has_code:
        objectives.append("Initialiser les services dans `backend/`, `harvester/`, `frontend/` (ou le stack cible) selon `docs/ARCHITECTURE.md`.")
    if not has_tests:
        objectives.append("Creer les premiers tests unitaires dans `tests/unit/`.")
    if integration_failed:
        objectives.append("Corriger en priorite les erreurs d'integration signalees dans `docs/CYCLE_REPORT.md`.")
    if qa_auditor_failed:
        objectives.append(
            "Corriger les remarques QA & Securite de `logs/qa_feedback.md` : " + (" ; ".join(qa_auditor_items[:3]) or "voir logs/qa_feedback.md")
        )
    if gpu_failed:
        objectives.append("Resoudre l'echec ou stagnation du dernier cycle GPU (`logs/gpu_cycle_summary.json`).")
    if defects:
        objectives.append(
            "Corriger les defauts visuels/HTML detectes sur localhost : " + " ; ".join(defects[:5])
        )
    if top_action:
        objectives.append(f"Appliquer l'amelioration prioritaire issue du protocole Copier et Faire Mieux : {top_action}")
    if not objectives:
        objectives.append("Maintenir et etendre les services dans `backend/`, `harvester/`, `frontend/` et les tests dans `tests/unit/`.")

    neo_model = env.get("NEO_MODEL", "gemini-neon")
    effort = env.get("NEO_REASONING_EFFORT", "high")
    gpu_model = env.get("OLLAMA_MODEL") or env.get("MODEL_NAME", "qwen2.5-coder:32b")
    sprint_lines = [
        "# Prochain sprint (concu par Antigravity / Gemini Neon)",
        "",
        f"- **Modele concepteur :** `{neo_model}` (raisonnement `{effort}`, synthese deterministe)",
        f"- **Modele executeur GPU :** `{gpu_model}`",
        f"- **Genere le :** {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}",
        "",
        "## Objectifs pour le cycle GPU",
        "",
    ]
    for idx, obj in enumerate(objectives, start=1):
        sprint_lines.append(f"{idx}. {obj}")
    sprint_lines.extend(
        [
            "",
            "## Criteres de validation",
            "- Verification TypeScript (`tsc --noEmit`), build Expo Web et tests unitaires `tests/unit/` OK.",
            "- La stack Podman rootless (`./start.sh`) et la QA BrowserOS (`docs/VISUAL_DEFECTS_REPORT.md`) sont conformes.",
        ]
    )

    ready_to_finish = (
        has_code
        and has_tests
        and (not integration_failed)
        and (not qa_auditor_failed)
        and (not gpu_failed)
        and (not defects)
        and (not top_action or "Priorite #1" not in top_action)
    )
    return {
        "next_sprint_md": "\n".join(sprint_lines) + "\n",
        "architecture_note": "",
        "done": ready_to_finish and env.get("AUTO_MARK_DONE", "false").lower() == "true",
        "done_reason": "Code + tests presents, integration OK et aucun defaut ouvert" if ready_to_finish else "",
        "mode": "deterministic-fallback",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Concepteur documentaire Gemini Neon High (hote)")
    parser.add_argument("--workdir", default=os.environ.get("FACTORY_DIR", "."))
    args = parser.parse_args(argv)

    workdir = Path(args.workdir).resolve()
    env = load_factory_env(workdir)
    planner_mode = env.get("HOST_PLANNER_MODE", "auto").lower()
    neo_model = env.get("NEO_MODEL", "gemini-neon")
    effort = env.get("NEO_REASONING_EFFORT", "high")

    context_blob = "\n\n".join(
        [
            "=== WHITE_PAPER ===\n" + _read_bounded(workdir / "docs" / "WHITE_PAPER.md", 3500),
            "=== OPENAPI_CONTRACT ===\n" + _read_bounded(workdir / "docs" / "openapi.json", 3000),
            "=== GPU_MEMORY ===\n" + _read_bounded(workdir / "logs" / "gpu_memory.json", 2500),
            "=== CYCLE_REPORT ===\n" + _read_bounded(workdir / "docs" / "CYCLE_REPORT.md", 3500),
            "=== QA_FEEDBACK ===\n" + _read_bounded(workdir / "logs" / "qa_feedback.md", 2500),
            "=== GPU_CYCLE_SUMMARY ===\n" + _read_bounded(workdir / "logs" / "gpu_cycle_summary.json", 1500),
            "=== VISUAL_DEFECTS_REPORT ===\n" + _read_bounded(workdir / "docs" / "VISUAL_DEFECTS_REPORT.md", 3500),
            "=== IMPROVEMENT_AUDIT ===\n" + _read_bounded(workdir / "docs" / "IMPROVEMENT_AUDIT.md", 3500),
            "=== ARCHITECTURE ===\n" + _read_bounded(workdir / "docs" / "ARCHITECTURE.md", 3500),
            "=== GIT ===\n" + _git_recent_diff(workdir),
        ]
    )
    logs_dir = workdir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    ctx_file = logs_dir / "neo_planner_context.txt"
    ctx_file.write_text(context_blob, encoding="utf-8")

    plan: dict | None = None
    used_mode = "deterministic-fallback"
    fallback_reason = ""
    if planner_mode != "deterministic":
        plan = call_neo_cli(env, ctx_file)
        if plan and str(plan.get("next_sprint_md", "")).strip():
            used_mode = "neo-cli"
        else:
            if env.get("NEO_CLI_CMD", "").strip():
                fallback_reason = "neo-cli sans sortie JSON valide"
            plan, api_mode = call_neo_api(env, context_blob)
            if plan and str(plan.get("next_sprint_md", "")).strip():
                used_mode = api_mode
                fallback_reason = ""
            elif env.get("NEO_API_KEY", "").strip() and not env.get("NEO_API_KEY", "").startswith("mock-"):
                fallback_reason = "API Gemini Neon indisponible ou reponse vide"
                plan = None

    if plan is None:
        plan = build_deterministic_plan(workdir, env)
        used_mode = plan.get("mode", "deterministic-fallback")

    sprint_md = str(plan.get("next_sprint_md", "")).strip()
    if sprint_md:
        (workdir / "docs" / "NEXT_SPRINT.md").write_text(sprint_md + "\n", encoding="utf-8")

    arch_note = str(plan.get("architecture_note", "")).strip()
    if arch_note:
        arch_path = workdir / "docs" / "ARCHITECTURE.md"
        existing = arch_path.read_text(encoding="utf-8") if arch_path.exists() else "# Architecture vivante\n"
        arch_path.write_text(
            existing.rstrip() + f"\n\n### Mise a jour Gemini Neon ({time.strftime('%Y-%m-%d %H:%M')})\n{arch_note}\n",
            encoding="utf-8",
        )

    if plan.get("done") and env.get("AUTO_MARK_DONE", "false").lower() == "true":
        reason = str(plan.get("done_reason", "Objectifs atteints")).strip()
        (workdir / ".DONE").write_text(reason + "\n", encoding="utf-8")
        print(f"[neo-planner] Marqueur .DONE cree : {reason}")

    (logs_dir / "neo_planner_last_run.json").write_text(
        json.dumps(
            {
                "model": neo_model,
                "reasoning_effort": effort,
                "mode": used_mode,
                "fallback_reason": fallback_reason,
                "done": bool(plan.get("done", False)),
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"[neo-planner] Plan concu (mode={used_mode}, modele={neo_model}, effort={effort})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
