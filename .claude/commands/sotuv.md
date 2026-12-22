---
disable-model-invocation: true
description: "Sotuv skripti, 'qimmat' va 'o'ylab ko'raman'ga javob, jim qolgan lidga xabarlar, qo'ng'iroqni baholash, sotuvchi mashqi (EN: /sales)"
argument-hint: <mahsulot, narx, muammo> [skript|e'tiroz|qayta aloqa|baholash|mashq]
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /sotuv — lidni sotuvga aylantirish

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

**$ARGUMENTS**

Agent: `sales-closer` (`agents/sales-closer.md`), metodika: `skills/sales/references/sales-playbook.md`.

1. Kerak: nima sotiladi, narxi, lid qaysi reklamadan keladi, birinchi qo'ng'iroq necha daqiqada bo'ladi.
2. So'ralganiga qarab: 6 qadamli skript, e'tiroz banki, 5 xabarli qayta aloqa, qo'ng'iroq bahosi yoki mashq (agent mijoz bo'lib gapiradi).
3. Yozuvlar bo'lsa: `tyrion_run call-insights report --input <papka|fayl> --group-by ad`.
4. Tasdiqlanmagan chegirma, kafolat, muddat o'rniga `[TASDIQLANG: …]`. Direct yozishmasi kerak bo'lsa — `/cro-dm`.
