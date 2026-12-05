#!/usr/bin/env python3
"""Non-regression : le snapshot Git distant de vast_supervisor.sh doit produire un HEAD valide.

Incident reel (2026-12-05) : `':!__pycache__'` est refuse par git 2.43 (pathspec magic),
`git add` echouait silencieusement, le depot distant n'avait aucun commit et les worktrees
retombaient en sandbox copiee. Ce test execute la commande exacte du superviseur.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SUPERVISOR = Path(__file__).resolve().parents[2] / "scripts" / "vast_supervisor.sh"


def _snapshot_commands() -> tuple[str, str]:
    text = SUPERVISOR.read_text(encoding="utf-8")
    add = re.search(r"(git (?:-c [^ ]+ )?add -A[^;]*);\s*git commit -q -m 'factory sync snapshot'", text)
    ign = re.search(r"printf '(\\n__pycache__/[^']*)' >> \.gitignore", text)
    assert add and ign, "commande de snapshot introuvable dans vast_supervisor.sh"
    return add.group(1), ign.group(1)


@unittest.skipUnless(shutil.which("git"), "git requis")
class SupervisorSnapshotTests(unittest.TestCase):
    def test_snapshot_creates_head_and_excludes_noise(self) -> None:
        add_cmd, ignore_fmt = _snapshot_commands()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "app.ts").write_text("export {}\n")
            (root / "node_modules" / "x").mkdir(parents=True)
            (root / "node_modules" / "x" / "i.js").write_text("1\n")
            (root / "src" / "__pycache__").mkdir()
            (root / "src" / "__pycache__" / "a.pyc").write_bytes(b"\0")
            (root / "logs").mkdir()
            (root / "logs" / "l.log").write_text("x\n")
            (root / ".env").write_text("SECRET=1\n")
            script = (
                "set -e; git init -q; git config user.name t; git config user.email t@t; "
                f"printf '{ignore_fmt}' >> .gitignore; {add_cmd}; git commit -q -m snap"
            )
            subprocess.run(["bash", "-c", script], cwd=root, check=True, capture_output=True)
            tracked = subprocess.run(
                ["git", "ls-files"], cwd=root, check=True, capture_output=True, text=True
            ).stdout.split()
            self.assertIn("src/app.ts", tracked)
            self.assertFalse([f for f in tracked if "node_modules" in f], tracked)
            self.assertFalse([f for f in tracked if f.endswith(".pyc")], tracked)
            self.assertNotIn(".env", tracked)
            self.assertFalse([f for f in tracked if f.startswith("logs/")], tracked)
            head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True)
            self.assertEqual(head.returncode, 0)

    def test_no_bang_pathspec_shorthand_with_underscore(self) -> None:
        text = SUPERVISOR.read_text(encoding="utf-8")
        self.assertNotIn("':!__", text)


if __name__ == "__main__":
    unittest.main()
