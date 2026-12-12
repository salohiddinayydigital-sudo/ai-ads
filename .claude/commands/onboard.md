---
disable-model-invocation: true
description: Yangi mijozni qabul qilish — 8 parametrli target brif, Go/Fix-First/No-Go filtri, BM/Pixel/IG/TG ruxsatlar cheklisti va kickoff taklifi
argument-hint: <mijoz xabari yoki transkript> [intake_brief|readiness_filter|access_checklist|kickoff_proposal]
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /onboard — yangi mijozni qabul qilish (`client-onboarder`)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Vazifa: **$ARGUMENTS**

## Oldindan

1. Qoidalar: `rules/00-manba.md` + `rules/40-xavfsizlik-va-hisob.md` (parol/SMS kod hech qachon so'ralmaydi) + `rules/60-loyiha-papkasi.md`.
2. Agent: `agents/client-onboarder.md` — rejimni tanla (noaniq bo'lsa `intake_brief`).
3. O'qi: `skills/strategy/references/client-onboarding-framework.md`.

## Ijro

1. 8 biznes parametrini ajrat; yetishmaganlarini mijozga oddiy savollar sifatida yoz.
2. Break-even CPA: `tyrion_run calculator breakeven ...` (yoki `tyrion_media_calculator`).
3. Tayyorlik hukmi (Go / Fix-First / No-Go) + ruxsatlar cheklisti (`granted/pending/missing`).
4. Mijoz papkasi kerak bo'lsa: `tyrion_run client-workspace`.

## Natija

`client_onboarding_packet` (`schemas/agent-handoff.schema.json`) + Self-Audit (>= 85/100). Keyingi qadam: `strategist`, `tracking-specialist`, `/ad-spy`.
