"""Audit 2026-12 #12: sonlar va versiyalar yagona manbadan (catalog.py) keladi; `check` marketplace.json va README.uz.md ni ham qoplaydi."""

from __future__ import annotations

import importlib
import json
import re
import unittest
from pathlib import Path

from tests._helpers import VAULT  # noqa: F401 (tools/ ni sys.path ga qo'shadi)

cat = importlib.import_module("catalog")


class CatalogCoversPublicClaimsTests(unittest.TestCase):
    def test_tools_count_matches_runnable_python_scripts(self) -> None:
        counts = cat.scan()["counts"]
        py = sorted((VAULT / "tools").glob("*.py"))
        cli = [p for p in py if "__main__" in p.read_text(encoding="utf-8")]
        self.assertEqual(counts["tools"], len(cli))
        self.assertEqual(counts["tool_libs"], len(py) - len(cli))

    def test_no_claim_problems_in_repo(self) -> None:
        self.assertEqual(cat.claim_problems(cat.scan()["counts"]), [])

    def test_manifests_and_readme_uz_state_the_catalog_numbers(self) -> None:
        counts = cat.scan()["counts"]
        mk = (VAULT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8")
        self.assertIn(f"{counts['skills']} platform and marketing skills", mk)
        self.assertIn(f"{counts['tools']} CLI tools", mk)
        self.assertIn(f"{counts['commands']} slash commands, {counts['tools']} tools)", mk)
        uz = (VAULT / "README.uz.md").read_text(encoding="utf-8")
        self.assertIn(f"tools={counts['tools']} ", uz)
        self.assertIn(f"badge/version-{(VAULT / 'VERSION').read_text().strip()}-", uz)

    def test_check_detects_stale_marketplace_and_readme_uz(self) -> None:
        counts = cat.scan()["counts"]
        for rel, old, new in ((".claude-plugin/marketplace.json", f"{counts['skills']} platform and marketing skills", "63 platform and marketing skills"),
                              (".claude-plugin/marketplace.json", f"{counts['commands']} slash commands, {counts['tools']} tools)", f"{counts['commands']} slash commands, 29 tools)"),
                              ("README.uz.md", f"tools={counts['tools']} ", "tools=40 "),
                              ("README.uz.md", f"badge/version-{(VAULT / 'VERSION').read_text().strip()}-", "badge/version-8.0.0-")):
            with self.subTest(rel=rel, new=new):
                f = VAULT / rel
                orig = f.read_text(encoding="utf-8")
                self.assertIn(old, orig)
                try:
                    f.write_text(orig.replace(old, new, 1), encoding="utf-8", newline="\n")
                    self.assertTrue(cat.claim_problems(cat.scan()["counts"]), new)
                finally:
                    f.write_text(orig, encoding="utf-8", newline="\n")

    def test_marketplace_versions_match_version_file(self) -> None:
        ver = (VAULT / "VERSION").read_text().strip()
        d = json.loads((VAULT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(d["metadata"]["version"], ver)
        self.assertEqual(d["plugins"][0]["version"], ver)


if __name__ == "__main__":
    unittest.main()
