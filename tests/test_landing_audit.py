"""landing-audit: sahifa tekshiruvi, halol "noma'lum" va xavfsiz yuklash."""

from __future__ import annotations

import contextlib
import importlib
import io
import unittest
from unittest import mock

from tests._helpers import VAULT  # noqa: F401

la = importlib.import_module("landing-audit")
FX = VAULT / "tests" / "fixtures" / "landing"
AD = "Ingliz tili kursi: bugun yozilsangiz 30% chegirma"


def check(name: str, ad: str = "") -> dict[str, str]:
    res = la.audit((FX / f"{name}.html").read_text(encoding="utf-8"), ad_text=ad)
    return {c["id"].split(".")[1]: c["status"] for c in res["checks"]}


class PageTests(unittest.TestCase):
    def test_good_page_passes(self) -> None:
        got = check("good", AD)
        self.assertEqual({k: v for k, v in got.items() if v not in ("pass", "n_a")}, {})

    def test_bad_page_lists_real_problems(self) -> None:
        got = check("bad", AD)
        for cid in ("tracking", "message_match", "mobile", "form_length", "privacy"):
            self.assertEqual(got[cid], "fail", cid)
        self.assertEqual(got["headline"], "warn")

    def test_js_page_is_unknown_not_failed(self) -> None:
        res = la.audit((FX / "spa.html").read_text(encoding="utf-8"), ad_text=AD)
        self.assertTrue(res["js_rendered"])
        got = {c["id"].split(".")[1]: c["status"] for c in res["checks"]}
        for cid in ("contact", "tracking", "message_match", "headline", "price"):
            self.assertEqual(got[cid], "unknown", cid)
        self.assertNotIn("/100", la.render(res, "uz"))  # dalil kam: ball ko'rsatilmaydi

    def test_price_missing_from_page_breaks_message_match(self) -> None:
        page = la.parse((FX / "good.html").read_text(encoding="utf-8"))
        self.assertEqual(la.message_match("Kurs atigi 390 000 so'm", page)["missing_numbers"], ["390000"])
        self.assertEqual(la.message_match("Kurs 450 000 so'm", page)["missing_numbers"], [])

    def test_all_checks_have_three_languages(self) -> None:
        for cid, (sev, tr) in la.CHECKS.items():
            self.assertIn(sev, ("critical", "high", "medium", "low"), cid)
            self.assertEqual(set(tr), {"uz", "ru", "en"}, cid)
        res = la.audit((FX / "bad.html").read_text(encoding="utf-8"))
        self.assertIn("Исправить", la.render(res, "ru"))
        self.assertIn("Fix", la.render(res, "en"))


class SafeFetchTests(unittest.TestCase):
    def test_internal_addresses_are_refused(self) -> None:
        for url in ("http://127.0.0.1/", "http://169.254.169.254/latest", "http://[::1]/", "http://10.0.0.5/", "http://2130706433/",
                    "http://localhost/", "http://db.internal/", "file:///etc/passwd", "ftp://example.com/", "http://user:pw@example.com/"):
            with self.subTest(url=url), self.assertRaises(la.LandingError):
                la.check_url(url)

    def test_public_name_resolving_to_private_ip_is_refused(self) -> None:
        with mock.patch.object(la.socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("192.168.1.10", 443))]):
            with self.assertRaises(la.LandingError):
                la._public_ips("evil.example", 443)

    def test_redirect_to_internal_address_is_refused(self) -> None:
        with mock.patch.object(la, "_request", return_value=(302, {"location": "http://169.254.169.254/"}, b"")) as req:
            with self.assertRaises(la.LandingError):
                la.fetch("https://example.com/")
            self.assertEqual(req.call_count, 1)

    def test_fetch_decodes_cp1251(self) -> None:
        body = "<html><head><title>Курс</title></head></html>".encode("cp1251")
        with mock.patch.object(la, "_request", return_value=(200, {"content-type": "text/html; charset=windows-1251"}, body)):
            self.assertIn("Курс", la.fetch("example.com")["html"])

    def test_cli_error_is_plain(self) -> None:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(la.main(["--url", "http://127.0.0.1/"]), 2)
        self.assertIn("rad etildi", err.getvalue())


if __name__ == "__main__":
    unittest.main()
