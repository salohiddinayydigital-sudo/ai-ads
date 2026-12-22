"""quick-audit: bitta buyruqli tekshiruv, summalarni ikki marta sanamaslik, halol ball. calculator: mer/influencer."""

from __future__ import annotations

import contextlib
import importlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests._helpers import VAULT  # noqa: F401

qa = importlib.import_module("quick-audit")
calc = importlib.import_module("calculator")
FX = VAULT / "tests" / "fixtures"
X = FX / "exports"
ALL = [str(X / f) for f in ("meta_ui_en.csv", "google_search_terms.csv", "google_campaign_is.csv", "google_products.csv", "google_pmax_channels.csv")]


class QuickAuditTests(unittest.TestCase):
    def test_file_types_are_detected(self) -> None:
        got = [qa.detect_kinds(Path(p)) for p in ALL]
        self.assertEqual(got, [["export"], ["terms"], ["export", "share"], ["shopping"], ["pmax"]])

    def test_waste_is_not_added_across_reports(self) -> None:
        res = qa.run_audit(ALL, target_cpa=7, breakeven_roas=2)
        single = [qa.run_audit([p], target_cpa=7, breakeven_roas=2)["headline_waste"] for p in ALL]
        self.assertEqual(res["headline_waste"]["amount"], max(s["amount"] for s in single if s))
        self.assertIn(qa.T["uz"]["overlap"], qa.render(res))

    def test_actions_are_sorted_by_money_and_named_once(self) -> None:
        res = qa.run_audit(ALL, target_cpa=7, breakeven_roas=2)
        money = [x["money"] for x in res["do_now"] if x["kind"] != "watch"]
        self.assertEqual(money, sorted(money, reverse=True))
        for lst in (res["do_now"], res["grow"]):
            names = [x["name"] for x in lst if x["name"]]
            self.assertEqual(len(names), len(set(names)))
        self.assertEqual(res["mutations"], 0)

    def test_score_hidden_until_enough_is_checked(self) -> None:
        res = qa.run_audit([ALL[0]], target_cpa=7)
        self.assertNotIn("/100", qa.render(res))
        self.assertIn("need_landing", res["missing"])

    def test_pixel_claim_that_page_contradicts_is_not_shown_as_fine(self) -> None:
        res = qa.run_audit([], landing_file=str(FX / "landing" / "bad.html"), signals={"pixel": True})
        self.assertEqual(next(c["status"] for c in res["checks"] if c["id"] == "quick.pixel"), "unknown")

    def test_bad_file_does_not_stop_the_rest(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "x.csv"
            bad.write_text("", encoding="utf-8")
            res = qa.run_audit([str(bad), ALL[0]], target_cpa=7)
        self.assertEqual(len(res["errors"]), 1)
        self.assertEqual(len(res["inputs"]), 1)

    def test_nothing_checked_is_not_reported_as_no_waste(self) -> None:
        text = qa.render(qa.run_audit(["/no/such.csv"], target_cpa=5))
        self.assertIn(qa.T["uz"]["waste_unknown"], text)
        self.assertNotIn(qa.T["uz"]["no_waste"], text)

    def test_spend_without_any_result_points_to_tracking_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "zero.csv"
            p.write_text("Ad name,Amount spent (USD),Leads\nA,40,0\nB,25,0\n", encoding="utf-8")
            res = qa.run_audit([str(p)], target_cpa=10)
        self.assertEqual(res["do_now"][0]["kind"], "zero_all")
        text = qa.render(res)
        self.assertIn("$65", text)
        self.assertNotIn(qa.T["uz"]["no_waste"], text)

    def test_accounts_in_different_currencies(self) -> None:
        files = [str(X / "meta_ui_ru.csv"), str(X / "google_search_terms.csv")]
        one = qa.run_audit(files, target_cpa=7)  # dollar maqsadi: so'mdagi hisob tashlab ketilmaydi, o'rtachasiga solishtiriladi
        self.assertEqual(one["errors"], [])
        self.assertEqual(len(one["inputs"]), 2)
        self.assertIn("UZS", " ".join(one["notes"]))
        both = qa.run_audit(files, target_cpa=qa.parse_target("USD=7,UZS=60000"))
        self.assertEqual(both["notes"], [])
        self.assertEqual(len({w["currency"] for w in both["waste_by_currency"]}), len(both["waste_by_currency"]))
        # so'mdagi katta son dollardagi kichik sondan shunchaki kattaligi uchun oldinga chiqmaydi
        pcts = [w["pct"] for w in both["waste_by_currency"]]
        self.assertEqual(pcts, sorted(pcts, reverse=True))

    def test_target_formats(self) -> None:
        self.assertEqual(qa.parse_target("7"), 7)
        self.assertEqual(qa.parse_target("usd=7, UZS=90000"), {"USD": 7.0, "UZS": 90000.0})
        self.assertIsNone(qa.parse_target(None))
        for bad in ("0", "-1", "nan", "7,8", "UZ=5", "USD=", "inf"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                qa.parse_target(bad)

    def test_shopping_loss_counts_only_what_did_not_come_back(self) -> None:
        res = qa.run_audit([str(X / "google_products.csv")], target_cpa=7, breakeven_roas=2)
        kepka = next(x for x in res["do_now"] if "Kepka" in x["text"])
        self.assertAlmostEqual(kepka["money"], 7.5)  # $30, ROAS 1.5, zararsiz 2 -> chorak qismi
        self.assertAlmostEqual(res["headline_waste"]["amount"], 97.5)

    def test_html_is_self_contained_and_escaped(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            evil = Path(td) / "e.csv"
            evil.write_text("Campaign name,Amount spent (USD),Results,Result indicator\n<script>alert(1)</script>,100,0,actions:lead\nOk,50,10,actions:lead\n", encoding="utf-8")
            page = qa.render_html(qa.run_audit([str(evil)], target_cpa=5, lang="en"))
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("http://", page)

    def test_languages_have_the_same_keys(self) -> None:
        for lang in qa.LANGS:
            self.assertEqual(set(qa.T[lang]), set(qa.T["uz"]), lang)

    def test_cli_rejects_unknown_signal_and_empty_call(self) -> None:
        for argv in (["--signal", "foo=1"], []):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(qa.main(argv), 2)


class PdfTests(unittest.TestCase):
    def test_missing_browser_gives_plain_advice(self) -> None:
        rh = importlib.import_module("report-html")
        with tempfile.TemporaryDirectory() as td, mock.patch.object(rh, "find_browser", return_value=None):
            page = Path(td) / "a.html"
            page.write_text("<h1>a</h1>", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Ctrl"):
                rh.to_pdf(page, Path(td) / "a.pdf")

    def test_browser_that_writes_nothing_is_an_error(self) -> None:
        rh = importlib.import_module("report-html")
        with tempfile.TemporaryDirectory() as td, mock.patch.object(rh, "find_browser", return_value="chrome"), \
                mock.patch.object(rh.subprocess, "run"):
            with self.assertRaises(RuntimeError):
                rh.to_pdf(Path(td) / "a.html", Path(td) / "a.pdf")


class MerAndInfluencerTests(unittest.TestCase):
    def test_mer_against_margin(self) -> None:
        r = calc.calc_mer(12000, 4000, 40, new_customers=100, aov=60, orders_per_customer=3, orders_per_month=0.5, platform_revenue="meta=9000,google=5000")
        self.assertEqual((r["mer"], r["breakeven_mer"], r["contribution_after_ads"], r["ncac"], r["ltv_to_cac"]), (3.0, 2.5, 800.0, 40.0, 1.8))
        self.assertTrue(r["attribution"]["overclaim"])
        self.assertFalse(r["first_order_profitable"])

    def test_mer_losing(self) -> None:
        self.assertEqual(calc.calc_mer(5000, 4000, 40)["verdict"], "losing")

    def test_influencer_price(self) -> None:
        r = calc.calc_influencer(3_000_000, 20_000, 150_000, currency="UZS")
        self.assertEqual((r["expected_sales"], r["max_price_to_break_even"], r["verdict"]), (4.0, 600000.0, "too_expensive"))
        self.assertEqual(r["assumptions"]["label"], "ASSUMPTION")

    def test_bad_pairs_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            calc.calc_mer(1, 1, 40, platform_revenue="meta5000")


if __name__ == "__main__":
    unittest.main()
