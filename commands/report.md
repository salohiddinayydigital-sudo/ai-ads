---
name: report
description: "Executive client & operator performance report generator with MER, ROAS, CPA & next-sprint action plan (Alias: /hisobot)"
alias_of: hisobot
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# `/report` (Alias: `/hisobot`)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Executive client & operator performance report generator with MER, ROAS, CPA & next-sprint action plan (Alias: /hisobot).

## Execution Workflow
1. Detect user language and active market pack (`markets/<market>/pack.json`, default `global`).
2. Run the deterministic CLI tool:
   ```bash
   tyrion_run client-workspace --help
   ```
3. Synthesize findings in the user's language with currency-accurate metrics and source citations.
