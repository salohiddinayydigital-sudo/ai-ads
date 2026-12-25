"""Audit 2026-12 #4: Python 3.10+ yo'q bo'lsa SessionStart aniq xabar chiqarishi kerak (jim yiqilmasligi)."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
LAUNCHER = VAULT / "hooks" / "run-hook.cjs"
NODE = shutil.which("node")


@unittest.skipUnless(NODE, "node kerak")
class NoPythonTests(unittest.TestCase):
    def _run(self, mode: str, tmp: str) -> subprocess.CompletedProcess:
        bin_dir = Path(tmp) / "bin"
        bin_dir.mkdir()
        os.symlink(NODE, bin_dir / "node") if os.name != "nt" else shutil.copy(NODE, bin_dir / "node.exe")
        env = {"PATH": str(bin_dir), "TMPDIR": tmp, "TEMP": tmp, "TMP": tmp, "HOME": tmp,
               "CLAUDE_PLUGIN_ROOT": str(VAULT), "CLAUDE_PROJECT_DIR": tmp}
        if os.name == "nt":  # Node 24 aborts at start without it (CSPRNG lookup); every real Windows process has it
            env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", r"C:\Windows")
        return subprocess.run([str(bin_dir / "node"), str(LAUNCHER), mode], cwd=tmp, env=env, input="{}",
                              capture_output=True, text=True, encoding="utf-8", timeout=60)

    def test_brief_prints_install_instruction(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            res = self._run("brief", tmp)
            self.assertEqual(res.returncode, 0, res.stderr)
            out = res.stdout
            self.assertIn("Python 3.10+", out)
            self.assertIn("winget install Python.Python.3.12", out)
            self.assertIn("brew install python", out)
            self.assertIn("topilmadi", out)      # o'zbekcha
            self.assertIn("not found", out)       # inglizcha

    def test_other_hooks_stay_non_blocking(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            res = self._run("guard", tmp)
            self.assertEqual(res.returncode, 0)

    def test_skill_tells_model_to_say_so(self) -> None:
        text = (VAULT / "skills" / "tyrion" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Python 3.10+ topilmadi", text)
        self.assertIn("winget install Python.Python.3.12", text)
        self.assertIn("Do not silently work on without the tools", text)


if __name__ == "__main__":
    unittest.main()
