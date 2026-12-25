"""Audit 2026-12 #10: byudjet limiti valyutasiz 500 ga tushmasligi; valyuta natijada ko'rsatilishi kerak."""

from __future__ import annotations

import importlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _helpers import run_tool_inproc  # noqa: E402

VAULT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(VAULT / "tools"))
sg = importlib.import_module("spend-guard")
mcp = importlib.import_module("tyrion-mcp-server")


class CapCurrencyTests(unittest.TestCase):
    def test_missing_cap_is_blocked_not_defaulted(self) -> None:
        res = sg.check_budget_change(1_000_000, 1_100_000)
        self.assertFalse(res["passed"])
        self.assertIn("majburiy", res["error"])
        self.assertNotIn("500", res["error"])

    def test_uzs_amounts_are_not_blocked_by_hidden_500(self) -> None:
        res = sg.check_budget_change(1_000_000, 1_100_000, 5_000_000, currency="uzs")
        self.assertTrue(res["passed"], res)
        self.assertEqual(res["currency"], "UZS")
        self.assertEqual(res["max_daily_cap"], 5_000_000)

    def test_cap_still_enforced_in_given_currency(self) -> None:
        res = sg.check_budget_change(1_000_000, 1_150_000, 1_100_000, currency="UZS")
        self.assertFalse(res["passed"])
        self.assertEqual(res["currency"], "UZS")

    def test_invalid_currency_blocks(self) -> None:
        self.assertFalse(sg.check_budget_change(100, 110, 500, currency="dollars")["passed"])

    def test_cli_requires_cap_and_reports_currency(self) -> None:
        no_cap = run_tool_inproc("spend-guard.py", "budget", "--current", "100", "--proposed", "110", "--json")
        self.assertNotEqual(no_cap.returncode, 0)
        ok = run_tool_inproc("spend-guard.py", "budget", "--current", "1000000", "--proposed", "1100000",
                             "--max-cap", "5000000", "--currency", "UZS", "--json")
        self.assertEqual(ok.returncode, 0)
        self.assertEqual(json.loads(ok.stdout)["currency"], "UZS")

    def test_mcp_schema_requires_cap_and_has_no_default(self) -> None:
        tool = next(t for t in mcp.MCP_TOOLS if t["name"] == "tyrion_spend_guard")
        schema = tool["inputSchema"]
        self.assertIn("max_daily_cap", schema["required"])
        self.assertNotIn("default", schema["properties"]["max_daily_cap"])
        self.assertIn("currency", schema["properties"])

    def test_mcp_call_returns_currency_and_blocks_without_cap(self) -> None:
        def call(args):
            r = mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                    "params": {"name": "tyrion_spend_guard", "arguments": args}})
            return json.loads(r["result"]["content"][0]["text"])
        ok = call({"current_daily": 1_000_000, "proposed_daily": 1_100_000, "max_daily_cap": 5_000_000, "currency": "UZS"})
        self.assertTrue(ok["passed"])
        self.assertEqual(ok["currency"], "UZS")
        self.assertFalse(call({"current_daily": 100, "proposed_daily": 110})["passed"])

    def test_spend_gate_packet_in_uzs_not_denied_by_hidden_cap(self) -> None:
        from tests import test_spend_gate as tg
        case = tg.Base("setUp")
        case.setUp()
        try:
            call = {"entity_id": "123456", "daily_budget": 115_000_000}  # Meta summani tiyinda oladi
            case.put(tg.packet(proposal={"current_daily": 1_000_000, "proposed_daily": 1_150_000},
                               call={"tool": "ads_update_entity", "args": call}, currency="UZS"))
            res = case.ev(tinput=call, profile="strict")
            self.assertEqual(res["decision"], "allow", res)
        finally:
            case.tearDown()


if __name__ == "__main__":
    unittest.main()
