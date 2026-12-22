---
name: search
description: "Google and Yandex search ads: search-term waste, negative keywords export, impression share, Shopping products, Performance Max channels. Use for 'minus so'zlar', 'search terms', 'qidiruv so'rovlari', минус-слова, поисковые запросы."
triggers:
- "minus so'zlar"
- "minus so'z"
- "search terms"
- "negative keywords"
- "qidiruv so'rovlari"
- "kalit so'z tanlash"
- "impression share"
- "google shopping"
- "merchant center"
- "минус-слова"
- "минус слова"
- "поисковые запросы"
- "доля показов"
aliases:
- "search-terms"
- "negatives"
- "keywords"
- "ppc-search"
domains:
- "search"
- "ppc"
platforms:
- "google"
- "yandex"
- "microsoft"
attached_agents: [search-query-analyst]
related_skills: [audit, budget]
references:
- "skills/search/references/search-playbook.md"
- "skills/search/references/shopping-and-pmax.md"
risk_level: medium
output_contract: "Structured deliverable with evidence labels, assumptions, tools actually run and an honest execution report"
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# search

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Qidiruv reklamasida pul qayerga ketayotganini topadi va tayyor minus so'zlar faylini beradi.

## Tartib

1. Hisobot so'ra: Google Ads → Insights and reports → Search terms → Download (CSV). Yandex: Мастер отчетов, "Поисковый запрос" kesimi.
2. `tyrion_run search-ads terms --file <csv> --target-cpa <n> --brand "<brend>" --lang uz|ru|en`
3. Minus fayl: `tyrion_run search-ads negatives --file <csv> --keywords <faol so'zlar> --format google|yandex --out <fayl>`. Kalit so'zlar ro'yxatisiz asbob ataylab rad etadi.
4. Byudjet savoli: `tyrion_run search-ads share --file <kampaniyalar.csv> --target-cpa <n>`
5. Tovar/PMax: `tyrion_run search-ads shopping|pmax --file <csv>`

Natijada isbotlangan (`block`), kuzatiladigan (`review`) va ma'nosi mos kelmaydigan (`intent`) so'zlar alohida turadi. Yuklash qo'lda, tasdiqdan keyin.

## Manbalar

| Fayl | Qachon |
|---|---|
| `skills/search/references/search-playbook.md` | So'rov, minus, moslik turi, ko'rsatish ulushi, yangi kampaniya |
| `skills/search/references/shopping-and-pmax.md` | Tovar feed'i, zarar keltiruvchi tovar, PMax kanallari |
