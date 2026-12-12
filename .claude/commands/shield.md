---
disable-model-invocation: true
description: TyrionShield xavfsizlik skaneri — sirlar (.env/tokenlar), hooklar, MCP, barcha agent va skill himoyasini tekshirish
argument-hint: [scan | --json]
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /shield — TyrionShield Xavfsizlik Auditi

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Vazifa: **$ARGUMENTS**

## Ishga tushirish

```powershell
tyrion_run tyrion-shield scan
```

## Tekshiriladigan 5 qatlam

1. **Secrets & `.env` Exposure:** Butun ombor va `claude-ads-main/` ichida API kalitlar (`EAA...`, `sk-...`, Telegram bot tokenlari va `.env` fayllari) sizib chiqmaganini tekshiradi.
2. **Hooks & MCP Safety:** `hooks.json`, `.claude/settings.json` va `.mcp.json` fayllarida xavfli tarmoq chaqiruvlari yoki qotirilgan lokal yo'llar yo'qligini tekshiradi.
3. **Agent Charter Defense:** Barcha 19 kanonik agentda [[70-charter-baseline]] (Prompt Defense Baseline, `untrusted data` qalqoni va `skills:` ulanishi) mavjudligini tekshiradi.
4. **Skill Surface Safety (59):** Barcha skilllarda YAML frontmatter to'g'riligi va ikki tomonlama agent ulanishini tekshiradi.
5. **Spend-Guard & Mutation Gates:** [[40-xavfsizlik-va-hisob]] va `tools/spend-guard.py` 6 ta darvozasi faolligini tasdiqlaydi.
