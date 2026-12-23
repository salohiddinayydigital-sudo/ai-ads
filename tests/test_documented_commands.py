"""Hujjat, skill va buyruqlarda yozilgan har bir CLI chaqiruvi haqiqiy asbob va haqiqiy bayroqni nomlaydi."""

from __future__ import annotations

import argparse
import contextlib
import importlib
import io
import re
import subprocess
import sys
import unittest
from unittest import mock

from tests._helpers import VAULT

CALL = re.compile(r"(?:tyrion_run|python3? tools[/\\])\s*([a-z_-]+)(?:\.py)?((?:[ \t]|\\\n)[^`\n|]*(?:\\\n[^`\n]*)*)?")
SKIP = ("CHANGELOG", "LOG.md", "docs/history/", "evals/results/", "manifests/")


def _parser(stem: str) -> argparse.ArgumentParser | None:
    source = (VAULT / "tools" / f"{stem}.py").read_text(encoding="utf-8")
    if stem == "tyrion" or "ArgumentParser(" not in source or not re.search(r"^def main\(", source, re.M):
        return None  # argparse'siz main() chaqirilsa asbob chindan ishlab ketardi
    seen: list[argparse.ArgumentParser] = []

    def grab(self, *_a, **_k):
        seen.append(self)
        raise SystemExit(0)

    module = importlib.import_module(stem)
    with mock.patch.object(argparse.ArgumentParser, "parse_args", grab), mock.patch.object(argparse.ArgumentParser, "parse_known_args", grab), \
            mock.patch.object(sys, "argv", [stem, "--help"]), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        with contextlib.suppress(SystemExit):
            module.main()
    return seen[0] if seen else None


def _subcommands(parser: argparse.ArgumentParser) -> dict:
    return next((a.choices for a in parser._actions if isinstance(a, argparse._SubParsersAction)), {})


def _options(parser: argparse.ArgumentParser) -> set[str]:
    return {o for a in parser._actions for o in a.option_strings}


class DocumentedCommandTests(unittest.TestCase):
    def test_documented_flags_exist(self) -> None:
        listed = subprocess.run(["git", "ls-files", "*.md", "*.html"], cwd=VAULT, capture_output=True, text=True, encoding="utf-8")
        files = [f for f in listed.stdout.split("\n") if f] or [p.relative_to(VAULT).as_posix() for p in VAULT.rglob("*.md")]
        parsers: dict[str, argparse.ArgumentParser | None] = {}
        bad, calls = [], 0
        for rel in files:
            if rel.startswith(SKIP) or "legacy" in rel or not (VAULT / rel).is_file():
                continue
            for m in CALL.finditer((VAULT / rel).read_text(encoding="utf-8")):
                tool, rest = m.group(1), re.split(r"\s+#|&&|;|→| — ", (m.group(2) or "").replace("\\\n", " "))[0]
                path = VAULT / "tools" / f"{tool}.py"
                if not path.is_file():
                    bad.append((rel, m.group(0)[:100], "bunday asbob yo'q"))
                    continue
                if tool not in parsers:
                    parsers[tool] = _parser(tool)
                parser = parsers[tool]
                if parser is None:
                    continue
                calls += 1
                words, allowed = rest.split(), _options(parser)
                while words and _subcommands(parser):
                    sub = next((w for w in words if not w.startswith("-")), "")
                    if sub not in _subcommands(parser):
                        break
                    parser = _subcommands(parser)[sub]
                    allowed |= _options(parser)
                    words = words[words.index(sub) + 1:]
                for flag in re.findall(r"(?<![\w-])--[a-z][a-z0-9-]*", " ".join(words)):
                    if not any(o.startswith(flag) for o in allowed):
                        bad.append((rel, m.group(0)[:140], flag))
        self.assertGreater(calls, 300)
        self.assertEqual(bad, [])

    def test_tool_messages_name_real_subcommands(self) -> None:
        """Asbob maslahatida `search-ads terms` deyilsa, shunday ish chindan bor bo'lishi kerak."""
        tools = sorted((VAULT / "tools").glob("*.py"))
        parsers = {p.stem: _parser(p.stem) for p in tools}
        bad = []
        for path in [*tools, *sorted((VAULT / "locales").rglob("*.json"))]:
            for m in re.finditer(r"`(?:tyrion_run |python3 tools/)?([a-z]+(?:-[a-z]+)*)(?:\.py)? ([a-z][a-z0-9-]+)[^`\n]*`", path.read_text(encoding="utf-8")):
                subs = _subcommands(parsers[m.group(1)]) if parsers.get(m.group(1)) else {}
                if subs and m.group(2) not in subs:
                    bad.append((path.name, m.group(0)[:100]))
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
