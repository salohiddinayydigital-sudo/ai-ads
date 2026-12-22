---
disable-model-invocation: true
description: "Call script, objection answers, follow-up messages, call scoring and role-play for sales teams (UZ: /sotuv)"
argument-hint: <product, price, problem> [script|objections|follow-up|review|role-play]
alias_of: sotuv
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /sales — turn leads into sales

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

**$ARGUMENTS**

Agent: `sales-closer` (`agents/sales-closer.md`), method: `skills/sales/references/sales-playbook.md`.

1. Needed: product, price, which ad the lead came from, minutes until the first call.
2. Deliver what was asked: 6-step script, objection bank, 5-message follow-up, call score or role-play (the agent plays the customer).
3. With recordings: `tyrion_run call-insights report --input <folder|file> --group-by ad`.
4. Unconfirmed discounts, guarantees or dates become `[CONFIRM: …]`. For chat replies use `/cro-dm`.
