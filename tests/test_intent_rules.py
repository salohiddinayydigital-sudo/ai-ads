"""Maqsad qoidalari (tools/intent_rules.py), so'zlashuv tili va routerning halol "ishonchim past" belgisi."""

from __future__ import annotations

import importlib
import json
import unittest

from tests._helpers import VAULT

intents = importlib.import_module("intent_rules")
ss = importlib.import_module("skill-search")
skill_eval = importlib.import_module("skill-eval")


class IntentRuleTests(unittest.TestCase):
    def test_rules_point_to_real_agents_and_skills(self) -> None:
        agents = {p.stem for p in (VAULT / "agents").glob("*.md")}
        skills = {p.parent.name for p in (VAULT / "skills").glob("*/SKILL.md")}
        self.assertEqual(intents.validate(agents, skills), [])

    def test_spoken_uzbek_is_understood(self) -> None:
        for query, agent in (
            ("kecha 40 dollar yedi 1 ta lid berdi nma qilay", "daily-optimizer"),
            ("odamlar yozyapti lekin sotib olmayapti", "funnel-cro-doctor"),
            ("gugl reklamada keraksiz sozlarga pul ketvotti", "search-query-analyst"),
            ("мижозлар қимматсиниб кетиб қоляпти", "sales-closer"),
            ("klient nega qimmat deb urushvotti", "client-comms-lead"),
        ):
            with self.subTest(query=query):
                hit = intents.match(query)
                self.assertIsNotNone(hit)
                self.assertEqual(hit["agent"], agent)

    def test_unrelated_text_matches_nothing(self) -> None:
        for query in ("palov retsepti", "havo qanday bugun toshkentda", "python da funksiya yozib ber"):
            with self.subTest(query=query):
                self.assertIsNone(intents.match(query))


class AgentChoiceTests(unittest.TestCase):
    def _plan(self, query: str) -> dict:
        return ss.route_task(query, load=False, context_mode="manifest")

    def test_named_rule_is_visible_and_trusted(self) -> None:
        choice = self._plan("minus so'zlar ro'yxatini tayyorla")["agent_choice"]
        self.assertEqual((choice["basis"], choice["trust"], choice["rule"]), ("intent_rule", "high", "negatives"))
        self.assertNotIn("roster", choice)

    def test_word_similarity_hands_the_choice_to_the_model(self) -> None:
        plan = self._plan("make my ad less boring")
        choice = plan["agent_choice"]
        self.assertEqual(choice["trust"], "low")
        self.assertEqual(set(choice["roster"]), {p.stem for p in (VAULT / "agents").glob("*.md")})
        self.assertNotEqual(plan["routing_confidence"]["level"], "high")

    def test_out_of_scope_still_offers_the_roster(self) -> None:
        plan = self._plan("people add to cart then vanish")
        self.assertEqual(plan["agent_choice"]["trust"], "low")
        self.assertIn("funnel-cro-doctor", plan["agent_choice"]["roster"])


class GoldenSetTests(unittest.TestCase):
    def test_accuracy_does_not_regress(self) -> None:
        res = skill_eval.run_golden()
        for name, s in res["sets"].items():
            with self.subTest(set=name):
                if name in res["measured_only"]:
                    self.assertGreaterEqual(s["accuracy_pct"], 50)
                    self.assertGreaterEqual(s["high_trust_correct"] / s["high_trust"], 0.8)
                else:
                    self.assertGreaterEqual(s["accuracy_pct"], 95)

    def test_expected_agents_exist(self) -> None:
        agents = {p.stem for p in (VAULT / "agents").glob("*.md")} | {"-"}
        data = json.loads((VAULT / "evals" / "router-golden.json").read_text(encoding="utf-8"))
        for name in (k for k in data if k != "_about"):
            for row in data[name]:
                self.assertLessEqual(set(row["agent"]), agents, row["q"])


if __name__ == "__main__":
    unittest.main()
