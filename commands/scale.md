---
disable-model-invocation: true
name: scale
description: "Meta, Google va Telegram kampaniyalarida Kill / Keep / Scale qarorini qabul qilish, Learning Phase himoyasi va 20% byudjet scaling"
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# `/scale` — Kill / Keep / Scale va Yuqori Byudjet Boshqaruvi

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Foydalanuvchi `/scale` deb chaqirganda:

1. **Kontekst:** `contexts/scale-mode.md`, `wiki/meta-katta-byudjet-scaling.md` va `wiki/scaling-cheklovlari.md` ga tayaning.
2. **Diagnostika va Charchoq Tekshiruvi:**
   - `tyrion_run meta-audience diagnose --cpm <X> --ctr <Y> --lp-cvr <Z> --frequency <F> --ftir <FTIR>`
   - `tyrion_run meta-audience saturation --audience-size <N> --daily-budget <B>`
   - `tyrion_run spend-guard budget --current <eski> --proposed <yangi> --max-cap <limit>`
3. **Qaror Matritsasi:**
   - **KILL (To'xtatish):** `Sarf >= 1.5x–2.0x Target CPA` va `0` konversiya, yoki 7 kunlik `ROAS < Break-even ROAS`.
   - **KEEP (Ushlab turish):** `CPA <= Target CPA`, `Frequency < 2.5`, `FTIR >= 60%`.
   - **SCALE (Kattalashtirish):**
     - **Vertikal:** Har 48–72 soatda byudjetni ko'pi bilan **+20%** oshirish (Learning Phase reset bo'lmasligi uchun).
     - **Gorizontal:** G'olib kreativning 3 ta yangi Hook variatsiyasini (`More -> Better -> New`) yangi auditoriya qatlamiga (Broad / 1% Value LAL) klonlash.
