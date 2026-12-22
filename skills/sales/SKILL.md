---
name: sales
description: "Sales conversation after the lead: call scripts, objection answers, follow-up sequence, call scorecard, role-play in UZ/RU. Use for 'sotuv skripti', 'qimmat desa', 'mijoz javob bermayapti', скрипт продаж, возражения."
triggers:
- "sotuv skripti"
- "qo'ng'iroq skripti"
- "e'tirozlarga javob"
- "qimmat desa"
- "mijoz javob bermayapti"
- "follow up"
- "sotuvchini o'qitish"
- "скрипт продаж"
- "скрипт звонка"
- "работа с возражениями"
- "дожим клиента"
aliases:
- "sales-script"
- "objections"
- "follow-up"
- "call-review"
domains:
- "sales"
- "crm"
platforms:
- "phone"
- "telegram"
- "whatsapp"
attached_agents: [sales-closer]
related_skills: [funnel, lead-quality]
references:
- "skills/sales/references/sales-playbook.md"
risk_level: low
output_contract: "Structured deliverable with evidence labels, assumptions, tools actually run and an honest execution report"
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# sales

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Reklama lid keltirdi, endi uni sotuvga aylantirish kerak: nima deyish, "qimmat"ga nima javob berish, jim qolganga qachon yozish.

## Tartib

1. So'ra: nima sotiladi, narxi, lid qaysi reklamadan keldi, birinchi qo'ng'iroq necha daqiqada bo'ladi.
2. Birinchi qo'ng'iroq kech bo'lsa, avval shuni tuzat: skript kech qo'ng'iroqni qutqarmaydi.
3. Skriptni playbook bo'yicha yoz, ovoz chiqarib o'qib tekshir; tasdiqlanmagan va'da o'rniga `[TASDIQLANG: …]`.
4. Qo'ng'iroq yozuvlari bo'lsa: `tyrion_run call-insights report --input <papka|fayl> --group-by ad`.
5. Eng ko'p takrorlangan e'tirozni kreativga uzat: reklamaning o'zida yopilsa, sotuvchi ishi yengillashadi.

## Manbalar

| Fayl | Qachon |
|---|---|
| `skills/sales/references/sales-playbook.md` | Skript, e'tiroz banki, 5 xabarli follow-up, baholash jadvali, mashq |
