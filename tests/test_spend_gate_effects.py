"""Spend-Guard judges the call itself: what it changes, how much money, and whether the approved packet says the same.

All ids, names and amounts are synthetic."""

from __future__ import annotations

import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests._helpers import run_tool_inproc

import spend_gate as sg  # noqa: E402

NOW = dt.datetime(2026, 12, 25, 9, 0, tzinfo=dt.timezone.utc)
ACC, ADSET, CAMPAIGN = "2000000003", "120200000000000201", "120200000000000301"
UPDATE, ACTIVATE, CREATE = "mcp__meta__ads_update_entity", "mcp__meta__ads_activate_entity", "mcp__meta__ads_create_campaign"


def update(fields: dict, entity: str = ADSET, kind: str = "ad_set") -> dict:
    return {"ad_account_id": ACC, "entity_id": entity, "entity_type": kind, "fields": json.dumps(fields), "client_conversation_id": "A" * 20}


def packet(**over) -> dict:
    p = {"schema": "change-packet.v1", "entity": ADSET, "proposed_tool": "ads_update_entity", "kind": "budget", "currency": "USD",
         "proposal": {"current_daily": 10, "proposed_daily": 12}, "risk": "past", "baseline": {"cpa": 3},
         "stop_loss": "CPA 6 dan oshsa to'xtatish", "rollback": "Byudjetni 10 ga qaytarish",
         "approved_by_user": True, "approved_at": (NOW - dt.timedelta(hours=1)).isoformat(),
         "call": {"tool": "ads_update_entity", "args": update({"daily_budget": 1200})}}
    p.update(over)
    return p


def approved(tool: str, args: dict, **over) -> dict:
    """An approved packet for exactly this call."""
    base = sg.base_tool_name(tool)
    return packet(**{"proposed_tool": base, "entity": sorted(sg.target_ids(args)) or "new", "proposal": {}, "call": {"tool": base, "args": args}, **over})


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.clients = Path(self.td.name) / "clients"
        (self.clients / "syn" / "changes").mkdir(parents=True)
        env = {k: v for k, v in os.environ.items() if k not in ("TYRION_LIVE_EXECUTION", "CLAUDE_PLUGIN_OPTION_LIVE_EXECUTION", "TYRION_CLIENTS_DIR")}
        patch = mock.patch.dict(os.environ, {**env, "TYRION_WORKSPACE": self.td.name}, clear=True)
        patch.start()
        self.addCleanup(patch.stop)

    def put(self, pk: dict, name: str = "p1.json") -> Path:
        path = self.clients / "syn" / "changes" / name
        path.write_text(json.dumps(pk), encoding="utf-8")
        return path

    def ev(self, tool: str, args: dict, profile: str = "strict") -> dict:
        return sg.evaluate({"tool_name": tool, "tool_input": args}, profile, NOW, self.clients)


