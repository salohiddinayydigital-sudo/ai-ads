"""Audit 2026-12 #15/#16/#17: plagin ildizi toza; .mcp.json to'g'ridan-to'g'ri launcher; push.sh xavfsiz."""

from __future__ import annotations

import unittest

from tests._helpers import VAULT


class RootLayoutTests(unittest.TestCase):
    def test_maintainer_reports_moved_to_docs_history(self) -> None:
        for name in ("OVERNIGHT_REPORT.md", "AGENTS_FULL_UPGRADE_REPORT.md", "VIDEO_UPGRADE_REPORT.md"):
            self.assertFalse((VAULT / name).exists(), f"{name} ildizda qolmasligi kerak")
            self.assertTrue((VAULT / "docs" / "history" / name).is_file(), name)


class PushScriptTests(unittest.TestCase):
    def test_no_remote_overwrite_no_tags_consistent_steps(self) -> None:
        import re
        for rel in ("push.sh", "push.ps1"):
            txt = (VAULT / rel).read_text(encoding="utf-8")
            self.assertNotIn("remote set-url", txt, rel)
            self.assertNotIn("--tags", txt, rel)
            self.assertNotIn("--force", txt, rel)
            steps = [(int(a), int(b)) for a, b in re.findall(r"\[(\d+)/(\d+)\]", txt)]
            self.assertEqual([a for a, _ in steps], list(range(1, len(steps) + 1)), f"{rel}: qadam raqamlari ketma-ket emas {steps}")
            self.assertEqual({b for _, b in steps}, {len(steps)}, f"{rel}: jami {steps}")

    def test_push_sh_keeps_existing_origin_in_a_real_repo(self) -> None:
        import shutil, subprocess, tempfile
        from pathlib import Path
        if not shutil.which("git") or not shutil.which("bash"):
            self.skipTest("git/bash kerak")
        if __import__("os").name == "nt":
            self.skipTest("push.sh POSIX skripti; Windows'da bash yo'l formati boshqacha (statik test hamma joyda ishlaydi)")
        txt = (VAULT / "push.sh").read_text(encoding="utf-8")
        tail = txt[txt.index('REMOTE_URL="${1:-'):]
        with tempfile.TemporaryDirectory() as tmp:
            bare = Path(tmp) / "bare.git"
            subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
            work = Path(tmp) / "w"
            work.mkdir()
            env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t", "PATH": __import__("os").environ["PATH"], "HOME": tmp}
            run = lambda *a: subprocess.run(a, cwd=work, env=env, check=True, capture_output=True, text=True)
            run("git", "init", "-q", "-b", "feature")
            run("git", "commit", "-q", "--allow-empty", "-m", "x")
            run("git", "tag", "v-local")
            run("git", "remote", "add", "origin", str(bare))
            script = work / "tail.sh"
            script.write_text("set -euo pipefail\n" + tail, encoding="utf-8")
            res = subprocess.run(["bash", str(script)], cwd=work, env=env, capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(run("git", "remote", "get-url", "origin").stdout.strip(), str(bare))  # qayta yozilmadi
            self.assertIn("o'zgartirilmaydi", res.stdout)
            refs = subprocess.run(["git", "--git-dir", str(bare), "for-each-ref"], capture_output=True, text=True).stdout
            self.assertIn("refs/heads/feature", refs)
            self.assertNotIn("v-local", refs)  # teglar yuborilmadi


if __name__ == "__main__":
    unittest.main()
