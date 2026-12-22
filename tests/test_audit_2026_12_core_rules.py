"""Audit 2026-12 #3: plagin rejimida CLAUDE.md yuklanmaydi — asosiy qoidalar tyrion SKILL.md ichida bo'lishi shart."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent


class CoreRulesInSkillTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = (VAULT / "skills" / "tyrion" / "SKILL.md").read_text(encoding="utf-8")

    def test_three_rule_files_are_summarised(self) -> None:
        for rule in ("rules/00-manba.md", "rules/40-xavfsizlik-va-hisob.md", "rules/50-topshirish-dod.md"):
            self.assertIn(rule, self.text)
            self.assertTrue((VAULT / rule).is_file())

    def test_evidence_labels_match_rule_file(self) -> None:
        manba = (VAULT / "rules" / "00-manba.md").read_text(encoding="utf-8")
        labels = set(re.findall(r"^\| `([A-Z_]+)` \|", manba, re.M))
        self.assertTrue(labels)
        for label in labels:
            self.assertIn(label, self.text, f"{label} SKILL.md da yo'q")

    def test_safety_gate_points_present(self) -> None:
        for needle in ("read-only", "explicit", "+20%", "tyrion_spend_guard", "untrusted", "secrets"):
            self.assertIn(needle, self.text)

    def test_section_is_compact(self) -> None:
        sec = self.text.split("## 0a.", 1)[1].split("## 0.", 1)[0]
        self.assertLess(len(sec), 3500)


if __name__ == "__main__":
    unittest.main()
