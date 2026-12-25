---
disable-model-invocation: true
description: Ertalabki 5 daqiqalik media-buyer triage — har ad set/ad uchun KILL/HOLD/ITERATE/SCALE, CPL sakrashi tashxisi (CPM x CTR x CVR), xavfsiz masshtab
argument-hint: <eksport yoki 1/3/7 kunlik raqamlar> [morning_triage|cpl_spike_diagnosis|fatigue_rotation|safe_scale_plan]
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /morning-triage — kunlik qaror jadvali (`daily-optimizer`)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Vazifa: **$ARGUMENTS**

## Oldindan

1. Qoidalar: `rules/00-manba.md` (raqam faqat asbobdan) + `rules/40-xavfsizlik-va-hisob.md` (> +20% yoki pauza → Spend-Guard).
2. Agent: `agents/daily-optimizer.md`; o'qi: `skills/budget/references/daily-triage-kill-scale.md`.

## Ijro

1. Raqamlar (read-only, jonli hisobga yozilmaydi):
   - **Meta MCP ulangan bo'lsa:** `ads_get_ad_entities` — `level: "ad"` (yoki `adset`), `time_increment: "1"`, `date_preset: "last_28d"`, maydonlar: `amount_spent, impressions, reach, frequency, clicks, link_click, lead, results, omni_purchase, omni_purchase_values, effective_status`. `pagination.next_cursor` bo'sh bo'lmaguncha keyingi sahifalarni ham oling.
   - `results` ni albatta so'rang: qo'ng'iroq va Direct kampaniyalarida natija shu yerda keladi.
   - Xom javobni o'zgartirmasdan (matnli o'ram, JSON yoki ro'yxat — `normalize` o'zi o'qiydi) `clients/<slug>/data/raw/<YYYY-MM-DD>-meta_mcp.json` ga saqlang (bir nechta sahifa bo'lsa — ro'yxat sifatida).
   - `tyrion_run normalize meta_mcp --input clients/<slug>/data/raw/<fayl>.json --out clients/<slug>/data/metrics.v1.json --level ad --currency <KOD> --account-id <act_id> --merge` (`--merge` tarixni saqlaydi; `pagination_incomplete: true` chiqsa — sahifalar to'liq emas, xulosa qilmang).
   - MCP yo'q bo'lsa: eksport fayl → `tyrion_run normalize generic_csv …`.
   - `tyrion_run pulse run --client <slug> --format md` (drift, charchoq, tracking, pacing) va `tyrion_run ad-export-analyzer analyze --metrics clients/<slug>/data/metrics.v1.json --target-cpa <X> --currency <KOD> --days 7 --json` (har entity uchun hukm, sabab, tasodif ehtimoli; jadval: `skills/budget/references/daily-triage-kill-scale.md`).
2. Har entity: spend vs minimal chegara (0 natijada < 2 × maqsadli CPA → HOLD, o'chirish summasi oldindan aytiladi), keyin daraxt bo'yicha qaror.
3. Hisob: `tyrion_run calculator` / `tyrion_breakdown_effect` (segment kesishdan oldin).
4. Harakat chiptalari: `tyrion_run spend-guard` draft; jonli o'zgarish faqat tasdiqdan keyin.

## Natija

`daily_triage_packet` + Self-Audit (Pass/Fail). Yo'naltirish: CTR ↓ → `creative-strategist`; CVR ↓ → `/cro-dm`; mijozga → `/client-update`.
