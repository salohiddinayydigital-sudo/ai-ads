"""Audit 2026-12 #18: CI run #128/#129 (9.0.0 release) — `tyrion_run` Windows-style yo'llarni POSIX da o'tkazib yuborardi.

Sabab: release Windows'da (yo'l tekshiruvi `os.name == "nt"` shoxi) tekshirilgan; Linux/macOS CI da `C:/Windows/System32`
va `..\\\\x` oddiy nisbiy nom sifatida o'tib ketdi (test_tyrion_run xatosi, coverage-gate ham shu testda yiqildi).
c4b0396 kodni tuzatdi; bu fayl POSIX shoxini istalgan OS da (Windows dev mashinasida ham) majburan tekshiradi.
"""

from __future__ import annotations

import importlib
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from tests._helpers import VAULT  # noqa: F401

mcp = importlib.import_module("tyrion-mcp-server")

WINDOWS_STYLE_ESCAPES = (
    "C:/Windows/System32", "C:\\Windows\\System32", "c:/x", "--clients-dir=c:/x", "--clients-dir=C:\\x",
    "..\\outside", "sub\\..\\..\\escape", "\\\\server\\share\\x", "../outside", "/etc/passwd",
)


class PosixPathCheckRegression(unittest.TestCase):
    def test_windows_style_escapes_refused_on_posix_branch(self) -> None:
        with tempfile.TemporaryDirectory() as ws, mock.patch.object(mcp, "os", types.SimpleNamespace(name="posix")):
            roots = (Path(ws), VAULT)
            for bad in WINDOWS_STYLE_ESCAPES:
                with self.subTest(arg=bad), self.assertRaises(PermissionError):
                    mcp._check_run_arg("pulse", bad, roots)

    def test_harmless_relative_names_still_allowed_on_posix_branch(self) -> None:
        with tempfile.TemporaryDirectory() as ws, mock.patch.object(mcp, "os", types.SimpleNamespace(name="posix")):
            for ok in ("clients", "./clients/acme", "sub\\inside", "https://brand.uz/a/b", "--slug=acme"):
                with self.subTest(arg=ok):
                    mcp._check_run_arg("pulse", ok, (Path(ws), VAULT))

    def test_ci_matrix_covers_posix_and_windows(self) -> None:
        wf = (VAULT / ".github" / "workflows" / "tyrion-ci.yml").read_text(encoding="utf-8")
        for os_name in ("ubuntu-latest", "windows-latest", "macos-latest"):
            self.assertIn(os_name, wf)


class BranchProtectionConfigTests(unittest.TestCase):
    def test_required_checks_exist_in_workflow(self) -> None:
        import json
        cfg = json.loads((VAULT / ".github" / "branch-protection.main.json").read_text(encoding="utf-8"))
        wf = (VAULT / ".github" / "workflows" / "tyrion-ci.yml").read_text(encoding="utf-8")
        self.assertIn("Coverage gate (stdlib line coverage, minimum 75%)", wf)
        self.assertIn("Verify (${{ matrix.os }} / Python ${{ matrix.python }})", wf.replace("matrix.python-version", "matrix.python"))
        self.assertFalse(cfg["allow_force_pushes"])
        self.assertTrue(cfg["required_status_checks"]["contexts"])


if __name__ == "__main__":
    unittest.main()
