"""Bosh buyruq (tyrion.py): nisbiy yo'l, bayroqsiz fayl, imlo xatosi, argumentsiz chaqiruv. MCP: tushunarli xato."""

from __future__ import annotations

import importlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests._helpers import VAULT

ty = importlib.import_module("tyrion")
srv = importlib.import_module("tyrion-mcp-server")


class MasterCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        shutil.copy(VAULT / "tests" / "fixtures" / "exports" / "google_search_terms.csv", self.dir / "terms.csv")
        shutil.copy(VAULT / "tests" / "fixtures" / "landing" / "bad.html", self.dir / "bad.html")

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(VAULT / "tools" / "tyrion.py"), *args], cwd=self.dir, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=90)

    def test_bare_relative_files_work_from_the_users_folder(self) -> None:
        for args, wanted in ((("terms", "terms.csv"), "Behuda sarf"), (("check", "terms.csv"), "Behuda ketayotgan pul"), (("landing", "bad.html"), "/100"),
                             (("terms", "terms", "--file", "terms.csv"), "Behuda sarf")):
            proc = self.run_cli(*args)
            self.assertEqual(proc.returncode, 0, (args, proc.stderr[-300:]))
            self.assertIn(wanted, proc.stdout, args)

    def test_arguments_are_understood_without_flags(self) -> None:
        f = ty._with_input_flag
        self.assertEqual(f("check", ["a.csv", "b.xlsx", "mysite.uz", "--target-cpa", "5"]), ["--files", "a.csv", "b.xlsx", "--url", "mysite.uz", "--target-cpa", "5"])
        self.assertEqual(f("landing", ["https://mysite.uz/a"]), ["--url", "https://mysite.uz/a"])
        self.assertEqual(f("landing", ["page.html"]), ["--file", "page.html"])
        self.assertEqual(f("calc", ["breakeven", "--price", "10"]), ["breakeven", "--price", "10"])
        self.assertEqual(f("check", ["--files", "a.csv"]), ["--files", "a.csv"])

    def test_typo_and_empty_calls_get_a_helpful_answer(self) -> None:
        self.assertIn("Balki `analyze`?", self.run_cli("anlyze").stderr)
        for cmd in ("route", "check", "landing", "launch-pack"):
            proc = self.run_cli(cmd)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("Masalan", proc.stderr)
        proc = self.run_cli("client")
        self.assertEqual((proc.returncode, "new" in proc.stdout), (0, True), proc.stderr)

    def test_question_without_quotes(self) -> None:
        self.assertIn("lead-quality-loop", self.run_cli("search", "lid", "sifati", "--top", "3").stdout)

    def test_every_example_and_menu_item_is_a_real_command(self) -> None:
        self.assertLessEqual({*ty.EXAMPLES, *ty.SUBCOMMAND_TOOLS, *ty.INPUT_FLAG}, set(ty.ROUTES))
        self.assertLessEqual({c for c, _ in ty.MENU}, {*ty.ROUTES, "demo"})

    def test_launch_pack_is_readable_text(self) -> None:
        proc = self.run_cli("launch-pack", "--product", "Atir")
        self.assertEqual(proc.returncode, 0, proc.stderr[-300:])
        self.assertIsNone(re.search(r"\{'|\['|: None|: True|: False", proc.stdout))

    def test_mcp_names_the_missing_field(self) -> None:
        with self.assertRaisesRegex(ValueError, "seg_a_name, seg_a_spend"):
            srv.call_tool("tyrion_breakdown_effect", {})


if __name__ == "__main__":
    unittest.main()
