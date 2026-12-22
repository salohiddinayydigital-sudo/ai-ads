---
disable-model-invocation: true
description: "Search-term waste and an import-ready negative keyword file for Google Ads Editor or Yandex (UZ: /minus)"
argument-hint: <search terms CSV> [target CPA] [brand]
alias_of: minus
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /negatives — negative keywords

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

**$ARGUMENTS**

Agent: `search-query-analyst` (`agents/search-query-analyst.md`), method: `skills/search/references/search-playbook.md`.

1. **Needed:** search terms report (Google Ads → Insights and reports → Search terms → CSV), target CPA, brand name, list of active keywords.
2. `tyrion_run search-ads terms --file <csv> --target-cpa <n> --brand "<brand>" --lang en`
3. `tyrion_run search-ads negatives --file <csv> --keywords <list> --brand "<brand>" --format google|yandex --out <file>`. Without the keyword list the tool refuses on purpose: a good query could be blocked.
4. **Answer:** money wasted, proven negatives, and the ones a person should review. The user uploads the file.