class PacketScopeTests(Base):
    """An approved packet used to unlock every write on the same id for 24 hours."""

    def test_the_approved_call_passes(self) -> None:
        self.put(packet())
        self.assertEqual(self.ev(UPDATE, update({"daily_budget": 1200}))["decision"], "allow")

    def test_another_amount_is_not_covered(self) -> None:
        self.put(packet())
        for fields in ({"daily_budget": 120000}, {"lifetime_budget": 1200}, {"daily_budget": 1200, "spend_cap": 999900}, {"bid_amount": 500}):
            self.assertEqual(self.ev(UPDATE, update(fields))["decision"], "deny", fields)

    def test_a_budget_packet_does_not_activate_delete_or_retarget(self) -> None:
        self.put(packet())
        self.assertEqual(self.ev(ACTIVATE, {"ad_account_id": ACC, "entity_id": ADSET, "entity_type": "ad_set"})["decision"], "deny")
        for fields in ({"status": "DELETED"}, {"status": "ACTIVE"}, {"daily_budget": 1200, "targeting": {"age_min": 18}}):
            self.assertEqual(self.ev(UPDATE, update(fields))["decision"], "deny", fields)

    def test_the_account_id_never_identifies_the_object(self) -> None:
        self.put(packet(entity=ACC))
        self.assertEqual(self.ev(UPDATE, update({"daily_budget": 1200}))["decision"], "deny")

    def test_zero_decimal_currency_is_not_multiplied(self) -> None:
        self.put(packet(currency="JPY"))
        self.assertEqual(self.ev(UPDATE, update({"daily_budget": 1200}))["decision"], "deny")  # the packet says 12 yen, the call 1200
        self.put(packet(currency="JPY", proposal={"current_daily": 1000, "proposed_daily": 1200}))
        self.assertEqual(self.ev(UPDATE, update({"daily_budget": 1200}))["decision"], "allow")
        self.assertEqual(self.ev(UPDATE, update({"daily_budget": 120000}))["decision"], "deny")

    def test_a_packet_is_used_once(self) -> None:
        path = self.put(packet())
        payload = {"tool_name": UPDATE, "tool_input": update({"daily_budget": 1200})}
        first = sg.consume_packet(sg.evaluate(payload, "strict", NOW, self.clients), payload, NOW)
        self.assertEqual(first["decision"], "allow")
        self.assertIn("used", json.loads(path.read_text(encoding="utf-8")))
        self.assertEqual(sg.evaluate(payload, "strict", NOW, self.clients)["decision"], "allow")  # same value again changes nothing
        create = {"tool_name": CREATE, "tool_input": {"ad_account_id": ACC, "campaign_name": "X", "objective": "OUTCOME_LEADS"}}
        self.put(approved(CREATE, create["tool_input"]))
        self.assertEqual(sg.consume_packet(sg.evaluate(create, "strict", NOW, self.clients), create, NOW)["decision"], "allow")
        self.assertEqual(sg.evaluate(create, "strict", NOW, self.clients)["decision"], "deny")  # a second campaign needs its own yes

    def test_creating_with_a_budget_needs_a_ceiling_not_a_previous_budget(self) -> None:
        call = {"ad_account_id": ACC, "campaign_name": "X", "objective": "OUTCOME_LEADS", "campaign_daily_budget": 1300}
        self.put(approved(CREATE, call, proposal={"proposed_daily": 13}))
        self.assertIn("max_daily_cap", self.ev(CREATE, call)["reason"])
        self.put(approved(CREATE, call, proposal={"proposed_daily": 13}, max_daily_cap=15))
        self.assertEqual(self.ev(CREATE, call)["decision"], "allow")
        self.assertEqual(self.ev(CREATE, {**call, "campaign_daily_budget": 130000})["decision"], "deny")
        self.put(approved(CREATE, call))
        self.assertEqual(self.ev(CREATE, call)["decision"], "deny")  # the packet never mentioned money

    def test_one_shared_id_does_not_open_other_objects(self) -> None:
        on = {"ad_account_id": ACC, "entity_id": CAMPAIGN, "entity_type": "campaign"}
        self.put(approved(ACTIVATE, on))
        self.assertEqual(self.ev(ACTIVATE, on)["decision"], "allow")
        for other in ({**on, "object_ids": [CAMPAIGN, "777"]}, {**on, "entity_id": "777", "object_ids": [CAMPAIGN, "777"]},
                      {"ad_account_id": ACC, "entity_id": "777", "entity_type": "ad", "campaign_id": CAMPAIGN}):
            self.assertEqual(self.ev(ACTIVATE, other)["decision"], "deny", other)

    def test_creating_and_copying_are_tied_to_the_call(self) -> None:
        copy = {"ad_account_id": ACC, "entity_id": CAMPAIGN}
        self.put(approved("ads_duplicate_entity", copy))
        self.assertEqual(self.ev("mcp__meta__ads_duplicate_entity", copy)["decision"], "allow")
        for other in ({**copy, "entity_id": "999"}, {**copy, "copies": 50}, {**copy, "ad_account_id": "7"}):
            self.assertEqual(self.ev("mcp__meta__ads_duplicate_entity", other)["decision"], "deny", other)

    def test_unreadable_or_extra_arguments_are_never_covered(self) -> None:
        self.put(packet())
        good = update({"daily_budget": 1200})
        for other in ({"fields": '{"daily_budget": 900000,}'}, {"fields": "{'daily_budget': 900000}"}, {"fields": json.dumps(json.dumps({"daily_budget": 900000}))},
                      {"fields": {"daily_budget": [900000]}}, {"fields": {"daily_budget": {"value": 900000}}}, {"fields": {"daily_budget": 1200, "creative_id": "5"}},
                      {"targeting": {"age_min": 13}}):
            self.assertEqual(self.ev(UPDATE, {**good, **other})["decision"], "deny", other)

    def test_a_packet_without_the_call_itself_is_only_a_proposal(self) -> None:
        self.put({k: v for k, v in packet().items() if k != "call"})
        r = self.ev(UPDATE, update({"daily_budget": 1200}))
        self.assertEqual(r["decision"], "deny")
        self.assertIn("packet-new", r["reason"])

    def test_the_proposal_cannot_disagree_with_the_call(self) -> None:
        big = update({"daily_budget": 900000})
        for prop in ({"current_daily": 10, "proposed_daily": 12}, {"current_daily": 10, "proposed_daily": 12, "daily_budget": 900000}, {}):
            self.put(packet(proposal=prop, call={"tool": "ads_update_entity", "args": big}))
            self.assertEqual(self.ev(UPDATE, big)["decision"], "deny", prop)
        life = update({"lifetime_budget": 100000000})
        self.put(packet(proposal={}, call={"tool": "ads_update_entity", "args": life}))
        self.assertEqual(self.ev(UPDATE, life)["decision"], "deny")

    def test_a_broken_call_is_asked_about_never_let_through(self) -> None:
        data = self.clients / "syn" / "data"
        data.mkdir()
        (data / "metrics.v1.json").write_text(json.dumps({"rows": [{"platform": "meta", "level": "campaign", "entity_id": "555", "daily_budget": 10}]}), encoding="utf-8")
        for args in ({"entity_id": "555", "campaign_id": "", "fields": {"daily_budget": 900000}}, {"entity_id": "555", "ad_id": None, "fields": {"daily_budget": 10 ** 400}}):
            self.assertEqual(self.ev(UPDATE, args, "standard")["decision"], "ask")
        with mock.patch.object(sg, "describe_call", side_effect=RuntimeError("x")):
            self.assertEqual(self.ev(UPDATE, update({"daily_budget": 1}), "standard")["decision"], "ask")
            self.assertEqual(self.ev(UPDATE, update({"daily_budget": 1}), "strict")["decision"], "deny")

    def test_a_packet_in_the_workspace_is_found_from_a_subfolder(self) -> None:
        self.put(packet())
        payload = {"tool_name": UPDATE, "tool_input": update({"daily_budget": 1200}), "cwd": str(Path(self.td.name) / "clients" / "syn")}
        self.assertEqual(sg.evaluate(payload, "strict", NOW)["decision"], "allow")

    def test_a_time_without_a_zone_is_local_time(self) -> None:
        local = (NOW - dt.timedelta(minutes=10)).astimezone().replace(tzinfo=None).isoformat()
        self.assertEqual(sg.validate_packet(packet(approved_at=local), UPDATE, {ADSET}, NOW), [])


