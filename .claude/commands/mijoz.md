---
disable-model-invocation: true
name: mijoz
description: "Yangi mijoz loyihasi uchun 1 buyruqda tayyor BRIEF, 4-qatlamli Meta Auditoriya xaritasi, 3x3 Kreativ Matritsa va Tracking cheklistini ochish"
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# `/mijoz` — Mijoz Ish Maydoni (Client Workspace Scaffolder)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Foydalanuvchi `/mijoz [nomi]` deb chaqirganda:

1. **Avtomatik Scaffold (`0 token`):**
   ```bash
   tyrion_run client-workspace new --client "<nom>" --niche <nisha> --budget <oylik> --aov <ortacha_chek> --currency <USD|UZS> --margin-pct <marja_foizi> --geo "<hudud>"
   ```
   Mijoz aytmagan raqamni o'zingiz qo'ymang, bayrog'ini tashlab keting: briefda "noma'lum" bo'lib turadi va javobdagi `missing` ro'yxatini mijozdan so'raysiz.
2. **Yaratiladigan Artefaktlar (`clients/<slug>/`):**
   - `BRIEF.md` — Break-even ROAS, Target CPA va 70/20/10 byudjet taqsimoti.
   - `AUDIENCE-MAP.md` — `meta-audience.py` tomonidan hisoblangan 4-qatlamli `TOF/MOF/BOF` + `Exclusions` + `Solventnost` xaritasi.
   - `CREATIVE-MATRIX.md` — `creative-matrix.py` tomonidan tuzilgan 3x3 Andromeda 2 kreativ sinov matritsasi.
   - `TRACKING-CHECKLIST.md` — Pixel + CAPI + `event_id` + Telegram Bot + AmoCRM tekshiruv ro'yxati.
   - `journal.md` — Kampaniya qarorlari jurnali.
