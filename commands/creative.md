---
name: creative
description: "3x3 Creative Testing Matrix, Andromeda PDA diversity plan, 9:16 video ad scripts, multilingual 3-second hooks, BNPL price anchors & fatigue diagnostics (Aliases: /ad-creative, /kreativ)"
alias_of: kreativ
argument-hint: "<product/offer> [--niche ecom|edu|real-estate|medical|b2b|beauty|auto|local] [--price 100] [--market global|uz|eu|us]"
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# `/creative` (Aliases: `/ad-creative`, `/kreativ`) — Creative Strategy, Video Scripts & Hook Studio

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Task: **$ARGUMENTS**

## Execution Workflow (Never Stop at `--help`!)

1. Detect user language and active market pack (`markets/<market>/pack.json`, default `global`).
2. Execute the deterministic creative, video-script, and hook engines:
   ```bash
   tyrion_run creative-matrix pda-matrix --niche <niche> --product "<product>" --price <price> --market <market> --currency <ISO>
   tyrion_run creative-matrix video-script --niche <niche> --product "<product>" --format ugc_reaction_demo --language <lang>
   tyrion_run creative-matrix hooks --niche <niche> --offer "<product>" --languages <lang>
   ```
3. Synthesize the 3x3 Angle x Format matrix, Andromeda PDA diversity plan, time-coded 9:16 video script, character-validated copy, and falsifiable test hypotheses in the user's language.
