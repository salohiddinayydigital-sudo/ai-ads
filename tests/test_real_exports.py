"""Ads Manager / Google Ads interfeysidan yuklangan eksportlar ko'rinishidagi fayllar (sintetik raqamlar, haqiqiy sarlavhalar)."""

from __future__ import annotations

import importlib
import json
import tempfile
import unittest
from pathlib import Path

from tests._helpers import VAULT, run_tool_inproc

ae = importlib.import_module("ad-export-analyzer")
nz = importlib.import_module("normalize")
FX = VAULT / "tests" / "fixtures" / "exports"


def _csv(tmp: str, text: str, name: str = "x.csv") -> Path:
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return p


class SearchCampaignAdviceTests(unittest.TestCase):
    """Google'da "hook" yo'q, brend kampaniyasi esa arzon bo'lgani uchun ko'paytirilmaydi."""

    def test_google_campaigns_get_search_advice(self) -> None:
        for lang, hook in (("uz", "Hook"), ("ru", "хук"), ("en", "hook")):
            res = ae.analyze_export(FX / "google_campaigns.csv", lang=lang)
            got = {d["name"]: d for d in res["decisions"]}
            self.assertIn("search-ads pmax", got["PMax"]["action"])
            self.assertEqual(got["Brand"]["verdict"], "KEEP_AND_MONITOR")
            self.assertIn("search-ads share", got["Brand"]["action"])
            self.assertTrue(got["Search | Kurs"]["verdict"].startswith("SCALE"))
            text = ae.render_text(res, lang=lang)
            self.assertNotIn(hook, text)
            self.assertIn("search-ads share", text)
            self.assertNotRegex(text, r"(chastota|частота|frequency) —")

    def test_meta_export_keeps_creative_advice(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = ae.analyze_export(_csv(tmp, "Campaign name,Amount spent (USD),Leads\nBrand video,100,40\nYangi,300,10\n"), target_cpa=8.0)
        got = {d["name"]: d for d in res["decisions"]}
        self.assertTrue(got["Brand video"]["verdict"].startswith("SCALE"))
        self.assertIn("Hook", got["Yangi"]["action"])


class MetaUiExportTests(unittest.TestCase):
    def test_ad_level_names_and_parents(self) -> None:
        res = ae.analyze_export(FX / "meta_ui_en.csv", target_cpa=8.0)
        self.assertEqual(res["level"], "ad")
        self.assertEqual([d["name"] for d in res["decisions"]], ["Reels-Dilnoza-v1", "Static-narx-v2", "Reels-ustoz-v3"])
        self.assertEqual(res["decisions"][0]["parents"], {"campaign": "UZ | Leads | Kurs", "adset": "LAL 1%"})
        self.assertEqual(res["period"]["days"], 14)

    def test_zero_conversion_spend_stays_in_family_cpa(self) -> None:
        res = ae.analyze_export(FX / "meta_ui_en.csv", target_cpa=8.0)
        self.assertEqual(res["summary_by_conversion_family"]["LEAD"]["spend"], 399.5)
        self.assertEqual(res["summary_by_conversion_family"]["LEAD"]["cpa"], 8.5)
        self.assertNotIn("NONE", res["summary_by_conversion_family"])

    def test_russian_export_with_uzs(self) -> None:
        res = ae.analyze_export(FX / "meta_ui_ru.csv", target_cpa=60000)
        self.assertEqual((res["currency"], res["summary"]["total_spend"]), ("UZS", 3520500.5))
        self.assertIsNone(res["summary"]["total_spend_usd"])
        self.assertEqual(res["decisions"][0]["frequency"], 2.03)
        self.assertEqual(res["decisions"][1]["verdict"], "KILL_ZERO_CONV")

    def test_target_in_wrong_currency_is_refused(self) -> None:
        with self.assertRaises(ae.ExportFormatError):
            ae.analyze_export(FX / "meta_ui_ru.csv", target_cpa=8.0)

    def test_traffic_results_are_not_leads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = ae.analyze_export(_csv(tmp, "Campaign name,Amount spent (USD),Results,Result indicator\n"
                                              "Traffic,100,900,actions:link_click\nLeads,100,10,actions:lead\n"), target_cpa=10)
        self.assertEqual(res["decisions"][0]["verdict"], "NOT_JUDGED_UPPER_FUNNEL")
        self.assertEqual(res["active_conversion_families"], ["LEAD"])
        self.assertEqual(res["summary"]["total_conversions"], 10)

    def test_summary_row_with_blank_name_is_dropped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = ae.analyze_export(_csv(tmp, "Campaign name,Amount spent (USD),Leads\n,300,30\nA,100,10\nB,200,20\n"), target_cpa=10)
        self.assertEqual((res["summary"]["total_spend"], res["skipped_total_rows"]), (300.0, 1))

    def test_purchase_and_lead_columns_do_not_swap_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = _csv(tmp, "Campaign name,Amount spent (USD),Leads,Purchases\nA,100,40,5\n")
            self.assertEqual(ae.analyze_export(p, target_cpa=20)["decisions"][0]["cpa"], 20.0)
            self.assertEqual(ae.analyze_export(p, target_cpa=20, primary_conversion="lead")["decisions"][0]["cpa"], 2.5)


class GoogleUiExportTests(unittest.TestCase):
    def test_total_row_in_first_column_is_not_double_counted(self) -> None:
        res = ae.analyze_export(FX / "google_campaigns.csv", target_cpa=10)
        self.assertEqual((res["summary"]["total_spend"], res["summary"]["total_conversions"]), (571.07, 47))
        self.assertEqual(res["skipped_total_rows"], 1)
        self.assertEqual((res["period"]["since"], res["period"]["until"]), ("2026-12-01", "2026-12-14"))

    def test_search_term_report_uses_the_term_as_name(self) -> None:
        res = ae.analyze_export(FX / "google_search_terms.csv", target_cpa=7)
        self.assertIn("bepul ingliz tili kursi", [d["name"] for d in res["decisions"]])
        self.assertTrue(any("search-ads" in w for w in res["warnings"]))


class DecisionTests(unittest.TestCase):
    def _one(self, spend: float, conv: int, target: float | None = 10.0, extra: str = "") -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            p = _csv(tmp, f"Ad name,Amount spent (USD),Leads\nX,{spend},{conv}\n{extra}")
            return ae.analyze_export(p, target_cpa=target)["decisions"][0]

    def test_target_in_the_wrong_currency_is_refused_both_ways(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            som = _csv(tmp, "Ad name,Amount spent (UZS),Leads\nX,900000,10\n")
            with self.assertRaises(ae.TargetCurrencyError):
                ae.analyze_export(som, target_cpa=7)
            usd = _csv(tmp, "Ad name,Amount spent (USD),Leads\nX,90,10\n")
            with self.assertRaises(ae.TargetCurrencyError):
                ae.analyze_export(usd, target_cpa=90000)

    def test_no_target_never_invents_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = ae.analyze_export(_csv(tmp, "Ad name,Amount spent (UZS),Leads\nX,900000,0\nY,500000,0\n"))
        self.assertEqual({d["verdict"] for d in res["decisions"]}, {"NOT_JUDGED_NO_TARGET"})
        self.assertEqual(res["target_cpa_basis"], "NONE")

    def test_relative_basis_is_disclosed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = ae.analyze_export(_csv(tmp, "Ad name,Amount spent (USD),Leads\nX,100,20\nY,100,2\n"))
        self.assertEqual(res["target_cpa_basis"], "ACCOUNT_BLENDED_CPA")
        self.assertTrue(res["warnings"])

    def test_zero_conversion_thresholds(self) -> None:
        self.assertEqual(self._one(14, 0)["verdict"], "KEEP_AND_MONITOR")
        self.assertEqual(self._one(17, 0)["verdict"], "WATCH_ZERO_CONV")
        self.assertEqual(self._one(20, 0)["verdict"], "KILL_ZERO_CONV")

    def test_high_cpa_on_one_conversion_is_not_a_kill(self) -> None:
        one = self._one(15, 1)
        self.assertEqual((one["verdict"], one["evidence"]["level"]), ("WATCH_HIGH_CPA", "weak"))
        self.assertEqual(self._one(300, 12)["verdict"], "KILL_OR_REBUILD")

    def test_poisson_cdf(self) -> None:
        self.assertAlmostEqual(ae.poisson_cdf(0, 3.0), 0.0498, places=3)
        self.assertAlmostEqual(ae.poisson_cdf(6, 12.0), 0.0458, places=3)
        self.assertLessEqual(ae.poisson_cdf(5000, 5000.0), 1.0)

    def test_unknown_frequency_stays_unknown(self) -> None:
        self.assertIsNone(self._one(100, 20)["frequency"])

    def test_mixed_currencies_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = _csv(tmp, "Campaign name,Currency,Cost,Leads\nA,USD,100,10\nB,UZS,900000,9\n")
            with self.assertRaises(ae.ExportFormatError):
                ae.analyze_export(p, target_cpa=10)
            self.assertEqual(ae.analyze_export(p, target_cpa=10, only_currency="usd")["summary"]["total_spend"], 100.0)


class DecimalConventionTests(unittest.TestCase):
    def test_comma_decimal_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rows = ae.load_rows(_csv(tmp, "Кампания;Расход;Частота;Показы\nA;1 234,50;2,035;1.234\n"))
        self.assertEqual((rows[0]["Частота"], rows[0]["Показы"]), ("2.035", "1234"))

    def test_comma_thousands_file_is_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rows = ae.load_rows(_csv(tmp, "Campaign;Cost;Impr.\nA;12.50;1,234\n"))
        self.assertEqual(rows[0]["Impr."], "1,234")

    def test_loose_dates(self) -> None:
        for raw in ("2026-12-01", "01.12.2026", "Dec 1, 2026", "December 1, 2026", "1 декабря 2026 г.", "1-dekabr 2026"):
            self.assertEqual(ae.parse_loose_date(raw), "2026-12-01", raw)
        self.assertIsNone(ae.parse_loose_date("hello"))
        self.assertIsNone(ae.parse_loose_date("31.02.2026"))


class NormalizeUiCsvTests(unittest.TestCase):
    def test_meta_csv_levels_ids_and_period(self) -> None:
        doc = nz.normalize("meta_csv", FX / "meta_ui_ru.csv")
        r1, r2 = doc["rows"]
        self.assertEqual((r1["platform"], r1["level"], r1["entity_name"], r1["adset_name"]), ("meta", "ad", "Reels 1", "LAL 1%"))
        self.assertNotEqual(r1["entity_id"], r2["entity_id"])
        self.assertEqual((r1["date"], r1["period_end"]), ("2026-12-01", "2026-12-14"))
        self.assertEqual(r1["conversions"], {"lead": 41})
        self.assertEqual(nz.validate_metrics(doc), [])

    def test_google_csv_date_comes_from_the_report_header(self) -> None:
        doc = nz.normalize("google_csv", FX / "google_campaigns.csv")
        self.assertEqual((len(doc["rows"]), doc["rows"][0]["date"], doc["skipped_rows"]), (3, "2026-12-01", 1))

    def test_pulse_refuses_period_totals_as_daily_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "m.json"
            out.write_text(json.dumps(nz.normalize("meta_csv", FX / "meta_ui_en.csv")), encoding="utf-8")
            proc = run_tool_inproc("pulse.py", "run", "--client", "x", "--metrics", str(out))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("kunlik", proc.stderr + proc.stdout)

    def test_same_ad_name_in_two_ad_sets_is_two_entities(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            doc = nz.normalize("meta_csv", _csv(tmp, "Day,Ad set name,Ad name,Amount spent (USD),Leads\n"
                                                     "2026-12-01,A,Video,10,1\n2026-12-01,B,Video,20,2\n"))
        self.assertEqual(len({r["entity_id"] for r in doc["rows"]}), 2)


if __name__ == "__main__":
    unittest.main()
