"""Audit 2026-12 #1: commands/skills/agents hujjatlarida chaqirilgan agent nomlari agents/ da mavjud bo'lishi shart."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
AGENTS = {p.stem for p in (VAULT / "agents").glob("*.md")}
# `subagent_type: x`, `subagent_type = x`, `subagent_type: x` (backtick/qo'shtirnoqli)
SUBAGENT_RE = re.compile(r"subagent_type\W{0,4}\s*[:=]\s*[`\"']?(?:tyrion:)?([A-Za-z0-9_<>\-]+)")


def _scan_files():
    yield from sorted((VAULT / "commands").glob("*.md"))
    yield from sorted((VAULT / "skills").glob("*/SKILL.md"))
    yield from sorted((VAULT / "agents").glob("*.md"))


class AgentReferenceTests(unittest.TestCase):
    def test_every_subagent_type_exists(self) -> None:
        bad = []
        for f in _scan_files():
            for m in SUBAGENT_RE.finditer(f.read_text(encoding="utf-8")):
                name = m.group(1)
                if name in {"the", "stage"}:  # nasriy matn: "subagent_type = the stage agent"
                    continue
                if name not in AGENTS:
                    bad.append(f"{f.relative_to(VAULT)}: {name}")
        self.assertEqual(bad, [], "mavjud bo'lmagan agent nomlari")

    def test_audit_command_dispatches_platform_auditor(self) -> None:
        text = (VAULT / "commands" / "audit.md").read_text(encoding="utf-8")
        self.assertNotIn("audit-<platforma>", text)
        self.assertIn("subagent_type: platform-auditor", text)
        self.assertIn("tyrion:platform-auditor", text)

    def test_dispatch_names_in_command_tables_exist(self) -> None:
        """commands/*.md dagi `Agent` dispatch jadvallarida tilga olingan kebab-case agent nomlari agents/ da bo'lishi kerak."""
        known_legacy = set()
        for p in (VAULT / "skills").glob("*/references/legacy-agents/*.md"):
            known_legacy.add(p.stem)
        offenders = []
        for f in sorted((VAULT / "commands").glob("*.md")):
            for name in re.findall(r"`([a-z]+(?:-[a-z]+)+)`", f.read_text(encoding="utf-8")):
                if name in known_legacy and name not in AGENTS:
                    offenders.append(f"{f.name}: {name}")
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
