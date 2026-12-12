"""Audit 2026-12 #15/#16/#17: plagin ildizi toza; .mcp.json to'g'ridan-to'g'ri launcher; push.sh xavfsiz."""

from __future__ import annotations

import unittest

from tests._helpers import VAULT


class RootLayoutTests(unittest.TestCase):
    def test_maintainer_reports_moved_to_docs_history(self) -> None:
        for name in ("OVERNIGHT_REPORT.md", "AGENTS_FULL_UPGRADE_REPORT.md", "VIDEO_UPGRADE_REPORT.md"):
            self.assertFalse((VAULT / name).exists(), f"{name} ildizda qolmasligi kerak")
            self.assertTrue((VAULT / "docs" / "history" / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
