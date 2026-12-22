"""Audit 2026-12 #9: umumiy bir so'zli triggerlar audit skilini "yutib yubormasligi" kerak."""

from __future__ import annotations

import importlib
import re
import sys
import unittest
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(VAULT / "tools"))

GENERIC = {"reklama", "реклама", "meta ads", "instagram reklama", "фейсбук реклама", "мета реклама", "conductor"}


class TriggerBreadthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ss = importlib.import_module("skill-search")

    def test_audit_skill_has_no_generic_triggers(self) -> None:
        skill = next(s for s in self.ss.load_skills() if s["name"] == "audit")
        trig = {t.lower() for t in skill["triggers"]}
        self.assertEqual(trig & GENERIC, set())

    def _skills(self, q: str) -> list[str]:
        return self.ss.route_task(q, load=False, context_mode="manifest")["required_skills"]

    def test_writing_requests_route_to_creative_not_audit(self) -> None:
        for q in ("reklama uchun matn yoz", "реклама для кофейни: напиши текст",
                  "meta ads uchun kreativ g'oyalar ber", "instagram reklama posti yoz"):
            sk = self._skills(q)
            self.assertIn("creative", sk, q)
            self.assertNotIn("audit", sk, q)

    def test_real_audit_requests_still_route_to_audit(self) -> None:
        for q in ("meta ads audit qil", "google ads audit qil", "reklama akkaunti auditi", "реклама аудит аккаунта"):
            self.assertIn("audit", self._skills(q), q)

    def test_search_terms_go_to_the_search_skill(self) -> None:
        # v10: qidiruv so'rovlari uchun alohida skill bor; umumiy audit emas
        self.assertIn("search", self._skills("google ads search terms tahlil"))

    def test_budget_request_still_budget(self) -> None:
        self.assertIn("budget", self._skills("meta ads kampaniya byudjeti qancha bo'lsin"))


if __name__ == "__main__":
    unittest.main()
