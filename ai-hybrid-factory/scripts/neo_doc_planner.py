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

from env_loader import load_factory_env, resolve_doc_file  # noqa: E402
from gpu_context import urlopen_no_proxy  # noqa: E402

GEMINI_DEFAULT_BASE = "https://generativelanguage.googleapis.com/v1beta"

SYSTEM_PROMPT = (
    "Tu es l'architecte principal Antigravity utilisant le modele Gemini Neon en raisonnement High. "
    "Ton role est de concevoir dans 08_NEXT_SPRINT.md un cahier des charges MASSIF, multi-couches et directement executable, "
    "calibre pour occuper pleinement les workers paralleles de la carte GPU dediee pendant toute la duree du cycle "
    "(frontend/, backend/, harvester/, infra/, tests/unit/ ou dossiers externes). "
    "COEUR STRATEGIQUE ('Copier et Faire Mieux' + Doctrine Anti-Akira + UX TDAH-Friendly) : "
    "applique strictement `03_CULTURE_COPIER_ET_FAIRE_MIEUX.md` et `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` : "
    "1) dissèque les concurrents de la MEME NICHE sur chaque facette sans bloat (A >= 5, S = I*A/E, licences compatibles) ; "
    "2) RECONCILIE et UNIFIE toute fonctionnalite concurrente meme opposee (simple vs expert, visuel no-code vs code, brouillon vs temps reel) "
    "pour eviter l'effet 'boule biologique Akira' : point d'entree unique + boutons segmentes + divulgation progressive en 3 strates "
    "(Essentiel / Personnalisation / Expert), groupement fractal <= 3-5 controles par carte, navigation chronologique <= 5 entrees "
    "(icone+texte), labels permanents, boutons Verbe+Objet sans jargon, 5 etats UI (vide, chargement, partiel, ideal, erreur), cibles >= 44x44px, WCAG AA. "
    "Decoupe le plan par domaine (Contract Lead, Backend, Harvester/Integrations, Frontend UI/UX/Workflows, Tests/QA) avec au moins 5 chantiers riches. "
    "Reponds UNIQUEMENT en JSON valide : "
    '{"next_sprint_md": "...", "architecture_note": "...", "done": false, "done_reason": "..."}.'
)


def _find_culture_doc(workdir: Path) -> Path | None:
    for cand in (
        resolve_doc_file(workdir / "docs", "CULTURE_COPIER_ET_FAIRE_MIEUX.md"),
        workdir / "docs" / "CULTURE_COPIER_ET_FAIRE_MIEUX.md",
        workdir / "culture_et_protocole_copier_et_faire_mieux.md",
        workdir.parent / "culture_et_protocole_copier_et_faire_mieux.md",
    ):
        if cand.exists() and cand.is_file():
            return cand
    return None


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
    for sub in ("backend", "harvester", "frontend", "packages", "control-plane", "bootstrap", "mcp-server", "containers"):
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


