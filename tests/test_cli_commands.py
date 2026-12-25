"""Buyruqlarning o'zi (main) jarayon ichida: katalog, graf, MCP server sikli, baholash, qidiruv va eksport tahlili."""

from __future__ import annotations

import copy
import importlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests._helpers import VAULT, run_tool_inproc

cat = importlib.import_module("catalog")
bg = importlib.import_module("brain-graph")
mcp = importlib.import_module("tyrion-mcp-server")
X = VAULT / "tests" / "fixtures" / "exports"


class CatalogCommandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = cat.scan()

    def test_clean_repository(self) -> None:
        for argv, text in ((["drift"], "nusxalar mos"), (["sync-claims", "--dry-run"], "raqamlar katalogga mos"),
                           (["sync-mirrors", "--dry-run"], "yangilash kerak emas"), (["summary"], "agents")):
            with self.subTest(argv=argv):
                res = run_tool_inproc("catalog", *argv)
                self.assertEqual(res.returncode, 0, res.stdout)
                self.assertIn(text, res.stdout)

    def test_list_layer(self) -> None:
        res = run_tool_inproc("catalog", "list", "--layer", "agents")
        self.assertIn(f"## agents ({self.data['counts']['agents']})", res.stdout)
        self.assertIn("search-query-analyst", res.stdout)
        self.assertEqual(run_tool_inproc("catalog", "list", "--layer", "yoq").returncode, 2)

    def test_check_names_every_difference(self) -> None:
        stored = copy.deepcopy(self.data)
        gone = stored["items"]["agents"].pop(0)["name"]  # katalogda yo'q, faylda bor
        stored["items"]["wiki"][0]["sha256"] = "0" * 64  # mazmuni o'zgargan
        stored["counts"]["agents"] -= 1
        with tempfile.TemporaryDirectory() as tmp:
            m = Path(tmp) / "catalog.json"
            with mock.patch.object(cat, "MANIFEST", m):
                self.assertEqual(run_tool_inproc("catalog", "check").returncode, 2)  # katalog yo'q
                m.write_text(json.dumps({**stored, "schema": "eski"}), encoding="utf-8")
                self.assertEqual(run_tool_inproc("catalog", "check").returncode, 2)
                m.write_text(json.dumps(stored), encoding="utf-8")
                res = run_tool_inproc("catalog", "check")
        self.assertEqual(res.returncode, 1)
        self.assertIn(f"agents/{gone}", res.stdout)
        self.assertIn(f"wiki/{stored['items']['wiki'][0]['name']}", res.stdout)
        self.assertIn("soni: agents", res.stdout)

    def test_drift_shows_the_changed_copy(self) -> None:
        data = copy.deepcopy(self.data)
        data["mirrors"][0]["status"] = "differs"
        with mock.patch.object(cat, "scan", return_value=data):
            res = run_tool_inproc("catalog", "drift")
        self.assertEqual(res.returncode, 1)
        self.assertIn(data["mirrors"][0]["name"], res.stdout)

    def test_sync_claims_writes_real_numbers(self) -> None:
        agents = self.data["counts"]["agents"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "VERSION").write_text((VAULT / "VERSION").read_text(encoding="utf-8"), encoding="utf-8")
            doc = root / "README.md"
            doc.write_text("# Tyrion\n<!-- tyrion:catalog agents=3 -->\n\n- **3 specialist agents**\n", encoding="utf-8")
            before = doc.read_text(encoding="utf-8")
            with mock.patch.object(cat, "VAULT", root), mock.patch.object(cat, "scan", return_value=self.data):
                dry = run_tool_inproc("catalog", "sync-claims", "--dry-run")
                self.assertEqual(doc.read_text(encoding="utf-8"), before)  # --dry-run yozmaydi
                self.assertIn("agents=3", dry.stdout)
                run_tool_inproc("catalog", "sync-claims")
            after = doc.read_text(encoding="utf-8")
        self.assertIn(f"agents={agents} ", after)
        self.assertIn(f"{agents} specialist agents", after)

    def test_sync_mirrors_copies_byte_for_byte(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old = cat.LAYERS["commands.mirror"]
            with mock.patch.dict(cat.LAYERS, {"commands.mirror": (Path(tmp) / "commands", *old[1:])}):
                dry = run_tool_inproc("catalog", "sync-mirrors", "--dry-run")
                self.assertFalse((Path(tmp) / "commands").exists())
                self.assertIn("hech narsa yozilmadi", dry.stdout)
                run_tool_inproc("catalog", "sync-mirrors")
            for name in ("tekshir", "minus"):
                self.assertEqual((Path(tmp) / "commands" / f"{name}.md").read_bytes(), (VAULT / "commands" / f"{name}.md").read_bytes())


class GraphTests(unittest.TestCase):
    def test_links_become_edges(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "wiki").mkdir()
            (root / "wiki" / "a.md").write_text("---\nname: Alfa\ntags: [meta]\n---\n[[b]] [[b|yana]] [[yoq]] `[[c]]`\n", encoding="utf-8")
            (root / "wiki" / "b.md").write_text("---\nname: Beta\ntags: [meta]\n---\n[[wiki/a]] [[b]]\n", encoding="utf-8")
            (root / "wiki" / "c.md").write_text("# teg yo'q\n", encoding="utf-8")
            out, rep = root / "g" / "graph.json", root / "g" / "GRAPH_REPORT.md"
            with mock.patch.multiple(bg, VAULT=root, OUT=out, REPORT=rep):
                self.assertEqual(run_tool_inproc("brain-graph", "stats").returncode, 2)  # hali qurilmagan
                self.assertEqual(run_tool_inproc("brain-graph", "build", "--report").returncode, 0)
                stats = run_tool_inproc("brain-graph", "stats")
            data = json.loads(out.read_text(encoding="utf-8"))
            report = rep.read_text(encoding="utf-8")
        edges = {(e["source"], e["target"]) for e in data["links"]}
        self.assertEqual(edges, {("wiki_a", "wiki_b"), ("wiki_b", "wiki_a")})  # takror, o'ziga, yo'q va kod ichidagi havola sanalmaydi
        self.assertEqual(len(data["nodes"]), 3)
        self.assertIn("3 tugun", stats.stdout)
        self.assertIn("Beta", report)


class McpServerTests(unittest.TestCase):
    def call(self, name: str, **args):
        resp = mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})
        self.assertFalse(resp["result"].get("isError"), resp)
        return json.loads(resp["result"]["content"][0]["text"])

    def test_stdin_loop_answers_each_line(self) -> None:
        lines = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}, {"jsonrpc": "2.0", "method": "notifications/initialized"},
                 {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
        with mock.patch.object(mcp.sys, "stdin", io.StringIO("\n\n".join(map(json.dumps, lines)) + "\nbuzuq\n")):
            res = run_tool_inproc("tyrion-mcp-server")
        got = [json.loads(ln) for ln in res.stdout.splitlines()]
        self.assertEqual([g["id"] for g in got], [1, 2, None])  # xabarnomaga javob yo'q, buzuq qator serverni yiqitmaydi
        self.assertEqual(len(got[1]["result"]["tools"]), len(mcp.MCP_TOOLS))
        self.assertEqual(got[2]["error"]["code"], -32700)

    def test_list_tools(self) -> None:
        self.assertEqual(json.loads(run_tool_inproc("tyrion-mcp-server", "--list-tools").stdout)["version"], (VAULT / "VERSION").read_text().strip())

    def test_calculations_through_the_server(self) -> None:
        guard = self.call("tyrion_spend_guard", current_daily=100, proposed_daily=150, max_daily_cap=500, currency="USD")
        self.assertFalse(guard["passed"])  # +50% o'tmaydi
        self.assertTrue(self.call("tyrion_spend_guard", current_daily=100, proposed_daily=115, max_daily_cap=500, currency="USD")["passed"])
        trap = self.call("tyrion_breakdown_effect", seg_a_name="Feed", seg_a_spend=900, seg_a_conv=90, seg_b_name="Reels", seg_b_spend=100, seg_b_conv=12)
        self.assertTrue(trap["breakdown_effect_trap_detected"])
        self.assertIn("utm_source", json.dumps(self.call("tyrion_capi_utm", url="https://brand.example/x", platform="meta", campaign="kuz")))
        self.assertTrue(self.call("tyrion_brain_search", query="telegram ads")["output"])

    def test_creative_modes(self) -> None:
        for mode in ("matrix", "video-script", "pda-matrix", "ad-copy"):
            with self.subTest(mode=mode):
                res = self.call("tyrion_creative_matrix", mode=mode, product="Ingliz tili kursi", niche="education")
                self.assertIn("claim_safety", res)
        diag = self.call("tyrion_creative_matrix", mode="iterate", metrics={"hook_rate": 10}, baselines={"hook_rate": 30}, impressions=20000)
        self.assertIn("hook", json.dumps(diag).lower())


class EvalCommandTests(unittest.TestCase):
    def test_golden_reports_every_set(self) -> None:
        ev = importlib.import_module("skill-eval")
        res = {"sets": {"dev": {"total": 2, "correct": 1, "accuracy_pct": 50.0, "high_trust": 1, "high_trust_correct": 1, "named": 2}}, "measured_only": [],
               "misses": [{"set": "dev", "q": "savol", "got": "x", "want": ["y", "z"], "trust": "low"}]}
        with mock.patch.object(ev, "run_golden", return_value=res):
            text = run_tool_inproc("skill-eval", "golden", "--show").stdout
            self.assertEqual(json.loads(run_tool_inproc("skill-eval", "golden", "--json").stdout), res)
        self.assertIn("1/2 (50.0%) · 2/2 · 1/1", text)
        self.assertIn("savol → x (kerak: y/z)", text)

    def test_failed_scenario_gives_exit_code_one(self) -> None:
        ev = importlib.import_module("skill-eval")
        real = ev.run_evals()
        self.assertEqual(real["failed"], 0)
        with mock.patch.object(ev, "run_evals", return_value={**real, "failed": 1, "results": [{**real["results"][0], "passed": False}]}):
            res = run_tool_inproc("skill-eval")
        self.assertEqual(res.returncode, 1)
        self.assertIn("✗", res.stdout)


class AdToolCommandTests(unittest.TestCase):
    def test_search_reports_render(self) -> None:
        for cmd, name, extra, text in (("shopping", "google_products.csv", ("--breakeven-roas", "2"), "Krossovka Lite"),
                                       ("pmax", "google_pmax_channels.csv", (), "→"), ("share", "google_campaign_is.csv", ("--target-cpa", "7"), "CPA")):
            with self.subTest(cmd=cmd):
                res = run_tool_inproc("search-ads", cmd, "--file", str(X / name), *extra)
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertIn(text, res.stdout)

    def test_negatives_file_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            kw, out = Path(tmp) / "kw.txt", Path(tmp) / "n" / "minus.csv"
            kw.write_text('"ingliz tili kursi"\n[ielts kursi]\n', encoding="utf-8")
            res = run_tool_inproc("search-ads", "negatives", "--file", str(X / "google_search_terms.csv"), "--target-cpa", "7", "--keywords", str(kw), "--out", str(out))
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertTrue(out.read_bytes().startswith(b"\xef\xbb\xbf"))  # Google Ads Editor uchun BOM
            self.assertIn("bepul", out.read_text(encoding="utf-8"))
        self.assertEqual(run_tool_inproc("search-ads", "terms", "--file", "yoq.csv").returncode, 2)
        self.assertEqual(run_tool_inproc("search-ads", "terms", "--file", str(X / "google_search_terms.csv"), "--target-cpa", "0").returncode, 2)

    def test_export_analysis_text_and_errors(self) -> None:
        res = run_tool_inproc("ad-export-analyzer", "analyze", "--file", str(X / "meta_ui_ru.csv"), "--target-cpa", "60000", "--lang", "ru")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Static 2", res.stdout)
        self.assertIn("UZS", res.stdout)
        for argv in (["analyze"], ["analyze", "--file", "x.csv", "--days", "3"], ["analyze", "--file", "yoq.csv"]):
            with self.subTest(argv=argv):
                bad = run_tool_inproc("ad-export-analyzer", *argv)
                self.assertNotEqual(bad.returncode, 0)
                self.assertIn("Xato", bad.stderr)

    def test_quick_audit_report_files_and_pdf_failure(self) -> None:
        rh = importlib.import_module("report-html")
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "r" / "hisobot.pdf"
            with mock.patch.object(rh, "find_browser", return_value=None):  # kompyuterda Chrome/Edge yo'q
                res = run_tool_inproc("quick-audit", "--files", str(X / "google_search_terms.csv"), "--target-cpa", "7", "--pdf", str(pdf))
            self.assertEqual(res.returncode, 2)
            self.assertIn("Chrome", res.stderr)
            self.assertIn("bepul", pdf.with_suffix(".html").read_text(encoding="utf-8"))  # HTML baribir tayyor
        for argv in ([], ["--files", "a.csv", "--breakeven-roas", "0"], ["--files", "a.csv", "--target-cpa", "yetti"]):
            with self.subTest(argv=argv):
                self.assertEqual(run_tool_inproc("quick-audit", *argv).returncode, 2)


if __name__ == "__main__":
    unittest.main()
