---
name: client
description: "Client workspace onboarding & 5-file campaign scaffolding (brief, unit economics, audience, creative, tracking) (Alias: /mijoz)"
alias_of: mijoz
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# `/client` (Alias: `/mijoz`)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Client workspace onboarding & 5-file campaign scaffolding (brief, unit economics, audience, creative, tracking) (Alias: /mijoz).

## Execution Workflow
1. Detect user language and active market pack (`markets/<market>/pack.json`, default `global`).
2. Run the deterministic CLI tool:
   ```bash
   tyrion_run client-workspace new --client "<name>" --niche <niche> --budget <monthly> --aov <avg_order> --currency <USD|UZS|EUR> --margin-pct <pct> --geo "<region>"
   ```
   Leave out any flag the client has not answered: the brief then says "unknown" and `missing` lists what to ask. Never fill in a guess.
3. Synthesize findings in the user's language with currency-accurate metrics and source citations.
