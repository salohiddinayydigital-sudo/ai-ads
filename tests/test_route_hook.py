"""prompt:route hook — routes on the user's words only, never on harness-injected text.

Claude Code prepends <system-reminder> blocks (CLAUDE.md contents, directory changes, memory notices)
to the UserPromptSubmit prompt. Before v9 the hook routed on the first 2000 characters of that text,
so "Ha, boshla" was sent to video-producer and an out-of-scope question to a 7-agent strategy workflow.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from unittest import mock

from tests._helpers import VAULT

HOOK = VAULT / "hooks" / "tyrion-hook.py"

# Shape taken from a real Claude Code desktop transcript (contents replaced with synthetic text).
MARKETING_REMINDER = (
    "<system-reminder>\nContents of CLAUDE.md (project instructions):\n"
    "# TYRION — AI PAID MEDIA & TARGETOLOGY OS\nMeta reklama strategiya, auditoriya, kreativ, "
    "video ssenariy, Reels hook, byudjet, CPL, ROAS, targetolog, voronka, Telegram Ads.\n"
    "</system-reminder>\n\n"
)
MEMORY_REMINDER = (
    "<system-reminder>\nThis session's memory directory is now C:\\Users\\x\\.claude\\projects\\p\\memory."
    "\n</system-reminder>\n\n"
)


def _load_hook():
    spec = importlib.util.spec_from_file_location("tyrion_hook_route_test", HOOK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ExtractUserPromptTests(unittest.TestCase):
    def setUp(self) -> None:
        self.hook = _load_hook()

    def test_reminder_blocks_are_removed(self) -> None:
        raw = MARKETING_REMINDER + MEMORY_REMINDER + "Ha, boshla"
        self.assertEqual(self.hook.extract_user_prompt(raw), "Ha, boshla")

    def test_text_between_and_after_blocks_is_kept(self) -> None:
        raw = "Mana eksport. " + MARKETING_REMINDER + "Qaysi reklamani o'chiray?"
        self.assertEqual(self.hook.extract_user_prompt(raw), "Mana eksport. Qaysi reklamani o'chiray?")

    def test_unclosed_reminder_is_dropped_to_the_end(self) -> None:
        raw = "Meta CPL oshdi " + "<system-reminder>\nCLAUDE.md: reklama strategiya video"
        self.assertEqual(self.hook.extract_user_prompt(raw), "Meta CPL oshdi")

    def test_ide_and_local_command_blocks_are_removed(self) -> None:
        raw = ("<ide_opened_file>The user opened reklama-strategiya.md</ide_opened_file>"
               "<local-command-stdout>Meta ads audit done</local-command-stdout>salom")
        self.assertEqual(self.hook.extract_user_prompt(raw), "salom")

    def test_slash_command_invocations_are_not_routed(self) -> None:
        raw = "<command-message>ecc:plan</command-message>\n<command-name>/ecc:plan</command-name>\n<command-args>reklama</command-args>"
        self.assertEqual(self.hook.extract_user_prompt(raw), "")

    def test_reminder_with_attributes_and_mixed_case(self) -> None:
        raw = '<System-Reminder kind="x">Meta reklama strategiya</System-Reminder> ok'
        self.assertEqual(self.hook.extract_user_prompt(raw), "ok")

    def test_length_cap_applies_after_cleaning(self) -> None:
        raw = MARKETING_REMINDER * 50 + "Meta reklama " * 400
        out = self.hook.extract_user_prompt(raw)
        self.assertEqual(len(out), self.hook.ROUTE_INPUT_MAX)
        self.assertTrue(out.startswith("Meta reklama"))

    def test_empty_and_plain_input(self) -> None:
        self.assertEqual(self.hook.extract_user_prompt(""), "")
        self.assertEqual(self.hook.extract_user_prompt("  Meta   reklama\n strategiya  "), "Meta reklama strategiya")


class RouteHookBehaviourTests(unittest.TestCase):
    """cmd_route end to end (in process): silent on harness-only noise, routes real marketing requests."""

    def setUp(self) -> None:
        self.hook = _load_hook()

    def _route(self, prompt: str) -> str:
        env = {k: v for k, v in os.environ.items() if not k.startswith("TYRION_")}
        buf = io.StringIO()
        stdin = io.StringIO(json.dumps({"prompt": prompt}))
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "stdin", stdin), redirect_stdout(buf):
            rc = self.hook.cmd_route(None)
        self.assertEqual(rc, 0)
        return buf.getvalue().strip()

    def test_short_reply_wrapped_in_marketing_reminders_stays_silent(self) -> None:
        self.assertEqual(self._route(MARKETING_REMINDER + MEMORY_REMINDER + "Ha, boshla"), "")

    def test_out_of_scope_question_wrapped_in_reminders_stays_silent(self) -> None:
        self.assertEqual(self._route(MARKETING_REMINDER + "hozir gi tyrion versiya yaxshi yoki yangi versiyami"), "")

    def test_real_marketing_request_after_reminders_is_still_routed(self) -> None:
        out = self._route(MEMORY_REMINDER + "Shu biznes uchun Meta Ads strategiya tuz")
        self.assertIn("workflow=meta_strategy", out)

    def test_slash_command_is_silent(self) -> None:
        self.assertEqual(self._route("<command-name>/audit</command-name><command-args>meta</command-args>"), "")

    def test_malformed_stdin_never_raises(self) -> None:
        buf = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO("{not json")), redirect_stdout(buf):
            self.assertEqual(self.hook.cmd_route(None), 0)
        self.assertEqual(buf.getvalue(), "")


class RouteScopeTests(unittest.TestCase):
    """v9: the plugin's hooks run in every project, so the route hint must not fire on code talk."""

    ROUTED = (
        "Meta reklamamda CPL 3 baravar oshdi nima qilay",
        "lid narxi kecha keskin oshdi",
        "Shu biznes uchun Meta Ads strategiya tuz",
        "Почему CPL вырос в 2 раза",
        "Need a Meta audit for my ads account",
        "ROAS past, byudjetni oshirsam bo'ladimi",
        "kreativlar charchadi, yangilarini tayyorla",
        "fix my campaign, CPA doubled since the pixel change",  # dev-ish words but two paid-media words
    )
    SILENT_OUTSIDE_WORKSPACE = (
        "routerni nima alosi bor san ai-ads ni yaxshilavosanimi?",  # project name, not ads
        "Ha, boshla",
        "hozir gi tyrion versiya yaxshi yoki yangi versiyami",
        "fix the bug in tools/pulse.py where ads count is wrong",
        "google sheets ga yozadigan funksiya yoz",
        "write unit tests for the campaign router hook",
        "mijozga haftalik hisobot yoz",  # no paid-media word: fine inside a workspace, silent elsewhere
    )

    def setUp(self) -> None:
        self.hook = _load_hook()

    def test_clear_paid_media_requests_route_everywhere(self) -> None:
        for q in self.ROUTED:
            for ws in (False, True):
                with self.subTest(q=q, workspace=ws):
                    self.assertTrue(self.hook.should_route(q, ws))

    def test_code_and_meta_talk_is_silent_outside_a_workspace(self) -> None:
        for q in self.SILENT_OUTSIDE_WORKSPACE:
            with self.subTest(q=q):
                self.assertFalse(self.hook.should_route(q, False))

    def test_workspace_defers_to_router_but_still_skips_code_talk(self) -> None:
        self.assertTrue(self.hook.should_route("mijozga haftalik hisobot yoz", True))
        self.assertFalse(self.hook.should_route("routerni nima alosi bor san ai-ads ni yaxshilavosanimi?", True))
        self.assertFalse(self.hook.should_route("hozir gi tyrion versiya yaxshi yoki yangi versiyami", True))

    def test_workspace_detection(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            base = {k: v for k, v in os.environ.items() if k != "TYRION_WORKSPACE"}
            with mock.patch.dict(os.environ, {**base, "CLAUDE_PROJECT_DIR": d}, clear=True):
                self.assertFalse(self.hook.is_tyrion_workspace())
                os.mkdir(os.path.join(d, "clients"))
                self.assertTrue(self.hook.is_tyrion_workspace())
            with mock.patch.dict(os.environ, {**base, "CLAUDE_PROJECT_DIR": str(VAULT)}, clear=True):
                self.assertTrue(self.hook.is_tyrion_workspace())

    def test_graph_hint_is_maintainer_only(self) -> None:
        buf = io.StringIO()
        with mock.patch.object(self.hook, "is_maintainer_mode", return_value=False), redirect_stdout(buf):
            self.hook.cmd_brief(None)
        self.assertNotIn("brain-graph", buf.getvalue())
        self.assertIn("Tyrion:", buf.getvalue())


class RouteHookSubprocessTests(unittest.TestCase):
    """Same contract through the real entry point (run-hook.cjs when Node exists)."""

    def test_entry_point_ignores_reminder_text(self) -> None:
        import shutil
        node = shutil.which("node")
        cmd = [node, str(VAULT / "hooks/run-hook.cjs"), "route"] if node else [sys.executable, str(HOOK), "route"]
        env = {**{k: v for k, v in os.environ.items() if not k.startswith("TYRION_")}, "CLAUDE_PLUGIN_ROOT": str(VAULT)}
        out = subprocess.run(cmd, input=json.dumps({"prompt": MARKETING_REMINDER + "Ha, boshla"}),
                             capture_output=True, text=True, encoding="utf-8", env=env, timeout=60).stdout
        self.assertEqual(out.strip(), "")


class CertaintyWordingTests(unittest.TestCase):
    """One everyday word in an unrelated project ("sotuv bo'limi") is a suggestion, not an order."""

    def run_route(self, prompt: str, workspace: bool) -> str:
        hook, buf = _load_hook(), io.StringIO()
        with mock.patch.object(hook, "_read_hook_prompt", return_value=prompt), \
                mock.patch.object(hook, "is_tyrion_workspace", return_value=workspace), \
                mock.patch.dict(os.environ, {"TYRION_HOOK_PROFILE": "standard"}), redirect_stdout(buf):
            hook.cmd_route(None)
        return buf.getvalue()

    def test_one_word_outside_a_workspace_is_optional(self) -> None:
        out = self.run_route("kecha sotuv bo'limi bilan gaplashdik, yozib qo'y", False)
        self.assertNotIn("majburiy", out)
        self.assertIn("e'tiborsiz", out)

    def test_a_matching_workflow_does_not_turn_it_into_an_order(self) -> None:
        out = self.run_route("reklama ishga tushirish rejasi", False)
        self.assertIn("workflow=", out)
        self.assertIn("e'tiborsiz", out)
        self.assertNotIn("chaqirmasdan javob yozmang", out)
        self.assertIn("chaqirmasdan javob yozmang", self.run_route("reklama ishga tushirish rejasi", True))

    def test_clear_requests_and_workspaces_stay_mandatory(self) -> None:
        self.assertIn("majburiy", self.run_route("Meta reklama byudjeti qancha bo'lsin", False))
        self.assertIn("majburiy", self.run_route("sotuv skripti kerak", True))


if __name__ == "__main__":
    unittest.main()
