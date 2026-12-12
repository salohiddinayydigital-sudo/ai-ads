"""Audit 2026-12 #11: asbob xatosi -> result.isError (model o'qiydi); JSON-RPC error faqat protokol muammolari uchun."""

from __future__ import annotations

import importlib
import json
import unittest

from tests._helpers import assert_tool_error  # noqa: F401 (tools/ ni sys.path ga qo'shadi)

mcp = importlib.import_module("tyrion-mcp-server")


def rpc(method: str, params=None, req_id=1):
    return mcp.handle_request({"jsonrpc": "2.0", "id": req_id, "method": method, **({"params": params} if params is not None else {})})


class ToolErrorShapeTests(unittest.TestCase):
    def test_tool_failure_is_result_with_is_error_and_text(self) -> None:
        resp = rpc("tools/call", {"name": "tyrion_spend_guard", "arguments": {"current_daily": "nan", "proposed_daily": 10}})
        text = assert_tool_error(self, resp)
        self.assertTrue(text.startswith("validation_error:"), text)
        self.assertEqual(resp["id"], 1)

    def test_execution_failure_is_also_is_error(self) -> None:
        from unittest import mock
        with mock.patch.object(mcp, "call_tool", side_effect=RuntimeError("boom")):
            resp = rpc("tools/call", {"name": "tyrion_brain_search", "arguments": {"query": "x"}})
        self.assertTrue(assert_tool_error(self, resp).startswith("execution_error:"))

    def test_protocol_problems_stay_json_rpc_errors(self) -> None:
        self.assertEqual(rpc("tools/call", "bad")["error"]["code"], -32602)
        self.assertEqual(rpc("tools/call", {"name": "nope", "arguments": {}})["error"]["code"], -32602)
        self.assertEqual(rpc("does/not/exist")["error"]["code"], -32601)
        self.assertEqual(mcp.process_raw_line("{bad")["error"]["code"], -32700)

    def test_success_has_no_is_error(self) -> None:
        resp = rpc("tools/call", {"name": "tyrion_media_calculator", "arguments": {"price": 100, "cogs": 40}})
        self.assertNotIn("error", resp)
        self.assertFalse(resp["result"].get("isError", False))
        json.loads(resp["result"]["content"][0]["text"])


class ProtocolVersionTests(unittest.TestCase):
    def _init(self, version):
        params = {"capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}
        if version is not None:
            params["protocolVersion"] = version
        return rpc("initialize", params)["result"]["protocolVersion"]

    def test_echoes_supported_client_version(self) -> None:
        for v in mcp.SUPPORTED_PROTOCOLS:
            self.assertEqual(self._init(v), v)

    def test_unknown_or_missing_version_gets_latest_supported(self) -> None:
        for v in ("1999-01-01", None, 7):
            self.assertEqual(self._init(v), mcp.SUPPORTED_PROTOCOLS[0])

    def test_latest_is_newer_than_2024_11_05(self) -> None:
        self.assertGreater(mcp.SUPPORTED_PROTOCOLS[0], "2024-11-05")


if __name__ == "__main__":
    unittest.main()
