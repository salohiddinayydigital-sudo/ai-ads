"""Audit 2026-12 #2: router chiqishidagi yo'llar plagin ildiziga nisbatan absolyut va cwd'dan mustaqil mavjud bo'lishi shart."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
SKILL_SEARCH = VAULT / "tools" / "skill-search.py"

PATH_KEYS = {"path", "read_full_with", "gate_tool", "benchmarks_path", "pack_path", "readme_path"}
PATH_LIST_KEYS = {"read_in_full_before_claiming", "references_to_load", "rules_to_load", "tools_to_use"}


def collect_paths(obj, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in PATH_KEYS and isinstance(v, str):
                out.append(v)
            elif k in PATH_LIST_KEYS and isinstance(v, list):
                out.extend(x for x in v if isinstance(x, str))
            else:
                collect_paths(v, out)
    elif isinstance(obj, list):
        for x in obj:
            collect_paths(x, out)


class RouterAbsolutePathsTests(unittest.TestCase):
    def _route(self, query: str, cwd: str) -> dict:
        res = subprocess.run(
            [sys.executable, str(SKILL_SEARCH), "route", query, "--load", "--json"],
            cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=120,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        return json.loads(res.stdout)

    def test_paths_exist_when_cwd_is_foreign_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for query in ("meta ads audit qil", "reklama uchun matn yoz", "byudjet va break-even hisobla"):
                plan = self._route(query, tmp)
                paths: list[str] = []
                collect_paths(plan, paths)
                self.assertTrue(paths, query)
                for p in paths:
                    self.assertTrue(os.path.isabs(p), f"{query}: nisbiy yo'l qaytdi: {p}")
                    self.assertTrue(Path(p).exists(), f"{query}: mavjud emas: {p}")
                    self.assertTrue(Path(p).resolve().is_relative_to(VAULT.resolve()), p)

    def test_in_process_api_stays_relative_and_helpers_roundtrip(self) -> None:
        sys.path.insert(0, str(VAULT / "tools"))
        import importlib
        ss = importlib.import_module("skill-search")
        plan = ss.route_task("meta ads audit qil", load=False, context_mode="manifest")
        rel: list[str] = []
        collect_paths(plan, rel)
        self.assertTrue(any(not os.path.isabs(p) for p in rel))
        absd = ss.absolutize_paths(plan)
        self.assertEqual(ss.absolutize_paths(absd), absd)  # idempotent
        self.assertEqual(ss.relativize_paths(absd), plan)

    def test_plugin_root_note_in_markdown(self) -> None:
        for pattern in ("agents/*.md", "commands/audit.md", "skills/tyrion/SKILL.md"):
            for f in VAULT.glob(pattern):
                self.assertIn("CLAUDE_PLUGIN_ROOT", f.read_text(encoding="utf-8"), f.name)


if __name__ == "__main__":
    unittest.main()
