"""InstinctsTests — test_tyrion_tools.py dan ajratilgan (asbob/mavzu bo'yicha)."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

from tests._helpers import VAULT, run_tool_inproc as _run_tool_inproc



class InstinctsTests(unittest.TestCase):
    """instincts — ECC continuous learning va marketing instinktlari reestri."""

    def _run(self, *args):
        return _run_tool_inproc("instincts.py", *args)

    def test_check_passes(self) -> None:
        proc = self._run("check")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("butun", proc.stdout)

    def test_list_by_domain(self) -> None:
        proc = self._run("list", "--domain", "meta")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("meta-asc-existing-cap-25", proc.stdout)

    def test_add_dry_run_changes_nothing(self) -> None:
        manifest = VAULT / "manifests" / "instincts.json"
        before = manifest.read_bytes()
        proc = self._run(
            "add", "--id", "test-instinct-dry", "--domain", "meta",
            "--trigger", "Sinov holati", "--action", "Sinov qoidasi",
            "--evidence", "wiki/learning-phase-qoidalari.md", "--confidence", "4", "--dry-run"
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(manifest.read_bytes(), before)

    def test_promote_dry_run(self) -> None:
        proc = self._run("promote", "kreativ-ftir-fatigue-radar", "--dry-run")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("REJA (dry-run)", proc.stdout)



class InstinctsPluginModeTests(unittest.TestCase):
    """Installed as a plugin, `/learn` writes to `<project>/.tyrion/`, never into the plugin cache folder."""

    def test_add_list_promote_stay_in_the_project(self) -> None:
        import os
        import tempfile
        from unittest import mock
        manifest = VAULT / "manifests" / "instincts.json"
        memory = VAULT / "MEMORY.md"
        before = (manifest.read_bytes(), memory.read_bytes())
        with tempfile.TemporaryDirectory() as ws, mock.patch.dict(os.environ, {"TYRION_WORKSPACE": ws}):
            add = _run_tool_inproc("instincts.py", "add", "--id", "proj-lesson-x", "--domain", "meta", "--trigger", "CPL spike",
                                   "--action", "Check CPM before creatives", "--evidence", "acme 2026-12", "--confidence", "4")
            self.assertEqual(add.returncode, 0, add.stderr)
            listed = _run_tool_inproc("instincts.py", "list", "--json")
            ids = [i["id"] for i in json.loads(listed.stdout)]
            self.assertIn("proj-lesson-x", ids)
            self.assertIn("meta-asc-existing-cap-25", ids)  # shipped lessons still visible
            prom = _run_tool_inproc("instincts.py", "promote", "proj-lesson-x")
            self.assertEqual(prom.returncode, 0, prom.stdout + prom.stderr)
            own = json.loads((Path(ws) / ".tyrion" / "instincts.json").read_text(encoding="utf-8"))
            self.assertEqual([i["id"] for i in own["instincts"]], ["proj-lesson-x"])
            self.assertIn("proj-lesson-x", (Path(ws) / ".tyrion" / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertEqual((manifest.read_bytes(), memory.read_bytes()), before, "plugin files must not change")


if __name__ == "__main__":
    unittest.main()
