---
description: Boshlash — demo yoki yangi mijoz uchun 5 savolli wizard, birinchi tezkor natija va HTML hisobot
argument-hint: [demo | <mijoz>]
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /start — Tyrion 8 bilan boshlash

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Vazifa: **$ARGUMENTS**

## `demo` bo'lsa (savolsiz, jonli hisobsiz)

`tyrion_run tyrion demo` — sintetik `examples/demo-brand` → `client-workspace init` → baseline → `pulse` → **HTML hisobot** (`output/demo/demo-brand-report.html`). Natijani foydalanuvchiga 5 qatorda tushuntir (topilgan 3 ogohlantirish: CPA drift, tracking uzilishi, charchoq) va `/connect` ni taklif qil.

## Yangi mijoz bo'lsa — ketma-ketlik (qadamni o'tkazib yuborma)

1. **Muhitni aniqla.** Qaysi harness (Claude Code / Codex / Cursor / Windsurf) va qaysi konnektorlar bor: sessiyadagi asboblar NOMI bo'yicha (`ads_get_ad_accounts` — rasmiy Meta Ads MCP; Google Ads MCP; yo'q bo'lsa CSV/screenshot). Batafsil: `skills/connect/SKILL.md`.
2. **Ko'pi bilan 5 ta savol** (95% qonun: javobsiz taxmin qilma; allaqachon ma'lum bo'lganini so'rama):
   1. Biznes nima va qaysi bozor/til (UZ/RU/EN)?
   2. Offer va narx (o'rtacha chek)?
   3. Marja yoki maqsadli CPA?
   4. Oylik/kunlik byudjet?
   5. Asosiy kanal (Meta, Telegram, Google, TikTok…)?
3. **Mijoz ish maydoni:** `tyrion_run client-workspace init --client <slug> --market <uz|…> --lang <uz|ru|en> --budget <…> --target-cpa <…> --aov <…> --margin-pct <…> --event <lead|purchase|call|messaging> --scaffold`.
4. **Birinchi tezkor natija** (bittasini tanla): CSV eksport → `tyrion_run normalize generic_csv --input <fayl> --out clients/<slug>/data/metrics.v1.json` va `tyrion_run ad-export-analyzer analyze --metrics …`; screenshot → qo'lda o'qib `UNVERIFIED` yorlig'i bilan audit; MCP → `connect` skilli (snapshot → normalize → tahlil); hech narsa yo'q → demo.
5. **HTML hisobot:** `tyrion_run report-html --client <slug> --root clients --lang <uz|ru|en> --out output/<slug>-report.html`.

Oxirida: client state yangilangan (`client-workspace.py state get`), keyingi qadamlar egasi va metrikasi bilan, hisobga yozish faqat Spend-Guard change packet orqali.
