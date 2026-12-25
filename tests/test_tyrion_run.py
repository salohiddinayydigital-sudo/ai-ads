"""`tyrion_run` MCP tool and workspace resolution: tools work from any folder, data stays in the project.

The plugin lives in a versioned cache folder that is replaced on update, so client data written next
to the tools would be lost. These tests pin both halves: tools run from anywhere through the MCP
server, and their default data roots point at the operator's workspace, not at the plugin.
"""

from __future__ import annotations

import importlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests._helpers import TOOLS, VAULT, assert_tool_error  # also puts tools/ on sys.path

import tyrion_core as tcore  # noqa: E402

mcp = importlib.import_module("tyrion-mcp-server")


def rpc(arguments) -> dict:
    return mcp.handle_request({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "tyrion_run", "arguments": arguments}})


class WorkspaceRootTests(unittest.TestCase):
    def test_env_order_tyrion_workspace_then_project_dir_then_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            with mock.patch.dict(os.environ, {"TYRION_WORKSPACE": a, "CLAUDE_PROJECT_DIR": b}):
                self.assertEqual(tcore.workspace_root(), Path(a).resolve())
            env = {k: v for k, v in os.environ.items() if k != "TYRION_WORKSPACE"}
            env["CLAUDE_PROJECT_DIR"] = b
            with mock.patch.dict(os.environ, env, clear=True):
                self.assertEqual(tcore.workspace_root(), Path(b).resolve())
                self.assertEqual(tcore.clients_root(), Path(b).resolve() / "clients")

    def test_missing_directory_is_ignored(self) -> None:
        env = {k: v for k, v in os.environ.items() if k not in ("TYRION_WORKSPACE", "CLAUDE_PROJECT_DIR")}
        env["TYRION_WORKSPACE"] = str(VAULT / "no-such-dir-xyz")
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(tcore.workspace_root(), Path.cwd().resolve())


class TyrionRunTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self._tmp.name).resolve()
        self._env = mock.patch.dict(os.environ, {"TYRION_WORKSPACE": str(self.ws)})
        self._env.start()

    def tearDown(self) -> None:
        self._env.stop()
        self._tmp.cleanup()

    def test_listed_with_whitelist_enum(self) -> None:
        tool = next(t for t in mcp.MCP_TOOLS if t["name"] == "tyrion_run")
        enum = tool["inputSchema"]["properties"]["tool"]["enum"]
        self.assertIn("pulse", enum)
        self.assertIn("normalize", enum)
        for maintainer in ("catalog", "skill-eval", "install-hooks", "harness-export", "tyrion-mcp-server"):
            self.assertNotIn(maintainer, enum)
        for name in enum:
            self.assertTrue((TOOLS / f"{name}.py").is_file(), name)

    def test_runs_in_workspace_and_writes_client_data_there(self) -> None:
        res = mcp.call_tool("tyrion_run", {"tool": "client-workspace", "args": ["new", "--client", "acme-run-test", "--json"]})
        self.assertEqual(res["exit_code"], 0, res)
        self.assertEqual(Path(res["cwd"]), self.ws)
        self.assertTrue((self.ws / "clients" / "acme-run-test").is_dir())
        self.assertFalse((VAULT / "clients" / "acme-run-test").exists(), "client data leaked into the plugin folder")

    def test_json_output_is_parsed(self) -> None:
        res = mcp.call_tool("tyrion_run", {"tool": "client-workspace", "args": ["new", "--client", "json-test", "--json", "--dry-run"]})
        self.assertEqual(res["exit_code"], 0, res)
        self.assertIn("result", res)
        self.assertNotIn("stdout", res)

    def test_unknown_and_maintainer_tools_refused(self) -> None:
        for args in ({"tool": "catalog"}, {"tool": "../tools/catalog"}, {"tool": "tyrion", "args": ["export"]}, {"tool": "tyrion", "args": ["eval"]}):
            with self.subTest(args=args):
                assert_tool_error(self, rpc(args))

    def test_outbound_send_refused_including_argparse_prefixes(self) -> None:
        for flag in ("--confirm", "--conf", "--co"):
            with self.subTest(flag=flag):
                resp = rpc({"tool": "crm-bridge", "args": ["send", "--input", "x.csv", "--stage-map", "m.json", flag]})
                assert_tool_error(self, resp, "operator")

    def test_paths_outside_project_and_plugin_refused(self) -> None:
        for bad in ("../outside", "--clients-dir=../../x", "C:/Windows/System32", "/etc/passwd", "sub/../../escape",
                    "..\\outside", "sub\\..\\..\\escape", "C:\\Windows\\System32", "--clients-dir=c:/x"):
            with self.subTest(arg=bad):
                assert_tool_error(self, rpc({"tool": "pulse", "args": ["run", "--clients-dir", bad]}))

    def test_paths_inside_project_or_plugin_allowed(self) -> None:
        for ok in ("clients", "./clients/acme", str(self.ws / "clients"), str(VAULT / "examples"), "https://brand.uz/a/b"):
            with self.subTest(arg=ok):
                mcp._check_run_arg("pulse", ok, (self.ws, VAULT))

    def test_bad_argument_shapes_refused(self) -> None:
        for args in ("run", [["nested"]], [True], ["x"] * (mcp.RUN_MAX_ARGS + 1), ["a\x00b"]):
            with self.subTest(args=str(args)[:40]):
                assert_tool_error(self, rpc({"tool": "pulse", "args": args}))

    def test_secrets_redacted_from_output(self) -> None:
        secret = "access_token=EAAB" + "x" * 40
        fake = mock.Mock(returncode=0, stdout=secret, stderr="")
        with mock.patch.object(mcp.subprocess, "run", return_value=fake):
            res = mcp.call_tool("tyrion_run", {"tool": "doctor", "args": []})
        self.assertNotIn("EAAB" + "x" * 40, res["stdout"])

    def test_timeout_reports_instead_of_hanging(self) -> None:
        with mock.patch.object(mcp.subprocess, "run", side_effect=subprocess.TimeoutExpired(cmd="x", timeout=5)):
            res = mcp.call_tool("tyrion_run", {"tool": "doctor", "args": [], "timeout_sec": 5})
        self.assertTrue(res["timed_out"])
        self.assertIsNone(res["exit_code"])

    def test_bom_on_first_rpc_line_is_tolerated(self) -> None:
        resp = mcp.process_raw_line('\ufeff{"jsonrpc":"2.0","id":1,"method":"initialize"}')
        self.assertIn("result", resp)


class ModelFacingNotationTests(unittest.TestCase):
    """Model-facing docs call operator tools through `tyrion_run`, which works from any folder.

    `python3 tools/<tool>.py` only works when the repo itself is the working directory (and `python3`
    exists), so it stays only for maintainer tools and in archived legacy texts.
    """

    DIRS = ("agents", "skills", "commands", "rules", "contexts", "templates", "playbooks", "markets", "core", "wiki")

    def test_no_repo_relative_calls_to_runnable_tools(self) -> None:
        pat = re.compile(r"\bpython3? tools/([A-Za-z0-9_\-]+)\.py\b")
        offenders = []
        files = [VAULT / "AGENTS.md"]
        for d in self.DIRS:
            files += [p for p in (VAULT / d).rglob("*.md") if "legacy-agents" not in p.parts]
        for p in files:
            for m in pat.finditer(p.read_text(encoding="utf-8")):
                if m.group(1) in mcp.RUNNABLE_TOOLS:
                    offenders.append(f"{p.relative_to(VAULT).as_posix()}: {m.group(0)}")
        self.assertEqual(offenders, [], "use `tyrion_run <tool> ...` in model-facing docs")

    def test_notation_names_real_runnable_tools_and_files_carry_the_legend(self) -> None:
        for d in self.DIRS:
            for p in (VAULT / d).rglob("*.md"):
                if "legacy-agents" in p.parts:
                    continue
                text = p.read_text(encoding="utf-8")
                names = set(re.findall(r"tyrion_run ([a-z0-9_\-]+)", text))
                if not names:
                    continue
                with self.subTest(file=p.relative_to(VAULT).as_posix()):
                    self.assertLessEqual(names, set(mcp.RUNNABLE_TOOLS))
                    self.assertTrue("MCP tool `tyrion_run`" in text or p.parent.name == "agents", "legend line missing")

    def test_every_agent_can_call_tyrion_run(self) -> None:
        for p in sorted((VAULT / "agents").glob("*.md")):
            with self.subTest(agent=p.stem):
                self.assertIn("mcp__plugin_tyrion_tyrion-core__tyrion_run", p.read_text(encoding="utf-8"))


