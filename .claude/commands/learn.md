---
disable-model-invocation: true
description: Uzluksiz o'rganish — sessiya yoki kampaniyadan tasdiqlangan instinkt (qoida/saboq) ajratib olish va xotiraga muhrlash
argument-hint: [list | add | promote <id>]
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /learn — Uzluksiz O'rganish va Instinktlar (ECC Continuous Learning)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Vazifa: **$ARGUMENTS**

## Nima qiladi

Kampaniya auditi, A/B sinov, kreativ sprint yoki texnik nosozlikdan olingan tasdiqlangan saboqni **atomik instinkt** sifatida `manifests/instincts.json` reestriga yozadi va ishonch balli ($\ge 4/5$) yetganda `MEMORY.md` §6 yoki `wiki/` ga ko'taradi ([[uzluksiz-organish-instinktlar]]).

## Buyruqlar

```powershell
# Mavjud instinktlarni ko'rish
tyrion_run instincts list

# Yangi instinkt qo'shish (confidence 1..5)
tyrion_run instincts add --id <slug> --domain <meta|google|telegram|kreativ|tracking|tizim> --trigger "<qachon>" --action "<nima qilinadi>" --evidence "<manba>" --confidence 4

# Yuqori ishonchli (>=4) instinktni memory.md §6 ga ko'tarish
tyrion_run instincts promote <id>
```

## Qoidalar

1. **Manbasiz instinkt yozilmaydi** — har bir instinktda `evidence` (akkaunt eksporti, test natijasi yoki wiki qayd) bo'lishi shart ([[00-manba]]).
2. **Tasodifiy tebranish qoida emas** — kamida statistik ahamiyatli namuna bo'lgandagina `confidence >= 4` beriladi.
