---
disable-model-invocation: true
description: "Google/Yandex qidiruvda behuda ketgan pul va tayyor minus so'zlar fayli (EN: /negatives)"
argument-hint: <so'rovlar hisoboti CSV> [maqsadli CPA] [brend]
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /minus — minus so'zlar

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

**$ARGUMENTS**

Agent: `search-query-analyst` (`agents/search-query-analyst.md`), metodika: `skills/search/references/search-playbook.md`.

1. **Kerak:** so'rovlar hisoboti (Google Ads → Insights and reports → Search terms → CSV; Yandex → Мастер отчетов), maqsadli CPA, brend nomi, faol kalit so'zlar ro'yxati.
2. `tyrion_run search-ads terms --file <csv> --target-cpa <n> --brand "<brend>"`
3. Fayl: `tyrion_run search-ads negatives --file <csv> --keywords <so'zlar> --brand "<brend>" --format google|yandex --out <fayl>`. Kalit so'zlar ro'yxati bo'lmasa so'ra: usiz yaxshi so'z bloklanib qolishi mumkin.
4. **Javob:** qancha pul behuda ketgan, qaysi so'zlar isbotlangan, qaysilarini o'zi ko'rib chiqsin. Faylni Editor'ga yuklash foydalanuvchida.
