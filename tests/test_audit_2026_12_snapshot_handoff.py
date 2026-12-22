"""Audit 2026-12 #5: subagentlar jonli Meta ma'lumotini o'zi olmaydi — asosiy sessiya snapshot yo'lini beradi; yozish asboblari yo'q."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
WRITE_RE = re.compile(r"ads_(create|update|activate|duplicate|delete|boost|finalize|creative|catalog|pixel|dataset|experiment|permission)|assets_(create|upload)|labels_manage")


class SnapshotHandoffTests(unittest.TestCase):
    def test_skill_documents_main_session_pull_and_snapshot_handoff(self) -> None:
        text = (VAULT / "skills" / "tyrion" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("The main session pulls the data", text)
        self.assertIn("snapshot:", text)
        self.assertIn("Write tools are never added to any agent", text)

    def test_no_agent_has_ad_platform_write_tool(self) -> None:
        for f in (VAULT / "agents").glob("*.md"):
            line = next((l for l in f.read_text(encoding="utf-8").splitlines() if l.startswith("tools:")), "")
            self.assertIsNone(WRITE_RE.search(line), f.name)


if __name__ == "__main__":
    unittest.main()
