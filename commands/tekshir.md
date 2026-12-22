---
disable-model-invocation: true
description: "Hisobni bitta buyruqda tekshirish: eksport fayllar va sayt havolasidan puli bo'yicha tartiblangan ishlar ro'yxati, HTML va PDF (EN: /check)"
argument-hint: <eksport fayllar> [maqsadli CPA] [sayt havolasi]
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /tekshir — hammasini bir yo'la tekshirish

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

**$ARGUMENTS**

1. **Nima bor:** xabardagi fayllar, maqsadli CPA, sayt havolasi va reklama matnini ol. Fayl ham, havola ham bo'lmasa, bitta savol ber: "Ads Manager'dan CSV tashlaysizmi yoki sayt havolasini berasizmi?"
2. **Ishga tushir:** `tyrion_run quick-audit --files <fayllar> --target-cpa <n> --url <havola> --ad-text "<matn>" --lang uz|ru|en --html <mijoz>/tekshiruv.html`. Hisoblar turli valyutada bo'lsa: `--target-cpa USD=7,UZS=90000`. Berilmagan parametrni tashlab ket, o'ylab topma. PDF so'ralsa `--pdf` qo'sh.
3. **Javob:** birinchi gap — qancha pul behuda ketyapti; keyin eng muhim 3 ta ish va har birining sababi; oxirida nimani bilolmaganing. To'liq ro'yxat faylda.
4. **Davomi:** foydalanuvchi bittasini tanlasa, tegishli mutaxassisga o't: qidiruv — `agents/search-query-analyst.md`, sahifa — `agents/funnel-cro-doctor.md`, byudjet — `agents/budget-analyst.md`, kreativ — `agents/creative-strategist.md`.

Hisobga hech narsa yozilmaydi; pauza yoki byudjet o'zgarishi Spend-Guard va tasdiq bilan.
