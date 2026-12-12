"""Audit 2026-12 #13: eskirgan ildiz plugin.json yo'q; Codex manifesti kanonikdan sinxron (Codex-only maydonlar saqlanadi)."""

from __future__ import annotations

import importlib
import json
import unittest

from tests._helpers import VAULT

cat = importlib.import_module("catalog")


class ManifestTests(unittest.TestCase):
    def test_no_stale_root_plugin_json(self) -> None:
        self.assertFalse((VAULT / "plugin.json").exists())

    def test_codex_manifest_in_sync_with_canonical(self) -> None:
        self.assertEqual(cat.manifest_problems(), [])
        canon = json.loads((VAULT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        codex = json.loads((VAULT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(canon["userConfig"], codex["userConfig"])  # live_execution ham
        self.assertIn("live_execution", codex["userConfig"])

    def test_drift_is_detected_and_repaired_by_sync(self) -> None:
        f = VAULT / ".codex-plugin" / "plugin.json"
        orig = f.read_text(encoding="utf-8")
        try:
            data = json.loads(orig)
            data["version"] = "0.0.1"
            f.write_text(json.dumps(data, indent=2), encoding="utf-8", newline="\n")
            self.assertTrue(cat.manifest_problems())
            self.assertTrue(cat.sync_codex_manifest())
            self.assertEqual(cat.manifest_problems(), [])
            self.assertEqual(json.loads(f.read_text(encoding="utf-8"))["version"], json.loads(orig)["version"])
        finally:
            f.write_text(orig, encoding="utf-8", newline="\n")

    def test_claude_manifest_has_no_ignored_fields(self) -> None:
        # Audit #14: Claude Code `suggestedPrompts` va `interface` ni e'tiborsiz qoldiradi (validator ogohlantiradi)
        canon = json.loads((VAULT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        for key in cat.CODEX_ONLY_KEYS:
            self.assertNotIn(key, canon)

    def test_codex_keeps_its_codex_only_fields(self) -> None:
        codex = json.loads((VAULT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        for key in cat.CODEX_ONLY_KEYS:
            self.assertIn(key, codex)


if __name__ == "__main__":
    unittest.main()
