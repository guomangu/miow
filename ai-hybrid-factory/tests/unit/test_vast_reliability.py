from __future__ import annotations

import os
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class VastReliabilityTests(unittest.TestCase):
    def test_dry_run_shows_vast_commands_without_invoking_cli(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bindir = root / "bin"
            bindir.mkdir()
            called = root / "vastai-called"
            vastai = bindir / "vastai"
            vastai.write_text("#!/bin/sh" + chr(10) + f": > '{called}'" + chr(10) + "exit 99" + chr(10), encoding="utf-8")
            vastai.chmod(0o755)
            env = dict(os.environ, PATH=f"{bindir}:{os.environ.get('PATH', '')}", VASTAI_CALLED=str(called))
            result = subprocess.run(["bash", str(script), "--dry-run"], env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Mode dry-run", result.stdout)
            self.assertIn("vastai create instance", result.stdout)
            self.assertFalse(called.exists())

    def test_integration_report_keeps_raw_command_output_in_cycle_log(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "target"
            (target / "scripts").mkdir(parents=True)
            (root / "logs" / "history").mkdir(parents=True)
            (root / "docs").mkdir()
            (root / ".CYCLE_COUNT").write_text("8\n", encoding="utf-8")
            (root / ".BUDGET_SPENT_USD").write_text("0\n", encoding="utf-8")
            (root / "logs" / "history" / "cycle_0008.vast.log").write_text(
                "event=instance_created instance=64214620\n", encoding="utf-8"
            )
            (target / "scripts" / "ci-local.sh").write_text(
                "#!/bin/sh\nprintf '\\033[31mNOISY_TEST_OUTPUT\\033[0m\\n'\n", encoding="utf-8"
            )
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
PROJECT_DIR="{target}"
REPORT_FILE="$FACTORY_DIR/docs/CYCLE_REPORT.md"
TASK_MODE=code
SKIP_QA_IN_INTEGRATION=1 CONTINUOUS_IMPROVEMENT_ENABLED=false HOST_PLANNER_MODE=off
run_integration 0'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            report = (root / "docs" / "CYCLE_REPORT.md").read_text(encoding="utf-8")
            raw_log = (root / "logs" / "history" / "cycle_0008.integration.log").read_text(encoding="utf-8")
            self.assertEqual(result.stdout.strip(), "OK")
            self.assertIn("instance=64214620", report)
            self.assertIn("logs/history/cycle_0008.integration.log", report)
            self.assertIn("logs/history/cycle_0008.vast.log", report)
            self.assertNotIn("NOISY_TEST_OUTPUT", report)
            self.assertNotIn("\\x1b[", report)
            self.assertIn("NOISY_TEST_OUTPUT", raw_log)

    def test_integration_report_marks_unconfirmed_active_instance_as_failure(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "target"
            target.mkdir()
            (root / "logs" / "history").mkdir(parents=True)
            (root / "docs").mkdir()
            (root / ".CYCLE_COUNT").write_text("9\n", encoding="utf-8")
            (root / ".BUDGET_SPENT_USD").write_text("0\n", encoding="utf-8")
            (root / ".ACTIVE_INSTANCE_ID").write_text("instance-42\n", encoding="utf-8")
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
PROJECT_DIR="{target}"
REPORT_FILE="$FACTORY_DIR/docs/CYCLE_REPORT.md"
TASK_MODE=media SKIP_QA_IN_INTEGRATION=1 CONTINUOUS_IMPROVEMENT_ENABLED=false HOST_PLANNER_MODE=off
run_integration 0'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            report = (root / "docs" / "CYCLE_REPORT.md").read_text(encoding="utf-8")
            self.assertTrue(result.stdout.strip().endswith("ECHEC"))
            self.assertIn("Instance Vast.ai toujours active", report)
            self.assertIn("instance-42", report)
            self.assertIn("Resultat global : ECHEC", report)

    def test_remote_runtime_logs_are_archived_with_cycle_number(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".CYCLE_COUNT").write_text("14\n", encoding="utf-8")
            (root / "logs" / "history").mkdir(parents=True)
            (root / "logs" / "ollama").mkdir()
            sources = {
                root / "logs" / "gpu_task_session.log": "api refused\n",
                root / "logs" / "vast_preflight_last.log": "stage=manifest\n",
                root / "logs" / "vast_failure_last.log": "stage=runtime\n",
                root / "logs" / "ollama" / "ollama.log": "server restarted\n",
            }
            for path, content in sources.items():
                path.write_text(content, encoding="utf-8")
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
archive_vast_cycle_logs'''
            subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertEqual((root / "logs" / "history" / "cycle_0014.gpu.log").read_text(), "api refused\n")
            self.assertEqual((root / "logs" / "history" / "cycle_0014.preflight.log").read_text(), "stage=manifest\n")
            self.assertEqual((root / "logs" / "history" / "cycle_0014.failure.log").read_text(), "stage=runtime\n")
            self.assertEqual((root / "logs" / "history" / "cycle_0014.ollama" / "ollama.log").read_text(), "server restarted\n")

    def test_standalone_cycle_clears_previous_offer_blacklist(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs").mkdir()
            bad = root / "logs" / ".bad_vast_offers"
            bad.write_text("old-offer\\n", encoding="utf-8")
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
acquire_lock() {{ return 0; }}
run_single_cycle() {{ [ -e "$BAD_OFFERS_FILE" ] && echo stale || echo clean; }}
main single'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout.strip(), "clean")

    def test_destroy_instance_clears_marker_only_after_vast_confirms_absence(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        for fail_destroy in (False, True):
            with self.subTest(fail_destroy=fail_destroy), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "logs" / "history").mkdir(parents=True)
                bindir = root / "bin"
                bindir.mkdir()
                state = root / "instance-state"
                state.write_text("active\n", encoding="utf-8")
                vastai = bindir / "vastai"
                vastai.write_text("\n".join([
                    "#!/bin/sh",
                    'if [ "$1" = show ] && [ "$2" = instance ]; then echo \'{"id":"instance-1","start_date":0,"dph_total":0,"actual_status":"running"}\'; exit 0; fi',
                    'if [ "$1" = show ] && [ "$2" = instances ]; then [ "$(cat "$MOCK_STATE")" = active ] && echo \'[{"id":"instance-1","actual_status":"running"}]\' || echo \'[]\'; exit 0; fi',
                    'if [ "$1" = destroy ]; then if [ "$MOCK_DESTROY_FAIL" = true ]; then exit 1; fi; echo absent >"$MOCK_STATE"; exit 0; fi',
                    "exit 2",
                    "",
                ]), encoding="utf-8")
                vastai.chmod(0o755)
                cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
INSTANCE_ID=instance-1 OFFER_ID=offer-1 INSTANCE_DPH=0.65
printf '%s\\n' "$INSTANCE_ID" >"$ACTIVE_INST_FILE"
if destroy_instance; then echo destroyed; else echo unconfirmed; fi
printf 'id=%s\\n' "$INSTANCE_ID"
printf 'marker=%s\\n' "$([ -f "$ACTIVE_INST_FILE" ] && echo present || echo absent)"'''
                env = dict(os.environ, PATH=f"{bindir}:{os.environ.get('PATH', '')}", MOCK_STATE=str(state), MOCK_DESTROY_FAIL=str(fail_destroy).lower(), VAST_DESTROY_VERIFY_INTERVAL_SEC="0")
                result = subprocess.run(["bash", "-c", cmd], env=env, capture_output=True, text=True, check=True)
                values = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
                if fail_destroy:
                    self.assertIn("unconfirmed", result.stdout)
                    self.assertEqual(values["id"], "instance-1")
                    self.assertEqual(values["marker"], "present")
                    trace = (root / "logs" / "history" / "cycle_0000.vast.log").read_text(encoding="utf-8")
                    self.assertIn("event=destroy_unconfirmed", trace)
                else:
                    self.assertIn("destroyed", result.stdout)
                    self.assertEqual(values["id"], "")
                    self.assertEqual(values["marker"], "absent")
                    trace = (root / "logs" / "history" / "cycle_0000.vast.log").read_text(encoding="utf-8")
                    self.assertIn("event=destroy_confirmed", trace)

    def test_unconfirmed_orphan_blocks_new_offer_selection(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs" / "history").mkdir(parents=True)
            (root / ".ACTIVE_INSTANCE_ID").write_text("instance-1\n", encoding="utf-8")
            bindir = root / "bin"
            bindir.mkdir()
            vastai = bindir / "vastai"
            vastai.write_text("\n".join([
                "#!/bin/sh",
                'if [ "$1" = show ] && [ "$2" = instance ]; then echo \'{"id":"instance-1","start_date":0,"dph_total":0,"actual_status":"running"}\'; exit 0; fi',
                'if [ "$1" = show ] && [ "$2" = instances ]; then echo \'[{"id":"instance-1","actual_status":"running"}]\'; exit 0; fi',
                'if [ "$1" = destroy ]; then exit 1; fi',
                "exit 2",
                "",
            ]), encoding="utf-8")
            vastai.chmod(0o755)
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
pick_offer() {{ touch "$FACTORY_DIR/pick-offer-called"; return 0; }}
VAST_DESTROY_VERIFY_INTERVAL_SEC=0
if ensure_warm_instance; then echo ready; else echo blocked; fi
printf 'marker=%s\\n' "$(cat "$ACTIVE_INST_FILE")"
printf 'picked=%s\\n' "$([ -f "$FACTORY_DIR/pick-offer-called" ] && echo yes || echo no)"'''
            env = dict(os.environ, PATH=f"{bindir}:{os.environ.get('PATH', '')}")
            result = subprocess.run(["bash", "-c", cmd], env=env, capture_output=True, text=True, check=True)
            values = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
            self.assertIn("blocked", result.stdout)
            self.assertEqual(values["marker"], "instance-1")
            self.assertEqual(values["picked"], "no")

    def test_gpu_failure_classification_covers_timeouts_ssh_network_apt_and_ollama(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs").mkdir()
            task_log = root / "task.log"
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
task_log="{task_log}"
printf '124=%s\\n' "$(classify_gpu_failure 124 "$task_log")"
printf '255=%s\\n' "$(classify_gpu_failure 255 "$task_log")"
printf '[Session] Arret anticipe : API LLM indisponible\\n' >"$task_log"
printf '143=%s\\n' "$(classify_gpu_failure 143 "$task_log")"
: >"$task_log"
printf '137=%s\\n' "$(classify_gpu_failure 137 "$task_log")"
printf 'fatal: unable to access https://github.com/acme/repo: Could not resolve host\\n' >"$task_log"
printf 'github=%s\\n' "$(classify_gpu_failure 1 "$task_log")"
printf 'E: Failed to fetch https://archive.ubuntu.com [IP: 1.2.3.4]\\n' >"$task_log"
printf 'apt=%s\\n' "$(classify_gpu_failure 1 "$task_log")"
printf 'ERREUR: telechargement du modele echoue\\n' >"$task_log"
printf 'ollama=%s\\n' "$(classify_gpu_failure 1 "$task_log")"'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            reasons = dict(line.split("=", 1) for line in result.stdout.splitlines())
            self.assertIn("budget des workers", reasons["124"])
            self.assertIn("SSH", reasons["255"])
            self.assertIn("API Ollama", reasons["143"])
            self.assertIn("enveloppe totale", reasons["137"])
            self.assertIn("GitHub", reasons["github"])
            self.assertIn("APT", reasons["apt"])
            self.assertIn("assets GitHub/ollama.com", reasons["ollama"])

    def test_runtime_failure_preserves_ollama_image_preference_and_blacklists_offer(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs" / "history").mkdir(parents=True)
            (root / ".VAST_IMAGE_PREFERENCE").write_text("true\n", encoding="utf-8")
            task_log = root / "task.log"
            task_log.write_text("API LLM indisponible: Connection refused\n", encoding="utf-8")
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
OFFER_ID=offer-1 VAST_PREFER_OLLAMA_IMAGE=true
record_remote_gpu_failure 143 "{task_log}"
printf 'preference=%s\\n' "$VAST_PREFER_OLLAMA_IMAGE"
printf 'saved=%s\\n' "$(cat "$VAST_IMAGE_PREFERENCE_FILE")"
printf 'bad=%s\\n' "$(cat "$BAD_OFFERS_FILE")"'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            values = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
            self.assertEqual(values["preference"], "true")
            self.assertEqual(values["saved"], "true")
            self.assertEqual(values["bad"], "offer-1")

    def test_git_checkpoint_requires_gpu_and_integration_success(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{tmp}"
source "{script}"
printf 'valid=%s\\n' "$(cycle_passed_validation 0 OK && echo true || echo false)"
printf 'gpu_failed=%s\\n' "$(cycle_passed_validation 1 OK && echo true || echo false)"
printf 'integration_failed=%s\\n' "$(cycle_passed_validation 0 ECHEC && echo true || echo false)"'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            values = dict(line.split("=", 1) for line in result.stdout.splitlines())
            self.assertEqual(values, {"valid": "true", "gpu_failed": "false", "integration_failed": "false"})

    def test_next_process_loads_persisted_image_preference(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".VAST_IMAGE_PREFERENCE").write_text("false\n", encoding="utf-8")
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}" VAST_PREFER_OLLAMA_IMAGE=true
source "{script}"
printf '%s' "$VAST_PREFER_OLLAMA_IMAGE"'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout, "false")

    def test_ssh_failure_blacklists_offer_then_uses_generic_image_on_new_offer(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs" / "history").mkdir(parents=True)
            bindir = root / "bin"
            bindir.mkdir()
            fixture = root / "offers.json"
            fixture.write_text(json.dumps([
                {"id": "offer-1", "dph_total": 0.65, "num_gpus": 1, "gpu_name": "RTX 5090", "verified": True, "reliability2": 0.999, "inet_down": 1200, "direct_port_count": 1},
                {"id": "offer-2", "dph_total": 0.66, "num_gpus": 1, "gpu_name": "RTX 5090", "verified": True, "reliability2": 0.998, "inet_down": 1100, "direct_port_count": 1},
            ]), encoding="utf-8")
            vastai = bindir / "vastai"
            vastai.write_text("#!/bin/sh" + chr(10) + 'cat "$VAST_FIXTURE"' + chr(10), encoding="utf-8")
            vastai.chmod(0o755)
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}" VAST_PREFER_OLLAMA_IMAGE=true
source "{script}"
create_instance() {{ INSTANCE_ID="instance-$OFFER_ID"; SSH_HOST="host-$OFFER_ID"; SSH_PORT=2200; }}
wait_for_ssh() {{ [ "$OFFER_ID" != "offer-1" ]; }}
preflight_remote_instance() {{ return 0; }}
destroy_instance() {{ INSTANCE_ID=""; return 0; }}
cleanup_orphan_instances() {{ return 0; }}
ensure_warm_instance
printf 'offer=%s preference=%s instance=%s\\n' "$OFFER_ID" "$VAST_PREFER_OLLAMA_IMAGE" "$INSTANCE_ID"
printf 'saved=%s\\n' "$(cat "$VAST_IMAGE_PREFERENCE_FILE")"
printf 'bad=%s\\n' "$(cat "$BAD_OFFERS_FILE")"'''
            env = dict(os.environ, PATH=f"{bindir}:{os.environ.get('PATH', '')}", VAST_FIXTURE=str(fixture), GPU_QUERY="RTX_5090", VAST_STRICT_GPU="true", VAST_MAX_DPH="0.8", MIN_RELIABILITY="0.99", VAST_MIN_INET_DOWN="800")
            result = subprocess.run(["bash", "-c", cmd], env=env, capture_output=True, text=True, check=True)
            values = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
            self.assertEqual(values["offer"], "offer-2 preference=false instance=instance-offer-2")
            self.assertEqual(values["saved"], "false")
            self.assertEqual(values["bad"], "offer-1")

    def test_worker_persists_ollama_logs_on_exit_and_timeout(self) -> None:
        runner = ROOT / "scripts" / "run_gpu_task.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workdir = root / "work"
            diag_tmp = root / "tmp-logs"
            workdir.mkdir()
            diag_tmp.mkdir()
            (diag_tmp / "ollama.log").write_text("".join(f"line-{i}\n" for i in range(1, 251)), encoding="utf-8")
            (diag_tmp / "ollama-watchdog.log").write_text("watchdog restarted server\n", encoding="utf-8")
            env = dict(os.environ, WORKDIR=str(workdir), OLLAMA_DIAGNOSTICS_TMP_DIR=str(diag_tmp), GPU_TASK_LIBRARY_ONLY="1")
            cmd = f'''source "{runner}"
install_ollama_diagnostic_traps
kill -TERM "$$"'''
            result = subprocess.run(["bash", "-c", cmd], env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 143, result.stderr)
            ollama_log = (workdir / "logs" / "ollama" / "ollama.log").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(ollama_log), 200)
            self.assertEqual(ollama_log[0], "line-51")
            self.assertEqual(ollama_log[-1], "line-250")
            self.assertEqual(
                (workdir / "logs" / "ollama" / "ollama-watchdog.log").read_text(encoding="utf-8"),
                "watchdog restarted server\n",
            )

    def test_worker_timeout_uses_remaining_cycle_budget(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{tmp}"
source "{script}"
CYCLE_DURATION_MIN=20 GPU_TASK_WALL_TIMEOUT=""
CYCLE_BUDGET_START_EPOCH=$(( $(date +%s) - 300 ))
remote_task_wall_timeout'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertTrue(895 <= int(result.stdout.strip().removesuffix("s")) <= 900)

    def test_unrelated_github_notice_does_not_switch_gpu_image(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs" / "history").mkdir(parents=True)
            task_log = root / "task.log"
            task_log.write_text("npm notice https://github.com/npm/cli\n", encoding="utf-8")
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
VAST_PREFER_OLLAMA_IMAGE=true
record_remote_gpu_failure 143 "{task_log}"
printf '%s' "$VAST_PREFER_OLLAMA_IMAGE"'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout.strip(), "true")

    def test_supervisor_returns_cycle_failure_to_caller(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1
source "{script}"
set +e
acquire_lock() {{ return 0; }}
run_single_cycle() {{ return 7; }}
main single
printf '%s' "$?"'''
        result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "7")

    def test_successful_gpu_cycle_pulls_code_back_before_incremental_qa(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs" / "history").mkdir(parents=True)
            calls = root / "calls.log"
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
CALLS="{calls}"
check_guards() {{ :; }}
ensure_warm_instance() {{ :; }}
push_code() {{ :; }}
run_remote() {{ :; }}
record_remote_gpu_failure() {{ :; }}
pull_back() {{ printf 'pull_back\\n' >>"$CALLS"; }}
run_incremental_qa() {{ printf 'incremental_qa\\n' >>"$CALLS"; }}
flush_instance_cost() {{ :; }}
record_vast_cycle_event() {{ :; }}
archive_vast_cycle_logs() {{ :; }}
run_integration() {{ echo OK; }}
cycle_passed_validation() {{ return 0; }}
auto_git_checkpoint() {{ :; }}
bump_cycle() {{ :; }}
destroy_instance() {{ :; }}
cleanup() {{ :; }}
current_cycle() {{ echo 0; }}
run_single_cycle false'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(calls.read_text(encoding="utf-8").splitlines(), ["pull_back", "incremental_qa"])

    def test_autonomous_loop_keeps_verified_warm_instance_after_transient_cycle_failure(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs").mkdir()
            events = root / "events.log"
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
EVENTS="{events}"
ATTEMPT=0
AUTONOMOUS_MAX_HOURS=0 MAX_CYCLES=0 MAX_CONSECUTIVE_INFRA_ERRORS=5 CYCLE_COOLDOWN_SEC=0
check_guards() {{ :; }}
instance_is_active() {{ [ "${{1:-}}" = "warm-instance" ]; }}
destroy_instance() {{
  if [ -n "${{INSTANCE_ID:-}}" ]; then
    printf 'destroy_at_attempt_%s\\n' "$ATTEMPT" >>"$EVENTS"
    INSTANCE_ID=""
  fi
}}
run_single_cycle() {{
  ATTEMPT=$((ATTEMPT + 1))
  if [ "$ATTEMPT" -eq 1 ]; then
    INSTANCE_ID=warm-instance KEEP_WARM_ON_EXIT=1
    printf 'INSTANCE_ID=warm-instance\\n' >"$WARM_META_FILE"
    return 1
  fi
  touch "$DONE_FILE"
  return 0
}}
sleep() {{ :; }}
run_autonomous_loop
cat "$EVENTS"'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.strip().splitlines()[-1], "destroy_at_attempt_2")
            self.assertIn("instance chaude conservee", result.stdout)

    def test_autonomous_loop_destroys_warm_instance_at_infrastructure_failure_limit(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs").mkdir()
            events = root / "events.log"
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
EVENTS="{events}"
ATTEMPT=0
AUTONOMOUS_MAX_HOURS=0 MAX_CYCLES=0 MAX_CONSECUTIVE_INFRA_ERRORS=1 CYCLE_COOLDOWN_SEC=0
check_guards() {{ :; }}
instance_is_active() {{ [ "${{1:-}}" = "warm-instance" ]; }}
destroy_instance() {{
  if [ -n "${{INSTANCE_ID:-}}" ]; then
    printf 'destroy_at_attempt_%s\\n' "$ATTEMPT" >>"$EVENTS"
    INSTANCE_ID=""
  fi
}}
run_single_cycle() {{
  ATTEMPT=$((ATTEMPT + 1))
  INSTANCE_ID=warm-instance KEEP_WARM_ON_EXIT=1
  printf 'INSTANCE_ID=warm-instance\\n' >"$WARM_META_FILE"
  printf 'timestamp=now stage=ssh reason=mock infrastructure failure\\n' >"$VAST_FAILURE_FILE"
  return 1
}}
notify_webhook() {{ :; }}
die() {{ touch "$DONE_FILE"; return 0; }}
sleep() {{ :; }}
run_autonomous_loop
cat "$EVENTS"'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.strip().splitlines()[-1], "destroy_at_attempt_1")

    def test_new_single_cycle_clears_stale_warm_exit_flag(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs" / "history").mkdir(parents=True)
            flag = root / "warm-flag"
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
INSTANCE_ID=warm-instance KEEP_WARM_ON_EXIT=1
check_guards() {{ :; }}
ensure_warm_instance() {{ return 1; }}
flush_instance_cost() {{ :; }}
destroy_instance() {{ printf '%s' "$KEEP_WARM_ON_EXIT" >"{flag}"; INSTANCE_ID=""; return 0; }}
archive_vast_cycle_logs() {{ :; }}
run_integration() {{ echo ECHEC; }}
cycle_passed_validation() {{ return 1; }}
bump_cycle() {{ :; }}
if run_single_cycle false; then :; fi
trap - EXIT INT TERM
printf '%s' "$KEEP_WARM_ON_EXIT"'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(result.stdout.strip().endswith("0"), result.stdout)
            self.assertEqual(flag.read_text(encoding="utf-8"), "0")

    def test_pull_back_transfer_failure_is_reported_after_rsync_and_tar_fail(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bindir = root / "bin"
            bindir.mkdir()
            rsync = bindir / "rsync"
            rsync.write_text("#!/bin/sh\\nexit 23\\n", encoding="utf-8")
            rsync.chmod(0o755)
            destination = root / "retrieved"
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
export SYNC_TRANSFER_RETRIES=1 SYNC_RETRY_DELAY_SEC=0
source "{script}"
PATH="{bindir}:$PATH"
SSH_HOST=vast.example GPU_PORT=22
ssh_cmd() {{ return 1; }}
if sync_dir_pull /workspace/worker "{destination}"; then
  printf 'success'
else
  printf 'failure'
fi'''
            result = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.strip(), "failure")
            self.assertTrue(destination.is_dir())

    def test_remote_preflight_probes_runtime_model_and_redirected_assets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bindir = Path(tmp) / "bin"
            bindir.mkdir()
            for name in ("date", "hostname", "uname"):
                source = Path("/usr/bin") / name
                if not source.exists():
                    source = Path("/bin") / name
                (bindir / name).symlink_to(source)
            curl = bindir / "curl"
            curl.write_text('''#!/bin/sh
for url do :; done
case "$url" in *.tgz) echo 404 ;; *manifests*) echo "${MOCK_MANIFEST_STATUS:-200}" ;; *) echo 200 ;; esac
''', encoding="utf-8")
            curl.chmod(0o755)
            env = {"PATH": f"{bindir}", "MOCK_MANIFEST_STATUS": "200"}
            script = ROOT / "scripts" / "vast_remote_preflight.sh"
            bash = shutil.which("bash") or "/bin/bash"
            ok = subprocess.run([bash, str(script), "qwen3-coder:30b"], env=env, capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertIn("PASS stage=ollama_asset_zst", ok.stdout)
            self.assertIn("PASS stage=model_manifest", ok.stdout)
            env["MOCK_MANIFEST_STATUS"] = "000"
            failed = subprocess.run([bash, str(script), "qwen3-coder:30b"], env=env, capture_output=True, text=True)
            self.assertEqual(failed.returncode, 1)
            self.assertIn("FAIL stage=model_manifest", failed.stdout)

    def test_instance_rate_refresh_uses_vast_billed_rate_and_keeps_fallback(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        for actual_rate, expected_rate, expected_status in (
            ("0.2566666667", "0.2566666667", "updated"),
            ("0", "0.2414", "unavailable"),
        ):
            with self.subTest(actual_rate=actual_rate), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                bindir = root / "bin"
                bindir.mkdir()
                vastai = bindir / "vastai"
                vastai.write_text(
                    "#!/bin/sh\n"
                    "[ \"$1\" = show ] && [ \"$2\" = instance ] || exit 2\n"
                    "printf '{\\\"id\\\":\\\"%s\\\",\\\"dph_total\\\":%s}\\n' \"$3\" \"$MOCK_RATE\"\n",
                    encoding="utf-8",
                )
                vastai.chmod(0o755)
                cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
INSTANCE_ID=instance-1
INSTANCE_DPH=0.2414
if refresh_instance_rate; then status=updated; else status=unavailable; fi
printf 'rate=%s\\nstatus=%s\\n' "$INSTANCE_DPH" "$status"'''
                env = dict(os.environ, PATH=f"{bindir}:{os.environ.get('PATH', '')}", MOCK_RATE=actual_rate)
                result = subprocess.run(["bash", "-c", cmd], env=env, capture_output=True, text=True, check=True)
                values = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
                self.assertEqual(values["rate"], expected_rate)
                self.assertEqual(values["status"], expected_status)

    def test_warm_instance_refreshes_rate_before_accounting_idle_time(self) -> None:
        script = ROOT / "scripts" / "vast_supervisor.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".WARM_INSTANCE_META").write_text(
                "INSTANCE_ID=instance-1\nOFFER_ID=offer-1\nSSH_HOST=host.example\n"
                "SSH_PORT=2222\nGPU_PORT=2222\nINSTANCE_DPH=0.2414\n"
                "WARM_CYCLE_USED=0\nWARM_SAVED_EPOCH=1\n",
                encoding="utf-8",
            )
            bindir = root / "bin"
            bindir.mkdir()
            vastai = bindir / "vastai"
            vastai.write_text(
                "#!/bin/sh\n"
                "[ \"$1\" = show ] && [ \"$2\" = instance ] || exit 2\n"
                "printf '{\\\"id\\\":\\\"%s\\\",\\\"dph_total\\\":0.2566666667}\\n' \"$3\"\n",
                encoding="utf-8",
            )
            vastai.chmod(0o755)
            cmd = f'''export SUPERVISOR_LIBRARY_ONLY=1 FACTORY_DIR="{root}"
source "{script}"
ssh_cmd() {{ return 0; }}
preflight_remote_instance() {{ return 0; }}
record_vast_cycle_event() {{ :; }}
ensure_warm_instance >/dev/null
printf 'rate=%s\\n' "$INSTANCE_DPH"'''
            env = dict(os.environ, PATH=f"{bindir}:{os.environ.get('PATH', '')}")
            result = subprocess.run(["bash", "-c", cmd], env=env, capture_output=True, text=True, check=True)
            values = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
            self.assertEqual(values["rate"], "0.2566666667")


if __name__ == "__main__":
    unittest.main(verbosity=2)
