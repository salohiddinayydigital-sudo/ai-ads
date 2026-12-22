---
disable-model-invocation: true
name: eksport
description: "Meta Ads, Google Ads yoki Telegram Ads CSV/JSON eksport fayllarini 0 tokenda tahlil qilish, Kill/Keep/Scale va Meta 'Breakdown Effect' tuzog'ini aniqlash"
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# `/eksport` — Ad Manager CSV/JSON Eksport va Breakdown Effect Tahlilchisi

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Foydalanuvchi `/eksport [fayl_yoli]` deb chaqirganda:

1. **Eksport Tahlili (`0 token`):**
   ```bash
   tyrion_run ad-export-analyzer analyze --file "<csv_yoki_json_fayl>" --target-cpa <target_cpa> --breakeven-roas <breakeven_roas>
   ```
2. **Meta "Breakdown Effect" Tekshiruvi:**
   Agar foydalanuvchi qaysidir placement (masalan, `Instagram Reels` vs `Facebook Feed`) yoki yosh segmentini "o'rtacha CPA qimmat ekan" deb o'chirmoqchi bo'lsa, darhol tekshiring:
   ```bash
   tyrion_run ad-export-analyzer breakdown-effect --seg-a-name "<Placement_A>" --seg-a-spend <Spend_A> --seg-a-conv <Conv_A> --seg-b-name "<Placement_B>" --seg-b-spend <Spend_B> --seg-b-conv <Conv_B>
   ```
3. **Natija:** birinchi gap — qancha pul behuda ketdi va nimani birinchi o'chirish kerak. Keyin `O'chirish / Kutish / Ko'paytirish / Tegmaslik` jadvali. Har hukm yonida "tasodif bo'lish ehtimoli"ni ayting; asbob ogohlantirishlarini (maqsad yo'q, davr qisqa, konversiya turlari aralash) yashirmang.
4. Bir nechta fayl yoki sayt havolasi bo'lsa — `/tekshir`. Qidiruv so'rovlari hisoboti bo'lsa — `/minus`.
