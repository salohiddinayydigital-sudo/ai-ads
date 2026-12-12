---
disable-model-invocation: true
name: funnel
description: "End-to-end conversion funnel architecture & leak diagnostics across E-Commerce, B2B SaaS, WhatsApp/Telegram/LINE & CRM (Alias: /voronka)"
alias_of: voronka
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# `/funnel` (Alias: `/voronka`)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

End-to-end conversion funnel architecture & leak diagnostics across E-Commerce, B2B SaaS, WhatsApp/Telegram/LINE & CRM (Alias: /voronka).

## Execution Workflow
1. Detect user language and active market pack (`markets/<market>/pack.json`, default `global`).
2. Run the deterministic CLI tool:
   ```bash
   tyrion_run calculator --help
   ```
3. Synthesize findings in the user's language with currency-accurate metrics and source citations.
