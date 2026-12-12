---
name: competitors
description: "Competitor Ad Library teardown, offer positioning matrix & counter-hook generation (Alias: /raqobatchi)"
alias_of: raqobatchi
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# `/competitors` (Alias: `/raqobatchi`)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Competitor Ad Library teardown, offer positioning matrix & counter-hook generation (Alias: /raqobatchi).

## Execution Workflow
1. Detect user language and active market pack (`markets/<market>/pack.json`, default `global`).
2. Run the deterministic CLI tool:
   ```bash
   tyrion_run creative-matrix --help
   ```
3. Synthesize findings in the user's language with currency-accurate metrics and source citations.
