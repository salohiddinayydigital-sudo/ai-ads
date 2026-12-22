---
description: Platforma auditi — conductor + worker'lar bilan (Meta, Google, TikTok, ...)
argument-hint: <platforma> <mijoz>
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /audit — platforma auditi

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Vazifa: **$ARGUMENTS** (platforma + mijoz)

## Oldindan (majburiy)

1. Qoida yukla: `rules/00-manba.md` + `rules/40-xavfsizlik-va-hisob.md` (+ mijoz bo'lsa `rules/30-ozbekiston-konteksti.md`).
2. Kontekst: `MEMORY.md` (operator xotirasi) + `journal/<mijoz>.md` (mijoz holati).
3. Ma'lumot bor/yo'q ro'yxatini tuz — yetishmaganini **so'ra**, taxmin qilma.

## E'lon (fan-out oldidan)

```
Maqsad: <X> · Jamoa: <N bot: nomlari>
```

## Ijro

| Qadam | Kim | Nima |
|-------|-----|------|
| 1 | conductor (shu sessiya) | kontrakt, dalil yig'ish, savol berish; eksport bo'lsa avval `tyrion_run quick-audit --files … --target-cpa …` |
| 2 | `platform-auditor` worker (platforma delegatsiya paketida) | platforma bo'yicha dalilga asoslangan findings |
| 3 | `tracking-specialist` / `budget-analyst` | kerak bo'lsa: o'lchov va matematika (2-qadam bilan **parallel**) |
| 4 | conductor | yig'ish, ziddiyatlarni ajratish, tavsiya |
| 5 | `release-verifier` | topshirish oldidan nazorat |

### Dispatch (haqiqiy ijro)

- 2–3-qadamdagi mustaqil worker'larni **bitta xabarda** `Agent` asbobi bilan parallel ishga tushir: `subagent_type: platform-auditor` — plagin sifatida o'rnatilgan bo'lsa `tyrion:platform-auditor`; avval ro'yxatda qaysi biri borligini ko'r, ikkalasini ham sinab ko'r. Platforma (`meta`, `google`, `tiktok`, ...) delegatsiya paketidagi `platform` maydoniga yoziladi (+ kerak bo'lsa `tracking-specialist`, `budget-analyst`; ular ham plaginda `tyrion:` prefiksi bilan bo'lishi mumkin). Har biriga: mijoz, oyna, valyuta, maqsad va dalil fayllari yo'li. Hisob o'zgartirish ruxsati berilmaydi.
- Worker natijasini charter `output_contract` ga solishtir (`status`, `missing_inputs`, `execution_evidence`). `needs_input` bo'lsa so'rovni foydalanuvchiga ko'tar; `blocked_mutation_approval` bo'lsa tasdiqsiz davom etma.
- Agent turi topilmasa yoki muhitda sub-agent yo'q bo'lsa (Codex/Cursor/CLI yoki yangi `.claude/agents/` hali yuklanmagan): worker ishlarini o'zing ketma-ket bajar va natijada **`execution_mode: single_conductor_fallback`** deb ochiq yoz; sub-agent ishga tushganday ko'rsatma. Muvaffaqiyatli dispatchda: `execution_mode: native_subagent_dispatch`.

## Natija

- Fayl: `outputs/<mijoz>/<sana>-<platforma>-audit.md`
- Har topilma: `control_id` · dalil · severity · confidence · teskari qadam
- Checklist: ROAS · Pixel/CAPI · UTM · Policy ([[50-topshirish-dod]])
- Hisob o'zgarishi kerak bo'lsa — **draft + tasdiq**, o'zing o'zgartirmaysan.

Oxirida: `journal/<mijoz>.md` ga qaror va sababi, `LOG.md` ga 1 qator.
