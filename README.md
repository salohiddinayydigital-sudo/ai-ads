# Tyrion v10.0 — a paid-ads team inside your AI assistant

<!-- tyrion:catalog agents=22 skills=22 wiki=101 playbooks=9 contexts=6 commands=51 rules=9 tools=45 -->

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10–3.13](https://img.shields.io/badge/Python-3.10%E2%80%933.13-3776AB.svg)](https://www.python.org/)
[![OS: Windows | macOS | Linux](https://img.shields.io/badge/OS-Windows%20%7C%20macOS%20%7C%20Linux-success.svg)](#install)

> 🇺🇿 **O'zbekcha:** [README.uz.md](README.uz.md) · Operator guide (Uzbek): [docs/operator-runbook.uz.md](docs/operator-runbook.uz.md) · Upgrading: [MIGRATION.md](MIGRATION.md) · What changed: [CHANGELOG.md](CHANGELOG.md)

Write what you need in plain Uzbek, Russian or English. Tyrion picks the right specialist, **calculates every number in code** instead of guessing it, answers in plain words first, and never touches a live ad account without your approval. It runs in Claude Code, Codex, Cursor and Windsurf.

```text
connect (MCP / token / CSV) → snapshot → normalize → analyze → decide → test → learn → CRM → back to Meta
```

## Install

```bash
/plugin install tyrion --marketplace salohiddinayydigital-sudo/ai-ads
```

Needs Python 3.10–3.13 (standard library only) and Node 18+. To try it without an ad account:

```bash
python3 tools/tyrion.py demo
```

## Start here

Drop your export files and a site link into the chat and type `/check` (Uzbek: `/tekshir`). You get one list of fixes ordered by money at stake, plus an HTML or PDF file you can send to a client.

| You want to | Say it in your own words, or type |
|---|---|
| Find where the money leaks | `/check` with CSV files, target CPA and a link |
| Know what to pause or scale this morning | `/morning-triage` |
| Stop paying for useless searches (Google, Yandex) | `/negatives` with the search terms report |
| See why the page gets clicks but no leads | `/landing <link>` |
| Decide whether a blogger or channel is worth the price | `/influencer` |
| Handle "too expensive", "I'll think about it" and silent leads | `/sales` |
| Get ad copy, hooks and video scripts | `/creative`, `/video-script` |
| Report to a client | `/report`, `/client-update` |

You never have to choose an agent, skill or tool yourself.

## Which files it reads

Ads Manager, Google Ads and Yandex Direct exports as they come: comma or semicolon, tab-separated, UTF-16, title rows above the header, `1 234,56` and `1,234.56` numbers, and English, Russian or Uzbek column names. If a column is missing, Tyrion says so instead of filling the gap.

Live connections, in order of preference:

1. **Official Meta Ads MCP** (OAuth) — `https://mcp.facebook.com/ads` *(checked against Meta's docs, 2026-11-19)*.
2. **Google Ads MCP** — [googleads/google-ads-mcp](https://github.com/googleads/google-ads-mcp).
3. Graph API token (`META_ACCESS_TOKEN`), then CSV/JSON export, then a screenshot.

Details: [docs/integrations.md](docs/integrations.md).

## What it will not do

- **Change a live account on its own.** A `PreToolUse` hook gates `ads_create_*`, `ads_update_entity`, `ads_activate_entity` and similar calls: they need a fresh, approved change packet with a rollback plan. `strict` mode denies, `standard` mode asks. [hooks/README.md](hooks/README.md) states the limits of this protection.
- **Present a guess as a fact.** Numbers carry a label such as `MEASURED_ACCOUNT_DATA`, `USER_PROVIDED` or `HEURISTIC_PRIOR_MODEL`.
- **Call an ad dead too early.** With zero conversions it shows how likely that is to be plain bad luck, and says "wait" when the data is thin.

## What's inside

- **22 specialist agents** — strategy, audits, creative, video, audiences, budget, tracking, data, content, compliance, research and release checks, plus the daily team: `client-onboarder`, `ad-spy-analyst`, `campaign-launcher`, `daily-optimizer`, `search-query-analyst`, `funnel-cro-doctor`, `influencer-planner`, `sales-closer`, `client-comms-lead`, `account-recovery-specialist` (white-hat only).
- **22 platform & marketing skills** — loaded only when a task needs them.
- **51 slash commands** — 12 are visible to the model; the rest are shortcuts for you in Uzbek and English.
- **45 deterministic 0-token Python CLI tools** — export analysis, search terms, landing check, budget math, experiments, reports, Spend-Guard and more ([tools/README.md](tools/README.md)).
- **Market packs** — `global us eu uk mena latam sea in uz`; the Uzbekistan pack (Telegram, amoCRM, Payme/Click, instalments) loads only when `market=uz`.

```text
ai-ads/
├── agents/      # specialist charters
├── skills/      # SKILL.md + references, read on demand
├── commands/    # slash commands
├── tools/       # calculations and the MCP server
├── hooks/       # safety gates
├── schemas/     # data and handoff contracts
├── markets/     # country packs
├── wiki/        # knowledge notes
└── tests/       # run with: python3 -m pytest -q tests
```

## License

[MIT](LICENSE). Third-party work is credited in [NOTICE](NOTICE) and [THIRD_PARTY.md](THIRD_PARTY.md).