class DefaultDataRootsTests(unittest.TestCase):
    """CLI defaults for client data follow the workspace (they used to point into the plugin folder)."""

    def test_no_tool_defaults_client_data_into_the_plugin_folder(self) -> None:
        offenders = []
        for py in sorted(TOOLS.glob("*.py")):
            text = py.read_text(encoding="utf-8")
            if re.search(r"(?:ROOT|VAULT)\s*/\s*[\"'](?:clients|outputs?)[\"']", text):
                offenders.append(py.name)
        self.assertEqual(offenders, [], "use tcore.clients_root() / tcore.workspace_root() for operator data")

    def test_cli_started_from_plugin_folder_writes_into_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            env = {**os.environ, "TYRION_WORKSPACE": d, "PYTHONIOENCODING": "utf-8"}
            proc = subprocess.run([sys.executable, str(TOOLS / "client-workspace.py"), "new", "--client", "ws-default-test", "--json"],
                                  cwd=str(VAULT), env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue((Path(d) / "clients" / "ws-default-test").is_dir())
            self.assertFalse((VAULT / "clients" / "ws-default-test").exists())



class SavedAnswerTests(unittest.TestCase):
    """Claude Code saves a too-large MCP answer outside the project; only `normalize --input` may read it there."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / "cfg"
        self.saved = self.home / "projects" / "p" / "s" / "tool-results"
        self.saved.mkdir(parents=True)
        self.ws = Path(tmp.name).resolve() / "ws"
        self.ws.mkdir()
        self.answer = self.saved / "mcp-meta-ads_get_ad_entities-1.txt"
        self.answer.write_text("{}", encoding="utf-8")
        patcher = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.home), "TYRION_WORKSPACE": str(self.ws)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def check(self, tool: str, *argv: str) -> None:
        mcp._check_run_args(tool, list(argv), (self.ws, VAULT))

    def test_the_saved_answer_can_be_read(self) -> None:
        self.check("normalize", "meta_mcp", "--input", str(self.answer), "--level", "ad")
        self.check("normalize", "meta_mcp", "-i", str(self.answer))
        self.check("normalize", "meta_mcp", f"--input={self.answer}")

    def test_nothing_else_opens(self) -> None:
        other = self.saved / "toolu_01.txt"
        other.write_text("x", encoding="utf-8")
        outside = self.home / "projects" / "p" / "mcp-meta-ads_get_ad_entities-1.txt"
        outside.write_text("x", encoding="utf-8")
        trick = self.saved / ".." / ".." / ".." / ".." / "mcp-x-ads_y.txt"
        for argv in (("normalize", "meta_mcp", "--input", str(other)), ("normalize", "meta_mcp", "--input", str(outside)),
                     ("normalize", "meta_mcp", "--input", str(trick)), ("normalize", "meta_mcp", "--out", str(self.answer)),
                     ("normalize", "meta_mcp", "--input", "x.json", str(self.answer)), ("normalize", "meta_mcp", "-o", str(self.answer)),
                     ("normalize", "meta_mcp", "--input", str(self.saved / "mcp-m-ads_missing.txt")),
                     ("pulse", "--input", str(self.answer))):
            with self.subTest(argv=argv), self.assertRaises(PermissionError):
                self.check(*argv)


if __name__ == "__main__":
    unittest.main()
