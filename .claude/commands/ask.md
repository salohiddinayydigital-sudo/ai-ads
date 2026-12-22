---
disable-model-invocation: true
name: ask
description: "Universal natural-language paid media & targetology routing query across all agents, skills & wiki notes (Alias: /savol)"
alias_of: savol
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# `/ask` (Alias: `/savol`)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Universal natural-language paid media & targetology routing query across all agents, skills & wiki notes (Alias: /savol).

## Execution Workflow
1. Detect user language and active market pack (`markets/<market>/pack.json`, default `global`).
2. Route with the single canonical system (the `tyrion` skill owns execution; do not pick agents or skills manually):
   ```bash
   tyrion_run skill-search route "$ARGUMENTS" --context-mode manifest --json
   ```
   Then follow `skills/tyrion/references/conductor-v7.md` (read selected skills in full, delegate or run the labelled fallback, validate, synthesize).
3. Synthesize findings in the user's language with currency-accurate metrics and source citations.
