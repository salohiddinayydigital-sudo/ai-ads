---
name: export
description: "CSV/JSON ad account export analyzer — wasted spend detection, marginal CPA breakdown & scale/kill verdicts (Alias: /eksport)"
alias_of: eksport
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# `/export` (Alias: `/eksport`)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

CSV/JSON ad account export analyzer — wasted spend detection, marginal CPA breakdown & scale/kill verdicts (Alias: /eksport).

## Execution Workflow
1. Detect user language and active market pack (`markets/<market>/pack.json`, default `global`).
2. Run the deterministic CLI tool:
   ```bash
   tyrion_run ad-export-analyzer --help
   ```
3. Synthesize findings in the user's language with currency-accurate metrics and source citations.
