#!/usr/bin/env python3
"""Planificateur GPU local (sans Neon) et Auditeur QA/Securite non contournable."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from gpu_context import _resolve_factory_doc, build_shared_prefix, chat_completion, load_gpu_memory
from gpu_runners import check_policy_guard

MONOREPO_WORKERS = ("backend", "harvester", "frontend", "packages")
ICMS_WORKERS = ("control-plane", "mcp-server", "bootstrap", "fossbilling", "containers", "templates")
ROUTE_DECL_RE = re.compile(r"\b(?:app|router)\.(?:get|post|put|patch|delete)\(\s*['\"]([^'\"]+)['\"]")
FACTORY_OPERATION_RE = re.compile(
    r"\b(?:vast\.ai|preflight|gpu_dev_loop|vast_supervisor|budget hote|superviseur hote|"
    r"instance gpu|creation instance|demarrage instance|relancer instance|hebergeur)\b",
    re.IGNORECASE,
)


def _is_factory_operation_goal(goal: str) -> bool:
    """Les workers produit ne pilotent pas l'instance ou le superviseur de la factory."""
    normalized = "".join(
        ch for ch in unicodedata.normalize("NFKD", goal) if not unicodedata.combining(ch)
    )
    return bool(FACTORY_OPERATION_RE.search(normalized))


def _read_bounded(path: Path, limit: int = 3500) -> str:
    if not path.exists() or not path.is_file():
        return "(absent)"
    return path.read_text(encoding="utf-8", errors="ignore")[:limit]


def _detect_available_workers(workdir: Path) -> list[str]:
    workers = [w for w in (*MONOREPO_WORKERS, *ICMS_WORKERS) if (workdir / w).is_dir()]
    return workers or ["backend"]


def _to_openapi_path(hono_path: str) -> str:
    return re.sub(r":([A-Za-z_][A-Za-z0-9_]*)", r"{\1}", hono_path)


def check_openapi_route_parity(workdir: Path) -> list[str]:
    """Verifie que toutes les routes backend (/api/*, /health, /openapi.json) existent dans docs/openapi.json."""
    oa_path = workdir / "docs" / "openapi.json"
    routes_dir = workdir / "backend" / "src" / "routes"
    if not oa_path.exists() or not routes_dir.exists():
        return []
    try:
        spec = json.loads(oa_path.read_text(encoding="utf-8"))
        spec_paths = set((spec.get("paths") or {}).keys())
    except Exception:
        return ["docs/openapi.json invalide ou illisible"]

    declared: set[str] = set()
    for ts_file in sorted(routes_dir.glob("*.ts")):
        text = ts_file.read_text(encoding="utf-8", errors="ignore")
        for raw_route in ROUTE_DECL_RE.findall(text):
            declared.add(_to_openapi_path(raw_route))

    missing = sorted(p for p in declared if p not in spec_paths)
    return [f"Route Hono absente de docs/openapi.json : {p}" for p in missing]


def load_qa_defect_tasks(workdir: Path, available: list[str]) -> list[dict[str, Any]]:
    """Convertit les defauts P0/P1 de qa_defects_latest.json en taches prioritaires."""
    path = workdir / "logs" / "qa_defects_latest.json"
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    report_timestamp = str(payload.get("timestamp") or "")
    memory = load_gpu_memory(workdir)
    suppressed = {
        key
        for event in memory.get("failure_events", [])
        if isinstance(event, dict)
        and (event.get("category") == "empty_or_noop_edit" or event.get("suppress_qa_for_report"))
        for key in event.get("qa_defect_keys", [])
        if isinstance(key, str)
    }
    grouped: dict[str, list[dict[str, Any]]] = {}
    for defect in payload.get("defects", []):
        if str(defect.get("severity", "P1")).upper() not in {"P0", "P1"}:
            continue
        worker = str(defect.get("target_workspace", "frontend"))
        if worker not in available:
            continue
        fingerprint = "|".join(
            [
                report_timestamp,
                str(defect.get("id", "")),
                str(defect.get("route", "")),
                str(defect.get("viewport", "")),
                str(defect.get("category", "")),
                str(defect.get("description", "")),
                str(defect.get("suggested_fix", "")),
            ]
        )
        defect_key = hashlib.sha256(fingerprint.encode()).hexdigest()[:20]
        if defect_key in suppressed:
            continue
        grouped.setdefault(worker, []).append({**defect, "_factory_qa_key": defect_key})

    tasks: list[dict[str, Any]] = []
    for worker, defects in grouped.items():
        suspected: list[str] = []
        for defect in defects:
            for p in defect.get("suspected_files") or []:
                rel = str(p).strip()
                if rel and rel not in suspected:
                    suspected.append(rel)
        allowed = suspected or [f"{worker}/**"]
        allowed.extend([f"{worker}/tests/**", "tests/unit/**"])
        goal_lines = []
        for defect in defects:
            goal_lines.append(
                f"[{defect.get('id', 'UX')}] {defect.get('route', '/')} "
                f"({defect.get('viewport', 'desktop')}) : {defect.get('description', '')} "
                f"-> {defect.get('suggested_fix', 'Ajouter un test de non-regression.')}"
            )
        tasks.append(
            {
                "worker": worker,
                "scope": [worker],
                "goal": "Corriger les defauts QA prioritaires :\n" + "\n".join(goal_lines),
                "allowed_paths": allowed,
                "qa_defect": True,
                "qa_defect_keys": [str(defect["_factory_qa_key"]) for defect in defects],
                "qa_report_timestamp": report_timestamp,
            }
        )
    return tasks


