"""Small accounts that run click-to-call, Instagram Direct and lead campaigns side by side (all data synthetic).

Each test is one wrong money decision found by the 2026-12-25 audit: a daily export judged row by row, calls read
as "0 results", calls and messages added together, a saved goal that the daily check never looked at.
"""

from __future__ import annotations

import csv
import datetime as dt
import importlib
import json
import tempfile
import unittest
from pathlib import Path

from tests._helpers import run_tool_inproc

ae = importlib.import_module("ad-export-analyzer")
ca = importlib.import_module("creative-analytics")
cw = importlib.import_module("client-workspace")
nz = importlib.import_module("normalize")
pulse = importlib.import_module("pulse")
qa = importlib.import_module("quick-audit")
rh = importlib.import_module("report-html")
ge = importlib.import_module("goal_events")

CALL_IND = "actions:click_to_call_native_call_placed"
DM_IND = "actions:onsite_conversion.messaging_conversation_started_7d"
DAY0 = dt.date(2026, 12, 1)


def day(i: int) -> str:
    return str(DAY0 + dt.timedelta(days=i))


class Base(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def csv(self, name: str, rows: list[dict]) -> Path:
        path = self.dir / name
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return path

    def verdicts(self, res: dict) -> list[tuple[str, str]]:
        return [(d["name"], d["verdict"]) for d in res["decisions"]]


def daily_calls() -> list[dict]:
    """Two ad sets, $10 a day for 14 days, 28 calls each: exactly at the $5 target, with zero-call days in between."""
    rows = []
    for name, pattern in (("Toshkent 25-45", (0, 4)), ("Samarqand", (2, 2))):
        for i in range(14):
            n = pattern[i % 2]
            rows.append({"Day": day(i), "Reporting starts": day(i), "Reporting ends": day(i), "Campaign name": "Calls", "Ad set name": name,
                         "Amount spent (USD)": "10.00", "Impressions": 2000, "Frequency": 1.2, "Results": n or "", "Result indicator": CALL_IND if n else ""})
    return rows


def age_split() -> list[dict]:
    ages = (("18-24", 12, 0), ("25-34", 60, 14), ("35-44", 45, 9), ("45-54", 20, 4), ("55-64", 10, 0))
    return [{"Reporting starts": day(0), "Reporting ends": day(13), "Ad set name": "Toshkent", "Age": a, "Amount spent (USD)": s,
             "Impressions": s * 200, "Results": n or "", "Result indicator": CALL_IND if n else ""} for a, s, n in ages]


class ExportGroupingTests(Base):
    def test_a_daily_export_is_judged_per_ad_set_not_per_day(self) -> None:
        res = ae.analyze_export(self.csv("daily.csv", daily_calls()), target_cpa=5)
        self.assertEqual(self.verdicts(res), [("Toshkent 25-45", "KEEP_AND_MONITOR"), ("Samarqand", "KEEP_AND_MONITOR")])
        self.assertEqual((res["summary"]["total_spend"], res["summary"]["total_conversions"]), (280.0, 56))
        self.assertEqual(res["summary"]["estimated_wasted_spend"], 0)
        self.assertEqual((res["period"]["days"], res["source_rows"]), (14, 28))
        self.assertIsNone(res["decisions"][0]["frequency"])  # daily frequencies do not add up to a period frequency

    def test_quick_audit_inherits_the_grouping(self) -> None:
        res = qa.run_audit([str(self.csv("daily.csv", daily_calls()))], target_cpa=5)
        self.assertEqual([x["kind"] for x in res["do_now"] if x["kind"] in ("kill", "zero_all")], [])

    def test_a_breakdown_gives_one_verdict_and_a_segment_table(self) -> None:
        res = ae.analyze_export(self.csv("age.csv", age_split()), target_cpa=5)
        self.assertEqual(self.verdicts(res), [("Toshkent", "KEEP_AND_MONITOR")])
        seg = {s["segment"]: s for s in res["segments"]["rows"]}
        self.assertEqual(res["segments"]["by"], ["Age"])
        self.assertEqual((seg["25-34"]["spend"], seg["25-34"]["conversions"], seg["55-64"]["cpa"]), (60, 14, None))
        text = ae.render_text(res)
        self.assertIn("25-34", text)
        self.assertIn("Breakdown Effect", text)

    def test_the_same_names_in_one_period_are_different_ad_sets(self) -> None:
        rows = [{"Reporting starts": day(0), "Reporting ends": day(13), "Ad set name": "Broad", "Amount spent (USD)": s, "Results": n, "Result indicator": CALL_IND}
                for s, n in ((50, 10), (60, 0))]
        res = ae.analyze_export(self.csv("same.csv", rows), target_cpa=5)
        self.assertEqual(self.verdicts(res), [("Broad", "KEEP_AND_MONITOR"), ("Broad", "KILL_ZERO_CONV")])

    def test_segments_of_a_metrics_file(self) -> None:
        rows = [{**metric("s1", "Toshkent", "call", spend, n), "breakdown": {"region": region}} for region, spend, n in (("Tashkent", 40, 10), ("Samarqand", 10, 1))]
        path = self.dir / "m.json"
        path.write_text(json.dumps({"schema": "metrics.v1", "rows": rows}), encoding="utf-8")
        proc = run_tool_inproc("ad-export-analyzer.py", "analyze", "--metrics", str(path), "--target-cpa", "5", "--json")
        res = json.loads(proc.stdout)
        self.assertEqual(len(res["decisions"]), 1)
        self.assertEqual({s["segment"]: s["cpa"] for s in res["segments"]["rows"]}, {"Tashkent": 4, "Samarqand": 10})


class ResultColumnTests(Base):
    def rows(self, column: str, **extra) -> list[dict]:
        return [{"Reporting starts": day(0), "Reporting ends": day(13), "Ad set name": n, "Amount spent (USD)": s, column: c, **extra}
                for n, s, c in (("A", 100, 25), ("B", 60, 12))]

    def test_call_and_message_columns_are_results(self) -> None:
        for column, family in (("Phone calls placed", "CALL"), ("Звонки", "CALL"), ("Совершенные телефонные звонки", "CALL"),
                               ("Messaging conversations started", "MESSAGING"), ("Начатые переписки", "MESSAGING")):
            with self.subTest(column):
                res = ae.analyze_export(self.csv("c.csv", self.rows(column)), target_cpa=5)
                self.assertEqual(res["active_conversion_families"], [family])
                self.assertEqual(res["summary"]["total_conversions"], 37)
                self.assertEqual(self.verdicts(res)[0][1], "SCALE (+20% / 48h)")

    def test_long_calls_are_quality_not_extra_results(self) -> None:
        rows = self.rows("Phone calls placed", **{"20-second phone calls": 9, "60-second phone calls": 4, "Cost per phone call placed (USD)": 4})
        res = ae.analyze_export(self.csv("q.csv", rows), target_cpa=5)
        self.assertEqual(res["summary"]["total_conversions"], 37)
        self.assertEqual(res["decisions"][0]["quality"], {"call_20s": 9, "call_60s": 4})
        self.assertIn("20", ae.render_text(res))

    def test_without_a_result_column_nothing_is_judged(self) -> None:
        res = ae.analyze_export(self.csv("n.csv", self.rows("Some new metric")), target_cpa=5)
        self.assertEqual({v for _, v in self.verdicts(res)}, {"NOT_JUDGED_NO_RESULTS"})
        self.assertEqual(res["summary"]["estimated_wasted_spend"], 0)
        self.assertIn("Some new metric", " ".join(res["warnings"]))

    def test_calls_do_not_hide_the_optimised_result(self) -> None:
        rows = [{"Ad set name": "DM", "Amount spent (USD)": 50, "Results": 50, "Phone calls placed": 1, "Messaging conversations started": 50}]
        self.assertEqual(ae.analyze_export(self.csv("d.csv", rows), target_cpa=5)["active_conversion_families"], ["MESSAGING"])

    def test_rouble_header_with_a_dot_is_not_read_as_dollars(self) -> None:
        for header in ("Расход (руб.)", "Расход, руб.", "Расход (руб)"):
            rows = [{"Кампания": "Поиск", header: 2501, "Конверсии": 10}]
            self.assertEqual(ae.analyze_export(self.csv("y.csv", rows), target_cpa=500)["currency"], "RUB", header)

    def test_an_assumed_currency_is_said_out_loud(self) -> None:
        path = self.csv("u.csv", [{"Campaign": "A", "Cost": 100, "Conversions": 10}])
        res = json.loads(run_tool_inproc("ad-export-analyzer.py", "analyze", "--file", str(path), "--target-cpa", "5", "--json").stdout)
        self.assertTrue(any("USD" in w and "--currency" in w for w in res["warnings"]))
        res = json.loads(run_tool_inproc("ad-export-analyzer.py", "analyze", "--file", str(path), "--target-cpa", "5", "--currency", "USD", "--json").stdout)
        self.assertFalse(any("--currency" in w for w in res["warnings"]))


class MixedAccountTests(Base):
    def mixed(self) -> Path:
        base = {"Reporting starts": day(0), "Reporting ends": day(13)}
        return self.csv("mixed.csv", [{**base, "Ad set name": "A", "Amount spent (USD)": 100, "Results": 20, "Result indicator": CALL_IND},
                                      {**base, "Ad set name": "B", "Amount spent (USD)": 100, "Results": 50, "Result indicator": DM_IND},
                                      {**base, "Ad set name": "C", "Amount spent (USD)": 8, "Results": "", "Result indicator": CALL_IND}])

    def test_two_kinds_of_results_are_not_zero_results(self) -> None:
        kinds = {x["kind"] for x in qa.run_audit([str(self.mixed())], target_cpa=5)["do_now"]}
        self.assertNotIn("zero_all", kinds)

    def test_a_traffic_export_is_not_a_broken_pixel(self) -> None:
        path = self.csv("t.csv", [{"Campaign name": "Traffic", "Amount spent (USD)": 90, "Results": 900, "Result indicator": "actions:link_click"}])
        self.assertNotIn("zero_all", {x["kind"] for x in qa.run_audit([str(path)], target_cpa=5)["do_now"]})

    def test_real_zero_is_still_reported(self) -> None:
        path = self.csv("z.csv", [{"Campaign name": "Leads", "Amount spent (USD)": 90, "Results": 0, "Result indicator": "actions:lead"}])
        self.assertIn("zero_all", {x["kind"] for x in qa.run_audit([str(path)], target_cpa=5)["do_now"]})


def metric(entity: str, name: str, event: str | None, spend: float, n: float, date: str = "2026-12-14", level: str = "adset", **extra) -> dict:
    row = {"date": date, "platform": "meta", "account_id": "act_1", "level": level, "entity_id": entity, "entity_name": name, "spend": spend,
           "currency": "USD", "impressions": spend * 200, "link_clicks": spend * 4, "source": "meta_mcp", "evidence_label": "UNVERIFIED", "synthetic": True}
    if event and n:
        row["conversions"] = {event: n}
    row.update(extra)
    return row


def month(call_stops: bool = False) -> list[dict]:
    """28 days: a call ad set ($15 a day, 3 calls) and a small Direct ad set ($5 a day, 12 conversations)."""
    rows = []
    for i in range(28):
        n = 0 if call_stops and i >= 21 else 3
        rows.append(metric("s1", "Calls", "call", 15, n, day(i - 14)))
        rows.append(metric("s2", "Direct", "messaging", 5, 12, day(i - 14)))
    return rows


class GoalEventTests(Base):
    def test_a_goal_finds_its_event_whatever_it_is_called(self) -> None:
        have = {"lead", "messaging", "call", "purchase"}
        for wanted, event in (("Lead", "lead"), ("Purchase", "purchase"), ("Contact", "call"), ("Qo'ng'iroq", "call"), ("calls", "call"),
                              ("Direct", "messaging"), ("Messages", "messaging"), ("CompleteRegistration", None)):
            self.assertEqual(ge.match_event(wanted, have), event, wanted)
        self.assertEqual(ge.match_event("lead", {"Lead"}), "Lead")

    def test_without_a_goal_the_event_with_most_money_behind_it_wins(self) -> None:
        self.assertEqual(ge.pick_event(month(), {})[0], "call")  # 336 cheap messages do not outvote $420 spent on calls

    def test_a_goal_missing_from_the_data_is_replaced_and_said(self) -> None:
        event, note = ge.pick_event(month(), {"primary_event": "Lead"})
        self.assertEqual(event, "call")
        self.assertIn("Lead", note)

    def test_pulse_uses_the_goal_saved_by_client_workspace(self) -> None:
        for goals in ({"primary_event": "call"}, {"primary_event": "Contact"}, {}):
            rep = pulse.run_pulse({"rows": month(call_stops=True)}, {"goals": goals})
            self.assertEqual(rep["windows"]["conversion_event"], "call")
            self.assertIn("tracking_break", {f["check"] for f in rep["findings"] if f["severity"] == "critical"}, goals)

    def test_pulse_cpa_leaves_out_money_spent_on_another_goal(self) -> None:
        rep = pulse.run_pulse({"rows": month()}, {"goals": {"primary_event": "call"}, "pulse_config": {"min_conversions": 10}})
        cpa = next(c["detail"] for c in rep["checks"] if c["check"] == "cpa_drift")
        self.assertEqual((cpa["cpa_recent"], cpa["cpa_baseline"]), (5, 5))

    def test_pacing_works_from_the_monthly_budget_the_setup_stores(self) -> None:
        rep = pulse.run_pulse({"rows": month()}, {"goals": {"primary_event": "call", "monthly_budget": 300}})
        pacing = next(c for c in rep["checks"] if c["check"] == "pacing")
        self.assertEqual(pacing["status"], "flagged")  # $20 a day against $300 a month (about $9.87 a day)
        self.assertEqual(pacing["detail"]["planned_daily"], 9.87)

    def test_baseline_reads_the_default_goal(self) -> None:
        rows = [metric("c1", "Leads", "lead", 12, 4, day(i), level="campaign") for i in range(14)]
        self.assertEqual(cw.compute_baseline(rows, event="Lead")["cpa"], 3)

    def test_google_device_rows_add_up_in_the_daily_check(self) -> None:
        def rows(split: bool) -> list[dict]:
            out = []
            for d in range(1, 15):
                base = {**metric("s1", "Search", "lead", 10, 2), "platform": "google", "date": f"2026-12-{d:02d}"}
                out += [{**base, **{k: base[k] * share for k in ("spend", "impressions", "link_clicks")}, "conversions": {"lead": 2 * share},
                         "breakdown": {"Device": dev}} for dev, share in (("mobile", 0.5), ("desktop", 0.5))] if split else [base]
            return out
        whole, parts = (cw.compute_baseline(rows(x), "lead") for x in (False, True))
        self.assertNotIn("error", parts)
        self.assertEqual(whole, parts)
        pulse.run_pulse({"rows": rows(True)}, {})

    def test_pulse_refuses_breakdown_rows(self) -> None:
        with self.assertRaisesRegex(pulse.PulseError, "region"):
            pulse.run_pulse({"rows": [metric("s1", "Calls", "call", 15, 3, breakdown={"region": "Tashkent"})]}, {})


class DeliveryTests(Base):
    def flagged(self, **extra) -> dict:
        rep = pulse.run_pulse({"rows": [metric("s1", "Calls", "call", 15, 3, day(i), **extra) for i in range(10)]}, {})
        return {f["evidence"]["status"]: f["severity"] for f in rep["findings"] if f["check"] == "delivery_status"}

    def test_unpaid_account_and_ads_in_error_are_critical(self) -> None:
        self.assertEqual(self.flagged(effective_status="ACTIVE", delivery_status="off", delivery_reason="account_needs_credit"), {"account_needs_credit": "critical"})
        self.assertEqual(self.flagged(effective_status="ACTIVE", delivery_status="error", delivery_reason="all_ads_in_error"), {"all_ads_in_error": "critical"})
        self.assertEqual(self.flagged(effective_status="DISAPPROVED"), {"disapproved": "critical"})

    def test_what_the_owner_paused_is_not_an_alarm(self) -> None:
        self.assertEqual(self.flagged(effective_status="PAUSED", delivery_status="off"), {})
        self.assertEqual(self.flagged(effective_status="CAMPAIGN_PAUSED", delivery_status="inactive", delivery_reason="campaign_off"), {})
        self.assertEqual(self.flagged(effective_status="ACTIVE", delivery_status="active"), {})


class ReportTests(Base):
    def test_only_the_goal_is_counted_and_only_its_own_money(self) -> None:
        rows = [metric("s1", "Leads", "lead", 100, 10), metric("s2", "Direct", "messaging", 100, 50)]
        m = rh.build_model({"goals": {"primary_event": "Lead", "target_cpa": 5}}, rows, [], [], "uz")
        self.assertEqual((m["total"]["conv"], m["total"]["cpa"], m["total"]["spend"]), (10, 10, 200))
        self.assertEqual([(g["event"], g["conv"], g["cpa"]) for g in m["by_goal"]], [("lead", 10, 10), ("messaging", 50, 2)])
        page = rh.render_html(m) + rh.render_md(m)
        self.assertNotIn("$3.33", page)
        self.assertIn("$10", page)

    def test_period_export_shows_its_last_day_and_missing_clicks_are_not_zero(self) -> None:
        row = metric("s1", "Leads", "lead", 100, 10, "2026-12-01", period_end="2026-12-14")
        del row["link_clicks"]
        m = rh.build_model({}, [row], [], [], "uz")
        self.assertEqual(m["period"], ("2026-12-01", "2026-12-14"))
        self.assertIsNone(m["total"]["ctr"])


class CreativeTests(Base):
    def ads(self) -> list[dict]:
        return [metric("a1", "aksiya_savol_rasm_ona_v1", "messaging", 20, 40, level="ad"), metric("a2", "narx_savol_rasm_ona_v1", "messaging", 21, 38, level="ad"),
                metric("a3", "narx_savol_video_ona_v1", "call", 100, 20, level="ad"), metric("a4", "isbot_savol_video_ona_v1", "call", 60, 12, level="ad")]

    def test_a_cheap_message_does_not_beat_a_call(self) -> None:
        out = ca.analyze(self.ads(), {})
        self.assertEqual(out["event"], "call")  # most money is behind calls
        self.assertEqual(set(out["ads"]), {"a3", "a4"})
        self.assertEqual(out["other_events"], {"messaging": 2})
        self.assertEqual(set(ca.analyze(self.ads(), {}, "messaging")["ads"]), {"a1", "a2"})

    def test_more_results_than_clicks_does_not_crash(self) -> None:
        out = ca.analyze([metric("a1", "x", "messaging", 20, 400, level="ad")], {})
        self.assertIsNone(out["ads"]["a1"]["cvr_ci95"])


class GraphInsightsTests(unittest.TestCase):
    def test_calls_from_the_graph_api_are_results(self) -> None:
        sync = importlib.import_module("meta-insights-sync")
        actions = [{"action_type": "click_to_call_native_call_placed", "value": "7"}, {"action_type": "click_to_call_native_20s_call_connect", "value": "3"},
                   {"action_type": "onsite_conversion.messaging_conversation_started_7d", "value": "1"}]
        row = {"adset_id": "1", "adset_name": "Calls", "spend": "35", "account_currency": "USD", "actions": actions}
        got = sync.normalize_insights_rows([row])[0]
        self.assertEqual((got["conversion_family"], got["conversions"]), ("CALL", 7))
        self.assertEqual(sync.normalize_insights_rows([row], primary_conversion="messaging")[0]["conversions"], 1)


class NormalizeCsvTests(Base):
    def norm(self, path: Path, *extra: str) -> dict:
        out = self.dir / "out.json"
        proc = run_tool_inproc("normalize.py", "meta_csv", "--input", str(path), "--out", str(out), "--account-id", "act_1", *extra)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return json.loads(out.read_text(encoding="utf-8"))

    def test_reading_a_breakdown_export_twice_keeps_all_the_money(self) -> None:
        path = self.csv("age.csv", age_split())
        for _ in range(2):
            doc = self.norm(path, "--merge")
            self.assertEqual(sum(r["spend"] for r in doc["rows"]), 147)
        self.assertEqual([r["breakdown"] for r in doc["rows"]][0], {"Age": "18-24"})

    def test_the_summary_row_is_skipped(self) -> None:
        rows = daily_calls()[:3]
        total = {k: "" for k in rows[0]} | {"Amount spent (USD)": "30.00", "Reporting starts": day(0), "Reporting ends": day(2)}
        doc = self.norm(self.csv("total.csv", [total, *rows]))
        self.assertEqual((len(doc["rows"]), doc["skipped_rows"]), (3, 1))

    def test_calls_reach_metrics(self) -> None:
        rows = [{"Day": day(0), "Ad set name": "A", "Amount spent (USD)": 30, "Phone calls placed": 6, "20-second phone calls": 3}]
        row = self.norm(self.csv("calls.csv", rows))["rows"][0]
        self.assertEqual((row["conversions"], row["quality_events"]), ({"call": 6}, {"call_20s": 3}))
        rows = [{"Day": day(0), "Ad set name": "A", "Amount spent (USD)": 30, "Results": 6, "Result indicator": CALL_IND}]
        self.assertEqual(self.norm(self.csv("ind.csv", rows))["rows"][0]["conversions"], {"call": 6})


class BreakdownEffectTests(unittest.TestCase):
    def test_a_big_segment_without_results_is_not_balanced(self) -> None:
        for conv in (0, 2):
            res = ae.analyze_breakdown_effect("Feed", 80, conv, "Reels", 20, 10)
            self.assertFalse(res["breakdown_effect_trap_detected"])
            self.assertNotIn("mutanosib", res["explanation"])
            self.assertIn("Feed", res["recommended_action"])
        self.assertIn("mutanosib", ae.analyze_breakdown_effect("Feed", 50, 10, "Reels", 50, 11)["explanation"])



def m_row(**over) -> dict:
    return {"date": day(0), "platform": "meta", "account_id": "act_1", "level": "campaign", "entity_id": "1", "entity_name": "Lidlar", "spend": 100, "currency": "USD",
            "source": "csv", "evidence_label": "UNVERIFIED", "synthetic": True, "conversions": {"lead": 5}, **over}


class DoNotAddTheseTests(Base):
    """Sums that are not true: two currencies, a campaign plus its own ads, a total row plus the only campaign."""

    def analyze_metrics(self, rows: list[dict], *extra: str):
        path = self.dir / "m.json"
        path.write_text(json.dumps({"schema": "metrics.v1", "rows": rows}), encoding="utf-8")
        return run_tool_inproc("ad-export-analyzer.py", "analyze", "--metrics", str(path), "--json", *extra)

    def test_two_currencies_are_never_one_total(self) -> None:
        rows = [m_row(), m_row(date=day(1), currency="UZS", spend=100000)]
        res = self.analyze_metrics(rows)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("valyuta", res.stderr)
        self.assertEqual(self.analyze_metrics(rows, "--only-currency", "USD").returncode, 0)
        with self.assertRaisesRegex(pulse.PulseError, "valyuta"):
            pulse.run_pulse({"rows": rows})
        with self.assertRaisesRegex(ValueError, "valyuta"):
            rh.build_model({}, rows, [], [], "uz")

    def test_same_name_in_two_currencies_is_not_summed_by_the_reader(self) -> None:
        rows = [{"Day": day(0), "Campaign name": "Lidlar", "Spend": s, "Currency": c, "Leads": 3} for s, c in ((10, "USD"), (100000, "UZS"))]
        doc = nz.normalize("generic_csv", self.csv("two.csv", rows), level="campaign", platform="meta")
        self.assertEqual(sorted((r["currency"], r["spend"]) for r in doc["rows"]), [("USD", 10), ("UZS", 100000)])

    def test_a_campaign_and_its_ads_are_the_same_money(self) -> None:
        rows = [m_row(), m_row(level="ad", entity_id="9", entity_name="Reklama")]
        res = json.loads(self.analyze_metrics(rows).stdout)
        self.assertEqual(res["summary"]["total_spend"] if "summary" in res else res["total_spend"], 100)
        self.assertTrue(any("daraja" in w for w in res["warnings"]))

    def test_accounts_saved_at_different_levels_both_stay(self) -> None:
        rows = [m_row(), m_row(level="ad", entity_id="9"), m_row(account_id="act_2", level="adset", entity_id="7", spend=40)]
        self.assertEqual(sum(r["spend"] for r in pulse.pick_level(rows)), 140)

    def test_the_total_row_of_a_single_campaign_is_skipped(self) -> None:
        rows = [{"Campaign name": n, "Amount spent (USD)": 100, "Results": "", "Reporting starts": day(0), "Reporting ends": day(6)} for n in ("", "Lidlar")]
        self.assertEqual([d["name"] for d in ae.analyze_export(self.csv("one.csv", rows), target_cpa=5)["decisions"]], ["Lidlar"])

    def test_a_channel_is_judged_by_its_own_result(self) -> None:
        rows = [m_row(spend=20, conversions={"lead": 4}), m_row(platform="google", account_id="g", entity_id="5", spend=100, conversions={"conversion": 20})]
        google = next(c for c in rh.build_model({"goals": {"primary_event": "Lead"}}, rows, [], [], "en")["channels"] if c["platform"].startswith("google"))
        self.assertEqual((google["conv"], google["cpa"]), (20, 5))
        self.assertIn("·", google["platform"])

    def test_the_report_makes_its_own_folder(self) -> None:
        path = self.dir / "m.json"
        path.write_text(json.dumps({"schema": "metrics.v1", "rows": [m_row()]}), encoding="utf-8")
        out = self.dir / "output" / "demo" / "r.html"
        res = run_tool_inproc("report-html.py", "--metrics", str(path), "--out", str(out), "--md", str(self.dir / "md" / "r.md"))
        self.assertEqual((res.returncode, out.is_file()), (0, True))


if __name__ == "__main__":
    unittest.main()
