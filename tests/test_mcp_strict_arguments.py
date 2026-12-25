"""MCP asboblari noto'g'ri argumentni jim yutmasligi kerak: aks holda so'ralganidan boshqa narsa hisoblanadi.

Haqiqiy holatlar: `budget: 20` yuborilganda reja $100 dan tuzilardi (maydon nomi `daily_budget`), `margin_pct: 0.4`
maqsadli CPA ni $0.00 qilardi, noma'lum nisha jimgina "ecom" bo'lib ketardi.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

VAULT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(VAULT / "tools"))
import tyrion_core as tcore  # noqa: E402

_spec = importlib.util.spec_from_file_location("tyrion_mcp_strict", VAULT / "tools" / "tyrion-mcp-server.py")
mcp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mcp)


class ArgumentTests(unittest.TestCase):
    def refused(self, tool: str, args: dict, *needles: str) -> None:
        with self.assertRaises(ValueError) as ctx:
            mcp.call_tool(tool, args)
        for n in needles:
            self.assertIn(n, str(ctx.exception))

    def test_unknown_field_is_refused_with_the_right_name(self) -> None:
        self.refused("tyrion_meta_audience", {"niche": "ecom", "budget": 20}, "budget", "daily_budget")

    def test_refusal_reaches_the_client_as_a_tool_error(self) -> None:
        res = mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                  "params": {"name": "tyrion_meta_audience", "arguments": {"niche": "ecom", "budget": 20}}})["result"]
        self.assertTrue(res["isError"])
        self.assertIn("daily_budget", res["content"][0]["text"])

    def test_budget_is_never_invented(self) -> None:
        for mode in ("architect", "launch-blueprint"):
            with self.subTest(mode=mode):
                self.refused("tyrion_meta_audience", {"niche": "edu", "mode": mode}, "daily_budget")
        self.assertTrue(mcp.call_tool("tyrion_meta_audience", {"niche": "edu", "mode": "market-intel", "product": "IELTS kursi"}))

    def test_percent_given_as_a_fraction_is_refused(self) -> None:
        base = {"niche": "ecom", "daily_budget": 20, "aov": 100}
        self.refused("tyrion_meta_audience", {**base, "margin_pct": 0.4}, "margin_pct", "foizda")
        self.refused("tyrion_meta_audience", {**base, "margin_pct": 40, "lead_to_sale_cvr": 0.25}, "lead_to_sale_cvr")
        self.assertTrue(mcp.call_tool("tyrion_meta_audience", {**base, "margin_pct": 40}))

    def test_a_real_half_percent_can_be_said(self) -> None:
        base = {"niche": "edu", "daily_budget": 100, "aov": 100, "margin_pct": 40}
        self.refused("tyrion_meta_audience", {**base, "lead_to_sale_cvr": 0.5}, "0.5%")
        self.assertAlmostEqual(mcp.call_tool("tyrion_meta_audience", {**base, "lead_to_sale_cvr": "0.5%"})["estimated_target_cpa"], 0.13, places=2)

    def test_an_empty_optional_choice_means_the_default(self) -> None:
        self.assertEqual(mcp.checked_args("tyrion_universal_router", {"query": "meta reklama audit", "context_mode": "", "caller": ""}), {"query": "meta reklama audit"})
        self.assertEqual(mcp.checked_args("tyrion_meta_live_insights", {"primary_conversion": "", "target_cpa": ""}), {})

    def test_a_new_launch_cannot_hide_a_known_budget(self) -> None:
        self.refused("tyrion_spend_guard", {"current_daily": 100, "new_launch": True, "proposed_daily": 1000, "max_daily_cap": 2000, "currency": "USD"}, "new_launch", "current_daily")

    def test_the_blueprint_uses_the_target_the_user_gave(self) -> None:
        res = mcp.call_tool("tyrion_meta_audience", {"mode": "launch-blueprint", "niche": "edu", "daily_budget": 20, "product": "IELTS", "target_cpa": 2})
        unit = res["1_unit_economics_and_guardrails"]
        self.assertEqual(unit["target_cpa"], 2)
        self.assertGreater(unit["stop_loss_kill_cpa"], 2)
        self.assertNotIn("UNKNOWN", unit["target_cpa_basis"])

    def test_fields_a_mode_does_not_use_are_named(self) -> None:
        res = mcp.call_tool("tyrion_meta_audience", {"niche": "edu", "daily_budget": 20, "proof": "120 bitiruvchi", "problem": "x"})
        self.assertEqual(sorted(res["ignored_args"]["fields"]), ["problem", "proof"])
        self.assertNotIn("ignored_args", mcp.call_tool("tyrion_meta_audience", {"niche": "edu", "daily_budget": 20}))

    def test_a_city_becomes_its_country_in_research_links(self) -> None:
        def links(geo: str) -> dict:
            res = mcp.call_tool("tyrion_meta_audience", {"mode": "market-intel", "niche": "edu", "product": "IELTS", "geo": geo})
            return res["2_competitor_teardown_and_gaps"]["official_ad_spy_links"]

        self.assertIn("country=UZ&", links("Tashkent")["meta_ad_library_url"])
        self.assertIn("region=KZ&", links("kz")["google_ads_transparency_url"])
        self.assertIn("country=UZ&", links("")["meta_ad_library_url"])
        self.refused("tyrion_meta_audience", {"mode": "market-intel", "niche": "edu", "product": "IELTS", "geo": "Atlantida"}, "davlat kodi")

    def test_values_sent_as_text_are_read(self) -> None:
        res = mcp.call_tool("tyrion_meta_audience", {"niche": "edu", "daily_budget": "20"})
        self.assertIn("20", res["formatted_daily_budget"])
        self.assertEqual(mcp.checked_args("tyrion_meta_detailed_targeting", {"queries": '["IELTS", "SAT"]', "validate_results": "false"}),
                         {"queries": ["IELTS", "SAT"], "validate_results": False})
        self.assertEqual(mcp.checked_args("tyrion_meta_detailed_targeting", {"queries": "IELTS, SAT"})["queries"], ["IELTS", "SAT"])
        self.assertEqual(mcp.call_tool("tyrion_run", {"tool": "calculator", "args": '["breakeven", "--help"]'})["exit_code"], 0)

    def test_everyday_niche_names(self) -> None:
        for word, niche in (("real estate", "real-estate"), ("ta\u02bclim", "edu"), ("o`quv markaz", "edu"), ("kiyim-kechak", "ecom"), ("uy joy", "real-estate"),
                            ("avto salon", "auto"), ("barber shop", "beauty"), ("coffee shop", "local"), ("online shop", "ecom"), ("go'zallik saloni", "beauty")):
            self.assertEqual(tcore.resolve_niche(word), niche, word)

    def test_command_line_as_one_string_is_refused_with_an_example(self) -> None:
        self.refused("tyrion_run", {"tool": "calculator", "args": "breakeven --help"}, "args", '["run"')

    def test_wrong_enum_and_missing_required(self) -> None:
        self.refused("tyrion_meta_audience", {"niche": "edu", "daily_budget": 20, "mode": "arxitektor"}, "architect")
        self.refused("tyrion_universal_router", {}, "query")

    def test_every_schema_is_consistent(self) -> None:
        for tool in mcp.MCP_TOOLS:
            schema = tool["inputSchema"]
            self.assertLessEqual(set(schema.get("required", [])), set(schema["properties"]), tool["name"])
            for key, spec in schema["properties"].items():
                if "enum" in spec and "default" in spec:
                    self.assertIn(spec["default"], spec["enum"], f"{tool['name']}.{key}")


class SpendGuardLaunchTests(unittest.TestCase):
    def test_new_launch_checks_only_the_ceiling(self) -> None:
        args = {"proposed_daily": 10, "currency": "USD", "new_launch": True}
        ok = mcp.call_tool("tyrion_spend_guard", {**args, "max_daily_cap": 15})
        self.assertTrue(ok["passed"])
        self.assertIsNone(ok["percent_change"])
        self.assertFalse(mcp.call_tool("tyrion_spend_guard", {**args, "max_daily_cap": 8})["passed"])

    def test_missing_current_budget_explains_the_way_out(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            mcp.call_tool("tyrion_spend_guard", {"proposed_daily": 10, "max_daily_cap": 15, "currency": "USD"})
        self.assertIn("new_launch", str(ctx.exception))


class NicheTests(unittest.TestCase):
    def test_common_words_find_their_table(self) -> None:
        for word, key in (("stomatologiya", "medical"), ("Klinika", "medical"), ("ta'lim", "edu"), ("do‘kon", "ecom"), ("sauna", "local"),
                          ("недвижимость", "real-estate"), ("real_estate", "real-estate"), ("B2B", "b2b"), ("barbershop", "beauty")):
            with self.subTest(word=word):
                self.assertEqual(tcore.resolve_niche(word), key)

    def test_unknown_niche_is_an_error_with_choices(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            tcore.resolve_niche("kosmos")
        self.assertIn("medical", str(ctx.exception))

    def test_tables_cover_every_niche(self) -> None:
        import importlib
        self.assertEqual(set(importlib.import_module("meta-audience").NICHE_TAXONOMY), set(tcore.NICHES))
        engine = importlib.import_module("meta-targeting-engine")
        self.assertEqual(set(engine.NICHE_SEED_CANDIDATES), set(tcore.NICHES))

    def test_response_names_the_resolved_niche(self) -> None:
        res = mcp.call_tool("tyrion_meta_audience", {"niche": "stomatologiya", "daily_budget": 20})
        self.assertEqual(json.loads(json.dumps(res))["niche"], "medical")


if __name__ == "__main__":
    unittest.main()
