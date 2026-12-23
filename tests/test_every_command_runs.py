"""Har bir asbobning har bir buyrug'i `--help` bilan ochiladi, asosiylari haqiqiy sonlar bilan yiqilmay ishlaydi.

Sabab: `google-sculpt --cvr` va `iterate --help` faqat buyruq satridan chaqirilganda yiqilardi, funksiya testlari buni ko'rmasdi.
"""

from __future__ import annotations

import argparse
import ast
import json
import unittest
from unittest import mock

from tests._helpers import VAULT, run_tool_inproc


def cli_tools() -> list[str]:
    out = []
    for path in sorted((VAULT / "tools").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        has_main = any(isinstance(n, ast.FunctionDef) and n.name == "main" for n in tree.body)
        if has_main and "ArgumentParser(" in path.read_text(encoding="utf-8"):
            out.append(path.name)
    return out


class HelpTests(unittest.TestCase):
    def test_help_opens_for_every_tool_and_subcommand(self) -> None:
        tools = cli_tools()
        self.assertGreater(len(tools), 25)
        for tool in tools:
            seen: list[argparse.ArgumentParser] = []
            original = argparse.ArgumentParser.parse_args

            def grab(parser, *a, _original=original, _seen=seen, **k):  # noqa: ANN001, ANN002, ANN003, ANN202
                _seen.append(parser)
                return _original(parser, *a, **k)

            with mock.patch.object(argparse.ArgumentParser, "parse_args", grab):
                res = run_tool_inproc(tool, "--help")
            with self.subTest(tool=tool):
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertTrue(res.stdout.strip())
            queue = [(tool, p) for p in seen]
            while queue:
                name, parser = queue.pop()
                with self.subTest(command=name):
                    self.assertTrue(parser.format_help())
                for action in parser._actions:  # noqa: SLF001
                    if isinstance(action, argparse._SubParsersAction):  # noqa: SLF001
                        queue += [(f"{name} {n}", p) for n, p in action.choices.items()]


class RealCallTests(unittest.TestCase):
    CALLS = {
        "meta-audience.py": [
            ("architect", "--niche", "beauty", "--daily-budget", "40", "--geo", "UZ"),
            ("architect", "--niche", "ecom", "--daily-budget", "500000", "--currency", "UZS", "--aov", "300000", "--margin-pct", "35"),
            ("interests", "--niche", "edu"),
            ("overlap", "--size-a", "500000", "--size-b", "300000", "--shared", "90000"),
            ("saturation", "--audience-size", "200000", "--daily-budget", "50"),
            ("retargeting", "--daily-visitors", "300", "--aov", "40"),
            ("lookalike", "--seed-size", "600", "--country", "UZ"),
            ("diagnose", "--cpm", "4", "--ctr", "0.6", "--lp-cvr", "2"),
            ("market-intel", "--product", "Atir"),
            ("launch-blueprint", "--product", "Atir", "--niche", "beauty", "--daily-budget", "30"),
        ],
        "creative-matrix.py": [
            ("matrix", "--niche", "ecom", "--product", "Krossovka"),
            ("hooks", "--niche", "edu", "--offer", "Ingliz tili kursi"),
            ("fatigue", "--hook-rate", "18", "--hold-rate", "6"),
            ("video-script", "--product", "Atir"),
            ("pda-matrix", "--product", "Atir"),
            ("ad-copy", "--product", "Atir", "--platform", "telegram", "--language", "ru"),
        ],
        "calculator.py": [
            ("breakeven", "--price", "50", "--cogs", "20"),
            ("telegram-funnel", "--budget", "100"),
            ("google-sculpt", "--monthly-budget", "3000", "--target-cpa", "20", "--avg-cpc", "0.5"),
            ("influencer", "--price", "300", "--views", "40000", "--gross-profit", "15"),
        ],
        "capi-utm-builder.py": [
            ("utm", "--url", "https://example.com/p#narx", "--platform", "meta", "--campaign", "Yozgi aksiya"),
            ("capi-payload", "--event", "Lead", "--phone", "+998901234567", "--country", "uz"),
        ],
    }

    def test_text_and_json_output(self) -> None:
        for tool, calls in self.CALLS.items():
            for args in calls:
                with self.subTest(call=f"{tool} {' '.join(args)}"):
                    text = run_tool_inproc(tool, *args)
                    self.assertEqual(text.returncode, 0, text.stderr or text.stdout[-300:])
                    self.assertNotIn("Traceback", text.stdout + text.stderr)
                    self.assertNotRegex(text.stdout, r"\$None|Nonex|\bnan\b")
                    data = run_tool_inproc(tool, *args, "--json")
                    self.assertEqual(data.returncode, 0, data.stderr)
                    self.assertTrue(json.loads(data.stdout))

    def test_absurd_numbers_get_a_clear_error_not_infinity(self) -> None:
        res = run_tool_inproc("calculator.py", "telegram-funnel", "--budget", "1e-300", "--cpm", "1e-300", "--aov", "999999999999", "--json")
        self.assertEqual((res.returncode, res.stdout), (2, ""))
        self.assertIn("cheksiz", res.stderr)


if __name__ == "__main__":
    unittest.main()
