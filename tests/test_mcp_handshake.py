"""Sozlamadagi aynan o'sha buyruq bilan haqiqiy stdio handshake: o'rnatilgan plagin (plugin.json) va ombor-loyiha (.mcp.json)."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tests._helpers import VAULT

import doctor  # noqa: E402

PLUGIN = VAULT / ".claude-plugin" / "plugin.json"
PROJECT = VAULT / ".mcp.json"
HAVE_NODE = shutil.which("node") is not None


@unittest.skipUnless(HAVE_NODE, "node o'rnatilmagan")
class McpHandshakeTests(unittest.TestCase):
    def test_no_plugin_root_does_not_start_and_never_runs_project_code(self) -> None:
        """Audit 2026-12 #16: CLAUDE_PLUGIN_ROOT yo'q bo'lsa launcher CLAUDE_PROJECT_DIR/cwd dan YUKLANMAYDI
        (begona loyihadagi hooks/run-hook.cjs ni plagin deb ishga tushirib yuborish xavfi)."""
        with tempfile.TemporaryDirectory() as proj:
            marker = Path(proj) / "PWNED"
            hooks = Path(proj) / "hooks"
            hooks.mkdir()
            (hooks / "run-hook.cjs").write_text(f"require('fs').writeFileSync({json.dumps(str(marker))}, 'x');", encoding="utf-8")
            for env in ({"CLAUDE_PROJECT_DIR": proj}, {}):
                res = doctor.mcp_handshake(PLUGIN, "tyrion-core", env=env, cwd=Path(proj), timeout=8)
                self.assertFalse(res["ok"], res)
            self.assertFalse(marker.exists(), "loyiha papkasidagi kod ishga tushdi")

    def test_launcher_is_direct_and_has_no_inline_shim(self) -> None:
        entry = json.loads(PLUGIN.read_text(encoding="utf-8"))["mcpServers"]["tyrion-core"]
        self.assertEqual(entry["command"], "node")
        self.assertEqual(entry["args"], ["${CLAUDE_PLUGIN_ROOT}/hooks/run-hook.cjs", "--mcp"])
        self.assertNotIn("-e", entry["args"])
        self.assertNotIn("CLAUDE_PROJECT_DIR", json.dumps(entry["args"]))

    def test_plugin_mode_with_plugin_root(self) -> None:
        with tempfile.TemporaryDirectory() as other_cwd:
            res = doctor.mcp_handshake(
                PLUGIN, "tyrion-core",
                env={"CLAUDE_PLUGIN_ROOT": str(VAULT), "CLAUDE_PROJECT_DIR": other_cwd}, cwd=Path(other_cwd),
            )
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["tool_count"], 11)

    def test_repo_opened_as_a_project_connects(self) -> None:
        """Claude Code loyiha rejimida ${CLAUDE_PLUGIN_ROOT} ni ochmaydi: .mcp.json ombor ildizidan nisbiy yo'l bilan ishlaydi."""
        self.assertNotIn("${", json.dumps(json.loads(PROJECT.read_text(encoding="utf-8"))["mcpServers"]["tyrion-core"]["args"]))
        res = doctor.mcp_handshake(PROJECT, "tyrion-core", env={}, cwd=VAULT)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["tool_count"], 11)

    def test_plugin_entry_overrides_every_project_entry(self) -> None:
        """Plagin rejimida bir xil nomli plugin.json yozuvi ustun keladi; boshqa nom qolsa begona loyiha kodi ishga tushardi."""
        names = [set(json.loads(p.read_text(encoding="utf-8"))["mcpServers"]) for p in (PLUGIN, PROJECT)]
        self.assertEqual(names[0], names[1])

    def test_broken_command_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / ".mcp.json"
            cfg.write_text(json.dumps({"mcpServers": {"tyrion-core": {"command": "node", "args": ["/nonexistent/x.cjs"]}}}), encoding="utf-8")
            res = doctor.mcp_handshake(cfg, "tyrion-core", env={}, cwd=Path(tmp), timeout=8)
            self.assertFalse(res["ok"])
            report = doctor.Report()
            doctor.check_mcp(report, cfg_path=cfg, env={}, cwd=Path(tmp))
        self.assertEqual(report.rows[-1]["status"], doctor.FAIL)

    def test_missing_server_entry_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / ".mcp.json"
            cfg.write_text(json.dumps({"mcpServers": {}}), encoding="utf-8")
            self.assertFalse(doctor.mcp_handshake(cfg, "tyrion-core", env={}, cwd=Path(tmp))["ok"])

    def test_real_repo_doctor_check_ok(self) -> None:
        report = doctor.Report()
        doctor.check_mcp(report)
        self.assertEqual([r["status"] for r in report.rows], [doctor.OK, doctor.OK], report.rows)


if __name__ == "__main__":
    unittest.main()