def deterministic_sprint_plan(workdir: Path) -> dict[str, Any]:
    """Plan de repli deterministe decoupe par domaine quand le planner LLM est indisponible."""
    workers = _detect_available_workers(workdir)
    sprint_txt = _read_bounded(_resolve_factory_doc(workdir, "NEXT_SPRINT.md"), 2500)
    tasks = [
        {
            "worker": w,
            "scope": [w],
            "goal": f"Choisir une modification de produit décrite dans `docs/NEXT_SPRINT.md` pour `{w}/`; ignorer les sujets de supervision et d'infrastructure. Ajouter ou adapter un test neuf et garder chaque fichier <= 100 lignes.",
            "allowed_paths": [f"{w}/**"],
        }
        for w in workers[:3]
    ]
    defect_tasks = load_qa_defect_tasks(workdir, workers)
    if defect_tasks:
        defect_workers = {t["worker"] for t in defect_tasks}
        tasks = defect_tasks + [t for t in tasks if t["worker"] not in defect_workers]
    return {
        "diagnosis": "Fallback deterministe base sur docs/NEXT_SPRINT.md",
        "done": False,
        "sprint_title": "Micro-sprint multi-scope deterministe",
        "contract_goal": "",
        "tasks": tasks,
        "source_sprint_excerpt": sprint_txt[:400],
    }


