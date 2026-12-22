"""Router niyat va scope regressiyalari (v8.3.2): A/B test, landing CRO, qurish niyati, agent-trigger scope-darvozasi."""

from __future__ import annotations

import importlib
import unittest

from tests._helpers import VAULT  # noqa: F401  (tools/ ni sys.path ga qo'shadi)

ss = importlib.import_module("skill-search")

# (so'rov, kutilgan primary agent, kutilgan birinchi skill yoki None)
CASES = [
    ("A/B test natijasi statistik ahamiyatli mi", "data-analyst", "experiments"),
    ("test natijasi qaysi variant yutdi", "data-analyst", "experiments"),
    ("landing sahifa konversiyasi past", "funnel-cro-doctor", "funnel"),
    ("Telegram Ads kampaniya tuz", "campaign-launcher", "strategy"),
    ("сделай план запуска для интернет-магазина", "campaign-launcher", "strategy"),
    ("CBO yoki ABO tanlash naming", "campaign-launcher", None),
    ("bozor tadqiqoti va custdev savollari", "research-verifier", None),
    ("release tekshir skill sifati", "release-verifier", None),
    ("ads ban appeal rus tilida", "account-recovery-specialist", None),
    ("reklamalarim charchadi frequency 4.5", "creative-strategist", None),
    ("dm qualification script", "funnel-cro-doctor", None),
    # audit niyati saqlanadi: qurish fe'li yo'q yoki audit fe'li bor
    ("Google Ads search terms wasted spend", "search-query-analyst", "search"),  # v10: alohida mutaxassis
    ("Telegram Ads kampaniya audit qil", "platform-auditor", "audit"),
    # v9: CPL/CPA spike phrased with words in between still reaches the daily optimizer
    ("Meta reklamamda CPL 3 baravar oshdi nima qilay", "daily-optimizer", None),
    ("lid narxi kecha keskin oshdi", "daily-optimizer", None),
    ("CPA 2 marta oshdi", "daily-optimizer", None),
    ("Почему CPL вырос в 2 раза", "daily-optimizer", None),
    ("Meta ads audit qil", "platform-auditor", "audit"),
]


class TriggerMatchStrengthTests(unittest.TestCase):
    def _m(self, trigger: str, query: str) -> int:
        norm_q = ss.normalize_multilingual_text(query)
        return ss.trigger_match_strength(trigger, norm_q, ss.tokens(query))

    def test_verbatim_phrase_is_strongest(self) -> None:
        self.assertEqual(self._m("cpl oshib ketdi", "bugun cpl oshib ketdi"), 2)

    def test_words_in_order_with_small_gap(self) -> None:
        self.assertEqual(self._m("cpl oshdi", "CPL 3 baravar oshdi"), 1)
        self.assertEqual(self._m("lid narxi oshdi", "lid narxi kecha keskin oshdi"), 1)

    def test_suffix_tolerance(self) -> None:
        self.assertEqual(self._m("lid narxi oshdi", "lidlar narxlari oshdi"), 1)

    def test_gap_too_large_or_wrong_order_does_not_match(self) -> None:
        self.assertEqual(self._m("cpl oshdi", "cpl bugun ertalab kechqurun yana oshdi"), 0)
        self.assertEqual(self._m("cpl oshdi", "oshdi cpl"), 0)

    def test_single_word_and_short_triggers_need_verbatim(self) -> None:
        self.assertEqual(self._m("pulse", "pulsex tahlil"), 2)  # substring, as before
        self.assertEqual(self._m("cpl", "cpl oshdi"), 0)  # under 4 chars never matches
        self.assertEqual(self._m("triage", "ertalab tekshir"), 0)


class RouterIntentTests(unittest.TestCase):
    def test_cases(self) -> None:
        for query, agent, skill in CASES:
            with self.subTest(query=query):
                plan = ss.route_task(query, load=False, context_mode="manifest")
                self.assertIn(plan["status"], ("ready", "fallback_ready"))
                self.assertEqual(plan["primary_agent"], agent)
                if skill:
                    self.assertEqual(plan["required_skills"][0], skill)

    def test_short_uzbek_sentences_detected_as_uzbek(self) -> None:
        for q in ("akkauntim bloklandi apellyatsiya yoz", "landing sahifa konversiyasi past", "UZS byudjet 5 mln break-even ROAS",
                  "CPA 2 marta oshdi", "hozirgi versiya yaxshi yoki yangi"):
            with self.subTest(query=q):
                self.assertEqual(ss.detect_language(q), "uz_latin")

    def test_uzbek_cyrillic_without_special_letters_vs_russian(self) -> None:
        for q, lang in (("Менга реклама стратегияси керак", "uz_cyrillic"), ("Лидларни топ ва текшир", "uz_cyrillic"),
                        ("Сделай топ креативов для Meta", "ru"), ("Мне нужен отчёт по рекламе", "ru"),
                        ("Create a campaign plan for a dental clinic", "en")):
            with self.subTest(query=q):
                self.assertEqual(ss.detect_language(q), lang)

    def test_out_of_scope_still_blocked(self) -> None:
        for q in ("python kod yozib ber", "bugun ob-havo qanday", "salom"):
            with self.subTest(query=q):
                plan = ss.route_task(q, load=False, context_mode="manifest")
                self.assertEqual(plan["status"], "out_of_scope")
                self.assertEqual(plan["primary_agent"], "")

    def test_every_agent_trigger_routes_to_its_owner(self) -> None:
        """Butun trigger iborasi bo'lgan so'rov boshqa agentga ketmasligi kerak (gate'dan o'tmagan juda qisqa iboralar bundan mustasno)."""
        for name, agent in ss.load_agents().items():
            for trig in agent["triggers"]:
                with self.subTest(agent=name, trigger=trig):
                    got = ss.route_task(trig, load=False, context_mode="manifest")["primary_agent"]
                    self.assertIn(got, (name, ""))

    def test_explicit_agent_hint_beats_build_bias(self) -> None:
        plan = ss.route_task("Meta Ads strategiya tuz", agent_hint="platform-auditor", load=False, context_mode="manifest")
        self.assertEqual(plan["primary_agent"], "platform-auditor")


if __name__ == "__main__":
    unittest.main()
