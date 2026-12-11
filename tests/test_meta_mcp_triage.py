"""Live Meta read path: official Meta Ads MCP answer -> snapshot -> metrics.v1 -> morning triage.

All data here is synthetic. The adapter is pinned against the field names of the MCP tool
`ads_get_ad_entities` (amount_spent, link_click, lead, omni_purchase, results ...) and the
tolerant envelope reader; the chain test runs the tools the way `tyrion_run` does, inside a
temporary workspace, so nothing is written into the plugin folder.
"""

from __future__ import annotations

import datetime as dt
import importlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests._helpers import VAULT, run_tool_inproc  # also puts tools/ on sys.path

import normalize as nz  # noqa: E402

mcp = importlib.import_module("tyrion-mcp-server")
ae = importlib.import_module("ad-export-analyzer")

FIX = Path(__file__).resolve().parent / "fixtures" / "raw" / "meta_mcp_ad_entities.json"


def _write(path: Path, doc) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _triage_snapshot(days: int = 28, end: dt.date = dt.date(2026, 12, 10)) -> dict:
    """Two synthetic ads; ad A's CPL jumps in the last 7 days, ad B stays efficient."""
    ents = []
    for i in range(days):
        d = str(end - dt.timedelta(days=days - 1 - i))
        spike = i >= days - 7
        ents.append({"id": "120200000000000101", "name": "SYN | UGC hook A", "date_start": d, "date_stop": d,
                     "amount_spent": "200000", "impressions": 25000, "reach": 11000,
                     "link_click": 190 if spike else 300,
                     "lead": {"values": [{"value": "7" if spike else "20", "attribution_windows": ["default"]}]}})
        ents.append({"id": "120200000000000102", "name": "SYN | Testimonial B", "date_start": d, "date_stop": d,
                     "amount_spent": 120000, "impressions": 14000, "reach": 9000, "link_click": 210, "lead": 14})
    return {"synthetic": True, "ad_entities": ents, "pagination": {"next_cursor": None}}


class MetaMcpAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.doc = nz.normalize("meta_mcp", FIX, level="ad", currency="UZS", account_id="act_2000000003")

    def test_fixture_is_valid_metrics_v1(self) -> None:
        self.assertEqual(nz.validate_metrics(self.doc), [])
        self.assertEqual(len(self.doc["rows"]), 3)
        self.assertTrue(self.doc["synthetic"])
        for row in self.doc["rows"]:
            self.assertEqual((row["source"], row["level"], row["evidence_label"]), ("meta_mcp", "ad", "UNVERIFIED"))

    def test_field_mapping_and_attribution_values(self) -> None:
        a = self.doc["rows"][0]
        self.assertEqual(a["entity_id"], "120200000000000101")  # the ad's own id, not its adset_id
        self.assertEqual(a["spend"], 185000.5)  # amount_spent as a numeric string
        self.assertEqual(a["link_clicks"], 305)  # {"value": ...}
        self.assertEqual(a["conversions"], {"lead": 17})  # default attribution window, not 7d_click
        self.assertEqual(a["thruplay"], 1200)
        self.assertEqual(self.doc["rows"][1]["frequency"], round(22000 / 10100, 4))  # derived when absent
        b = self.doc["rows"][2]
        self.assertEqual(b["conversions"], {"purchase": 3})
        self.assertEqual(b["conversion_value"], 1350000)

    def test_unknown_fields_are_reported_not_guessed(self) -> None:
        self.assertEqual(self.doc["unmapped_columns"], ["creative_diversity_label"])

    def test_level_is_required_for_bare_entities(self) -> None:
        with self.assertRaisesRegex(nz.NormalizeError, "--level"):
            nz.normalize("meta_mcp", FIX, currency="UZS")

    def test_envelope_level_currency_and_account_hints(self) -> None:
        raw = json.loads(FIX.read_text(encoding="utf-8"))
        raw.update({"level": "ad", "account_currency": "UZS", "ad_account_id": "act_9"})
        with tempfile.TemporaryDirectory() as td:
            doc = nz.normalize("meta_mcp", _write(Path(td) / "r.json", raw))
        self.assertEqual({(r["currency"], r["account_id"], r["level"]) for r in doc["rows"]}, {("UZS", "act_9", "ad")})

    def test_mcp_text_wrapper_and_saved_pages(self) -> None:
        raw = json.loads(FIX.read_text(encoding="utf-8"))
        page1 = {"ad_entities": raw["ad_entities"][:2], "pagination": {"next_cursor": "c2"}}
        page2 = {"ad_entities": raw["ad_entities"][2:], "pagination": {"next_cursor": None}}
        wrapped = {"content": [{"type": "text", "text": json.dumps(page1)}]}
        with tempfile.TemporaryDirectory() as td:
            doc = nz.normalize("meta_mcp", _write(Path(td) / "p.json", [page1, page2]), level="ad", currency="UZS")
            self.assertEqual(len(doc["rows"]), 3)
            self.assertNotIn("pagination_incomplete", doc)
            part = nz.normalize("meta_mcp", _write(Path(td) / "w.json", wrapped), level="ad", currency="UZS")
            self.assertEqual(len(part["rows"]), 2)
            self.assertTrue(part["pagination_incomplete"])  # a next_cursor was left unread

    def test_aggregate_rows_take_date_flag_and_results_fallback(self) -> None:
        raw = {"ad_entities": [{"id": "c1", "name": "SYN agg", "amount_spent": 5000, "results": 4}]}
        with tempfile.TemporaryDirectory() as td:
            path = _write(Path(td) / "a.json", raw)
            with self.assertRaisesRegex(nz.NormalizeError, "sana"):
                nz.normalize("meta_mcp", path, level="campaign", currency="USD")
            doc = nz.normalize("meta_mcp", path, level="campaign", currency="USD", date="2026-12-10")
        self.assertEqual(doc["rows"][0]["date"], "2026-12-10")
        self.assertEqual(doc["rows"][0]["conversions"], {"conversion": 4})
        self.assertEqual(doc["rows"][0]["evidence_label"], "MEASURED_ACCOUNT_DATA")

    def test_legacy_graph_shaped_mcp_snapshot_still_reads(self) -> None:
        doc = nz.normalize("meta_mcp", FIX.parent / "meta_mcp_insights.json")
        self.assertEqual(nz.validate_metrics(doc), [])
        self.assertTrue(doc["rows"])


