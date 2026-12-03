#!/usr/bin/env python3
"""Concepteur documentaire hote (Antigravity + modele Neo) pour piloter la 3090."""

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


def _read_bounded(path: Path, limit: int = 8000) -> str:
    if not path.exists():
        return "(absent)"
    return path.read_text(encoding="utf-8")[:limit]


def _git_recent_diff(workdir: Path) -> str:
    proc = subprocess.run(
        ["git", "status", "--short"],
        cwd=workdir,
        capture_output=True,
        text=True,
    )
    diff = subprocess.run(
        ["git", "diff", "--stat"],
        cwd=workdir,
        capture_output=True,
        text=True,
    )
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


def call_neo_api(
    env: dict[str, str],
    prompt_context: str,
) -> dict | None:
    """Interroge l'endpoint Neo configure dans .env (jamais envoye au GPU)."""
    api_url = env.get("NEO_API_URL", "").strip().rstrip("/")
    api_key = env.get("NEO_API_KEY", "").strip()
    neo_model = env.get("NEO_MODEL", "neo").strip() or "neo"
    timeout_sec = int(env.get("NEO_TIMEOUT_SEC", "120"))

    if not api_url or not api_key or api_key.startswith("mock-"):
        return None

    endpoint = api_url if api_url.endswith("/chat/completions") else f"{api_url}/chat/completions"
    payload = {
        "model": neo_model,
        "temperature": 0.2,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Tu es l'architecte Antigravity utilisant le modele Neo. "
                    "Concois des specifications claires, atomiques et testables dans NEXT_SPRINT.md "
                    "pour qu'un agent rapide sur RTX 3090 les implemente en toute fiabilite. "
                    "Reponds UNIQUEMENT en JSON valide : "
                    '{"next_sprint_md": "...", "architecture_note": "...", "done": false, "done_reason": "..."}.'
                ),
            },
            {"role": "user", "content": prompt_context},
        ],
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        return _extract_json(content)
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError, OSError) as exc:
        print(f"[neo-planner] API Neo indisponible ({exc}), bascule en mode deterministe", file=sys.stderr)
        return None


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
    audit_path = workdir / "docs" / "IMPROVEMENT_AUDIT.md"

    defects: list[str] = []
    if qa_json_path.exists():
        try:
            qa = json.loads(qa_json_path.read_text(encoding="utf-8"))
            for r in qa.get("route_audits", []):
                for d in r.get("defects", []):
                    defects.append(f"[{d.get('severity', 'medium')}] {d.get('route', '/')}: {d.get('detail', '')}")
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
    if integration_failed:
        objectives.append("Corriger en priorite les erreurs d'integration signalees dans `docs/CYCLE_REPORT.md`.")
    if defects:
        objectives.append(
            "Corriger les defauts visuels/HTML detectes sur localhost : " + " ; ".join(defects[:5])
        )
    if top_action:
        objectives.append(f"Appliquer l'amelioration prioritaire issue du protocole Copier et Faire Mieux : {top_action}")
    if not objectives:
        objectives.append("Maintenir et etendre les fonctionnalites dans `src/` et les tests dans `tests/unit/`.")

    sprint_lines = [
        "# Prochain sprint (concu par Antigravity / Neo)",
        "",
        f"- **Modele concepteur :** `{env.get('NEO_MODEL', 'neo')}` (synthese deterministe)",
        f"- **Modele executeur GPU :** `{env.get('MODEL_NAME', 'qwen2.5-coder:14b')}`",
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
            "- Tous les tests unitaires dans `tests/unit/` passent sans modifier les assertions preexistantes.",
            "- La stack localhost et les verifications BrowserOS (`docs/VISUAL_DEFECTS_REPORT.md`) sont conformes.",
        ]
    )

    done = (not integration_failed) and (not defects) and (not top_action or "Priorite #1" not in top_action)
    return {
        "next_sprint_md": "\n".join(sprint_lines) + "\n",
        "architecture_note": "",
        "done": done and env.get("AUTO_MARK_DONE", "false").lower() == "true",
        "done_reason": "Integration OK et aucun defaut ouvert" if done else "",
        "mode": "deterministic-fallback",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Concepteur documentaire Neo (hote)")
    parser.add_argument("--workdir", default=os.environ.get("FACTORY_DIR", "."))
    args = parser.parse_args(argv)

    workdir = Path(args.workdir).resolve()
    env = load_factory_env(workdir)
    planner_mode = env.get("HOST_PLANNER_MODE", "auto").lower()

    context_blob = "\n\n".join(
        [
            "=== CYCLE_REPORT ===\n" + _read_bounded(workdir / "docs" / "CYCLE_REPORT.md", 4000),
            "=== VISUAL_DEFECTS_REPORT ===\n" + _read_bounded(workdir / "docs" / "VISUAL_DEFECTS_REPORT.md", 4000),
            "=== IMPROVEMENT_AUDIT ===\n" + _read_bounded(workdir / "docs" / "IMPROVEMENT_AUDIT.md", 4000),
            "=== ARCHITECTURE ===\n" + _read_bounded(workdir / "docs" / "ARCHITECTURE.md", 4000),
            "=== GIT ===\n" + _git_recent_diff(workdir),
        ]
    )
    logs_dir = workdir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    ctx_file = logs_dir / "neo_planner_context.txt"
    ctx_file.write_text(context_blob, encoding="utf-8")

    plan: dict | None = None
    used_mode = "deterministic-fallback"
    if planner_mode != "deterministic":
        plan = call_neo_cli(env, ctx_file)
        if plan:
            used_mode = "neo-cli"
        else:
            plan = call_neo_api(env, context_blob)
            if plan:
                used_mode = "neo-api"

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
            existing.rstrip() + f"\n\n### Mise a jour Neo ({time.strftime('%Y-%m-%d %H:%M')})\n{arch_note}\n",
            encoding="utf-8",
        )

    if plan.get("done") and env.get("AUTO_MARK_DONE", "false").lower() == "true":
        reason = str(plan.get("done_reason", "Objectifs atteints")).strip()
        (workdir / ".DONE").write_text(reason + "\n", encoding="utf-8")
        print(f"[neo-planner] Marqueur .DONE cree : {reason}")

    print(f"[neo-planner] Sprint mis a jour (mode={used_mode}, modele={env.get('NEO_MODEL', 'neo')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
