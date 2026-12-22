---
disable-model-invocation: true
description: Klikdan keyingi konversiya — Instagram Direct / Telegram DM skripti (UZ/RU), Lead Form sifat filtri, mobil landing CRO va "lid bor, sotuv yo'q" diagnostikasi
argument-hint: <offer, narx, reklama hook'i, muammo> [direct_dm_script|lead_form_optimizer|landing_cro_audit|sales_leak_diagnosis]
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /cro-dm — Direct, Lead Form va landing (`funnel-cro-doctor`)

Vazifa: **$ARGUMENTS**

## Oldindan

1. Qoidalar: `rules/10-til-va-uslub.md` + `rules/30-ozbekiston-konteksti.md` + `rules/00-manba.md` (to'qilgan sharh yo'q).
2. Agent: `agents/funnel-cro-doctor.md`; o'qi: `skills/funnel/references/direct-dm-and-leadform-cro.md`.

## Ijro

1. Message match: reklama va'dasi ↔ DM birinchi javobi / landing 1-ekrani.
2. Rejim bo'yicha: 3–5 bosqichli DM skripti, Lead Form (Higher Intent + 2–3 filtr-savol), landing bloklari yoki SLA ↔ CRM uzilishi.
3. Tavsiyalar ICE bo'yicha tartiblanadi; tracking muammosi → `tracking-specialist`.

## Natija

`cro_fix_packet` + Self-Audit (>= 85/100). Keyingi qadam: `creative-strategist` (va'da moslashuvi), `/client-update`.
