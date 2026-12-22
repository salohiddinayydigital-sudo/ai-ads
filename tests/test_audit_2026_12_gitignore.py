"""Audit 2026-12 #7: mijoz ma'lumoti papkalari .gitignore da (examples/ saqlanadi)."""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent


def ignored(path: str) -> bool:
    return subprocess.run(["git", "check-ignore", "-q", path], cwd=VAULT).returncode == 0


class GitignoreClientDataTests(unittest.TestCase):
    def test_client_data_ignored(self) -> None:
        for p in ("clients/acme/data/raw/x.json", "outputs/acme/2026-01-01-meta-audit.md",
                  ".tyrion/MEMORY.md", "journal/acme.md"):
            self.assertTrue(ignored(p), p)

    def test_examples_kept(self) -> None:
        for p in ("examples/demo-brand/BRIEF.md", "examples/demo-brand/outputs/demo-audit-report.md",
                  "examples/demo-brand/journal.md"):
            self.assertFalse(ignored(p), p)

    def test_no_tracked_file_is_ignored(self) -> None:
        res = subprocess.run(["git", "ls-files", "-ci", "--exclude-standard"], cwd=VAULT,
                             capture_output=True, text=True)
        self.assertEqual(res.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
