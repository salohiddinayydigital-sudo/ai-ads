---
disable-model-invocation: true
description: "Blogger or Telegram-channel placement: is the price worth it, vetting, brief, contract points, promo code (UZ: /bloger)"
argument-hint: <product, asking price, views, profit per sale>
alias_of: bloger
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /influencer — creator placements

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

**$ARGUMENTS**

Agent: `influencer-planner` (`agents/influencer-planner.md`), method: `skills/influencer/references/influencer-playbook.md`.

1. Three numbers: asking price, median views of the last 10 posts, gross profit per sale. Ask for what is missing in one question.
2. `tyrion_run calculator influencer --price <n> --views <n> --gross-profit <n> --currency <code>`
3. **Answer:** is it worth it, the most you should pay, and how many sales pay it back. Say that click and order rates are assumptions until measured.
4. If agreed: brief, contract points, ad label, personal promo code and UTM.