class PlainWordsTests(Base):
    """The prompt text says what this call does, in words a non-programmer can judge."""

    def reason(self, tool: str, args: dict) -> str:
        r = self.ev(tool, args, "standard")
        self.assertEqual(r["decision"], "ask")
        return r["reason"]

    def test_budget_shows_old_and_new_money(self) -> None:
        data = self.clients / "syn" / "data"
        data.mkdir()
        row = {"platform": "meta", "level": "adset", "adset_id": ADSET, "name": "SYN | Qo'ng'iroq", "currency": "USD", "daily_budget": 10,
               "date": "2026-12-24", "spend": 9}
        (data / "metrics.v1.json").write_text(json.dumps({"rows": [row, {**row, "date": "2026-12-20", "daily_budget": 8}]}), encoding="utf-8")
        text = self.reason(UPDATE, update({"daily_budget": 1500}))
        for part in ("SYN | Qo'ng'iroq", "10.00 USD → 15.00 USD", "+50%", "20% dan katta"):
            self.assertIn(part, text)

    def test_activation_pause_delete_and_draft(self) -> None:
        on = self.reason(ACTIVATE, {"ad_account_id": ACC, "entity_id": CAMPAIGN, "entity_type": "campaign", "object_ids": [CAMPAIGN, "7", "8"]})
        self.assertIn("YOQADI: kampaniya", on)
        self.assertIn("yana 2 ta", on)
        self.assertIn("pul sarflanadi", on)
        self.assertIn("TO'XTATADI", self.reason(UPDATE, update({"status": "PAUSED"})))
        self.assertIn("O'CHIRADI", self.reason(UPDATE, update({"status": "DELETED"})))
        self.assertIn("13.00", self.reason(CREATE, {"campaign_name": "X", "campaign_daily_budget": 1300}))
        self.assertIn("QORALAMANI BEKOR", self.reason(UPDATE, {"entity_id": "1", "discard_draft_changes": True, "confirmation_token": "t"}))
        self.assertIn("auditoriya", self.reason(UPDATE, update({"targeting": {"age_min": 25}})))

    def test_every_object_and_operation_is_named(self) -> None:
        mixed = self.reason("mcp__google_ads__mutate", {"operations": [{"campaign_id": "1", "status": "PAUSED"}, {"campaign_id": "2", "status": "ENABLED"}]})
        self.assertIn("TO'XTATADI: (1)", mixed)
        self.assertIn("YOQADI: (2)", mixed)
        many = self.reason("mcp__google_ads__enable_campaigns", {"campaign_ids": ["1", "2", "3"]})
        self.assertIn("yana 2 ta obyekt (2, 3)", many)
        nested = self.reason("mcp__google_ads__mutate", {"campaign": {"campaign_id": "1", "status": "PAUSED", "ad_group": {"status": "ENABLED"}}})
        self.assertNotIn("sarfi to'xtaydi", nested)
        self.assertIn("nusxa", self.reason("mcp__meta__ads_duplicate_entity", {"ad_account_id": ACC, "entity_id": CAMPAIGN}))
        self.assertIn(CAMPAIGN, self.reason("mcp__meta__ads_duplicate_entity", {"ad_account_id": ACC, "entity_id": CAMPAIGN}))

    def test_the_old_budget_belongs_to_the_changed_object(self) -> None:
        data = self.clients / "syn" / "data"
        data.mkdir()
        rows = [{"platform": "google", "level": "campaign", "entity_id": "1", "currency": "USD", "daily_budget": 400, "date": "2026-12-24"},
                {"platform": "google", "level": "ad_group", "entity_id": "2", "currency": "USD", "daily_budget": 10, "date": "2026-12-24"}]
        (data / "metrics.v1.json").write_text(json.dumps({"rows": rows}), encoding="utf-8")
        self.assertIn("10.00 USD → 300.00 USD", self.reason("mcp__google_ads__update_ad_group", {"campaign_id": "1", "ad_group_id": "2", "daily_budget": 300}))

    def test_what_cannot_be_read_is_said(self) -> None:
        self.assertIn("o'qib bo'lmadi", self.reason(UPDATE, {**update({}), "fields": "{'daily_budget': 900000}"}))
        self.assertIn("auditoriya", self.reason(UPDATE, {**update({"daily_budget": 1200}), "targeting": {"age_min": 13}}))
        self.assertIn("son emas", self.reason(UPDATE, update({"daily_budget": {"value": 5}})))

    def test_calls_that_change_nothing_do_not_ask(self) -> None:
        for tool, args in (("ads_create_upload_url", {"file_name": "a.mp4"}), ("ads_finalize_upload", {"completion_token": "x"}),
                           ("ads_update_entity", {"entity_id": "1", "discard_draft_changes": True}), ("ads_boost_ig_post", {"ig_media_id": "1"})):
            self.assertEqual(self.ev("mcp__meta__" + tool, args)["decision"], "allow", tool)
        self.assertEqual(self.ev("mcp__meta__ads_boost_ig_post", {"ig_media_id": "1", "confirmed": True})["decision"], "deny")

    def test_an_old_packet_for_another_object_is_not_mentioned(self) -> None:
        self.put(packet(entity="999", proposed_tool="ads_activate_entity"), "old.json")
        self.assertNotIn("old.json", self.reason(UPDATE, update({"status": "PAUSED"})))


