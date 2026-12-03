#!/usr/bin/env python3
import os
import subprocess
import sys
import time
from pathlib import Path

WORKDIR = Path(os.environ.get("WORKDIR", "/workspace"))
MAX_LOOP_ITER = int(os.environ.get("MAX_LOOP_ITER", "10"))
LOG_DIR = WORKDIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "gpu_dev_loop.log"


def log(message: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def run_unit_tests() -> tuple[bool, str]:
    if subprocess.run(
        ["python3", "-c", "import pytest"], capture_output=True
    ).returncode == 0:
        proc = subprocess.run(
            ["python3", "-m", "pytest", "tests/unit", "-q"],
            cwd=WORKDIR,
            capture_output=True,
            text=True,
        )
        return proc.returncode == 0, proc.stdout + proc.stderr
    proc = subprocess.run(
        ["bash", "-c", 'for t in tests/unit/*; do [ -e "$t" ] || continue; if [ -x "$t" ]; then "$t" || exit 1; fi; done'],
        cwd=WORKDIR,
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0, proc.stdout + proc.stderr


def main() -> int:
    sprint = WORKDIR / "docs" / "NEXT_SPRINT.md"
    log(f"Demarrage de la boucle dev (max {MAX_LOOP_ITER} iterations)")
    if sprint.exists():
        excerpt = sprint.read_text(encoding="utf-8")[:500]
        log("Sprint lu : " + excerpt.replace("\n", " "))
    for iteration in range(1, MAX_LOOP_ITER + 1):
        ok, output = run_unit_tests()
        log(f"Iteration {iteration}/{MAX_LOOP_ITER} : {'OK' if ok else 'ECHEC'}")
        if ok:
            log("Tests unitaires valides sur le GPU")
            return 0
        log("Derniere sortie des tests :\n" + output[-2000:])
        time.sleep(2)
    log("Nombre max d'iterations atteint sans succes complet")
    return 1


if __name__ == "__main__":
    sys.exit(main())
