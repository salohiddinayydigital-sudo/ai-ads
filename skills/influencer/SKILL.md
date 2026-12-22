---
name: influencer
description: "Blogger and Telegram-channel advertising: selection, authenticity check, fair price, brief, contract points, ad label, promo-code measurement. Use for 'bloger reklama', 'bloger narxi', 'kanaldan reklama', реклама у блогера, посев."
triggers:
- "bloger reklama"
- "bloger narxi"
- "bloger tanlash"
- "influencer marketing"
- "telegram kanalda reklama"
- "kanaldan reklama olish"
- "partnership ads"
- "реклама у блогера"
- "реклама у блогеров"
- "посев в телеграм каналах"
- "инфлюенсер"
aliases:
- "blogger-ads"
- "creator-ads"
- "telegram-seeding"
domains:
- "influencer"
- "partnership"
platforms:
- "instagram"
- "telegram"
- "youtube"
- "tiktok"
attached_agents: [influencer-planner]
related_skills: [creative, budget]
references:
- "skills/influencer/references/influencer-playbook.md"
risk_level: medium
output_contract: "Structured deliverable with evidence labels, assumptions, tools actually run and an honest execution report"
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# influencer

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Bloger yoki Telegram kanaldagi reklama arziydimi, kimni tanlash va natijani qanday o'lchashga javob beradi.

## Tartib

1. Uchta raqamni so'ra: so'ralgan narx, oxirgi 10 ta postning median ko'rishi, bitta sotuvdan qoladigan foyda.
2. `tyrion_run calculator influencer --price <n> --views <n> --gross-profit <n> --currency UZS` — ko'pi bilan qancha to'lash mumkinligi chiqadi. Klik va buyurtma foizi o'z tarixingizdan berilsa (`--click-pct`, `--order-pct`), hisob aniqlashadi.
3. Haqiqiylik va auditoriya mosligini playbook bo'yicha tekshir; dalilsiz "toza" deb yozma.
4. Brif, shartnoma bandlari, «reklama» belgisi, har blogerga alohida promo-kod va UTM.

## Manbalar

| Fayl | Qachon |
|---|---|
| `skills/influencer/references/influencer-playbook.md` | Tanlash, nakrutka belgilari, brif, shartnoma, qonun, o'lchov |
