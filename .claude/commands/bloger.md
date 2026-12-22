---
disable-model-invocation: true
description: "Bloger yoki Telegram kanal reklamasi: narxi arziydimi, kimni tanlash, brif, shartnoma, promo-kod (EN: /influencer)"
argument-hint: <mahsulot, bloger narxi, ko'rishlar soni, bitta sotuv foydasi>
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /bloger — bloger reklamasi

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

**$ARGUMENTS**

Agent: `influencer-planner` (`agents/influencer-planner.md`), metodika: `skills/influencer/references/influencer-playbook.md`.

1. Uchta raqam: so'ralgan narx, oxirgi 10 postning median ko'rishi, bitta sotuvdan qoladigan foyda. Yetishmaganini bitta savolda so'ra.
2. `tyrion_run calculator influencer --price <n> --views <n> --gross-profit <n> --currency UZS`
3. **Javob:** arziydimi, ko'pi bilan qancha to'lash mumkin, o'zini oqlashi uchun nechta sotuv kerak. Klik va buyurtma foizi taxmin ekanini ayt.
4. Rozi bo'lsa: brif, shartnoma bandlari, «reklama» belgisi, shaxsiy promo-kod va UTM.