class MergeTests(unittest.TestCase):
    def test_merge_replaces_same_day_entity_and_keeps_history(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "metrics.v1.json"
            first = _write(Path(td) / "d1.json", {"ad_entities": [
                {"id": "a1", "date_start": "2026-12-09", "amount_spent": 100},
                {"id": "a1", "date_start": "2026-12-10", "amount_spent": 50}]})
            second = _write(Path(td) / "d2.json", {"ad_entities": [
                {"id": "a1", "date_start": "2026-12-10", "amount_spent": 80},
                {"id": "a1", "date_start": "2026-12-11", "amount_spent": 90}]})
            common = ["--level", "ad", "--currency", "USD", "--out", str(out), "--merge"]
            self.assertEqual(run_tool_inproc("normalize.py", "meta_mcp", "--input", str(first), *common).returncode, 0)
            self.assertEqual(run_tool_inproc("normalize.py", "meta_mcp", "--input", str(second), *common).returncode, 0)
            doc = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(nz.validate_metrics(doc), [])
        self.assertEqual([(r["date"], r["spend"]) for r in doc["rows"]],
                         [("2026-12-09", 100), ("2026-12-10", 80), ("2026-12-11", 90)])
        self.assertNotIn("synthetic", doc)

    def test_merge_refuses_a_foreign_out_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = _write(Path(td) / "metrics.v1.json", {"not": "metrics"})
            raw = _write(Path(td) / "d.json", {"ad_entities": [{"id": "a1", "date_start": "2026-12-09", "amount_spent": 1}]})
            proc = run_tool_inproc("normalize.py", "meta_mcp", "--input", str(raw), "--level", "ad", "--currency", "USD",
                                   "--out", str(out), "--merge")
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")), {"not": "metrics"})


class AnalyzerWindowTests(unittest.TestCase):
    def test_last_days_counts_back_from_newest_date(self) -> None:
        rows = [{"date": f"2026-12-{d:02d}"} for d in (1, 5, 8, 10)]
        kept, window = ae.last_days(rows, 3)
        self.assertEqual([r["date"] for r in kept], ["2026-12-08", "2026-12-10"])
        self.assertEqual(window, {"days": 3, "since": "2026-12-08", "until": "2026-12-10", "rows": 2})

    def test_days_needs_metrics(self) -> None:
        proc = run_tool_inproc("ad-export-analyzer.py", "analyze", "--file", str(FIX), "--days", "7")
        self.assertEqual(proc.returncode, 2)


class MorningTriageChainTests(unittest.TestCase):
    """snapshot -> `tyrion_run normalize meta_mcp` -> `tyrion_run pulse run` -> `tyrion_run ad-export-analyzer --days 7`."""

    def test_chain_flags_the_spike_and_keeps_data_in_the_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as ws, mock.patch.dict(os.environ, {"TYRION_WORKSPACE": ws}):
            _write(Path(ws) / "clients" / "syn-demo" / "data" / "raw" / "2026-12-11-meta_mcp.json", _triage_snapshot())
            norm = mcp.run_cli_tool("normalize", [
                "meta_mcp", "--input", "clients/syn-demo/data/raw/2026-12-11-meta_mcp.json",
                "--out", "clients/syn-demo/data/metrics.v1.json", "--level", "ad", "--currency", "UZS",
                "--account-id", "act_2000000003", "--merge"], 60)
            self.assertEqual(norm["exit_code"], 0, norm.get("stderr"))
            self.assertTrue((Path(ws) / "clients" / "syn-demo" / "data" / "metrics.v1.json").is_file())

            pulse = mcp.run_cli_tool("pulse", ["run", "--client", "syn-demo", "--format", "json"], 60)
            self.assertEqual(pulse["exit_code"], 0, pulse.get("stderr"))
            flagged = {f["check"]: f["severity"] for f in pulse["result"]["findings"] if f["status"] == "flagged"}
            self.assertEqual(flagged.get("cpa_drift"), "critical")
            self.assertEqual(pulse["result"]["windows"]["conversion_event"], "lead")

            tri = mcp.run_cli_tool("ad-export-analyzer", [
                "analyze", "--metrics", "clients/syn-demo/data/metrics.v1.json", "--target-cpa", "12000",
                "--currency", "UZS", "--days", "7", "--json"], 60)
            self.assertEqual(tri["exit_code"], 0, tri.get("stderr"))
            verdicts = {d["name"]: d["verdict"] for d in tri["result"]["decisions"]}
            self.assertTrue(verdicts["SYN | UGC hook A"].startswith("KILL"))
            self.assertTrue(verdicts["SYN | Testimonial B"].startswith("SCALE"))
            self.assertEqual(tri["result"]["window"]["since"], "2026-12-04")
        self.assertFalse((VAULT / "clients" / "syn-demo").exists())


class MorningTriageDocTests(unittest.TestCase):
    def test_command_documents_the_live_read_path(self) -> None:
        text = (VAULT / "commands" / "morning-triage.md").read_text(encoding="utf-8")
        for needle in ("ads_get_ad_entities", "time_increment", "data/raw/", "tyrion_run normalize meta_mcp",
                       "--merge", "tyrion_run pulse run", "--days", "next_cursor"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
