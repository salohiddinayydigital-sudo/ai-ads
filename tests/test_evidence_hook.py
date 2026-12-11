"""Stop hook `evidence`: KPI figures in a reply need evidence labels (rules/00-manba.md), and the output
templates carry a mandatory evidence section. Synthetic replies and transcripts only."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests._helpers import VAULT

_spec = importlib.util.spec_from_file_location("tyrion_hook_ev", VAULT / "hooks" / "tyrion-hook.py")
hook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hook)  # type: ignore[union-attr]

UNLABELED = ("Oxirgi 7 kunda CPA 28 571 so'm, CPL 2x oshdi, CTR 0.76% ga tushdi. "
             "A reklamani to'xtatish kerak, B ni +20% oshiring.")
LABELED = UNLABELED + "\n\nManba: clients/syn/data/metrics.v1.json · 2026-12-10 (MEASURED_ACCOUNT_DATA)"


def transcript(path: Path, turns: list[tuple[str, object]]) -> Path:
    with path.open("w", encoding="utf-8") as fh:
        for role, content in turns:
            fh.write(json.dumps({"type": role, "message": {"role": role, "content": content}}) + "\n")
    return path


class DetectionTests(unittest.TestCase):
    def test_unlabeled_kpis_are_counted(self) -> None:
        self.assertEqual(hook.unlabeled_kpis(UNLABELED), 3)

    def test_labels_or_source_line_satisfy_the_rule(self) -> None:
        self.assertEqual(hook.unlabeled_kpis(LABELED), 0)
        self.assertEqual(hook.unlabeled_kpis(UNLABELED + "\n- Manba: Ads Manager eksport, 2026-12-10"), 0)
        self.assertEqual(hook.unlabeled_kpis("CPA 12 000 (USER_PROVIDED), CTR 1.2% (USER_PROVIDED)"), 0)

    def test_single_figure_code_blocks_and_dev_talk_are_ignored(self) -> None:
        self.assertEqual(hook.unlabeled_kpis("CPA 12 000 so'mdan oshmasin."), 0)
        self.assertEqual(hook.unlabeled_kpis("```\nCPA 1\nCTR 2\nCPM 3\n```\nTayyor."), 0)
        self.assertEqual(hook.unlabeled_kpis("pulse.py testlari: CPA 10 va CTR 2 holatlari qo'shildi"), 0)

    def test_last_turn_is_read_from_the_transcript(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            path = transcript(Path(td) / "t.jsonl", [
                ("user", "eski savol"), ("assistant", [{"type": "text", "text": "CPA 1, CTR 2 (eski javob)"}]),
                ("user", "ertalabki triage"),
                ("assistant", [{"type": "text", "text": "Raqamlarni o'qiyman."}, {"type": "tool_use", "id": "1", "name": "x", "input": {}}]),
                ("user", [{"type": "tool_result", "tool_use_id": "1", "content": "{}"}]),
                ("assistant", [{"type": "text", "text": UNLABELED}]),
            ])
            text = hook.last_assistant_text({"transcript_path": str(path)})
        self.assertIn("Raqamlarni o'qiyman.", text)
        self.assertIn("CTR 0.76%", text)
        self.assertNotIn("eski javob", text)
        self.assertEqual(hook.last_assistant_text({"last_assistant_message": "direct"}), "direct")


class HookCliTests(unittest.TestCase):
    def run_hook(self, payload: dict, env_extra: dict, cwd: str) -> str:
        env = {k: v for k, v in os.environ.items() if k not in ("TYRION_WORKSPACE", "TYRION_DISABLED_HOOKS", "TYRION_HOOK_PROFILE")}
        env.update({"CLAUDE_PROJECT_DIR": cwd, "PYTHONIOENCODING": "utf-8", **env_extra})
        return subprocess.run([sys.executable, str(VAULT / "hooks" / "tyrion-hook.py"), "evidence"], input=json.dumps(payload),
                              capture_output=True, text=True, env=env, timeout=30, encoding="utf-8").stdout.strip()

    def test_blocks_once_in_a_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as ws:
            (Path(ws) / ".tyrion").mkdir()
            out = json.loads(self.run_hook({"last_assistant_message": UNLABELED}, {}, ws))
            self.assertEqual(out["decision"], "block")
            self.assertIn("MEASURED_ACCOUNT_DATA", out["reason"])
            self.assertEqual(self.run_hook({"last_assistant_message": UNLABELED, "stop_hook_active": True}, {}, ws), "")
            self.assertEqual(self.run_hook({"last_assistant_message": LABELED}, {}, ws), "")
            self.assertEqual(self.run_hook({"last_assistant_message": UNLABELED}, {"TYRION_HOOK_PROFILE": "minimal"}, ws), "")
            self.assertEqual(self.run_hook({"last_assistant_message": UNLABELED}, {"TYRION_DISABLED_HOOKS": "stop:evidence"}, ws), "")

    def test_silent_outside_a_tyrion_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as other:
            self.assertEqual(self.run_hook({"last_assistant_message": UNLABELED}, {}, other), "")

    def test_registered_as_a_stop_hook(self) -> None:
        stop = json.loads((VAULT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["Stop"]
        self.assertTrue(any(h["command"].rstrip().endswith(" evidence") for g in stop for h in g["hooks"]))

    @unittest.skipUnless(shutil.which("node"), "node yo'q")
    def test_launcher_skips_python_outside_a_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as other:
            env = {k: v for k, v in os.environ.items() if k != "TYRION_WORKSPACE"}
            env.update({"CLAUDE_PROJECT_DIR": other, "TYRION_PYTHON": str(Path(other) / "no-python.exe")})
            p = subprocess.run(["node", str(VAULT / "hooks" / "run-hook.cjs"), "evidence"], input="{}", capture_output=True,
                               text=True, env=env, cwd=other, timeout=20)
            self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))


class TemplateTests(unittest.TestCase):
    OUTPUT_TEMPLATES = ("audit-report-template", "campaign-launch-packet-template", "creative-brief-template", "weekly-report-template")

    def test_output_templates_require_labels_and_a_source_line(self) -> None:
        for name in self.OUTPUT_TEMPLATES:
            with self.subTest(name):
                text = (VAULT / "templates" / f"{name}.md").read_text(encoding="utf-8")
                self.assertIn("## Dalil va manba (majburiy)", text)
                self.assertIn("[[00-manba]]", text)
                self.assertIn("Manba: ", text)
                for label in ("MEASURED_ACCOUNT_DATA", "USER_PROVIDED", "HEURISTIC_PRIOR_MODEL", "ASSUMPTION", "UNVERIFIED"):
                    self.assertIn(label, text)
                self.assertEqual(hook.unlabeled_kpis(text), 0)


if __name__ == "__main__":
    unittest.main()
