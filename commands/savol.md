---
disable-model-invocation: true
description: Bilim grafidan tez javob — eng arzon bilim yo'li (butun vaultni o'qimasdan)
argument-hint: <savol>
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /savol — grafdan javob

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Foydalanuvchi savoli: **$ARGUMENTS**

## Qadamlar

0. Savol bilim emas, **ish** bo'lsa (strategiya, tahlil, skript, audit...) — `tyrion` skilli bilan davom eting: `tyrion_run skill-search route "$ARGUMENTS" --context-mode manifest --json`, so'ng skilldagi protokol (o'qi → bajar → tekshir → sintez). Quyidagi graf yo'li faqat sof bilim savollari uchun.
1. Qidiruvdan boshla (0 token, arzon yo'l — [[20-token-gigiyena]]):
   ```bash
   tyrion_run brain-search search "$ARGUMENTS" --top 5
   ```
2. Qidiruv mos qayd topmasa: `INDEX.md` dan mos qatorni topib, **faqat o'sha qayd(lar)ni** o'qi.
3. Javobni ber: o'zbekcha, zich, har fakt yonida manba ([[00-manba]]).
4. Manba topilmasa — "ma'lumot yo'q" deb ayt, to'qima.

## Cheklovlar

- Butun `wiki/` ni yoppasiga o'qima.
- Qidiruv natijasini xom fakt deb hisoblama — asl qaydga havola bo'lsa ko'rsat.
- Javob yangi bilim bersa: `wiki/` ga qayd yozishni **taklif qil** (o'zing boshlamay).
