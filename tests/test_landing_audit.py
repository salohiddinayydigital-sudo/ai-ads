"""landing-audit: sahifa tekshiruvi, halol "noma'lum" va xavfsiz yuklash."""

from __future__ import annotations

import contextlib
import http.server
import importlib
import io
import json
import ssl
import threading
import unittest
from unittest import mock

from tests._helpers import VAULT, run_tool_inproc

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


class _Site(http.server.BaseHTTPRequestHandler):
    PAGES = {"/": (200, "text/html; charset=utf-8", "<html><head><title>Kurs</title></head><body><a href='https://t.me/x'>Yozilish</a></body></html>"),
             "/yoq": (404, "text/html", "yo'q"), "/fayl": (200, "application/pdf", "%PDF"), "/kod": (200, "text/html; charset=bunday-kod-yoq", "<title>Ok</title>")}

    def do_GET(self) -> None:  # noqa: N802
        if self.path.startswith("/eski"):
            self.send_response(301)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/aylana":
            self.send_response(302)
            self.send_header("Location", "/aylana")
            self.end_headers()
            return
        code, ctype, body = self.PAGES[self.path]
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def log_message(self, *_a) -> None:
        pass


class RealFetchTests(unittest.TestCase):
    """Haqiqiy HTTP server bilan: nom tekshiruvi `site.example` uchun 127.0.0.1 ga almashtirilgan, qolgani haqiqiy kod."""

    def setUp(self) -> None:
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Site)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://site.example:{self.srv.server_address[1]}"
        for p in (mock.patch.object(la, "_public_ips", return_value=["127.0.0.1"]), mock.patch.object(la.urllib.request, "getproxies", return_value={})):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def test_page_redirect_and_unknown_charset(self) -> None:
        got = la.fetch(self.base + "/eski?utm_source=meta")
        self.assertEqual((got["redirects"], got["url"]), (1, self.base + "/"))
        self.assertIn("Yozilish", got["html"])
        self.assertIn("Ok", la.fetch(self.base + "/kod")["html"])

    def test_failures_are_explained(self) -> None:
        for path, text in (("/yoq", "404"), ("/fayl", "HTML sahifa emas"), ("/aylana", "juda ko'p")):
            with self.subTest(path=path), self.assertRaisesRegex(la.LandingError, text):
                la.fetch(self.base + path)
        with mock.patch.object(la, "_request", side_effect=ssl.SSLError("x")), self.assertRaisesRegex(la.LandingError, "SSL"):
            la.fetch(self.base)
        with mock.patch.object(la, "_request", side_effect=TimeoutError()), self.assertRaisesRegex(la.LandingError, "ochilmadi"):
            la.fetch(self.base)

    def test_cli_reads_url_and_file(self) -> None:
        res = run_tool_inproc("landing-audit", "--url", self.base + "/", "--json")
        self.assertEqual(json.loads(res.stdout)["page"]["title"], "Kurs")
        res = run_tool_inproc("landing-audit", "--file", str(FX / "bad.html"), "--ad-text", AD, "--lang", "ru")
        self.assertIn("Исправить", res.stdout)
        self.assertEqual(run_tool_inproc("landing-audit", "--file", "yoq.html").returncode, 2)


if __name__ == "__main__":
    unittest.main()