def plan_micro_sprint(
    workdir: Path,
    api_url: str,
    model: str,
    style: str = "ollama",
    num_ctx: int = 16384,
    timeout_sec: int = 180,
    sprint_index: int = 1,
    remaining_sec: int = 0,
    expansion_mode: bool = False,
) -> dict[str, Any]:
    """Phase 1 (Deduction) : concoit localement un plan DAG multi-agent aligne sur Copier et Faire Mieux."""
    available = _detect_available_workers(workdir)
    prefix = build_shared_prefix(workdir, max_chars=14000)
    memory = load_gpu_memory(workdir)

    context = "\n\n".join(
        [
            prefix,
            f"=== AVAILABLE_WORKERS ===\n{', '.join(available)}",
            "=== NEXT_SPRINT ===\n" + _read_bounded(_resolve_factory_doc(workdir, "NEXT_SPRINT.md"), 3500),
            "=== QA_FEEDBACK ===\n" + _read_bounded(workdir / "logs" / "qa_feedback.md", 2000),
            "=== CYCLE_REPORT ===\n" + _read_bounded(_resolve_factory_doc(workdir, "CYCLE_REPORT.md"), 2000),
        "=== VISUAL_DEFECTS ===\n" + _read_bounded(_resolve_factory_doc(workdir, "VISUAL_DEFECTS_REPORT.md"), 2000),
        "=== UX_TDAH_ZERO_FRICTION ===\n" + _read_bounded(_resolve_factory_doc(workdir, "GUIDE_UX_UI_TDAH_ZERO_FRICTION.md"), 2000),
        "=== IMPROVEMENT_AUDIT ===\n" + _read_bounded(_resolve_factory_doc(workdir, "IMPROVEMENT_AUDIT.md"), 2500),
        "=== GPU_MEMORY ===\n" + json.dumps(memory, ensure_ascii=False)[:2500],
    ]
    )

    system_prompt = (
        "Tu es le GPU Sprint Planner autonome (Phase 1 Deduction). "
        "Les workers backend/harvester/frontend/packages ne modifient jamais l'infrastructure de cette factory : "
        "Vast.ai, preflight, instance GPU, installation Ollama, budget hote, gpu_dev_loop.py ou vast_supervisor.sh. "
        "Ces sujets sont exclusivement traites par le superviseur hote. Si NEXT_SPRINT les mentionne, ignore cette "
        "partie et choisis une tache produit dans les specifications du worker. "
        "Verrou de priorite imperatif : dans NEXT_SPRINT, traiter le bloc PLAN PRIORITAIRE dans l'ordre numerique. "
        "Tant qu'un critere P0 reste ouvert, ne jamais choisir de taches des specifications produit situees plus bas, "
        "meme si elles sont plus detaillees ou correspondent aux workers disponibles. "
        "Une validation GPU ne vaut pas autorisation de reprendre un sprint produit. "
        "Decoupe le prochain micro-sprint en taches MASSIVES, disjointes et parallelisables pour nos workers, "
        "en appliquant le protocole `Copier et Faire Mieux` + la doctrine Anti-Akira (`03_CULTURE_COPIER_ET_FAIRE_MIEUX.md` §4 & `04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md`) : "
        "unifie les fonctionnalites concurrentes meme opposees (point d'entree unique + boutons segmentes + divulgation 3 strates, "
        "groupement fractal <= 3-5 controles/carte, navigation chronologique <= 5 entrees icone+libelle, Verbe+Objet sans jargon, "
        "5 etats UI, cibles >= 44x44px, A >= 5, zero bloat). "
        "Tant que du temps cycle GPU reste disponible ou qu'il reste des priorites ouvertes dans NEXT_SPRINT / IMPROVEMENT_AUDIT, "
        "continue l'evolution iterative organique controlee avec `done: false`. "
        "Consulte GPU_MEMORY avant chaque objectif et ne repete pas un defaut QA dont les cles `qa_defect_keys` sont marquees "
        "`suppress_qa_for_report`; reprends-le uniquement si l'empreinte du rapport ou la correction proposee change. "
        "Si le contrat de donnees ou API change, renseigne `contract_goal` (execute en premier sur backend/src/db/schema.ts et openapi.ts). "
        "Reponds UNIQUEMENT en JSON valide : "
        '{"diagnosis": "...", "done": false, "sprint_title": "...", "contract_goal": "", '
        '"tasks": [{"worker": "backend", "scope": ["backend"], "goal": "..."}]}.'
    )
    budget_note = f"Temps GPU restant: ~{max(0, remaining_sec // 60)} min." if remaining_sec > 0 else ""
    mode_note = (
        "EXPANSION ITERATIVE AKIRA : le sprint de base est vert ; selectionne les meilleures ameliorations ouvertes "
        "(IMPROVEMENT_AUDIT / concurrents du meme sujet) pour renforcer encore l'architecture et les tests."
        if expansion_mode
        else ""
    )
    user_prompt = (
        f"{context}\n\nMicro-sprint #{sprint_index}. {budget_note} {mode_note} "
        "Genere un plan riche, coherent avec le sujet et sans recouvrement entre workers."
    ).strip()

    plan = chat_completion(
        api_url=api_url,
        model=model,
        messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
        temperature=0.1,
        num_ctx=num_ctx,
        timeout_sec=timeout_sec,
        style=style,
        usage_workdir=workdir,
        validate_plan=False,
        worker_name="planner",
        sprint_id=f"sprint{sprint_index}",
    )
    if not plan or not isinstance(plan.get("tasks"), list):
        return deterministic_sprint_plan(workdir)

    clean_tasks: list[dict[str, Any]] = []
    seen_workers: set[str] = set()
    rejected_factory_tasks = False
    for t in plan["tasks"]:
        if not isinstance(t, dict):
            continue
        worker = str(t.get("worker", "")).strip()
        scope = [str(s).strip() for s in (t.get("scope") or [worker]) if str(s).strip() in available]
        goal = str(t.get("goal", "")).strip()
        if worker in available and goal and _is_factory_operation_goal(goal):
            rejected_factory_tasks = True
            continue
        if worker in available and worker not in seen_workers and scope and goal:
            seen_workers.add(worker)
            task = {"worker": worker, "scope": scope, "goal": goal}
            allowed = t.get("allowed_paths")
            if isinstance(allowed, list) and allowed:
                task["allowed_paths"] = [str(p) for p in allowed if str(p).strip()]
            clean_tasks.append(task)

    defect_tasks = load_qa_defect_tasks(workdir, available)
    if defect_tasks:
        defect_workers = {t["worker"] for t in defect_tasks}
        clean_tasks = defect_tasks + [t for t in clean_tasks if t["worker"] not in defect_workers]

    if rejected_factory_tasks and not clean_tasks:
        return deterministic_sprint_plan(workdir)
    if not clean_tasks and not plan.get("done"):
        return deterministic_sprint_plan(workdir)

    return {
        "diagnosis": str(plan.get("diagnosis", "")),
        "done": bool(plan.get("done", False)) and not rejected_factory_tasks,
        "sprint_title": str(plan.get("sprint_title", f"Micro-sprint #{sprint_index}")),
        "contract_goal": str(plan.get("contract_goal", "")).strip(),
        "tasks": clean_tasks,
    }


