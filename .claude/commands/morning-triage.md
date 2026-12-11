---
disable-model-invocation: true
description: Ertalabki 5 daqiqalik media-buyer triage — har ad set/ad uchun KILL/HOLD/ITERATE/SCALE, CPL sakrashi tashxisi (CPM x CTR x CVR), xavfsiz masshtab
argument-hint: <eksport yoki 1/3/7 kunlik raqamlar> [morning_triage|cpl_spike_diagnosis|fatigue_rotation|safe_scale_plan]
---

# /morning-triage — kunlik qaror jadvali (`daily-optimizer`)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Vazifa: **$ARGUMENTS**

## Oldindan

1. Qoidalar: `rules/00-manba.md` (raqam faqat asbobdan) + `rules/40-xavfsizlik-va-hisob.md` (> +20% yoki pauza → Spend-Guard).
2. Agent: `agents/daily-optimizer.md`; o'qi: `skills/budget/references/daily-triage-kill-scale.md`.

## Ijro

1. Raqamlar: `tyrion_run normalize` → `tyrion_run pulse` (yoki MCP snapshot).
2. Har entity: spend vs minimal chegara (< 1.5 × maqsadli CPA → HOLD), keyin daraxt bo'yicha qaror.
3. Hisob: `tyrion_run calculator` / `tyrion_breakdown_effect` (segment kesishdan oldin).
4. Harakat chiptalari: `tyrion_run spend-guard` draft; jonli o'zgarish faqat tasdiqdan keyin.

## Natija

`daily_triage_packet` + Self-Audit (Pass/Fail). Yo'naltirish: CTR ↓ → `creative-strategist`; CVR ↓ → `/cro-dm`; mijozga → `/client-update`.
