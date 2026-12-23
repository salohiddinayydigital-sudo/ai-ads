"""MCP router javobi: bitta natijaga sig'adi, matnni takrorlamaydi, bajarilmagan ishni "bajarildi" demaydi."""

from __future__ import annotations

import importlib
import json
import unittest

import tests._helpers  # noqa: F401  (tools/ ni sys.path ga qo'shadi)

ml = importlib.import_module("market_locale")
ss = importlib.import_module("skill-search")
srv = importlib.import_module("tyrion-mcp-server")

QUERIES = (
    "kecha 40 dollar yedi 1 ta lid berdi, nima qilay",
    "yangi mijoz uchun to'liq strategiya, auditoriya, kreativ va tracking tayyorla",
    "аудит google ads и meta, найти слив бюджета",
    "raqobatchilar reklamasini tahlil qil",
)


def ask(query: str, **args) -> dict:
    return srv.call_tool("tyrion_universal_router", {"query": query, **args})


class RouterReplyTests(unittest.TestCase):
    def test_reply_fits_one_tool_result_in_every_mode(self) -> None:
        for query in QUERIES:
            for args in ({}, {"context_mode": "full"}, {"execute": True}, {"reroute_with": "pixel ishlamayapti"}):
                reply = ask(query, **args)
                size = len(json.dumps(reply, ensure_ascii=False, indent=2))
                self.assertLessEqual(size, srv.ROUTER_MAX_CHARS, (query, args))
                self.assertTrue(reply.get("route_plan", reply)["primary_agent"])

    def test_step_down_is_said_aloud(self) -> None:
        reply = ask(QUERIES[1], context_mode="full")
        self.assertNotEqual(reply["context_mode"], "full")
        self.assertIn("sig'madi", reply["reply_size_note"])
        self.assertNotIn("reply_size_note", ask(QUERIES[0], context_mode="manifest"))

    def test_slimming_loses_no_text(self) -> None:
        plan = ss.route_task(QUERIES[0], load=True, context_mode="full")
        slim = ss.slim_context(plan)
        bundle = slim["loaded_context"]["compiled_context_package"]["full_markdown_bundle"]
        seen = 0
        for key, items in plan["loaded_context"].items():
            for before, after in zip(items, slim["loaded_context"][key]) if isinstance(items, list) else ():
                for field in ("content", "body_markdown"):
                    if isinstance(before, dict) and before.get(field):
                        seen += 1
                        self.assertTrue(after.get(field) == before[field] or before[field].strip() in bundle, before.get("path"))
        self.assertGreater(seen, 3)
        self.assertLess(len(json.dumps(slim)), len(json.dumps(plan)) / 2)

    def test_execute_does_not_invent_inputs_or_claim_finished_work(self) -> None:
        rep = ss.execute_task("break-even roas hisobla")
        text = json.dumps({k: v for k, v in rep.items() if k != "route_plan"}, ensure_ascii=False)
        self.assertNotIn("breakeven_cpa", text)
        self.assertEqual(rep["execution_status"], "ready_for_conductor")
        calc = next(t for t in rep["deterministic_tool_outputs"] if t["tool"] == "tools/calculator.py")
        self.assertEqual((calc["status"], calc["needs"][:4]), ("needs_input", "narx"))

    def test_primary_skill_is_never_cut(self) -> None:
        for query in ("Instagram uchun bir oylik kontent reja tayyorla", "meta ads audit", "5 ta reklama matni yoz", "reels ssenariy yoz"):
            plan = ss.route_task(query, load=True, context_mode="progressive")
            first = plan["loaded_context"]["loaded_skills"][0]
            self.assertEqual((first["name"], first["truncated"]), (plan["required_skills"][0], False), query)

    def test_short_money_complaint_is_understood(self) -> None:
        for query in ("kecha 40 dollar yedi", "вчера слил 50 долларов", "yesterday spent $40"):
            self.assertEqual(ss.route_task(query, load=False, context_mode="manifest")["primary_agent"], "daily-optimizer", query)
        self.assertEqual(ss.route_task("kecha 40 dollarga kitob oldim", load=False, context_mode="manifest")["status"], "out_of_scope")

    def test_everyday_short_complaints_reach_a_specialist(self) -> None:
        """Bir-uch so'zli shikoyat "mavzudan tashqari" deb qaytmasin; oddiy turmush gapi esa ichkariga kirmasin."""
        for query, agent in (("мало заявок с сайта", "funnel-cro-doctor"), ("saytdan ariza kam", "funnel-cro-doctor"), ("website gets traffic but no orders", "funnel-cro-doctor"),
                             ("нет продаж", "funnel-cro-doctor"), ("сайт посещают но не покупают", "funnel-cro-doctor"), ("lid yo'q", "daily-optimizer"),
                             ("заявки перестали идти", "daily-optimizer"), ("orders dropped this week", "daily-optimizer"), ("chastota baland", "daily-optimizer"),
                             ("reklama aylanmayapti", "daily-optimizer"), ("pul ketyapti natija yo'q", "daily-optimizer"), ("direktga hech kim yozmayapti", "daily-optimizer"),
                             ("мало просмотров рилс", "content-planner"), ("kursga o'quvchi yig'ish", "strategist"), ("нужны пациенты в стоматологию", "strategist"),
                             ("сколько тратить на рекламу", "budget-analyst")):
            self.assertEqual(ss.route_task(query, load=False, context_mode="manifest")["primary_agent"], agent, query)
        for query in ("choy yo'q", "нет времени", "мало сна", "uyda odam yo'q", "suv kelmayapti", "температура высокая", "the bus is not coming"):
            self.assertNotEqual(ss.route_task(query, load=False, context_mode="manifest")["status"], "ready", query)

    def test_specialist_gets_its_own_tool(self) -> None:
        for agent, names in ss.AGENT_TOOLS.items():
            self.assertTrue((ss.VAULT / "agents" / f"{agent}.md").is_file(), agent)
            for name in names:
                self.assertTrue((ss.VAULT / "tools" / f"{name}.py").is_file(), name)
        plan = ss.route_task(QUERIES[0], load=False, context_mode="manifest")
        self.assertIn("tools/ad-export-analyzer.py", plan["tools_to_use"])

    def test_currency_named_in_the_request_wins(self) -> None:
        for text, code in (("kecha 40 dollar yedi", "USD"), ("kuniga 100$ sarflayman", "USD"), ("5 mln so'm byudjet", "UZS"),
                           ("50 тыс. сум в день", "UZS"), ("€20 per day", "EUR"), ("sum up my results", None),
                           ("100 dollar yoki 1 mln so'm", None), ("сумма заказа", None)):
            self.assertEqual(ml.named_currency(text), code, text)
        found = ml.detect_market("kecha 40 dollar yedi", detected_lang="uz_latin")
        self.assertEqual((found["market_id"], found["currency"]), ("uz", "USD"))


if __name__ == "__main__":
    unittest.main()