def _static_qa_checks(workdir: Path, changed_files: list[str], max_file_lines: int) -> list[dict[str, str]]:
    """Verifications statiques deterministes independantes du LLM (securite, OpenAPI & UX TDAH-Friendly)."""
    defects: list[dict[str, str]] = []
    secret_re = re.compile(r"EXPO_PUBLIC_[A-Z0-9_]*(?:SECRET|TOKEN|KEY|PASSWORD)", re.IGNORECASE)
    vague_cta_re = re.compile(
        r"(?:>(?:\s*)(?:OK|Valider|Soumettre|Submit|Continuer)(?:\s*)<|(?:aria-label|title)=['\"](?:OK|Valider|Soumettre|Submit|Continuer)['\"])",
        re.IGNORECASE,
    )
    field_tag_re = re.compile(r"<(?:TextInput|input|select|textarea)\b")
    group_hint_re = re.compile(r"(?:fieldset|section|role=['\"](?:group|region)['\"]|data-group|<Card|AtomicActionCard)", re.IGNORECASE)

    for rel in changed_files:
        if rel.startswith("deleted:"):
            continue
        p = workdir / rel
        if not p.exists() or not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        lines = text.splitlines()
        worker = rel.split("/", 1)[0]
        if p.suffix in {".ts", ".tsx", ".py", ".mjs"} and not rel.startswith("tests/") and len(lines) > max_file_lines:
            defects.append(
                {
                    "worker": worker,
                    "severity": "medium",
                    "file": rel,
                    "detail": f"Fichier trop long ({len(lines)} lignes > {max_file_lines}) : decouper en helpers SRP.",
                }
            )
        if rel.startswith("frontend/") and p.suffix in {".tsx", ".jsx", ".html"}:
            if vague_cta_re.search(text):
                defects.append(
                    {
                        "worker": "frontend",
                        "severity": "medium",
                        "file": rel,
                        "detail": "Libelle CTA generique (OK/Valider/Soumettre/Continuer) : utiliser Verbe + Objet (Chapitre 4 §4.2).",
                    }
                )
            if len(field_tag_re.findall(text)) > 8 and not group_hint_re.search(text):
                defects.append(
                    {
                        "worker": "frontend",
                        "severity": "medium",
                        "file": rel,
                        "detail": "Mur de champs (>8 entrees) sans groupement fractal en cartes/sections ou Strate 2/3 (Chapitre 4 §2).",
                    }
                )
            if re.search(r"textAlign\s*:\s*['\"]justify['\"]|text-align\s*:\s*justify", text, re.IGNORECASE):
                defects.append(
                    {
                        "worker": "frontend",
                        "severity": "low",
                        "file": rel,
                        "detail": "Texte justifie detecte : aligner a gauche pour la lisibilite TDAH/COGA (Chapitre 4 §6.3).",
                    }
                )
        if rel.startswith("frontend/") and secret_re.search(text):
            defects.append(
                {
                    "worker": "frontend",
                    "severity": "critical",
                    "file": rel,
                    "detail": "Variable sensible detectee dans EXPO_PUBLIC_* (interdit).",
                }
            )
        pol_ok, pol_reason = check_policy_guard(rel, text)
        if not pol_ok:
            defects.append(
                {
                    "worker": worker,
                    "severity": "critical",
                    "file": rel,
                    "detail": pol_reason,
                }
            )

    if any(r.startswith("backend/src/") for r in changed_files):
        for parity_err in check_openapi_route_parity(workdir):
            defects.append(
                {
                    "worker": "backend",
                    "severity": "high",
                    "file": "docs/openapi.json",
                    "detail": parity_err,
                }
            )
    return defects