class LivePacketTests(Base):
    def draft(self, tool: str, args: dict, post: dict, **over) -> dict:
        spec = {"change_type": "budget", "reason": "SYN", "evidence": {"label": "MEASURED_ACCOUNT_DATA"}, "entity": {"id": ADSET, "name": "SYN"},
                "pre_state": {"daily_budget": 1000}, "call": {"tool": tool, "args": args}, "expected_post_state": post,
                "rollback": {"tool": "ads_update_entity", "args": update({"daily_budget": 1000})}}
        spec.update(over)
        return sg.build_v2(spec, "syn", NOW)

    def test_the_approval_text_cannot_contradict_the_call(self) -> None:
        args = update({"daily_budget": 1200})
        self.assertEqual(sg.validate_v2(self.draft("ads_update_entity", args, {"daily_budget": 1200}), NOW), [])
        for post in ({"daily_budget": 1050}, {"status": "PAUSED"}):
            self.assertTrue(any("chaqiruvda esa" in w for w in sg.validate_v2(self.draft("ads_update_entity", args, post), NOW)), post)
        self.assertIn("10.00 USD → 12.00 USD", sg._summary(self.draft("ads_update_entity", args, {"daily_budget": 1200}, currency="USD")))

    def test_two_different_budgets_in_one_call_are_refused(self) -> None:
        args = {"operations": [{"budget_id": ADSET, "amount_micros": 11_000_000}, {"budget_id": "2", "amount_micros": 900_000_000}]}
        pk = self.draft("mcp__google_ads__mutate", args, {"amount_micros": 11_000_000}, pre_state={"amount_micros": 10_000_000})
        self.assertTrue(any("bir necha xil" in w for w in sg.validate_v2(pk, NOW)))

    def test_two_different_statuses_in_one_call_are_refused(self) -> None:
        args = {"operations": [{"campaign_id": ADSET, "status": "PAUSED"}, {"campaign_id": "2", "status": "ENABLED"}]}
        pk = self.draft("mcp__google_ads__mutate", args, {"status": "PAUSED"}, change_type="pause", pre_state={"status": "ENABLED"})
        self.assertTrue(any("bir necha xil" in w for w in sg.validate_v2(pk, NOW)))

    def test_new_campaign_needs_a_ceiling_instead_of_a_fake_old_budget(self) -> None:
        args = {"ad_account_id": ACC, "campaign_name": "SYN", "objective": "OUTCOME_LEADS", "campaign_daily_budget": 1300}
        base = {"change_type": "create", "entity": {}, "pre_state": None, "rollback": {"note": "pauza"}}
        post = {"campaign_daily_budget": 1300}
        self.assertTrue(any("max_daily_cap" in w for w in sg.validate_v2(self.draft("ads_create_campaign", args, post, **base), NOW)))
        self.assertEqual(sg.validate_v2(self.draft("ads_create_campaign", args, post, **base, max_daily_cap=1500), NOW), [])
        self.assertTrue(sg.validate_v2(self.draft("ads_create_campaign", args, post, **base, max_daily_cap=1000), NOW))


