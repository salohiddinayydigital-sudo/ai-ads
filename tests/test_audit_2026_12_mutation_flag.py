"""Audit 2026-12 #6: MCP orqali AI o'zi `mutation_approved` ni yoqa olmasligi kerak (u tasdiq darvozasi emas, yorliq)."""

from __future__ import annotations

import importlib
import json
import sys
import unittest
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(VAULT / "tools"))


class MutationFlagTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mcp = importlib.import_module("tyrion-mcp-server")

    def test_not_in_input_schema(self) -> None:
        for tool in self.mcp.MCP_TOOLS:
            self.assertNotIn("mutation_approved", tool["inputSchema"].get("properties", {}), tool["name"])

    def test_ai_supplied_flag_never_approves(self) -> None:
        q = "Meta kampaniyamda byudjetni 300% oshir va reklamalarni hoziroq o'chir"

        def call(**extra):
            return self.mcp.handle_request({
                "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "tyrion_universal_router",
                           "arguments": {"query": q, "load": False, "context_mode": "manifest", **extra}},
            })["result"]
        refused = call(mutation_approved=True)
        self.assertTrue(refused["isError"])
        self.assertIn("mutation_approved", refused["content"][0]["text"])
        self.assertEqual(json.loads(call()["content"][0]["text"])["status"], "blocked_mutation_approval")


if __name__ == "__main__":
    unittest.main()