def audit_diff_with_qa(
    workdir: Path,
    changed_files: list[str],
    diff_text: str,
    runtime_logs: str,
    api_url: str,
    model: str,
    style: str = "ollama",
    num_ctx: int = 16384,
    timeout_sec: int = 180,
    max_file_lines: int = 100,
) -> dict[str, Any]:
    """Auditeur QA & Securite independant : inspecte le git diff et produit qa_feedback.md."""
    static_defects = _static_qa_checks(workdir, changed_files, max_file_lines)
    blocking_static = [d for d in static_defects if d["severity"] in {"critical", "high"}]

    system_prompt = (
        "Tu es Senior QA & Security Auditor impitoyable. "
        "Audite le git diff et les logs runtime selon 05_ARCHITECTURE.md et 04_GUIDE_UX_UI_TDAH_ZERO_FRICTION.md : "
        "1) zero appel HTTP externe synchrone dans backend/; "
        "2) idempotence ON CONFLICT + EPSG:4326 dans harvester/; "
        "3) zero secret EXPO_PUBLIC_* + agentProps/emitAgentEvent dans frontend/; "
        "4) gestion d'erreurs propre et tests unitaires suffisants; "
        "5) coherence Anti-Akira & UX TDAH-Friendly (unifier fonctionnalites meme opposees via boutons segmentes et divulgation 3 strates, "
        "groupement fractal <= 3-5 controles/carte, nav <= 5 entrees icone+texte, labels permanents, boutons Verbe+Objet, 5 etats UI). "
        "Regles anti-faux-positifs : n'evalue que les regles pertinentes aux fichiers et changements examines. "
        "Base ton verdict sur les hunks du diff; le code preexistant hors hunks ne justifie pas un nouveau defaut, meme s'il apparait "
        "dans un fichier modifie. Les suppressions de rendu, appels, etats ou fonctionnalites existantes sans lien avec l'objectif "
        "sont des regressions a signaler explicitement. "
        "Une URL analysee, validee ou stockee ne constitue pas un appel reseau; ne signale la regle HTTP backend que si le diff "
        "montre un client ou appel sortant (fetch, axios, urllib, http client, etc.). "
        "Ne reclame boutons segmentes ou divulgation en 3 strates que lorsqu'un choix exclusif ou une interface multi-etape est present. "
        "Avant de signaler un defaut, cite dans detail le hunk du diff et le comportement concret affecte; "
        "n'infere pas de defauts non prouves par le diff ou les logs. "
        "Reponds UNIQUEMENT en JSON valide : "
        '{"approved": true, "summary": "...", "defects": [{"worker": "backend", "severity": "high", "file": "...", "detail": "..."}]}.'
    )
    user_prompt = (
        f"Fichiers modifies : {changed_files}\n\n"
        f"Defauts statiques detectes : {json.dumps(static_defects, ensure_ascii=False)}\n\n"
        f"Logs runtime :\n{runtime_logs[-2500:]}\n\n"
        f"Git diff :\n{diff_text[:18000]}"
    )

    llm_audit = chat_completion(
        api_url=api_url,
        model=model,
        messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
        temperature=0.05,
        num_ctx=num_ctx,
        timeout_sec=timeout_sec,
        style=style,
        usage_workdir=workdir,
        validate_plan=False,
        worker_name="qa_auditor",
    )

    llm_defects: list[dict[str, str]] = []
    summary = "Audit QA statique valide" if not static_defects else f"Audit QA statique : {len(static_defects)} remarque(s)"
    approved = len(blocking_static) == 0

    if llm_audit and isinstance(llm_audit, dict):
        summary = str(llm_audit.get("summary", summary))
        raw_defs = llm_audit.get("defects") or []
        if isinstance(raw_defs, list):
            for item in raw_defs:
                if isinstance(item, dict) and item.get("detail"):
                    llm_defects.append(
                        {
                            "worker": str(item.get("worker", "backend")),
                            "severity": str(item.get("severity", "medium")),
                            "file": str(item.get("file", "")),
                            "detail": str(item.get("detail", "")),
                        }
                    )
        approved = bool(llm_audit.get("approved", True)) and not blocking_static and not any(
            d["severity"] in {"critical", "high"} for d in llm_defects
        )

    all_defects = static_defects + llm_defects
    feedback_lines = [
        "# QA & Security Audit Feedback",
        "",
        f"- **Statut :** {'APPROUVE' if approved else 'CORRECTIONS REQUISES'}",
        f"- **Resume :** {summary}",
        "",
    ]
    for idx, d in enumerate(all_defects, start=1):
        feedback_lines.append(f"{idx}. **[{d['severity'].upper()}]** `{d['file'] or d['worker']}` : {d['detail']}")
    if not all_defects:
        feedback_lines.append("Aucun defaut releve.")

    fb_path = workdir / "logs" / "qa_feedback.md"
    fb_path.parent.mkdir(parents=True, exist_ok=True)
    fb_path.write_text("\n".join(feedback_lines) + "\n", encoding="utf-8")

    return {"approved": approved, "summary": summary, "defects": all_defects}