def build_deterministic_plan(workdir: Path, env: dict[str, str], factory_dir: Path | None = None) -> dict:
    """Genere un NEXT_SPRINT.md propre et exploitable sans API distante."""
    fdir = factory_dir or workdir
    cycle_report = _read_bounded(resolve_doc_file(fdir / "docs", "CYCLE_REPORT.md"), 3000)
    qa_json_path = fdir / "logs" / "localhost_qa.json"
    qa_fb_path = fdir / "logs" / "qa_feedback.md"
    gpu_summary_path = fdir / "logs" / "gpu_cycle_summary.json"
    audit_path = resolve_doc_file(fdir / "docs", "IMPROVEMENT_AUDIT.md")

    has_code = _has_codebase_files(workdir)
    has_tests = (
        _has_real_files(workdir / "tests" / "unit")
        or _has_real_files(workdir / "backend" / "tests")
        or _has_real_files(workdir / "frontend" / "tests")
        or _has_real_files(workdir / "harvester" / "tests")
    )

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
    top_actions: list[str] = []
    if audit_path.exists():
        audit_lines = audit_path.read_text(encoding="utf-8").splitlines()
        in_sync_block = False
        sync_lines: list[str] = []
        for raw_ln in audit_lines:
            if "AUTO-IMPROVEMENT-SYNC-START" in raw_ln:
                in_sync_block = True
                continue
            if "AUTO-IMPROVEMENT-SYNC-END" in raw_ln:
                in_sync_block = False
                continue
            if in_sync_block:
                sync_lines.append(raw_ln)
        scan_lines = sync_lines if sync_lines else audit_lines
        for line in scan_lines:
            if line.startswith("**Priorite #1"):
                top_actions.append(line)
            elif line.startswith("| ") and "**" in line and not line.startswith("| Priorite"):
                cols = [c.strip() for c in line.strip("|").split("|")]
                if len(cols) >= 5 and cols[0].isdigit():
                    top_actions.append(f"Priorite #{cols[0]} ({cols[4]}): {cols[1]} — {cols[3]}")
            if len(top_actions) >= 6:
                break
    top_action = top_actions[0] if top_actions else ""

    cycle_min = env.get("CYCLE_DURATION_MIN", "30")
    total_hours = env.get("AUTONOMOUS_MAX_HOURS", "72")
    dedicated_gpu = env.get("GPU_QUERY", "RTX_3090")
    subject = env.get("PROJECT_SUBJECT", "").strip() or "coherence WHITE_PAPER.md"
    competitors = env.get("COMPETITOR_REPOS", "").strip() or "(benchmarking open source du meme sujet)"

    objectives: list[str] = []
    if not has_code:
        objectives.append("Initialiser les services complets dans `backend/`, `harvester/`, `frontend/` (ou le stack cible) selon `docs/ARCHITECTURE.md` et `docs/WHITE_PAPER.md`.")
    if not has_tests:
        objectives.append("Creer une couverture de tests unitaires complete dans `tests/unit/` (contrats, cas limites, securite).")
    if integration_failed:
        objectives.append("Corriger en priorite les erreurs d'integration signalees dans `docs/CYCLE_REPORT.md`.")
    if qa_auditor_failed:
        objectives.append(
            "Corriger les remarques QA & Securite de `logs/qa_feedback.md` : " + (" ; ".join(qa_auditor_items[:4]) or "voir logs/qa_feedback.md")
        )
    if gpu_failed:
        objectives.append("Resoudre l'echec ou stagnation du dernier cycle GPU (`logs/gpu_cycle_summary.json`).")
    if defects:
        objectives.append(
            "Corriger les defauts visuels/HTML detectes sur localhost : " + " ; ".join(defects[:5])
        )
    for act in top_actions[:5]:
        objectives.append(f"[Copier et Faire Mieux] {act}")
    objectives.extend(
        [
            f"[Concepts & Categories Fonctionnelles] Enrichir le modele metier, les entites Drizzle/OpenAPI et les familles fonctionnelles manquantes par rapport aux leaders de la niche ({subject}).",
            "[Faire Mieux — Harmonisation Anti-Akira] Reconcilier toute fonctionnalite inspiree ou en apparence opposee (ex. mode debutant vs mode expert, constructeur visuel vs code, brouillon auto-sauvegarde vs publication) dans un modele unique : point d'entree unique + boutons segmentes + divulgation progressive en 3 strates sans jamais dupliquer d'ecrans ni creer de surcharge visuelle.",
            "[UI & Design System TDAH-Friendly (Chapitre 4)] Appliquer le groupement fractal en 3 niveaux (Super-groupes > Cartes > 3-5 controles max), espacements proportionnels, contrastes apaises WCAG AA >= 4.5:1 (sans noir pur sur blanc pur), typo >= 16px alignee a gauche, `prefers-reduced-motion` et composants atomiques <= 100 lignes en desktop (1440x900) / mobile (390x844).",
            "[UX, Workflows Zero-Code & 5 Etats (Chapitre 4)] Structurer la navigation chronologiquement (<= 5 entrees, icone + texte, Construire | Exploiter), privilegier la selection a la saisie (labels permanents, boutons Verbe+Objet sans jargon en Strate 1), integrer les 5 etats (vide guide, chargement skeleton, partiel, ideal, erreur recuperable), auto-sauvegarde/Annuler, cibles >= 44x44px et semantique `data-agent-*` + `CustomEvent` verifiee par BrowserOS.",
            f"[Connexions Services Tiers & Harvester] Ajouter ou durcir des adaptateurs tiers asynchrones (202 Accepted, retries, rate-limit, fixtures anonymisees, 0 secret GPU, EPSG:4326 & invalidation GeoHash-6) inspires de : {competitors}.",
            f"[Expansion Iterative Akira Controlee] Enchainer toutes les facettes a plus fort score S=(I*A)/E (sources : {competitors}) en consolidant/factorisant d'abord l'existant tant qu'il reste du budget temps dans ce cycle ({cycle_min}m / enveloppe {total_hours}h sur `{dedicated_gpu}`).",
        ]
    )

    neo_model = env.get("NEO_MODEL", "gemini-neon")
    effort = env.get("NEO_REASONING_EFFORT", "high")
    gpu_model = env.get("OLLAMA_MODEL") or env.get("MODEL_NAME", "qwen2.5-coder:32b")
    sprint_lines = [
        "# Prochain sprint massif (concu par Antigravity / Gemini Neon)",
        "",
        f"- **Modele concepteur :** `{neo_model}` (raisonnement `{effort}`, synthese deterministe)",
        f"- **GPU dediee & executeur :** `{dedicated_gpu}` -> `{gpu_model}`",
        f"- **Budget temps :** cycle `{cycle_min} min` | developpement complet `{total_hours} h`",
        f"- **Sujet & coherence :** {subject}",
        "- **Protocole :** `03_CULTURE_COPIER_ET_FAIRE_MIEUX.md` + `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` (expansion iterative Anti-Akira)",
        f"- **Genere le :** {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}",
        "",
        "## Objectifs massifs multi-domaines pour le cycle GPU",
        "",
    ]
    for idx, obj in enumerate(objectives, start=1):
        sprint_lines.append(f"{idx}. {obj}")
    sprint_lines.extend(
        [
            "",
            "## Criteres de validation & coherence",
            "- Verification TypeScript (`tsc --noEmit`), parite `generate_openapi.mjs --check`, build Expo Web et tests unitaires `tests/unit/` OK.",
            "- Chaque module applicatif reste `<= 100` lignes (SRP), aligne sur `01_WHITE_PAPER.md` (`A >= 5`) sans bloat.",
            "- Conformite aux 10 tests UX TDAH-Friendly (`04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md` §8.2), zero mur de champs ni boutons opposes concurrents.",
            "- La stack conteneurisee (`./start.sh`) et la QA BrowserOS (`10_VISUAL_DEFECTS_REPORT.md`) sont conformes.",
        ]
    )

    iterative_on = env.get("GPU_ITERATIVE_EXPANSION", "true").lower() == "true"
    ready_to_finish = (
        (not iterative_on)
        and has_code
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
    parser.add_argument("--factory-dir", default=None)
    args = parser.parse_args(argv)

    workdir = Path(args.workdir).resolve()
    factory_dir = Path(args.factory_dir).resolve() if args.factory_dir else workdir
    env = load_factory_env(factory_dir)
    planner_mode = env.get("HOST_PLANNER_MODE", "auto").lower()
    neo_model = env.get("NEO_MODEL", "gemini-neon")
    effort = env.get("NEO_REASONING_EFFORT", "high")

    culture_path = _find_culture_doc(factory_dir) or _find_culture_doc(workdir)
    culture_text = _read_bounded(culture_path, 7500) if culture_path else "(protocole Copier et Faire Mieux absent)"
    runtime_cfg = (
        f"CYCLE_DURATION_MIN={env.get('CYCLE_DURATION_MIN', '30')}\n"
        f"AUTONOMOUS_MAX_HOURS={env.get('AUTONOMOUS_MAX_HOURS', '72')}\n"
        f"GPU_QUERY={env.get('GPU_QUERY', 'RTX_3090')}\n"
        f"GPU_WORKERS={env.get('GPU_WORKERS', '3')}\n"
        f"PROJECT_SUBJECT={env.get('PROJECT_SUBJECT', '')}\n"
        f"COMPETITOR_REPOS={env.get('COMPETITOR_REPOS', '')}"
    )

    wp_path = resolve_doc_file(workdir / "docs", "WHITE_PAPER.md")
    if not wp_path.exists():
        wp_path = resolve_doc_file(factory_dir / "docs", "WHITE_PAPER.md")
    proj_overview = _read_bounded(wp_path, 3500)
    if proj_overview == "(absent)" or (workdir / "docs" / "00_sommaire.md").exists():
        extra_docs = "\n\n".join(
            _read_bounded(workdir / "docs" / rel, 2500)
            for rel in ("00_sommaire.md", "07_avancement_tests.md", "13_plan_audit_phases.md")
            if (workdir / "docs" / rel).exists()
        )
        if extra_docs:
            proj_overview = extra_docs

    ux_doc = resolve_doc_file(factory_dir / "docs", "GUIDE_UX_UI_TDAH_ZERO_FRICTION.md")
    init_doc = factory_dir / "docs" / "00_MESSAGE_INITIAL_IA.md"
    context_blob = "\n\n".join(
        [
            "=== ENV_TIMING_AND_SUBJECT ===\n" + runtime_cfg,
            "=== MESSAGE_INITIAL_IA ===\n" + _read_bounded(init_doc, 2500),
            "=== CULTURE_COPIER_ET_FAIRE_MIEUX ===\n" + culture_text,
            "=== GUIDE_UX_UI_TDAH_ZERO_FRICTION ===\n" + _read_bounded(ux_doc, 4000),
            "=== WHITE_PAPER ===\n" + proj_overview,
            "=== OPENAPI_CONTRACT ===\n" + _read_bounded(workdir / "docs" / "openapi.json", 3000),
            "=== GPU_MEMORY ===\n" + _read_bounded(factory_dir / "logs" / "gpu_memory.json", 2500),
            "=== CYCLE_REPORT ===\n" + _read_bounded(resolve_doc_file(factory_dir / "docs", "CYCLE_REPORT.md"), 3500),
            "=== QA_FEEDBACK ===\n" + _read_bounded(factory_dir / "logs" / "qa_feedback.md", 2500),
            "=== GPU_CYCLE_SUMMARY ===\n" + _read_bounded(factory_dir / "logs" / "gpu_cycle_summary.json", 1500),
            "=== VISUAL_DEFECTS_REPORT ===\n" + _read_bounded(resolve_doc_file(factory_dir / "docs", "VISUAL_DEFECTS_REPORT.md"), 3500),
            "=== IMPROVEMENT_AUDIT ===\n" + _read_bounded(resolve_doc_file(factory_dir / "docs", "IMPROVEMENT_AUDIT.md"), 3500),
            "=== ARCHITECTURE ===\n" + _read_bounded(resolve_doc_file(factory_dir / "docs", "ARCHITECTURE.md"), 3500),
            "=== GIT ===\n" + _git_recent_diff(workdir),
        ]
    )
    logs_dir = factory_dir / "logs"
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
        plan = build_deterministic_plan(workdir, env, factory_dir=factory_dir)
        used_mode = plan.get("mode", "deterministic-fallback")

    sprint_md = str(plan.get("next_sprint_md", "")).strip()
    if sprint_md:
        (factory_dir / "docs").mkdir(parents=True, exist_ok=True)
        resolve_doc_file(factory_dir / "docs", "NEXT_SPRINT.md", for_write=True).write_text(sprint_md + "\n", encoding="utf-8")

    arch_note = str(plan.get("architecture_note", "")).strip()
    if arch_note:
        arch_path = resolve_doc_file(factory_dir / "docs", "ARCHITECTURE.md", for_write=True)
        existing = arch_path.read_text(encoding="utf-8") if arch_path.exists() else "# Architecture vivante\n"
        arch_path.write_text(
            existing.rstrip() + f"\n\n### Mise a jour Gemini Neon ({time.strftime('%Y-%m-%d %H:%M')})\n{arch_note}\n",
            encoding="utf-8",
        )

    if plan.get("done") and env.get("AUTO_MARK_DONE", "false").lower() == "true":
        reason = str(plan.get("done_reason", "Objectifs atteints")).strip()
        (factory_dir / ".DONE").write_text(reason + "\n", encoding="utf-8")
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
