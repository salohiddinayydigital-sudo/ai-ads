"""search-ads: minus so'zlar, ko'rsatish ulushi, PMax va Shopping hukmlari."""

from __future__ import annotations

import contextlib
import csv
import importlib
import io
import tempfile
import unittest
from pathlib import Path

from tests._helpers import VAULT  # noqa: F401

sa = importlib.import_module("search-ads")
FX = VAULT / "tests" / "fixtures" / "exports"


def row(term: str, clicks: float, cost: float, conv: float = 0, **kw) -> dict:
    return {"term": term, "clicks": clicks, "cost": cost, "conv": conv, "value": 0.0, "impressions": clicks * 10,
            "campaign": "C", "adgroup": "A", "keyword": "ingliz tili kursi", "currency": "USD", "line": 1, **kw}


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = sa.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TermsTests(unittest.TestCase):
    def test_real_export_finds_waste_once(self) -> None:
        res = sa.analyze_terms(sa.load(FX / "google_search_terms.csv"), target_cpa=5)
        names = [b["ngram"] for b in res["block"]]
        self.assertIn("bepul", names)
        self.assertEqual(res["totals"]["spend"], 147.97)  # "Total:" qatori qo'shilmagan
        # Behuda sarf — so'rovlar birlashmasi: har biri bir marta sanaladi
        self.assertAlmostEqual(res["wasted_spend"], 22.40 + 16.64 + 16.83, places=2)

    def test_word_from_converting_term_is_never_blocked(self) -> None:
        rows = [row("arzon ingliz tili", 200, 60), row("arzon kurs", 10, 3, 4)]
        res = sa.analyze_terms(rows, target_cpa=5)
        self.assertNotIn("arzon", [b["ngram"] for b in res["block"] + res["watch"] + res["intent_mismatch"]])

    def test_own_keyword_and_brand_are_protected(self) -> None:
        rows = [row("nemis tili darsi", 100, 40), row("boshqa so'rov", 60, 20, 10), row("tyrion sharh", 90, 30)]
        res = sa.analyze_terms(rows, target_cpa=5, brand=["Tyrion"], keywords=["nemis tili"])
        reasons = {c["ngram"]: c["reason"] for c in res["conflicts"]}
        self.assertEqual(reasons["nemis"], "keyword")
        self.assertEqual(reasons["tyrion"], "brand")
        self.assertNotIn("nemis", [b["ngram"] for b in res["block"]])

    def test_few_clicks_give_no_verdict(self) -> None:
        res = sa.analyze_terms([row("qizil gul", 4, 2), row("kurs", 50, 20, 5)], target_cpa=4)
        self.assertEqual(res["block"], [])

    def test_no_conversions_means_check_tracking_not_block(self) -> None:
        res = sa.analyze_terms([row("kurs narxi", 500, 200), row("ish bormi", 300, 100)], target_cpa=5)
        self.assertEqual(res["block"], [])
        self.assertIn("o'lchovini tekshiring", sa.render(res, "uz"))

    def test_expand_lists_converting_terms_without_keyword(self) -> None:
        res = sa.analyze_terms(sa.load(FX / "google_search_terms.csv"), target_cpa=5)
        self.assertEqual([e["term"] for e in res["expand"]], ["ingliz tili kursi toshkent"])

    def test_three_languages_render(self) -> None:
        res = sa.analyze_terms(sa.load(FX / "google_search_terms.csv"), target_cpa=5)
        for lang, needle in (("uz", "MINUSGA TAKLIF"), ("ru", "В МИНУС"), ("en", "EXCLUDE")):
            self.assertIn(needle, sa.render(res, lang))
        self.assertEqual({k for t in sa.T.values() for k in t}, set(sa.T["uz"]))
        for t in sa.T.values():
            self.assertEqual(set(t), set(sa.T["uz"]))


class NegativesExportTests(unittest.TestCase):
    def test_editor_csv_shape(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "minus.csv"
            code, _o, _e = run("negatives", "--file", str(FX / "google_search_terms.csv"), "--target-cpa", "5", "--out", str(out))
            self.assertEqual(code, 0)
            rows = list(csv.DictReader(io.StringIO(out.read_text(encoding="utf-8-sig"))))
        self.assertEqual(rows[0], {"Campaign": "Search | Kurs", "Keyword": "bepul", "Criterion Type": "Campaign Negative Phrase"})

    def test_refuses_without_keyword_inventory(self) -> None:
        res = sa.analyze_terms([row("bepul kurs", 100, 40, keyword=""), row("kurs", 50, 10, 5, keyword="")], target_cpa=5)
        with self.assertRaises(sa.SearchAdsError):
            sa.negatives_csv(res)

    def test_formula_like_campaign_is_skipped_and_reported(self) -> None:
        res = sa.analyze_terms([row("bepul kurs", 100, 40, campaign="=cmd()"), row("kurs", 50, 10, 5)], target_cpa=5)
        text, meta = sa.negatives_csv(res)
        self.assertNotIn("=cmd", text)
        self.assertEqual(meta["skipped"][0]["reason"], "unsafe_campaign_name")

    def test_yandex_format(self) -> None:
        res = sa.analyze_terms([row("бесплатно курсы", 100, 40), row("курсы", 50, 10, 5)], target_cpa=5)
        self.assertEqual(sa.negatives_csv(res, "yandex")[0], "-бесплатно\n")


class ShareAndShoppingTests(unittest.TestCase):
    def test_share_verdicts(self) -> None:
        res = sa.analyze_share(sa.load(FX / "google_campaign_is.csv"), target_cpa=7)
        got = {c["campaign"]: c["verdict"] for c in res["campaigns"]}
        self.assertEqual(got, {"Brend": "BUDGET", "Kurs | Umumiy": "FIX_FIRST", "IELTS": "RANK", "Yangi": "BUDGET_UNPROVEN", "Display": "NO_DATA"})

    def test_shopping_verdicts(self) -> None:
        res = sa.analyze_shopping(sa.load(FX / "google_products.csv"), breakeven_roas=2.0)
        got = {p["item"]: p["verdict"] for p in res["products"]}
        self.assertEqual(got, {"A1": "HERO", "A2": "BLEEDER", "A3": "OK", "A4": "ZOMBIE", "A5": "BLEEDER"})

    def test_pmax_flags_channel_with_low_result_share(self) -> None:
        res = sa.analyze_pmax(sa.load(FX / "google_pmax_channels.csv"))
        got = {c["channel"]: c["verdict"] for c in res["channels"]}
        self.assertEqual(got, {"Google Search": "OK", "YouTube": "CHECK", "Google Display Network": "OK", "Gmail": "LOW"})
        self.assertIn("marjinal emas", sa.render(res, "uz"))

    def test_missing_columns_give_plain_error(self) -> None:
        code, _o, err = run("share", "--file", str(FX / "google_products.csv"))
        self.assertEqual(code, 2)
        self.assertIn("Search lost IS", err)


if __name__ == "__main__":
    unittest.main()
