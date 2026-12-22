"""Hayotdagi "iflos" fayllar: Excel CRM eksporti, buzuq JSON, haddan katta sonlar. Asbob qotmaydi, yiqilmaydi va summani jim nolga aylantirmaydi."""

from __future__ import annotations

import importlib
import json
import math
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tests._helpers import run_tool_inproc

import tyrion_core as tcore  # noqa: E402

aea = importlib.import_module("ad-export-analyzer")
crm = importlib.import_module("crm-bridge")
exp = importlib.import_module("experiments")
sads = importlib.import_module("search-ads")
HEAD = "lead_id;stage;value;phone;consent;campaign;event_time"
STAGES = {"won": "Purchase"}


class CrmExcelTests(unittest.TestCase):
    def _leads(self, rows: list[str], encoding: str = "utf-8-sig") -> list[dict]:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "crm.csv"
            p.write_bytes("\r\n".join([HEAD, *rows]).encode(encoding))
            return crm.apply_stage_map(crm.parse_csv(p), STAGES)

    def test_excel_semicolon_file_with_spaced_amounts_and_local_dates(self) -> None:
        for enc in ("utf-8-sig", "utf-16", "cp1251"):
            leads = self._leads(["1;won;450 000;901112233;ha;Курс;01.12.2026 10:00", "2;won;1 500 000,50;901112234;ha;Курс;2026-12-01T05:00:00Z"], enc)
            self.assertEqual([l["value"] for l in leads], [450000.0, 1500000.5], enc)
            self.assertEqual({l["event_time"] for l in leads}, {1796101200}, enc)  # 10:00 Toshkent = 05:00 UTC
            data = crm.build_payload(leads)["data"]
            self.assertEqual([e["custom_data"]["value"] for e in data], [450000.0, 1500000.5], enc)

    def test_unreadable_amount_or_missing_time_is_never_sent(self) -> None:
        leads = self._leads(["1;won;kelishamiz;901112233;ha;C;01.12.2026", "2;won;100;901112234;ha;C;", "3;won;100;901112235;ha;C;01.12.2026"])
        out = crm.build_payload(leads)
        self.assertEqual(len(out["data"]), 1)
        self.assertEqual(out["skipped"], {"unreadable_value": 1, "no_event_time": 1})
        self.assertEqual(crm.report(leads)["totals"]["unreadable_values"], 1)

    def test_russian_and_uzbek_column_names(self) -> None:
        files = {"ru": "ID;Название сделки;Бюджет, сум;Этап сделки;Рабочий телефон (контакт);Согласие;utm_campaign;Дата создания\n1;Али;450 000;WON ;+998901234567;да;C1;01.12.2026 10:00\n",
                 "uz": "id,summa,bosqich,telefon,rozilik,kampaniya,sana\n1,\"450,000.00\",Won,901234567,ha,C1,01.12.2026 10:00\n"}
        for lang, text in files.items():
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "crm.csv"
                p.write_text(text, encoding="utf-8")
                leads = crm.apply_stage_map(crm.parse_csv(p), STAGES)
            ev = crm.build_payload(leads)["data"]
            self.assertEqual(len(ev), 1, lang)
            self.assertEqual((ev[0]["event_time"], ev[0]["custom_data"]["value"], ev[0]["user_data"]["ph"]),
                             (1796101200, 450000.0, [crm.sha256_norm("998901234567")]), lang)
            self.assertEqual(crm.report(leads)["by_campaign"][0]["campaign"], "C1", lang)

    def test_missing_stage_column_and_unknown_stages_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "crm.csv"
            p.write_text("a,b\n1,2\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "bosqich ustuni"):
                crm.parse_csv(p)
        rep = crm.report(self._leads(["1;yangi;0;901112233;ha;C;01.12.2026", "2;won;5;901112234;ha;C;01.12.2026"]))
        self.assertEqual(rep["unmapped_stages"], {"yangi": 1})
        self.assertNotIn("unmapped_stages", crm.report(self._leads(["2;won;5;901112234;ha;C;01.12.2026"])))

    def test_leads_without_id_or_with_excel_mangled_phone(self) -> None:
        out = crm.build_payload(self._leads([";won;5;901112233;ha;C;01.12.2026", "2;won;5;9,98901E+11;ha;C;01.12.2026"]))
        self.assertEqual((out["data"], out["skipped"]), ([], {"no_lead_id": 1, "no_identifiers": 1}))

    def test_bitrix_standard_date_fields_are_used(self) -> None:
        lead = crm.parse_bitrix24({"result": [{"ID": "7", "STAGE_ID": "won", "OPPORTUNITY": "2500000.00", "DATE_MODIFY": "2026-12-01T10:00:00+05:00"}]})[0]
        self.assertEqual((lead["value"], lead["event_time"]), (2500000.0, 1796101200))


class CoreParsingTests(unittest.TestCase):
    def test_parse_epoch(self) -> None:
        for raw, want in ((1700000000, 1700000000), ("1700000000000", 1700000000), ("2023-11-14T22:13:20Z", 1700000000), ("", 0), (None, 0),
                          ("kecha", 0), ("9" * 25, 0), ("0001-01-01", 0), (True, 0)):
            self.assertEqual(tcore.parse_epoch(raw), want, repr(raw))

    def test_safe_float_reads_decimal_comma(self) -> None:
        for raw, want in (("12,5", 12.5), ("1,234.50", 1234.5), ("$1,234", 1234.0), ("45%", 45.0), ("-3,5", -3.5), ("1e3", 1000.0), ("nan", 0.0), ("abc", 0.0)):
            self.assertEqual(tcore.safe_float(raw), want, raw)


class ExtremeNumberTests(unittest.TestCase):
    def test_poisson_large_counts_are_fast_and_accurate(self) -> None:
        def exact(k: int, lam: float) -> float:
            return min(1.0, math.fsum(math.exp(-lam + i * math.log(lam) - math.lgamma(i + 1)) for i in range(k + 1)))
        for lam in (2001.0, 5000.0):
            for d in (-3, -1, 0, 1, 3):
                k = int(lam + d * math.sqrt(lam))
                self.assertAlmostEqual(aea.poisson_cdf(k, lam), exact(k, lam), places=4)
        t0 = time.monotonic()
        self.assertEqual(aea.poisson_cdf(10**18, 1e17), 1.0)
        self.assertLess(time.monotonic() - t0, 1.0)

    def test_retracted_conversions_do_not_crash_the_verdict(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "g.csv"
            p.write_text("Campaign,Currency code,Impr.,Clicks,Cost,Conversions,Conv. value\nA,USD,1000,50,90.00,-1.00,0\nB,USD,1000,50,40.00,8.00,0\n", encoding="utf-8")
            r = run_tool_inproc("ad-export-analyzer.py", "analyze", "--file", str(p), "--target-cpa", "7", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("A", r.stdout)

    def test_more_conversions_than_clicks(self) -> None:
        """Google "Every" sanashida bitta klik bir nechta konversiya berishi mumkin: CVR > 100%."""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "t.csv"
            rows = "\n".join(f"behuda so'z {i},C,G,30,300,USD,40.00,0,0" for i in range(3))
            p.write_text(f"Search term,Campaign,Ad group,Clicks,Impr.,Currency code,Cost,Conversions,Conv. value\nkurs,C,G,10,100,USD,5.00,900,0\n{rows}\n", encoding="utf-8")
            r = run_tool_inproc("search-ads.py", "terms", "--file", str(p), "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        json.loads(r.stdout, parse_constant=lambda c: self.fail(c))

    def test_experiment_readout_rejects_impossible_samples(self) -> None:
        for n in (1e300, 0.4):
            with self.assertRaises(exp.ExperimentError):
                exp.readout(n, 0, 100, 5)


class BrokenJsonTests(unittest.TestCase):
    CASES = (("pulse.py", ["run", "--client", "demo", "--metrics", "{f}", "--state", "{f}"]), ("creative-analytics.py", ["analyze", "--metrics", "{f}", "--creatives", "{f}"]),
             ("crm-bridge.py", ["report", "--input", "{f}", "--format", "amocrm", "--stage-map", "{f}"]), ("adlib-mine.py", ["mine", "--input", "{f}"]),
             ("call-insights.py", ["report", "--input", "{f}"]))
    DOC = {"rows": [5], "leads": [7], "calls": ["x"], "ads": [3], "creatives": 4, "schema": "metrics.v1"}

    def test_wrong_structure_gives_one_clear_line_and_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as td, mock.patch.dict(os.environ, {"TYRION_DEBUG": ""}):
            f = Path(td) / "bad.json"
            f.write_text(json.dumps(self.DOC), encoding="utf-8")
            for tool, argv in self.CASES:
                r = run_tool_inproc(tool, *[a.replace("{f}", str(f)) for a in argv])
                self.assertEqual(r.returncode, 2, f"{tool}: {r.stdout[:200]} {r.stderr[:200]}")
                self.assertTrue((r.stderr or r.stdout).strip(), tool)
                self.assertNotIn("Traceback", r.stderr, tool)

    def test_debug_mode_keeps_the_traceback(self) -> None:
        def broken(_argv=None) -> int:
            raise KeyError("x")
        with mock.patch.dict(os.environ, {"TYRION_DEBUG": "1"}), self.assertRaises(KeyError):
            tcore.clean_input_errors(broken)()


if __name__ == "__main__":
    unittest.main()
