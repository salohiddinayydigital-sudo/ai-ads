---
disable-model-invocation: true
description: "One-command account check: drop any exports and a landing link, get a money-ranked action list with HTML/PDF (UZ: /tekshir)"
argument-hint: <export files> [target CPA] [landing URL]
alias_of: tekshir
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /check — check everything at once

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

**$ARGUMENTS**

1. Collect the files, target CPA, landing link and ad text from the message. If there is neither a file nor a link, ask one question for either.
2. Run `tyrion_run quick-audit --files <files> --target-cpa <n> --url <link> --ad-text "<text>" --lang <user language> --html <client>/check.html`. Accounts in different currencies: `--target-cpa USD=7,UZS=90000`. Leave out anything not given; never invent it. Add `--pdf` when asked.
3. Answer in the user's language: first the money being wasted, then the three most important actions with their reason, then what could not be checked. The full list stays in the file.
4. Hand the chosen item to its specialist: search → `agents/search-query-analyst.md`, page → `agents/funnel-cro-doctor.md`, budget → `agents/budget-analyst.md`, creative → `agents/creative-strategist.md`.

Nothing is written to the account; pauses and budget changes go through Spend-Guard and approval.
