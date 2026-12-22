---
name: budget
description: "Budget math: break-even CPA/ROAS, MER, pacing, allocation, 20% scaling rule, kill/keep/scale. Use for 'byudjet', 'break-even', 'roas', 'scale', 'qancha sarflay', бюджет, масштабирование."
triggers:
- "unit ekonomika"
- "unit economics"
- "break-even roas"
- "target cpa"
- "romi"
- "cac"
- "ltv"
- "marja hisobi"
- "юнит экономика"
- "окупаемость"
- "ҳисоб-китоб"
- "byudjet"
- "budget"
- "byudjet taqsimoti"
- "spend allocation"
- "pacing"
- "scaling budget"
- "бюджет"
- "распределение бюджета"
- "бюджет режаси"
aliases:
- "media-math"
- "breakeven"
- "roas-calc"
- "unit-economics"
- "ads-math"
- "budget-plan"
- "spend-allocation"
- "media-budget"
- "ads-budget"
domains:
- "budget"
- "finance"
- "analytics"
- "strategy"
platforms:
- "multi-platform"
attached_agents: [budget-analyst, strategist]
related_skills: []
references:
- "skills/budget/references/ads-budget.md"
- "skills/budget/references/ads-math.md"
risk_level: high
output_contract: "Structured deliverable with evidence labels, assumptions, tools actually run and an honest execution report"
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# budget

Budget math: break-even CPA/ROAS, MER, pacing, allocation, 20% scaling rule, kill/keep/scale. Use for 'byudjet', 'break-even', 'roas', 'scale', 'qancha sarflay', бюджет, масштабирование.

## Qoidalar
Matematika `tools/calculator.py` orqali; byudjet > +20% o'zgarish — Spend-Guard.

## Manbalar (v7.1 dan ko'chirilgan to'liq matnlar)

Kerakli faylni `Read` bilan och; hammasini yoppasiga o'qima.

| Eski skill | Fayl | Qachon |
|---|---|---|
| `ads-math` | `skills/budget/references/ads-math.md` | Calculate and model paid-media CPA, CPL, CPC, CPM, ROAS, MER, break-even targets, contribution margin, LTV:CAC, impression-share opportunity, budgets,… |
| `ads-budget` | `skills/budget/references/ads-budget.md` | Plan and review paid-media budgets, bidding, pacing, marginal return, forecasts, CPA, ROAS, MER, LTV:CAC, constraints, and allocation across supported… |

Eski nomlar `manifests/migration-v8.json` da; router ularni alias sifatida taniydi.
