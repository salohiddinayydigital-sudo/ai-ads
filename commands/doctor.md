---
disable-model-invocation: true
name: doctor
description: "Tyrion v10.2 tizimining ko'p qatlamli sog'liq, katalog, MCP, xavfsizlik va unit-test diagnostikasi"
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# `/doctor` — Tizim Sog'lig'i Diagnostikasi

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

```bash
tyrion_run doctor              # To'liq hisobot (unit-testlar va eval bilan)
tyrion_run doctor --quick      # Tezkor tekshiruv (1 soniyada)
tyrion_run tyrion-shield scan  # 5-qavatli TyrionShield xavfsizlik skaneri
```

`doctor.py` quyidagi qatlamlarni tekshiradi: majburiy fayllar, bilim qatlami (`vault-audit`), YAML frontmatter, katalog (`catalog.json`), buyruq nusxalari, hujjatlardagi sonlar, skill reyestri (skill ↔ agent), `/learn` instinktlari, TyrionShield (`5/5`), `MEMORY.md` (`<=90` qator), MCP Server & Eval qatlami, bilim grafi (`graph.json`), sirlar (`0` sizish), Git tozaligi va unit-testlar.
