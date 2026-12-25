"""The answer shape the official Meta Ads MCP server really sends (captured 2026-12-24, values here are synthetic).

What earlier versions got wrong: `ad_entities` is a JSON *string* inside the JSON answer, money is
{"value","unit"}, a result is {"indicator","values"|"value"}, "Not available" and null are normal, calls are
only visible through `results` or `cost_per_action_type:<type>`, and rows without `time_increment` carry no date.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests._helpers import run_tool_inproc

import normalize as nz  # noqa: E402

CALL = "click_to_call_native_call_placed"
CALL_20 = "click_to_call_native_20s_call_connect"
CALL_60 = "click_to_call_native_60s_call_connect"
DM = "onsite_conversion.messaging_conversation_started_7d"
DEPTH = "onsite_conversion.messaging_user_depth_{}_message_send"
NO_CALLS = {f"cost_per_action_type:{k}": ... for k in (CALL, CALL_20, CALL_60)}


def money(value, unit="USD", **extra) -> dict:
    return {"value": str(value), "unit": unit, **extra}


def result(action: str, count=None) -> dict:
    """`results` as Meta sends it: with a count, or 'Not available' when there was no result."""
    if count is None:
        return {"indicator": action, "value": "Not available"}
    return {"indicator": action, "values": [{"attribution_windows": ["default"], "value": str(count)}]}


def answer(rows: list[dict], **envelope) -> dict:
    return {"ad_entities": json.dumps(rows, ensure_ascii=False), "client_conversation_id": "syn-conversation", **envelope}


def call_row(day: str = "2026-12-08", **over) -> dict:
    """One day of a click-to-call ad; pass `field=...` (Ellipsis) to leave a field out."""
    row = {
        "id": "120200000000000201", "name": "SYN | Qo'ng'iroq A", "campaign_name": "SYN | Calls",
        "adset_id": "120200000000000021", "adset_name": "SYN | Toshkent 25+", "date_start": day, "date_stop": day,
        "amount_spent": money("27.00", formatted="$27.00"), "impressions": "5400", "reach": "4000", "frequency": "1.35",
        "ctr": "1,47%", "cpm": money("5.00"), "clicks": "160", "link_click": "80",
        "results": result(f"actions:{CALL}", 9), "cost_per_result": {**money("3.00"), "conversion_type": "Phone calls placed"},
        f"cost_per_action_type:{CALL}": "3", f"cost_per_action_type:{CALL_20}": "5.4", f"cost_per_action_type:{CALL_60}": "13.5",
        "cost_per_action_type:offsite_lead_add_20_s_calls": "5.4", "cost_per_action_type:post_engagement": "0.01",
        "effective_status": "ACTIVE", "optimization_goal": "QUALITY_CALL", "destination_type": "PHONE_CALL",
        "delivery": {"status": "active", "substatuses": ["active"]}, "creative_id": "120200000000000301",
    }
    row.update(over)
    return {k: v for k, v in row.items() if v is not ...}


class Base(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def norm(self, doc, name: str = "raw.json", **opts) -> dict:
        path = self.dir / name
        path.write_text(doc if isinstance(doc, str) else json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        opts.setdefault("level", "ad")
        out = nz.normalize("meta_mcp", path, **opts)
        self.assertEqual(nz.validate_metrics(out), [])
        return out

    def merge(self, out: Path):
        return run_tool_inproc("normalize.py", "meta_mcp", "--input", str(self.dir / "raw.json"), "--level", "ad", "--out", str(out), "--merge")


class CallCampaignTests(Base):
    def test_json_string_envelope_reads_a_click_to_call_day(self) -> None:
        doc = self.norm(answer([call_row()]))
        row = doc["rows"][0]
        self.assertEqual((row["date"], row["spend"], row["currency"]), ("2026-12-08", 27, "USD"))  # currency from `unit`
        self.assertEqual((row["impressions"], row["reach"], row["frequency"], row["link_clicks"]), (5400, 4000, 1.35, 80))
        self.assertEqual(row["conversions"], {"call": 9})
        self.assertEqual((row["result_event"], row["result_count"]), ("call", 9))
        self.assertEqual(row["quality_events"], {"call_20s": 5, "call_60s": 2})
        self.assertEqual((row["campaign_name"], row["adset_name"]), ("SYN | Calls", "SYN | Toshkent 25+"))
        self.assertEqual(doc["unmapped_columns"], [])
        self.assertNotIn("period_end", row)

    def test_counts_that_come_only_from_cost_are_marked_as_derived(self) -> None:
        row = self.norm(answer([call_row(results=...)]))["rows"][0]
        self.assertEqual(row["conversions"], {"call": 9})  # 27.00 / 3
        self.assertEqual(row["derived_events"], ["call", "call_20s", "call_60s"])

    def test_no_result_is_zero_calls_not_an_unknown_goal(self) -> None:
        row = self.norm(answer([call_row(results=result(f"actions:{CALL}"), **{k: None for k in NO_CALLS})]))["rows"][0]
        self.assertNotIn("conversions", row)
        self.assertEqual((row["result_event"], row["result_count"]), ("call", 0))

    def test_a_cost_rounded_too_coarsely_is_not_turned_into_a_count(self) -> None:
        row = self.norm(answer([call_row(**{"cost_per_action_type:video_view": "0.01"})]))["rows"][0]
        self.assertNotIn("video_3s", row)  # 0.01 may stand for 0.005 .. 0.015, i.e. 1800 .. 5400 views
        row = self.norm(answer([call_row(**{"cost_per_action_type:video_view": str(round(27 / 2187, 6))})]))["rows"][0]
        self.assertEqual(row["video_3s"], 2187)


class OtherGoalTests(Base):
    def test_direct_messages_keep_reply_depth_as_quality(self) -> None:
        row = self.norm(answer([call_row(
            results=result(f"actions:{DM}", 14), **NO_CALLS, **{
                f"actions:{DM}": "14", "actions:onsite_conversion.messaging_first_reply": "11", f"actions:{DEPTH.format(2)}": "8",
                f"actions:{DEPTH.format(3)}": "5", f"actions:{DEPTH.format(5)}": "2", "actions:onsite_conversion.messaging_block": None})]))["rows"][0]
        self.assertEqual(row["conversions"], {"messaging": 14})
        self.assertEqual(row["result_event"], "messaging")
        self.assertEqual(row["quality_events"], {"messaging_first_reply": 11, "messaging_depth_2": 8, "messaging_depth_3": 5, "messaging_depth_5": 2})

    def test_leads_are_counted_once_and_null_lead_field_does_not_hide_results(self) -> None:
        for indicator in ("actions:offsite_conversion.fb_pixel_lead", "actions:lead", "actions:leadgen.other"):
            with self.subTest(indicator):
                row = self.norm(answer([call_row(results=result(indicator, 5), lead="5", **NO_CALLS)]))["rows"][0]
                self.assertEqual(row["conversions"], {"lead": 5})
                row = self.norm(answer([call_row(results=result(indicator, 4), lead=None, **NO_CALLS)]))["rows"][0]
                self.assertEqual((row["conversions"], row["result_event"]), ({"lead": 4}, "lead"))

    def test_the_optimised_result_survives_next_to_another_event(self) -> None:
        row = self.norm(answer([call_row(lead="2")]))["rows"][0]
        self.assertEqual(row["conversions"], {"lead": 2, "call": 9})
        self.assertEqual(row["result_event"], "call")

    def test_reach_visits_and_views_are_results_but_never_conversions(self) -> None:
        for indicator in ("reach", "total_profile_visits", "profile_visit_view", "actions:link_click", "video_thruplay_watched_actions",
                          "estimated_ad_recallers", "actions:omni_landing_page_view", "actions:offsite_conversion.fb_pixel_view_content"):
            with self.subTest(indicator):
                row = self.norm(answer([call_row(results=result(indicator, 700), **NO_CALLS)]))["rows"][0]
                self.assertNotIn("conversions", row)
                self.assertEqual((row["result_event"], row["result_count"]), ("upper_funnel", 700))
                self.assertEqual(row["result_indicator"], indicator)

    def test_unknown_result_type_is_kept_under_its_own_label(self) -> None:
        indicator = "actions:offsite_conversion.custom.1234567890"
        row = self.norm(answer([call_row(results=result(indicator, 3), **NO_CALLS)]))["rows"][0]
        self.assertEqual((row["conversions"], row["result_event"]), ({"conversion": 3}, "conversion"))
        self.assertEqual(row["result_indicator"], indicator)


class DateAndGrainTests(Base):
    def test_a_total_without_dates_needs_the_window_and_is_marked_as_one(self) -> None:
        raw = answer([call_row(date_start=..., date_stop=...)])
        with self.assertRaisesRegex(nz.NormalizeError, "time_increment.*--date"):
            self.norm(raw)
        row = self.norm(raw, date="2026-12-01", date_end="2026-12-07")["rows"][0]
        self.assertEqual((row["date"], row["period_end"]), ("2026-12-01", "2026-12-07"))
        with self.assertRaisesRegex(nz.NormalizeError, "--date-end"):
            self.norm(raw, date="2026-12-07", date_end="2026-12-01")

    def test_weekly_and_monthly_rows_are_not_daily_rows(self) -> None:
        row = self.norm(answer([call_row(date_start="2026-11-01", date_stop="2026-11-30")]))["rows"][0]
        self.assertEqual((row["date"], row["period_end"]), ("2026-11-01", "2026-11-30"))

    def test_breakdown_rows_stay_apart_and_do_not_enter_the_daily_history(self) -> None:
        daily = self.dir / "metrics.v1.json"
        daily.write_text(json.dumps(self.norm(answer([call_row()]))), encoding="utf-8")
        split = self.norm(answer([call_row(region="Tashkent", amount_spent=money(20)), call_row(region="Samarqand Region", amount_spent=money(7))]))
        self.assertEqual([r["breakdown"] for r in split["rows"]], [{"region": "Tashkent"}, {"region": "Samarqand Region"}])
        self.assertEqual(sum(r["spend"] for r in split["rows"]), 27)
        proc = self.merge(daily)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("region", json.loads(proc.stdout)["error"])
        self.assertEqual(len(json.loads(daily.read_text(encoding="utf-8"))["rows"]), 1)  # history untouched

    def test_a_period_total_never_overwrites_a_day(self) -> None:
        daily = self.dir / "metrics.v1.json"
        daily.write_text(json.dumps(self.norm(answer([call_row("2026-12-01"), call_row("2026-12-02")]))), encoding="utf-8")
        self.norm(answer([call_row(date_start="2026-12-01", date_stop="2026-12-07")]))
        self.assertEqual(self.merge(daily).returncode, 2)
        self.assertEqual([r["date"] for r in json.loads(daily.read_text(encoding="utf-8"))["rows"]], ["2026-12-01", "2026-12-02"])

    def test_repeated_rows_of_an_unknown_split_are_refused(self) -> None:
        rows = [call_row(new_meta_split="a", amount_spent=money(20)), call_row(new_meta_split="b", amount_spent=money(7))]
        with self.assertRaisesRegex(nz.NormalizeError, "new_meta_split"):
            self.norm(answer(rows))

    def test_the_same_page_saved_twice_is_counted_once(self) -> None:
        doc = self.norm([answer([call_row()]), answer([call_row()])])
        self.assertEqual(len(doc["rows"]), 1)


class HonestErrorTests(Base):
    def test_drafts_are_named_as_drafts(self) -> None:
        with self.assertRaisesRegex(nz.NormalizeError, "qoralama"):
            self.norm({"ad_drafts": json.dumps([{"id": "1", "name": "SYN draft"}]), "client_conversation_id": "syn"})

    def test_an_empty_answer_is_explained(self) -> None:
        with self.assertRaisesRegex(nz.NormalizeError, "bo'sh"):
            self.norm(answer([]))

    def test_account_level_answer_says_which_level_to_ask_for(self) -> None:
        for level in ("ad_account", "account"):
            with self.assertRaisesRegex(nz.NormalizeError, "campaign"):
                self.norm({"request": {"level": level, "time_increment": "1"}, "response": answer([call_row()])}, level=None)

    def test_a_saved_too_large_notice_points_to_the_real_file(self) -> None:
        notice = ("Error: result (186,558 characters) exceeds maximum allowed tokens. Output has been saved to "
                  "C:\\Users\\syn\\.claude\\projects\\p\\s\\tool-results\\mcp-meta-ads_get_ad_entities-1.txt.\nFormat: JSON")
        with self.assertRaisesRegex(nz.NormalizeError, r"mcp-meta-ads_get_ad_entities-1\.txt"):
            self.norm(notice, name="raw.txt")

    def test_a_wrong_level_flag_is_refused(self) -> None:
        for level in ("campaign", "adset"):  # these are ads: their campaign and ad set ids differ from their own id
            with self.assertRaisesRegex(nz.NormalizeError, "level"):
                self.norm(answer([call_row(campaign_id="120200000000000001")]), level=level)

    def test_missing_spend_field_is_named(self) -> None:
        with self.assertRaisesRegex(nz.NormalizeError, "amount_spent"):
            self.norm(answer([call_row(amount_spent=...)]))
        with self.assertRaisesRegex(nz.NormalizeError, "amount_spent"):  # a plain listing, no metrics asked for at all
            self.norm(answer([{"id": "120200000000000001", "name": "SYN | Calls", "effective_status": "ACTIVE"}]))

    def test_entities_that_never_delivered_are_skipped_and_counted(self) -> None:
        doc = self.norm(answer([call_row(), call_row(id="120200000000000299", amount_spent=..., impressions=..., results=...)]))
        self.assertEqual(len(doc["rows"]), 1)
        self.assertEqual(doc["skipped_rows"], 1)

    def test_the_account_currency_beats_a_wrong_flag_and_says_so(self) -> None:
        doc = self.norm(answer([call_row()]), currency="UZS")
        self.assertEqual(doc["rows"][0]["currency"], "USD")
        self.assertTrue(any("UZS" in w and "USD" in w for w in doc["warnings"]))

    def test_fields_the_server_refused_are_passed_on(self) -> None:
        doc = self.norm(answer([call_row()], additional_info={"unsupported_fields": "Unsupported fields: actions. Supported fields at this level are: spend"}))
        self.assertTrue(any("actions" in w for w in doc["warnings"]))


class WrapperTests(Base):
    def test_every_way_the_same_answer_gets_saved(self) -> None:
        body = answer([call_row()])
        text = json.dumps(body, ensure_ascii=False)
        want = self.norm(body)["rows"]
        for name, doc in {"text file": text, "one json string": json.dumps(text), "content list": [{"type": "text", "text": text}],
                          "content object": {"content": [{"type": "text", "text": text}]}, "decoded rows": {"ad_entities": [call_row()]},
                          "bare list": [call_row()], "page list": [body], "pages": {"pages": [body]}}.items():
            with self.subTest(name):
                self.assertEqual(self.norm(doc)["rows"], want)

    def test_unread_cursor_is_reported_for_the_string_envelope_too(self) -> None:
        doc = self.norm(answer([call_row()], pagination={"next_cursor": "syn-cursor"}))
        self.assertTrue(doc["pagination_incomplete"])
        self.assertNotIn("pagination_incomplete", self.norm(answer([call_row()], next_actions={"actions": []})))

    def test_a_snapshot_with_its_request_needs_no_flags(self) -> None:
        request = {"ad_account_id": "2000000003", "level": "adset", "time_range": {"since": "2026-12-01", "until": "2026-12-07"}}
        snap = {"schema": "mcp-snapshot.v1", "tool": "ads_get_ad_entities", "captured_at": "2026-12-08T09:00:00+05:00",
                "request": request, "response": answer([call_row(adset_id=..., date_start=..., date_stop=...)])}
        row = self.norm(snap, level=None)["rows"][0]
        self.assertEqual((row["level"], row["account_id"], row["date"], row["period_end"]), ("adset", "act_2000000003", "2026-12-01", "2026-12-07"))

    def test_a_date_preset_is_resolved_from_the_capture_day(self) -> None:
        for preset, since, until in (("today", "2026-12-08", None), ("yesterday", "2026-12-07", None), ("last_7d", "2026-12-01", "2026-12-07"),
                                     ("last_3d", "2026-12-05", "2026-12-07"), ("this_month", "2026-12-01", "2026-12-08"), ("last_month", "2026-11-01", "2026-11-30")):
            with self.subTest(preset):
                snap = {"captured_at": "2026-12-08T09:00:00+05:00", "request": {"level": "ad", "date_preset": preset},
                        "response": answer([call_row(date_start=..., date_stop=...)])}
                row = self.norm(snap, level=None)["rows"][0]
                self.assertEqual((row["date"], row.get("period_end")), (since, until))
        with self.assertRaisesRegex(nz.NormalizeError, "--date"):  # `maximum` has no start date to infer
            self.norm({"captured_at": "2026-12-08T09:00:00+05:00", "request": {"level": "ad", "date_preset": "maximum"},
                       "response": answer([call_row(date_start=..., date_stop=...)])}, level=None)


class SamePlaceTests(Base):
    """One account, one day, several saved answers: the money is counted once and stays with its own period."""

    def test_the_account_id_has_one_spelling(self) -> None:
        out = self.dir / "m.json"
        snap = {"request": {"level": "ad", "ad_account_id": "2000000003"}, "captured_at": "2026-12-09T08:00:00Z", "response": answer([call_row()])}
        for doc in (answer([call_row(account_id="2000000003")]), snap, answer([call_row()]), answer([call_row(account_id="act_2000000003")])):
            (self.dir / "raw.json").write_text(json.dumps(doc), encoding="utf-8")
            self.assertEqual(self.merge(out).returncode, 0)
        rows = json.loads(out.read_text(encoding="utf-8"))["rows"]
        self.assertEqual([(r["account_id"], r["spend"]) for r in rows], [("act_2000000003", 27)])

    def test_an_account_named_later_takes_over_its_unnamed_rows(self) -> None:
        out = self.dir / "m.json"
        for doc in (answer([call_row()]), answer([call_row(account_id="2000000003")])):
            (self.dir / "raw.json").write_text(json.dumps(doc), encoding="utf-8")
            self.assertEqual(self.merge(out).returncode, 0)
        self.assertEqual([r["account_id"] for r in json.loads(out.read_text(encoding="utf-8"))["rows"]], ["act_2000000003"])

    def snap(self, level: str, since: str, until: str, account: str, *ids: str) -> dict:
        rows = [{"id": i, "name": "SYN " + i, "amount_spent": money("60.00")} for i in ids]
        return {"request": {"level": level, "ad_account_id": account, "time_range": {"since": since, "until": until}}, "response": answer(rows)}

    def test_each_page_keeps_its_own_period_and_account(self) -> None:
        doc = self.norm([self.snap("campaign", "2026-12-01", "2026-12-07", "1", "11"), self.snap("campaign", "2026-12-08", "2026-12-14", "2", "22")], level=None)
        self.assertEqual([(r["entity_id"], r["date"], r["period_end"], r["account_id"]) for r in doc["rows"]],
                         [("11", "2026-12-01", "2026-12-07", "act_1"), ("22", "2026-12-08", "2026-12-14", "act_2")])

    def test_pages_of_different_levels_are_refused(self) -> None:
        with self.assertRaisesRegex(nz.NormalizeError, "daraja"):
            self.norm([self.snap("campaign", "2026-12-01", "2026-12-07", "1", "11"), self.snap("adset", "2026-12-08", "2026-12-14", "1", "22")], level=None)


class StatusTests(Base):
    def test_delivery_problem_reaches_the_row(self) -> None:
        row = self.norm(answer([call_row(delivery={"status": "off", "substatuses": ["account_needs_credit"]}, daily_budget=money("13.00"))]))["rows"][0]
        self.assertEqual((row["effective_status"], row["delivery_status"], row["delivery_reason"]), ("ACTIVE", "off", "account_needs_credit"))
        self.assertEqual((row["optimization_goal"], row["destination_type"], row["creative_id"]), ("QUALITY_CALL", "PHONE_CALL", "120200000000000301"))
        self.assertEqual(row["daily_budget"], 13)  # currency units, not cents


if __name__ == "__main__":
    unittest.main()
