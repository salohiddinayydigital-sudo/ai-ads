"""Hook runtime: interpreter discovery and per-prompt cost.

Hooks run on every prompt and tool call in every project once Tyrion is installed as a plugin, so
the launcher must find a working Python >= 3.10 (Windows `python`/`python3` are often Store stubs),
and a prompt that is not about ads must not pay for loading the router or the catalog.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from tests._helpers import VAULT

HOOK = VAULT / "hooks" / "tyrion-hook.py"
LAUNCHER = VAULT / "hooks" / "run-hook.cjs"
NODE = shutil.which("node")


class SilentPromptCostTests(unittest.TestCase):
    def test_non_marketing_prompt_does_not_load_router_or_catalog(self) -> None:
        code = (
            "import importlib.util, io, json, sys\n"
            f"spec = importlib.util.spec_from_file_location('h', r'{HOOK}')\n"
            "h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)\n"
            "sys.stdin = io.StringIO(json.dumps({'prompt': 'refactor the parser in tools/pulse.py please'}))\n"
            "h.cmd_route(None)\n"
            "print(json.dumps({'router': 'skill-search' in sys.modules, 'catalog': 'catalog' in sys.modules}))\n"
        )
        env = {k: v for k, v in os.environ.items() if not k.startswith("TYRION_")}
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8",
                             env=env, timeout=60, cwd=tempfile.gettempdir())
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout.strip().splitlines()[-1]), {"router": False, "catalog": False})

    def test_silent_route_is_fast(self) -> None:
        env = {k: v for k, v in os.environ.items() if not k.startswith("TYRION_")}
        start = time.perf_counter()
        out = subprocess.run([sys.executable, str(HOOK), "route"], input=json.dumps({"prompt": "how do I rename a git branch"}),
                             capture_output=True, text=True, encoding="utf-8", env=env, timeout=60, cwd=tempfile.gettempdir())
        elapsed = time.perf_counter() - start
        self.assertEqual(out.stdout.strip(), "")
        self.assertLess(elapsed, 3.0, f"silent route took {elapsed:.2f}s")


@unittest.skipUnless(NODE, "node o'rnatilmagan")
class LauncherPythonDiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _env(self, **extra: str) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items() if not k.startswith("TYRION_")}
        env.update({"TEMP": self.tmp, "TMP": self.tmp, "TMPDIR": self.tmp, "CLAUDE_PLUGIN_ROOT": str(VAULT)})
        env.update(extra)
        return env

    def _brief(self, env: dict[str, str]) -> subprocess.CompletedProcess:
        return subprocess.run([NODE, str(LAUNCHER), "brief"], capture_output=True, text=True, encoding="utf-8",
                              env=env, timeout=120, cwd=self.tmp)

    def test_tyrion_python_override_is_used_and_cached(self) -> None:
        res = self._brief(self._env(TYRION_PYTHON=sys.executable))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Tyrion:", res.stdout)
        caches = list(Path(self.tmp).glob("tyrion-python-*.json"))
        self.assertEqual(len(caches), 1)
        self.assertEqual(json.loads(caches[0].read_text(encoding="utf-8"))["cmd"], sys.executable)

    def test_broken_override_falls_back_to_a_working_interpreter(self) -> None:
        res = self._brief(self._env(TYRION_PYTHON=str(Path(self.tmp) / "no-such-python")))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Tyrion:", res.stdout)

    def test_vanished_cached_interpreter_is_probed_again(self) -> None:
        env = self._env(TYRION_PYTHON=sys.executable)
        self.assertEqual(self._brief(env).returncode, 0)
        cache = next(Path(self.tmp).glob("tyrion-python-*.json"))
        data = json.loads(cache.read_text(encoding="utf-8"))
        data["cmd"] = str(Path(self.tmp) / "gone" / "python")
        cache.write_text(json.dumps(data), encoding="utf-8")
        res = self._brief(env)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Tyrion:", res.stdout)
        self.assertEqual(json.loads(cache.read_text(encoding="utf-8"))["cmd"], sys.executable)

    def test_mcp_launcher_passes_the_workspace(self) -> None:
        env = self._env(TYRION_PYTHON=sys.executable, CLAUDE_PROJECT_DIR=self.tmp)
        req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                          "params": {"name": "tyrion_run", "arguments": {"tool": "client-workspace", "args": ["new", "--client", "launcher-ws", "--json"]}}})
        res = subprocess.run([NODE, str(LAUNCHER), "--mcp"], input=req + "\n", capture_output=True, text=True,
                             encoding="utf-8", env=env, timeout=120, cwd=self.tmp)
        self.assertIn('"exit_code\\": 0', res.stdout, res.stderr)
        self.assertTrue((Path(self.tmp) / "clients" / "launcher-ws").is_dir())


if __name__ == "__main__":
    unittest.main()
