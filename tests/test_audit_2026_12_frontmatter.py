"""Audit 2026-12 #8: har agent, skill va command front matter'i yaml.safe_load bilan o'qilishi shart (qo'shtirnoqsiz ikki nuqta yo'q)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

try:
    import yaml  # CI da `pip install pyyaml`
except ImportError:  # pragma: no cover
    yaml = None

VAULT = Path(__file__).resolve().parent.parent
FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)


def targets():
    yield from sorted((VAULT / "agents").glob("*.md"))
    yield from sorted((VAULT / "skills").glob("*/SKILL.md"))
    yield from sorted((VAULT / "commands").glob("*.md"))


@unittest.skipUnless(yaml, "PyYAML kerak")
class FrontMatterYamlTests(unittest.TestCase):
    def test_all_front_matter_parses(self) -> None:
        bad = []
        for f in targets():
            m = FM_RE.match(f.read_text(encoding="utf-8"))
            if not m:
                bad.append(f"{f.relative_to(VAULT)}: front matter yo'q")
                continue
            try:
                data = yaml.safe_load(m.group(1))
            except yaml.YAMLError as exc:
                bad.append(f"{f.relative_to(VAULT)}: {str(exc).splitlines()[0]}")
                continue
            if not isinstance(data, dict):
                bad.append(f"{f.relative_to(VAULT)}: front matter dict emas")
        self.assertEqual(bad, [])

    def test_fixed_values_are_strings(self) -> None:
        for rel, key in (("commands/auditoriya.md", "argument-hint"), ("commands/connect.md", "description"),
                         ("commands/pulse.md", "description")):
            data = yaml.safe_load(FM_RE.match((VAULT / rel).read_text(encoding="utf-8")).group(1))
            self.assertIsInstance(data[key], str, rel)


if __name__ == "__main__":
    unittest.main()
