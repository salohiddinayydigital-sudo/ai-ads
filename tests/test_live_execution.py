"""Opt-in live execution (change-packet.v2): approved exact calls only, caps, no deletes, audit log, verify.

Everything is synthetic: no MCP server is called. The gate is fed the same payloads Claude Code would
send to the PreToolUse / PostToolUse hooks for the official Meta Ads MCP write tool `ads_update_entity`
(whose `fields` argument is a JSON-encoded string and which carries per-call metadata).
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests._helpers import VAULT  # also puts tools/ on sys.path

import spend_gate as sg  # noqa: E402

NOW = dt.datetime(2026, 12, 11, 9, 0, tzinfo=dt.timezone.utc)
TOOL = "mcp__meta__ads_update_entity"
AD = "120200000000000101"


def call_args(fields: dict, **meta) -> dict:
    args = {"ad_account_id": "act_2000000003", "entity_id": AD, "entity_type": "ad", "fields": json.dumps(fields)}
    args.update(meta)
    return args


def spec(fields: dict | None = None, pre: dict | None = None, post: dict | None = None, rb_fields: dict | None = None) -> dict:
    fields = fields or {"status": "PAUSED"}
    return {
        "change_type": "budget" if "daily_budget" in fields else "pause",
        "reason": "SYN: CPL 7 kunda +180%, KILL (ad-export-analyzer --days 7)",
        "evidence": {"label": "MEASURED_ACCOUNT_DATA", "source": "clients/syn/data/metrics.v1.json"},
        "entity": {"id": AD, "level": "ad", "name": "SYN | UGC hook A"},
        "pre_state": pre if pre is not None else {"status": "ACTIVE"},
        "call": {"tool": "ads_update_entity", "args": call_args(fields)},
        "expected_post_state": post or fields,
        "rollback": {"tool": "ads_update_entity", "args": call_args(rb_fields or {"status": "ACTIVE"}),
                     "note": "SYN rollback"},
        "synthetic": True,
    }


def approve(packet: dict, when: dt.datetime = NOW) -> dict:
    packet["approval"] = {"approved_by_user": True, "approved_at": when.isoformat(),
                          "approved_call_sha256": packet["call_sha256"], "user_reply": "ha, to'xtat"}
    return packet


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.td = tempfile.TemporaryDirectory()
        self.clients = Path(self.td.name) / "clients"
        (self.clients / "syn" / "changes").mkdir(parents=True)
        env = {k: v for k, v in os.environ.items() if k not in ("TYRION_LIVE_EXECUTION", "CLAUDE_PLUGIN_OPTION_LIVE_EXECUTION")}
        env.update({"TYRION_LIVE_EXECUTION": "approve", "TYRION_WORKSPACE": self.td.name})
        self.env = mock.patch.dict(os.environ, env, clear=True)
        self.env.start()

    def tearDown(self) -> None:
        self.env.stop()
        self.td.cleanup()

    def put(self, packet: dict, name: str | None = None) -> Path:
        path = self.clients / "syn" / "changes" / (name or f"{packet['id']}.json")
        path.write_text(json.dumps(packet), encoding="utf-8")
        return path

    def packet(self, **kw) -> dict:
        return sg.build_v2(spec(**kw), "syn", NOW - dt.timedelta(minutes=30))

    def ev(self, args: dict, tool: str = TOOL, profile: str = "standard") -> dict:
        return sg.evaluate({"tool_name": tool, "tool_input": args}, profile, now=NOW, clients_dir=self.clients)


class ModeTests(unittest.TestCase):
    def _mode(self, env: dict, cfg: dict | None = None) -> tuple[str, str]:
        with tempfile.TemporaryDirectory() as ws:
            if cfg is not None:
                (Path(ws) / ".tyrion").mkdir()
                (Path(ws) / ".tyrion" / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
            base = {k: v for k, v in os.environ.items() if k not in ("TYRION_LIVE_EXECUTION", "CLAUDE_PLUGIN_OPTION_LIVE_EXECUTION")}
            with mock.patch.dict(os.environ, {**base, **env, "TYRION_WORKSPACE": ws}, clear=True):
                return sg.live_mode()

    def test_default_is_off(self) -> None:
        self.assertEqual(self._mode({}), ("off", "default"))

    def test_sources_in_order(self) -> None:
        self.assertEqual(self._mode({}, {"live_execution": "approve"})[0], "approve")
        self.assertEqual(self._mode({"CLAUDE_PLUGIN_OPTION_LIVE_EXECUTION": "approve"})[0], "approve")
        self.assertEqual(self._mode({"TYRION_LIVE_EXECUTION": "off"}, {"live_execution": "approve"}), ("off", "TYRION_LIVE_EXECUTION"))

    def test_unknown_value_is_off(self) -> None:
        self.assertEqual(self._mode({"TYRION_LIVE_EXECUTION": "yes-please"})[0], "off")
        self.assertEqual(self._mode({}, {"live_execution": "auto"})[0], "off")

    def test_plugin_option_declared_default_off(self) -> None:
        opt = json.loads((VAULT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["userConfig"]["live_execution"]
        self.assertEqual(opt["default"], "off")


class CanonicalCallTests(unittest.TestCase):
    def test_metadata_and_fields_encoding_do_not_change_the_hash(self) -> None:
        a = call_args({"status": "PAUSED"}, client_conversation_id="A" * 20, advertiser_request="to'xtat")
        b = {"entity_type": "ad", "entity_id": AD, "ad_account_id": "act_2000000003", "fields": {"status": "PAUSED"},
             "client_conversation_id": "B" * 20, "client_model": "claude-opus-5-5", "advertiser_job": "update_existing_campaigns"}
        self.assertEqual(sg.call_sha256(TOOL, a), sg.call_sha256("ads_update_entity", b))

    def test_any_substantive_change_changes_the_hash(self) -> None:
        h = sg.call_sha256(TOOL, call_args({"daily_budget": 12000}))
        self.assertNotEqual(h, sg.call_sha256(TOOL, call_args({"daily_budget": 12001})))
        self.assertNotEqual(h, sg.call_sha256(TOOL, {**call_args({"daily_budget": 12000}), "entity_id": "999"}))

    def test_destructive_calls_are_recognised(self) -> None:
        self.assertTrue(sg.destructive_reasons("mcp__x__ads_delete_custom_audience", {}))
        self.assertTrue(sg.destructive_reasons(TOOL, call_args({"status": "DELETED"})))
        self.assertTrue(sg.destructive_reasons(TOOL, call_args({"status": "archived"})))
        self.assertTrue(sg.destructive_reasons(TOOL, {"entity_id": AD, "discard_draft_changes": True}))
        self.assertEqual(sg.destructive_reasons(TOOL, call_args({"status": "PAUSED"})), [])


class ApproveGateTests(Base):
    def test_no_packet_denies_even_on_minimal_profile(self) -> None:
        for profile in ("minimal", "standard", "strict"):
            self.assertEqual(self.ev(call_args({"status": "PAUSED"}), profile=profile)["decision"], "deny", profile)

    def test_destructive_calls_denied_even_with_a_packet(self) -> None:
        for args, tool in ((call_args({"status": "DELETED"}), TOOL), ({"audience_id": "1"}, "mcp__m__ads_delete_custom_audience"),
                           ({"entity_id": AD, "discard_draft_changes": True, "confirmation_token": "t"}, TOOL)):
            r = self.ev(args, tool=tool)
            self.assertEqual(r["decision"], "deny")
            self.assertIn("taqiqlangan", r["reason"])

    def test_draft_without_approval_is_denied(self) -> None:
        self.put(self.packet())
        r = self.ev(call_args({"status": "PAUSED"}))
        self.assertEqual(r["decision"], "deny")
        self.assertIn("tasdiqlanmagan", r["reason"])

    def test_approved_exact_call_asks_with_a_summary(self) -> None:
        pk = self.put(approve(self.packet()))
        r = self.ev(call_args({"status": "PAUSED"}, client_conversation_id="Z" * 20))
        self.assertEqual(r["decision"], "ask")  # Claude Code still prompts the human
        self.assertEqual(r["packet"], str(pk))
        self.assertIn("TO'XTATADI: reklama «SYN | UGC hook A»", r["reason"])
        self.assertIn("ha, to'xtat", r["reason"])

    def test_changed_args_or_tampered_packet_are_denied(self) -> None:
        self.put(approve(self.packet(fields={"daily_budget": 11000}, pre={"daily_budget": 10000})))
        self.assertEqual(self.ev(call_args({"daily_budget": 11900}))["decision"], "deny")
        tampered = approve(self.packet(fields={"daily_budget": 11000}, pre={"daily_budget": 10000}))
        tampered["call"]["args"] = call_args({"daily_budget": 11900})
        tampered["call_sha256"] = sg.call_sha256(TOOL, tampered["call"]["args"])  # re-hashed, approval left as it was
        self.put(tampered, "tampered.json")
        r = self.ev(call_args({"daily_budget": 11900}))
        self.assertEqual(r["decision"], "deny")
        self.assertIn("xeshi", r["reason"])

    def test_expired_executed_and_v1_packets_are_denied(self) -> None:
        old = approve(sg.build_v2(spec(), "syn", NOW - dt.timedelta(hours=25)), NOW - dt.timedelta(hours=25))
        self.put(old)
        self.assertIn("muddati", self.ev(call_args({"status": "PAUSED"}))["reason"])
        done = approve(self.packet())
        done["execution"] = {"executed_at": NOW.isoformat(), "ok": True}
        self.put(done, "done.json")
        self.assertIn("bir martalik", self.ev(call_args({"status": "PAUSED"}))["reason"])
        v1 = {"schema": "change-packet.v1", "entity": AD, "approved_by_user": True, "approved_at": NOW.isoformat(),
              "rollback": "x", "proposed_tool": "ads_update_entity"}
        self.put(v1, "v1.json")
        self.assertEqual(self.ev(call_args({"status": "PAUSED"}))["decision"], "deny")

    def test_budget_step_over_20_percent_is_refused_at_draft(self) -> None:
        errs = sg.validate_v2(self.packet(fields={"daily_budget": 12500}, pre={"daily_budget": 10000}), NOW)
        self.assertTrue(any("20" in e for e in errs), errs)
        self.assertEqual(sg.validate_v2(self.packet(fields={"daily_budget": 12000}, pre={"daily_budget": 10000}), NOW), [])
        no_pre = self.packet(fields={"daily_budget": 12000}, pre={"status": "ACTIVE"})
        self.assertTrue(any("pre_state.daily_budget" in e for e in sg.validate_v2(no_pre, NOW)))

    def test_rollback_and_pre_state_are_required(self) -> None:
        pk = self.packet()
        pk["rollback"] = {"note": "keyin o'ylaymiz"}
        pk["pre_state"] = {}
        errs = sg.validate_v2(pk, NOW)
        self.assertTrue(any("rollback" in e for e in errs) and any("pre_state" in e for e in errs), errs)

    def test_daily_change_cap(self) -> None:
        cdir = self.clients / "syn"
        for i in range(sg.live_limits()["max_changes_per_day"]):
            sg.append_ledger(cdir, {"ts": (NOW - dt.timedelta(minutes=i + 1)).isoformat(), "event": "executed", "entity": f"x{i}"})
        self.put(approve(self.packet()))
        r = self.ev(call_args({"status": "PAUSED"}))
        self.assertEqual(r["decision"], "deny")
        self.assertIn("bugungi limit", r["reason"])

    def test_cumulative_budget_step_per_entity_per_day(self) -> None:
        sg.append_ledger(self.clients / "syn", {"ts": (NOW - dt.timedelta(hours=1)).isoformat(), "event": "executed",
                                                "entity": AD, "budget_before": {"daily_budget": 10000},
                                                "budget_after": {"daily_budget": 12000}})
        self.put(approve(self.packet(fields={"daily_budget": 13000}, pre={"daily_budget": 12000})))
        r = self.ev(call_args({"daily_budget": 13000}))
        self.assertEqual(r["decision"], "deny")
        self.assertIn("jami +30.0%", r["reason"])


class OffModeTests(unittest.TestCase):
    def test_off_mode_keeps_the_v1_gate_and_ignores_v2_packets(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            clients = Path(td) / "clients"
            (clients / "syn" / "changes").mkdir(parents=True)
            pk = approve(sg.build_v2(spec(), "syn", NOW - dt.timedelta(minutes=5)))
            (clients / "syn" / "changes" / "p.json").write_text(json.dumps(pk), encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if k not in ("TYRION_LIVE_EXECUTION", "CLAUDE_PLUGIN_OPTION_LIVE_EXECUTION")}
            with mock.patch.dict(os.environ, {**env, "TYRION_WORKSPACE": td}, clear=True):
                r = sg.evaluate({"tool_name": TOOL, "tool_input": call_args({"status": "PAUSED"})}, "standard", now=NOW, clients_dir=clients)
                self.assertEqual(r["decision"], "ask")  # 8.x behaviour: no v1 packet -> ask
                self.assertIsNone(sg.record_execution({"tool_name": TOOL, "tool_input": call_args({"status": "PAUSED"})},
                                                      NOW, clients_dir=clients))


class RecordTests(Base):
    def test_success_marks_packet_and_writes_ledger(self) -> None:
        path = self.put(approve(self.packet(fields={"daily_budget": 12000}, pre={"daily_budget": 10000})))
        res = sg.record_execution({"tool_name": TOOL, "tool_input": call_args({"daily_budget": 12000}, client_model="m"),
                                   "tool_response": {"success": True, "is_draft": False, "token": "EAAB" + "x" * 40}},
                                  NOW, clients_dir=self.clients)
        self.assertTrue(res["ok"])
        self.assertIn("live verify", res["note"])
        pk = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(sg.is_executed(pk))
        led = sg.read_ledger(self.clients / "syn")
        self.assertEqual([(e["event"], e["entity"], e["budget_before"], e["budget_after"]) for e in led],
                         [("executed", AD, {"daily_budget": 10000}, {"daily_budget": 12000.0})])
        self.assertEqual(sg.post_hook_output(res)["hookSpecificOutput"]["hookEventName"], "PostToolUse")
        # one-shot: the same call is now refused
        self.assertEqual(self.ev(call_args({"daily_budget": 12000}))["decision"], "deny")

    def test_failed_call_is_logged_but_can_be_retried(self) -> None:
        path = self.put(approve(self.packet()))
        res = sg.record_execution({"tool_name": TOOL, "tool_input": call_args({"status": "PAUSED"}),
                                   "tool_response": {"is_error": True, "error": "VALIDATION"}}, NOW, clients_dir=self.clients)
        self.assertFalse(res["ok"])
        self.assertFalse(sg.is_executed(json.loads(path.read_text(encoding="utf-8"))))
        self.assertEqual(sg.read_ledger(self.clients / "syn")[0]["event"], "failed")
        self.assertEqual(self.ev(call_args({"status": "PAUSED"}))["decision"], "ask")

    def test_verify_compares_expected_state(self) -> None:
        pk = self.packet(fields={"daily_budget": 12000}, pre={"daily_budget": 10000})
        self.assertTrue(sg.verify_packet(pk, {"daily_budget": "12000"})["ok"])
        bad = sg.verify_packet(pk, {"daily_budget": 10000})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["mismatches"][0]["field"], "daily_budget")


class CliFlowTests(unittest.TestCase):
    """draft -> approve -> PreToolUse(ask) -> PostToolUse(record) -> verify -> rollback-draft, through the real CLIs."""

    def run_py(self, script: Path, *args: str, stdin: str | None = None, env: dict) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(script), *args], input=stdin, capture_output=True, text=True,
                              env=env, timeout=60, encoding="utf-8")

    def test_full_cycle(self) -> None:
        with tempfile.TemporaryDirectory() as ws:
            env = {k: v for k, v in os.environ.items() if k not in ("TYRION_LIVE_EXECUTION", "CLAUDE_PLUGIN_OPTION_LIVE_EXECUTION",
                                                                     "TYRION_CLIENTS_DIR", "TYRION_DISABLED_HOOKS")}
            env.update({"TYRION_WORKSPACE": ws, "CLAUDE_PROJECT_DIR": ws, "PYTHONIOENCODING": "utf-8", "CLAUDE_PLUGIN_ROOT": str(VAULT)})
            sgcli, hook = VAULT / "tools" / "spend-guard.py", VAULT / "hooks" / "tyrion-hook.py"
            s = spec(fields={"daily_budget": 12000}, pre={"daily_budget": 10000}, rb_fields={"daily_budget": 10000})

            d = self.run_py(sgcli, "live", "draft", "--client", "syn", "--spec", json.dumps(s), env=env)
            self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
            out = json.loads(d.stdout)
            self.assertIn("note", out)  # off mode: a draft only
            packet_path = out["written"]
            self.assertTrue(Path(packet_path).resolve().is_relative_to(Path(ws).resolve()), packet_path)

            a = self.run_py(sgcli, "live", "approve", "--packet", packet_path, "--user-reply", "ha", env=env)
            self.assertEqual(a.returncode, 1, a.stdout)  # approval is refused while live_execution is off

            (Path(ws) / ".tyrion").mkdir()
            (Path(ws) / ".tyrion" / "config.json").write_text('{"live_execution": "approve"}', encoding="utf-8")
            a = self.run_py(sgcli, "live", "approve", "--packet", packet_path, "--user-reply", "ha, +20% qil", env=env)
            self.assertEqual(a.returncode, 0, a.stdout + a.stderr)

            payload = {"tool_name": TOOL, "cwd": ws, "tool_input": call_args({"daily_budget": 12000}, client_conversation_id="Q" * 20)}
            pre = self.run_py(hook, "spend", stdin=json.dumps(payload), env=env)
            self.assertEqual(json.loads(pre.stdout)["hookSpecificOutput"]["permissionDecision"], "ask", pre.stdout + pre.stderr)

            post = self.run_py(hook, "spend-post", stdin=json.dumps({**payload, "tool_response": {"success": True}}), env=env)
            self.assertIn("bajarildi", json.loads(post.stdout)["hookSpecificOutput"]["additionalContext"])
            again = self.run_py(hook, "spend", stdin=json.dumps(payload), env=env)
            self.assertEqual(json.loads(again.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

            v = self.run_py(sgcli, "live", "verify", "--packet", packet_path, "--observed", '{"daily_budget": "12000"}', env=env)
            self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
            st = json.loads(self.run_py(sgcli, "live", "status", env=env).stdout)
            self.assertEqual((st["live_execution"], st["clients"][0]["executed_today"]), ("approve", 1))

            rb = self.run_py(sgcli, "live", "rollback-draft", "--packet", packet_path, env=env)
            self.assertEqual(rb.returncode, 0, rb.stdout + rb.stderr)
            rbp = json.loads(Path(json.loads(rb.stdout)["written"]).read_text(encoding="utf-8"))
            self.assertEqual(json.loads(rbp["call"]["args"]["fields"]), {"daily_budget": 10000})
            self.assertEqual(rbp["expected_post_state"], {"daily_budget": 10000})
            events = [json.loads(x)["event"] for x in (Path(ws) / "clients" / "syn" / "changes" / "log.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(events, ["executed", "verified"])
        self.assertFalse((VAULT / "clients" / "syn").exists())


class WiringTests(unittest.TestCase):
    def test_post_hook_uses_the_write_tool_matcher(self) -> None:
        hooks = json.loads((VAULT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        pre = [h for h in hooks["PreToolUse"] if h["hooks"][0]["command"].rstrip().endswith(" spend")][0]
        post = [h for h in hooks["PostToolUse"] if h["hooks"][0]["command"].rstrip().endswith(" spend-post")][0]
        self.assertEqual(pre["matcher"], post["matcher"])

    @unittest.skipUnless(shutil.which("node"), "node yo'q")
    def test_launcher_skips_python_when_live_mode_is_off(self) -> None:
        with tempfile.TemporaryDirectory() as ws:
            env = {k: v for k, v in os.environ.items() if k not in ("TYRION_LIVE_EXECUTION", "CLAUDE_PLUGIN_OPTION_LIVE_EXECUTION")}
            env.update({"TYRION_WORKSPACE": ws, "TYRION_PYTHON": str(Path(ws) / "no-python.exe")})
            p = subprocess.run(["node", str(VAULT / "hooks" / "run-hook.cjs"), "spend-post"], input="{}", capture_output=True,
                               text=True, env=env, timeout=20)
            self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main()