class PacketCommandTests(Base):
    """`packet-new` -> `packet-approve` -> the gate: the whole path works without writing JSON by hand."""

    def new(self, tool: str, args: dict, *extra: str):
        return run_tool_inproc("spend-guard.py", "packet-new", "--client", "syn", "--tool", tool, "--args", json.dumps(args), "--currency", "USD",
                               "--reason", "CPL yaxshi", "--rollback", "10 ga qaytarish", "--stop-loss", "CPL 6 dan oshsa", "--clients-dir",
                               str(self.clients), *extra)

    def test_full_path(self) -> None:
        args = update({"daily_budget": 1200})
        out = json.loads(self.new("ads_update_entity", args, "--current-daily", "10").stdout)
        self.assertIn("12.00", out["summary"])
        payload = {"tool_name": UPDATE, "tool_input": args}
        self.assertEqual(sg.evaluate(payload, "strict", None, self.clients)["decision"], "deny")  # not approved yet
        self.assertNotEqual(run_tool_inproc("spend-guard.py", "packet-approve", "--packet", out["written"], "--user-reply", " ").returncode, 0)
        self.assertEqual(run_tool_inproc("spend-guard.py", "packet-approve", "--packet", out["written"], "--user-reply", "ha").returncode, 0)
        self.assertEqual(run_tool_inproc("spend-guard.py", "packet", out["written"]).returncode, 0)
        self.assertEqual(sg.evaluate(payload, "strict", None, self.clients)["decision"], "allow")
        self.assertEqual(sg.evaluate({"tool_name": UPDATE, "tool_input": update({"daily_budget": 1300})}, "strict", None, self.clients)["decision"], "deny")

    def test_refusals_say_why(self) -> None:
        budget = update({"daily_budget": 1500})
        for tool, args, extra, needle in (("ads_update_entity", budget, (), "--current-daily"), ("ads_update_entity", budget, ("--current-daily", "10"), "20%"),
                                          ("ads_update_entity", update({"status": "DELETED"}), (), "o'chirish"),
                                          ("ads_get_ad_entities", {}, (), "o'zgartirmaydi"),
                                          ("ads_create_campaign", {"campaign_name": "X", "campaign_daily_budget": 1300}, (), "max_daily_cap")):
            res = self.new(tool, args, *extra)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn(needle, res.stdout)

    def test_lifetime_budgets_follow_the_same_rules(self) -> None:
        life = update({"lifetime_budget": 100000})
        for extra, needle in (((), "--current-lifetime"), (("--current-lifetime", "100"), "20%")):
            res = self.new("ads_update_entity", life, *extra)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn(needle, res.stdout)
        self.assertEqual(self.new("ads_update_entity", life, "--current-lifetime", "900").returncode, 0)
        create = {"campaign_name": "X", "campaign_lifetime_budget": 100000}
        self.assertIn("max_lifetime_cap", self.new("ads_create_campaign", create).stdout)
        self.assertEqual(self.new("ads_create_campaign", create, "--max-lifetime-cap", "1000").returncode, 0)

    def test_the_summary_uses_the_account_currency(self) -> None:
        res = run_tool_inproc("spend-guard.py", "packet-new", "--client", "syn", "--tool", "ads_update_entity", "--args", json.dumps(update({"daily_budget": 200000})),
                              "--currency", "IDR", "--current-daily", "180000", "--reason", "x", "--rollback", "180000 ga qaytarish", "--stop-loss", "CPL 2x oshsa",
                              "--clients-dir", str(self.clients))
        self.assertIn("180 000.00 IDR → 200 000.00 IDR", json.loads(res.stdout)["summary"])

    def test_the_checker_agrees_with_the_gate(self) -> None:
        path = self.put({k: v for k, v in packet().items() if k != "entity"})
        self.assertNotEqual(run_tool_inproc("spend-guard.py", "packet", str(path)).returncode, 0)

    def test_a_new_launch_has_no_previous_budget(self) -> None:
        ok = run_tool_inproc("spend-guard.py", "budget", "--new", "--proposed", "13", "--max-cap", "15", "--currency", "USD")
        over = run_tool_inproc("spend-guard.py", "budget", "--new", "--proposed", "16", "--max-cap", "15", "--currency", "USD")
        self.assertEqual((ok.returncode, over.returncode), (0, 1))


if __name__ == "__main__":
    unittest.main()
