"""Maqsad qoidalari (tools/intent_rules.py), so'zlashuv tili va routerning halol "ishonchim past" belgisi."""

from __future__ import annotations

import importlib
import json
import unittest
from unittest import mock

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
                self.assertGreaterEqual(s["high_trust_correct"] / s["high_trust"], 0.8)
                if name in res["measured_only"] or name == "dev2":
                    self.assertGreaterEqual(s["accuracy_pct"], 45)
                    self.assertGreaterEqual(s["named"] / s["total"], 0.7)  # javobda to'g'ri mutaxassis nomi bor
                else:
                    self.assertGreaterEqual(s["accuracy_pct"], 95)


class ExampleBankTests(unittest.TestCase):
    """tools/router_examples.py: qoida topilmaganda eng o'xshash namunaviy savollar nomzod beradi."""

    def setUp(self) -> None:
        self.ex = importlib.import_module("router_examples")

    def test_measured_only_questions_never_enter_the_bank(self) -> None:
        golden = json.loads((VAULT / "evals" / "router-golden.json").read_text(encoding="utf-8"))
        bank = {q for q, _agents in self.ex.load_bank()}
        for name in golden["_about"]["measured_only"]:
            self.assertFalse(bank & {r["q"] for r in golden[name]}, name)
        self.assertEqual(set(golden) - {"_about"}, {*golden["_about"]["tuned"], *golden["_about"]["measured_only"]})

    def test_bank_covers_every_specialist_with_a_real_skill(self) -> None:
        names = {p.stem for p in (VAULT / "agents").glob("*.md")} - {"README"}
        data = json.loads(self.ex.EXAMPLES_FILE.read_text(encoding="utf-8"))["examples"]
        self.assertEqual(set(data) - {"-"}, names)
        self.assertEqual(set(self.ex.MAIN_SKILL), names)
        for skill in self.ex.MAIN_SKILL.values():
            self.assertTrue((VAULT / "skills" / skill / "SKILL.md").is_file(), skill)
        questions = [q for qs in data.values() for q in qs]
        self.assertEqual(len(questions), len(set(questions)))

    def test_new_wording_finds_the_specialist(self) -> None:
        for q, want in (("tayyor rasmim bor, reklamani qanaqa qilib yoqsam bo'ladi", "campaign-launcher"),
                        ("клиент узнал цену и молчит", "sales-closer"), ("блогер қиз сторисга 200 доллар сўраяпти", "influencer-planner")):
            with self.subTest(q=q):
                self.assertIn(want, self.ex.top(q))

    def test_nonsense_gives_no_candidates(self) -> None:
        self.assertEqual(self.ex.rank("zzz qqq unknown holographic billboard telemetry xyz"), [])
        self.assertEqual(self.ex.rank(""), [])

    def test_measuring_does_not_count_the_question_itself(self) -> None:
        q = "qaysi so'zlarni minusga qo'yay"
        full = self.ex.rank(q)
        with self.ex.hidden(q):
            self.ex.rank(q)
        self.assertEqual(self.ex.rank(q), full)

    def test_damaged_bank_falls_back_quietly(self) -> None:
        with mock.patch.object(self.ex, "EXAMPLES_FILE", VAULT / "yoq.json"), mock.patch.object(self.ex, "GOLDEN_FILE", VAULT / "yoq.json"):
            self.assertEqual(self.ex.load_bank(), [])

    def test_a_guess_names_candidates_even_when_out_of_scope(self) -> None:
        ss = importlib.import_module("skill-search")
        plan = ss.route_task("первый урок бесплатно уже никого не цепляет, что предложить родителям", load=False, context_mode="manifest")
        self.assertEqual(plan["agent_choice"]["trust"], "low")
        self.assertIn("strategist", plan["agent_choice"]["candidates"])

    def test_expected_agents_exist(self) -> None:
        agents = {p.stem for p in (VAULT / "agents").glob("*.md")} | {"-"}
        data = json.loads((VAULT / "evals" / "router-golden.json").read_text(encoding="utf-8"))
        for name in (k for k in data if k != "_about"):
            for row in data[name]:
                self.assertLessEqual(set(row["agent"]), agents, row["q"])


if __name__ == "__main__":
    unittest.main()
