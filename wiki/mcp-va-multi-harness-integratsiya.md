---
name: mcp-va-multi-harness-integratsiya
description: "Tyrion v10.2 Native MCP Server (.mcp.json) va Multi-Harness Exporter (Claude Code, Cursor .mdc, Windsurf, Codex) arxitekturasi"
tags: [mcp, arxitektura, cursor, claude-code, ecc]
source: "affaan-m/ECC install-targets + pipeboard-co/meta-ads-mcp + googleads/google-ads-mcp (2026-10-18)"
source_status: unverified
updated: 2026-10-18
---

# 🔌 MCP SERVER VA MULTI-HARNESS INTEGRATSIYASI

## 1. Ichki STDIO MCP Server (`tools/tyrion-mcp-server.py`)
Tyrion v10.2 hech qanday tashqi kutubxonasiz (`stdlib` Python JSON-RPC 2.0) ishlaydigan shaxsiy **Model Context Protocol (MCP)** serveriga ega (`.mcp.json` ichida `tyrion-core` sifatida faol). U dvigatellarni AI agentlarga to'g'ridan-to'g'ri asbob sifatida ochib beradi. Asosiylari:
- `tyrion_meta_audience` — 4-qatlamli Meta Ads auditoriya va Exclusion matritsasi.
- `tyrion_breakdown_effect` — Marginal vs Average CPA tuzog'i tekshiruvi.
- `tyrion_creative_matrix` — 3x3 Andromeda kreativ matritsa va 3 tilli Hooklar.
- `tyrion_capi_utm` — Meta CAPI v26.0 SHA-256 payload, EMQ va Telegram Bot `<=64` belgi UTM.
- `tyrion_media_calculator` — Break-even CPA/ROAS va marja hisoblagichi.
- `tyrion_spend_guard` — 20% byudjet xavfsizlik darvozasi.
- `tyrion_brain_search` — 101 ta atomik qayd va 8 ta playbook bo'yicha 0-token qidiruv.

## 2. Tashqi Platforma MCP Serverlari (`.mcp.json`)
- **Meta Ads MCP (rasmiy, `https://mcp.facebook.com/ads`):** OAuth bilan ulanadi, jonli kampaniya va statistikani o'qiydi; yozish asboblari Spend-Guard darvozasidan o'tadi. Ulash tartibi: `docs/integrations.md`.
- **Google Ads MCP (`googleads/google-ads-mcp`):** Rasmiy Google Ads serveri (GAQL o'qish; `assets_*` va `labels_*` yozish asboblari ham bor, `tools_config.yaml` da o'chiriladi).

## 3. Multi-Harness Eksport (`tools/harness-export.py`)
`affaan-m/ECC` singari, Tyrion qoidalarini dublikat saqlamasdan istalgan AI muhitiga moslashtiradi:
```bash
python3 tools/harness-export.py --target cursor    # .cursor/rules/*.mdc
python3 tools/harness-export.py --target windsurf  # .windsurfrules
python3 tools/harness-export.py --target claude    # .claude/commands/*.md
```

**Bog'liq:** [[agent-os-qatlami]] · [[skill-router]] · [[token-gigiyenasi]] · [[uzluksiz-organish-instinktlar]]
