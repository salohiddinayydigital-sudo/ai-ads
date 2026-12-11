# MCP → snapshot → kod

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

KPI hech qachon "xayolda" hisoblanmaydi. Tartib:

1. **O'qish.** MCP o'qish asbobi chaqiriladi (jonli hisobga yozmaydi).
2. **Snapshot.** Xom javob `clients/<slug>/data/raw/<YYYY-MM-DD>-<source>.json` ga saqlanadi (masalan `2026-11-19-meta_mcp.json`). PII va tokenlar saqlanmaydi.
3. **Normalizatsiya.** `tyrion_run normalize meta_mcp --input clients/<slug>/data/raw/<fayl>.json --out clients/<slug>/data/metrics.v1.json --account-id <id> --currency <KOD>`. Xato bo'lsa exit 2 va tushunilmagan ustunlar ro'yxati qaytadi; to'qib to'ldirilmaydi. Tekshirish: `tyrion_run normalize validate <fayl>`.
4. **Tahlil.** `tyrion_run pulse run --client <slug>`, `ad-export-analyzer.py`, `calculator.py`, `creative-analytics.py`.
5. **Holat.** Natija `client-workspace.py state set` / `decision add` bilan yoziladi.

Yozish (o'zgartirish) alohida yo'l: change packet → foydalanuvchi tasdig'i → hook → asbob (`skills/connect/references/meta-ads-mcp.md`).
