#!/usr/bin/env python3
"""Tyrion Native MCP Server (JSON-RPC 2.0 over STDIO, Production-Hardened).

Guards against oversized payloads (>1 MB), malformed JSON (-32700), unknown methods (-32601),
invalid/NaN parameters (-32602), and subprocess hangs (15s timeout).
Includes:
  - `tyrion_meta_detailed_targeting` (6-status Detailed Targeting Accuracy Engine with official API provenance)
  - `tyrion_meta_live_insights` (paginated Meta Ads Graph API v26.0 account telemetry & conversion separation)
"""

from __future__ import annotations

import argparse
import difflib
import importlib
import inspect
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

TOOLS = Path(__file__).resolve().parent
VAULT = TOOLS.parent
sys.path.insert(0, str(TOOLS))

import tyrion_core as tcore  # noqa: E402

SERVER_VERSION = (VAULT / "VERSION").read_text(encoding="utf-8").strip() if (VAULT / "VERSION").is_file() else "0.0.0"

# Operator CLI tools that `tyrion_run` may start. Maintainer tools (catalog, skill-eval, install-hooks,
# harness-export, brain-graph, vault-audit, token-budget) stay on the command line on purpose.
RUNNABLE_TOOLS = (
    "ad-export-analyzer", "adlib-mine", "brain-search", "calculator", "call-insights", "capi-utm-builder",
    "client-workspace", "creative-analytics", "creative-matrix", "crm-bridge", "doctor", "experiments",
    "instincts", "landing-audit", "meta-audience", "meta-insights-sync", "meta-targeting-engine", "normalize", "pulse",
    "quick-audit", "report-html", "search-ads", "skill-search", "spend-guard", "tyrion", "tyrion-shield", "tyrion_workflows", "video-run",
)
# Runs that would send data out or rewrite the plugin itself: refused here, the operator runs them by hand.
RUN_BLOCKED_FLAGS = {"crm-bridge": frozenset({"--confirm"})}
RUN_BLOCKED_SUBCOMMANDS = {"tyrion": frozenset({"export", "eval", "mcp"})}
RUN_MAX_ARGS = 64
RUN_MAX_ARG_CHARS = 4000
RUN_MAX_OUTPUT_CHARS = 60_000
# Claude Code bitta MCP javobiga ~25 000 token beradi; undan kattasi faylga tushib qoladi. Router javobi shu chegarada qoladi.
ROUTER_MAX_CHARS = 60_000
CONTEXT_LADDER = ("full", "progressive", "compact", "manifest")
_ABS_PATH_RE = re.compile(r"^(?:[A-Za-z]:|[\\/])")
_DRIVE_RE = re.compile(r"^[A-Za-z]:")

MCP_TOOLS = [
    {
        "name": "tyrion_universal_router",
        "description": "Universal Auto-Router & Autonomous Agent Orchestrator: analyzes any natural-language marketing task (UZ Latin, UZ Cyrillic, RU, EN), selects primary_agent, supporting_agents, required_skills, supporting_skills, references_to_load, rules_to_load, tools_to_use, and workflow, enforces Spend-Guard mutation gates, and loads the required charter/skill/reference context.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "agent_hint": {"type": "string", "default": ""},
                "load": {"type": "boolean", "default": True},
                "context_mode": {"type": "string", "enum": ["manifest", "compact", "progressive", "full"], "default": "progressive", "description": "manifest: file paths only; progressive: core instructions; full: whole files. Steps down automatically when the reply would not fit in one tool result."},
                "max_context_bytes": {"type": "integer", "default": 180000},
                "execute": {"type": "boolean", "default": False},
                "harness": {"type": "string", "default": ""},
                "reroute_with": {"type": "string", "default": ""},
                "caller": {"type": "string", "enum": ["user", "specialist"], "default": "user", "description": "Sub-agent (mutaxassis) 'specialist' yuboradi: workflow/delegatsiya qo'llanmaydi (rekursiv marshrutlash yo'q). agent_hint berilganda ham avtomatik specialist."},
            },
            "required": ["query"],
        },
    },
    {
        "name": "tyrion_meta_detailed_targeting",
        "description": "Search and validate Meta Ads Detailed Targeting options (Interests, Behaviors, Demographics) via official Meta Graph API endpoints (/search, /act_<id>/targetingsearch, /targetingsuggestions, /targetingvalidation) with 6 strict verification statuses (VERIFIED_AVAILABLE, FOUND_NOT_VALIDATED, UNAVAILABLE_OR_CONSOLIDATED, RELATED_UNVERIFIED, NOT_FOUND, API_UNAVAILABLE). Never hallucinates unverified interests as valid Meta options.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product": {"type": "string", "default": ""},
                "niche": {"type": "string", "default": "ecom"},
                "customer_profile": {"type": "string", "default": ""},
                "objective": {"type": "string", "default": "SALES"},
                "country": {"type": "string", "default": "UZ"},
                "language": {"type": "string", "default": "auto"},
                "queries": {"type": "array", "items": {"type": "string"}},
                "ad_account_id": {"type": "string", "default": ""},
                "special_ad_category": {"type": "string", "default": "NONE"},
                "include_suggestions": {"type": "boolean", "default": False},
                "validate_results": {"type": "boolean", "default": True},
                "problem_solved": {"type": "string"}, "customer_needs": {"type": "string"},
                "purchase_intent": {"type": "string"}, "complementary_products": {"type": "string"},
                "max_queries": {"type": "integer", "default": 12},
                "min_relevance_score": {"type": "number", "default": 35.0},
                "locale": {"type": "string", "default": "en_US"},
            },
        },
    },
    {
        "name": "tyrion_meta_audience",
        "description": "Build 4-layer Meta Ads 2026 audience architecture (mode='architect'), Audience JTBD + Competitor Ad Teardown + Segment-Matched Grand Slam Offers (mode='market-intel'), or 9-section Turnkey Launch Blueprint (mode='launch-blueprint').",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {"type": "string", "default": "architect", "enum": ["architect", "market-intel", "launch-blueprint"]},
                "product": {"type": "string", "default": ""},
                "competitors": {"type": "array", "items": {"type": "string"}},
                "niche": {"type": "string", "description": "One of: ecom, edu, real-estate, medical, b2b, beauty, auto, local (or a common UZ/RU/EN word for it). An unknown niche is an error."},
                "daily_budget": {"type": "number", "description": "In `currency`. Real planned amount; ask if unknown. Not needed for market-intel."},
                "geo": {"type": "string", "description": "Country code, e.g. UZ, KZ, DE. architect also takes a city or region"},
                "target_cpa": {"type": "number"},
                "measured_cpa": {"type": "number"},
                "aov": {"type": "number"},
                "margin_pct": {"type": "number", "description": "Percent, 40 means 40%"},
                "lead_to_sale_cvr": {"type": ["number", "string"], "description": "Percent, 25 means 25% of leads buy. Below 1% send it as text: \"0.5%\""},
                "usd_rate": {"type": "number", "description": "Units of currency per 1 USD (for UZS etc.)"},
                "currency": {"type": "string", "default": "USD"},
                "problem": {"type": "string"}, "mechanism": {"type": "string"},
                "proof": {"type": "string", "description": "Real proof only; omit if unknown"},
            },
            "required": ["niche"],
        },
    },
    {
        "name": "tyrion_meta_live_insights",
        "description": "Pull and audit live Meta Ads account telemetry (Graph API v26.0 /act_<id>/insights with paging.next pagination, account_currency, and conversion-family separation) or parse a raw Graph API insights JSON file.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string", "default": ""},
                "level": {"type": "string", "default": "adset"},
                "date_preset": {"type": "string", "default": "last_7d"},
                "target_cpa": {"type": "number", "description": "In account currency. Omit if unknown: decisions are then relative to the account average, never to an invented target."},
                "breakeven_roas": {"type": "number", "description": "Omit if unknown"},
                "primary_conversion": {"type": "string", "enum": ["auto", "purchase", "lead", "call", "messaging"], "default": "auto"},
                "currency": {"type": "string", "default": ""},
                "max_pages": {"type": "integer", "default": 20},
                "from_raw_json": {"type": "string", "default": ""},
            },
        },
    },
    {
        "name": "tyrion_breakdown_effect",
        "description": "Detect Meta Ads 'Breakdown Effect' (Marginal vs Average CPA trap) across two placements or segments.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "seg_a_name": {"type": "string"},
                "seg_a_spend": {"type": "number"},
                "seg_a_conv": {"type": "integer"},
                "seg_b_name": {"type": "string"},
                "seg_b_spend": {"type": "number"},
                "seg_b_conv": {"type": "integer"},
            },
            "required": ["seg_a_name", "seg_a_spend", "seg_a_conv", "seg_b_name", "seg_b_spend", "seg_b_conv"],
        },
    },
    {
        "name": "tyrion_creative_matrix",
        "description": "Creative engine. mode='matrix' (default): Andromeda 3x3 Angle x Format matrix; 'video-script': shoot-ready 9:16 script with hook variants and claim_safety flags; 'pda-matrix'; 'ad-copy'; 'iterate': diagnostic hypotheses from REAL funnel metrics (hook/hold/outbound CTR/landing CVR/qualified-lead rate vs account baselines) - what to change next and what to keep. Unknown price stays unknown (no invented price anchor).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {"type": "string", "enum": ["matrix", "video-script", "pda-matrix", "ad-copy", "iterate"], "default": "matrix"},
                "niche": {"type": "string", "default": "ecom"},
                "product": {"type": "string", "description": "Required except for mode='iterate'"},
                "problem": {"type": "string"},
                "price": {"type": "number", "description": "Real price; omit if unknown"},
                "duration": {"type": "integer", "default": 30},
                "format": {"type": "string"},
                "metrics": {"type": "object", "description": "iterate: hook_rate, hold_rate, outbound_ctr, lp_cvr, qualified_lead_rate (percent)"},
                "baselines": {"type": "object", "description": "iterate: the account's own averages for the same metrics"},
                "cpa": {"type": "number"}, "breakeven_cpa": {"type": "number"}, "impressions": {"type": "integer"},
                "market": {"type": "string", "default": "global"}, "currency": {"type": "string"},
                "language": {"type": "string", "default": "uz_latin"},
                "platform": {"type": "string", "description": "ad-copy: meta | google | telegram | …", "default": "meta"},
                "proof": {"type": "string", "description": "ad-copy: real proof to quote"},
            },
        },
    },
    {
        "name": "tyrion_capi_utm",
        "description": "mode='utm' (default): tracked URL + Telegram Bot <=64-char deep-link. mode='capi-payload': Meta CAPI v26.0 event with SHA-256 hashed identifiers, built only from the values you pass; missing fields come back in missing_fields/warnings. Pass real data only.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {"type": "string", "enum": ["utm", "capi-payload"], "default": "utm"},
                "url": {"type": "string", "description": "utm: landing page (required)"},
                "platform": {"type": "string", "default": "meta"},
                "campaign": {"type": "string", "default": "launch"},
                "bot": {"type": "string", "default": ""},
                "event": {"type": "object", "description": "capi-payload: event_name, event_id, order_id, value + currency, phone, email, first_name, city, country, fbp, fbc, user_agent, ip, event_source_url, action_source, event_time, consent_granted"},
            },
        },
    },
    {
        "name": "tyrion_media_calculator",
        "description": "Calculate break-even CPA, break-even ROAS, and gross profit per unit.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "price": {"type": "number"},
                "cogs": {"type": "number"},
                "shipping": {"type": "number", "default": 0.0},
            },
            "required": ["price", "cogs"],
        },
    },
    {
        "name": "tyrion_spend_guard",
        "description": "Validate budget hike against the 20% learning-phase safety threshold and daily ceiling.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "current_daily": {"type": "number", "description": "Omit only together with new_launch=true"},
                "new_launch": {"type": "boolean", "default": False, "description": "A new campaign has no previous budget: only the daily ceiling is checked"},
                "proposed_daily": {"type": "number"},
                "max_daily_cap": {"type": "number", "description": "Daily hard ceiling in the client's currency. REQUIRED, no default (a bare number means different things in UZS and USD)."},
                "currency": {"type": "string", "description": "ISO 4217 code of the amounts (UZS, USD, EUR...); echoed in the result."},
            },
            "required": ["proposed_daily", "max_daily_cap", "currency"],
        },
    },
    {
        "name": "tyrion_brain_search",
        "description": "Search Tyrion's 101 atomic knowledge notes and 9 niche playbooks in 0 tokens.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "tyrion_run",
        "description": (
            "Run one of Tyrion's deterministic CLI tools by name, from any project folder: no python3/PATH or "
            "plugin-path guessing. Tyrion docs write these calls as `tyrion_run <tool> <args...>`; for example "
            "`tyrion_run pulse run --client demo --format md` means {\"tool\": \"pulse\", \"args\": [\"run\", \"--client\", "
            "\"demo\", \"--format\", \"md\"]}. Runs in the current project: client data lives in ./clients, outputs in "
            "./outputs, relative paths resolve there, and paths outside the project or the plugin are refused. "
            "Read/analyze/draft only: runs that send data out or change an ad account (for example `crm-bridge send "
            "--confirm`) are refused and stay with the operator. Returns exit_code plus parsed JSON (`result`) or text (`stdout`)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "tool": {"type": "string", "enum": list(RUNNABLE_TOOLS), "description": "Tool name without .py, e.g. pulse, normalize, experiments"},
                "args": {"type": "array", "items": {"type": "string"}, "default": [], "description": "Command-line arguments, one item per token"},
                "timeout_sec": {"type": "integer", "default": 120, "minimum": 5, "maximum": 600},
            },
            "required": ["tool"],
        },
    },
]


def _check_run_arg(tool: str, arg: str, roots: tuple[Path, ...]) -> None:
    if "\x00" in arg or len(arg) > RUN_MAX_ARG_CHARS:
        raise ValueError("tyrion_run: argument contains a NUL byte or is too long")
    flag = arg.split("=", 1)[0]
    # argparse accepts unambiguous prefixes (`--conf` == `--confirm`), so block those too.
    if flag.startswith("--") and len(flag) > 2 and any(b.startswith(flag) for b in RUN_BLOCKED_FLAGS.get(tool, ())):
        raise PermissionError(f"tyrion_run: `{tool} {flag}` sends data out; the operator must run it by hand after approval")
    value = arg.split("=", 1)[1] if arg.startswith("--") and "=" in arg else arg
    # Judge Windows-style paths the same way on every OS: on POSIX `C:/x` and `..\\x` would otherwise
    # pass as harmless relative names, so the same argument would be refused on one OS and allowed on another.
    norm = value.replace("\\", "/")
    if not (_ABS_PATH_RE.match(value) or ".." in norm.split("/")):
        return
    if os.name != "nt" and _DRIVE_RE.match(norm):
        raise PermissionError(f"tyrion_run: path outside the project and the plugin is refused: {value}")
    resolved = (roots[0] / norm).resolve()
    for root in roots:
        r = root.resolve()
        if resolved == r or r in resolved.parents:
            return
    raise PermissionError(f"tyrion_run: path outside the project and the plugin is refused: {value}")


def _saved_ads_answer(value: str) -> bool:
    """A too-large ads answer that Claude Code saved itself: <config>/projects/<project>/<session>/tool-results/mcp-…ads_….txt"""
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").resolve()
    path = Path(value).resolve()
    try:
        parts = path.relative_to(home / "projects").parts
    except ValueError:
        return False
    return len(parts) == 4 and parts[2] == "tool-results" and bool(re.fullmatch(r"mcp-.*ads_.*\.(?:txt|json)", parts[3])) and path.is_file()


def _check_run_args(tool: str, argv: list[str], roots: tuple[Path, ...]) -> None:
    for i, arg in enumerate(argv):
        if tool == "normalize":  # read only: the value of --input, never of --out
            value = arg.split("=", 1)[1] if arg.startswith("--input=") else arg if i and argv[i - 1] in ("--input", "-i") else ""
            if value and "\x00" not in value and len(value) <= RUN_MAX_ARG_CHARS and _saved_ads_answer(value):
                continue
        _check_run_arg(tool, arg, roots)


def run_cli_tool(tool: str, args: Any, timeout_sec: Any = 120) -> dict[str, Any]:
    """Run a whitelisted tools/<tool>.py with this server's interpreter, inside the operator's workspace."""
    tool = str(tool or "").strip().removesuffix(".py")
    if tool not in RUNNABLE_TOOLS:
        raise ValueError(f"tyrion_run: unknown tool '{tool}'. Allowed: {', '.join(RUNNABLE_TOOLS)}")
    if args is None:
        args = []
    if not isinstance(args, list) or not all(isinstance(a, (str, int, float)) and not isinstance(a, bool) for a in args):
        raise ValueError("tyrion_run: 'args' must be a list of strings")
    argv = [str(a) for a in args]
    if len(argv) > RUN_MAX_ARGS:
        raise ValueError(f"tyrion_run: at most {RUN_MAX_ARGS} arguments")
    if argv and argv[0] in RUN_BLOCKED_SUBCOMMANDS.get(tool, ()):
        raise PermissionError(f"tyrion_run: `{tool} {argv[0]}` is a maintainer command; run it from a repo checkout")
    workspace = tcore.workspace_root()
    _check_run_args(tool, argv, (workspace, VAULT))
    timeout = tcore.safe_int(timeout_sec, default=120, min_val=5, max_val=600, field_name="timeout_sec")
    env = {**os.environ, "TYRION_WORKSPACE": str(workspace), "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    cmd = [sys.executable, str(TOOLS / f"{tool}.py"), *argv]
    out: dict[str, Any] = {"tool": tool, "args": argv, "cwd": str(workspace)}
    try:
        proc = subprocess.run(cmd, cwd=str(workspace), env=env, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        out.update(exit_code=None, timed_out=True, error=f"no result after {timeout}s")
        return out
    stdout = tcore.redact_secrets(proc.stdout or "")
    stderr = tcore.redact_secrets(proc.stderr or "")
    out["exit_code"] = proc.returncode
    parsed: Any = None
    stripped = stdout.strip()
    if stripped[:1] in ("{", "[") and len(stripped) <= RUN_MAX_OUTPUT_CHARS:
        try:
            parsed = json.loads(stripped)
        except ValueError:
            parsed = None
    if parsed is not None:
        out["result"] = parsed
    else:
        out["stdout"] = stdout[:RUN_MAX_OUTPUT_CHARS]
        if len(stdout) > RUN_MAX_OUTPUT_CHARS:
            out["stdout_truncated"] = len(stdout) - RUN_MAX_OUTPUT_CHARS
    if stderr.strip():
        out["stderr"] = stderr[-8000:]
    return out


def _fit_router_reply(build: Any, mode: str) -> dict[str, Any]:
    """So'ralgan rejimdan boshlab, javob bitta natijaga sig'adigan birinchi rejimni qaytaradi va pasaytirilganini aytadi."""
    reply: dict[str, Any] = {}
    for step in CONTEXT_LADDER[CONTEXT_LADDER.index(mode):]:
        reply = build(step)
        if step != mode:
            reply["reply_size_note"] = (f"'{mode}' rejimi bitta javobga sig'madi, '{step}' yuborildi. "
                                        "To'liq matn kerak bo'lsa, ko'rsatilgan fayllarni Read bilan o'qing.")
        if len(json.dumps(reply, ensure_ascii=False, indent=2)) <= ROUTER_MAX_CHARS:
            break
    return reply


_MONEY_FIELDS = ("daily_budget", "geo", "target_cpa", "measured_cpa", "aov", "margin_pct", "lead_to_sale_cvr", "usd_rate", "currency")
_OFFER_FIELDS = ("product", "competitors", "aov", "geo", "currency", "problem", "mechanism", "proof")
AUDIENCE_FIELDS = {"architect": _MONEY_FIELDS, "market-intel": _OFFER_FIELDS, "launch-blueprint": (*_MONEY_FIELDS, *_OFFER_FIELDS)}
PERCENT_ARGS = frozenset({"margin_pct", "lead_to_sale_cvr"})
LIST_FROM_TEXT = frozenset({"queries", "competitors", "languages"})  # "a, b" ham ro'yxat; `args` uchun emas (so'z chegarasi yo'qoladi)
ANSWERS_MISSING = frozenset({"tyrion_spend_guard"})  # tushib qolgan limitga `passed: false` va sabab qaytaradi
_JSON_TYPES = {"array": list, "object": dict, "boolean": bool, "string": str}


def _coerce(tool: str, key: str, spec: dict[str, Any], value: Any) -> Any:
    """Ba'zi mijozlar ro'yxat, obyekt va mantiqiy qiymatni matn qilib yuboradi: o'qib olinadi, o'qilmasa aytiladi (jim tashlanmaydi)."""
    kind = props_type = spec.get("type")
    if isinstance(kind, list):  # foiz: "0.5%" deb yozilsa, 0.5 foiz ekani aniq
        if isinstance(value, str) and value.strip().endswith("%"):
            return tcore.require_number(value.strip()[:-1], key, min_val=0.0)
        kind = "number"
    if kind in ("array", "object", "boolean") and isinstance(value, str):
        text = value.strip()
        try:
            value = json.loads(text.lower() if kind == "boolean" else text)
        except ValueError:
            if kind == "array" and key in LIST_FROM_TEXT and text and text[:1] not in "[{":
                value = [x.strip() for x in text.split(",") if x.strip()]
    if kind in ("number", "integer"):
        if isinstance(value, (bool, list, dict)):
            raise ValueError(f"{tool}: '{key}' son bo'lishi kerak, keldi: {value!r}")
    elif kind == "string" and isinstance(value, (int, float)) and not isinstance(value, bool):
        value = str(value)
    elif kind in _JSON_TYPES and not isinstance(value, _JSON_TYPES[kind]):
        raise ValueError(f"{tool}: '{key}' turi {kind} bo'lishi kerak, keldi: {type(value).__name__}"
                         + (' (masalan ["run", "--client", "demo"])' if key == "args" else ""))
    if "enum" in spec and isinstance(value, str):
        value = next((e for e in spec["enum"] if e.lower() == value.strip().lower()), value)
        if value not in spec["enum"]:
            raise ValueError(f"{tool}: '{key}' = {value!r} noma'lum. Mumkin: {', '.join(spec['enum'])}")
    if key in PERCENT_ARGS and 0 < tcore.safe_float(value, default=0.0) < 1:
        raise ValueError(f"{tool}: '{key}' foizda yoziladi: 40% uchun 40 (keldi: {value})"
                         + (f". Haqiqatan ham {value} foiz bo'lsa, \"{value}%\" deb yuboring" if isinstance(props_type, list) else ""))
    return value


def checked_args(name: str, args: Any) -> dict[str, Any]:
    """Sxemada yo'q nom, noto'g'ri tur yoki tushib qolgan majburiy maydon xato beradi: aks holda so'ralganidan boshqa narsa hisoblanadi."""
    if not isinstance(args, dict):
        raise ValueError("Tool arguments must be a JSON object")
    schema = next(t["inputSchema"] for t in MCP_TOOLS if t["name"] == name)
    props = schema["properties"]
    unknown = [k for k in args if k not in props]
    if unknown:
        near = {k: difflib.get_close_matches(k, props, n=1, cutoff=0.5) for k in unknown}
        raise ValueError(f"{name}: noma'lum maydon: " + ", ".join(k + (f" ('{near[k][0]}' demoqchimisiz?)" if near[k] else "") for k in unknown)
                         + f". Mumkin: {', '.join(props)}")
    blank_is_default = {k for k, p in props.items() if "enum" in p or p.get("type") in ("number", "integer", "boolean")} - set(schema.get("required", []))
    out = {k: _coerce(name, k, props[k], v) for k, v in args.items() if v is not None and not (v == "" and k in blank_is_default)}
    missing = [k for k in schema.get("required", []) if out.get(k) in (None, "")]
    if missing and name not in ANSWERS_MISSING:
        raise ValueError(f"{name}: majburiy maydon berilmadi: {', '.join(missing)}")
    return out


def call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if any(t["name"] == name for t in MCP_TOOLS):
        args = checked_args(name, args)
    try:
        return _dispatch_tool(name, args)
    except KeyError as exc:
        schema = next((t["inputSchema"] for t in MCP_TOOLS if t["name"] == name), {})
        missing = [k for k in schema.get("required", []) if k not in args]
        if not missing:
            raise
        raise ValueError(f"{name}: majburiy maydon berilmadi: {', '.join(missing)}") from exc


def _dispatch_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(args, dict):
        raise ValueError("Tool arguments must be a JSON object")

    if name == "tyrion_run":
        return run_cli_tool(args.get("tool", ""), args.get("args", []), args.get("timeout_sec", 120))

    if name == "tyrion_universal_router":
        ss = importlib.import_module("skill-search")
        q = str(args.get("query", "")).strip()
        if not q:
            raise ValueError("'query' bo'sh bo'lishi mumkin emas")
        max_b = tcore.safe_int(args.get("max_context_bytes", 180000), default=180000, min_val=1024, max_val=2_000_000, field_name="max_context_bytes")
        cmode = str(args.get("context_mode") or "progressive").strip().lower()
        if cmode not in CONTEXT_LADDER:
            cmode = "progressive"
        hint, reroute_q, load = str(args.get("agent_hint", "")), str(args.get("reroute_with", "")).strip(), bool(args.get("load", True))
        # mutation_approved=False: MCP orqali tasdiq berilmaydi; haqiqiy darvoza — PreToolUse spend hook + change-packet
        if bool(args.get("execute", False)):
            def build(mode: str) -> dict:
                rep = ss.execute_task(query=q, agent_hint=hint, reroute_with=reroute_q, mutation_approved=False,
                                      harness_override=str(args.get("harness", "")), max_context_bytes=max_b, context_mode=mode)
                return {**rep, "route_plan": ss.slim_context(rep["route_plan"])}
        else:
            caller = "specialist" if str(args.get("caller", "")).strip().lower() == "specialist" else "user"

            def build(mode: str) -> dict:
                plan = ss.route_task(query=q, agent_hint=hint, load=load and mode != "manifest", context_mode=mode,
                                     max_context_bytes=max_b, mutation_approved=False, caller=caller)
                if reroute_q:
                    plan = ss.reroute_task(current_plan=plan, emergent_requirement=reroute_q, load=load and mode != "manifest", max_context_bytes=max_b)
                return ss.slim_context(plan)
        return _fit_router_reply(lambda mode: ss.absolutize_paths(build(mode)), cmode)  # plagin rejimi: absolyut yo'llar
    if name == "tyrion_meta_detailed_targeting":
        mte = importlib.import_module("meta-targeting-engine")
        raw_queries = args.get("queries")
        q_list = [str(x) for x in raw_queries] if isinstance(raw_queries, list) else None
        return mte.search_and_validate_targeting(
            product=str(args.get("product", "")),
            niche=tcore.resolve_niche(str(args.get("niche", "ecom"))),
            customer_profile=str(args.get("customer_profile", "")),
            problem_solved=str(args.get("problem_solved", "")),
            customer_needs=str(args.get("customer_needs", "")),
            purchase_intent=str(args.get("purchase_intent", "")),
            complementary_products=str(args.get("complementary_products", "")),
            objective=str(args.get("objective", "SALES")),
            country=str(args.get("country", "UZ")),
            language=str(args.get("language", "auto")),
            queries=q_list,
            ad_account_id=str(args.get("ad_account_id", "")),
            special_ad_category=str(args.get("special_ad_category", "NONE")),
            include_suggestions=bool(args.get("include_suggestions", False)),
            validate_results=bool(args.get("validate_results", True)),
            max_queries=int(args.get("max_queries", 12)),
            min_relevance_score=float(args.get("min_relevance_score", 35.0)),
            locale=str(args.get("locale", "en_US")),
        )
    if name == "tyrion_meta_audience":
        ma = importlib.import_module("meta-audience")
        mloc = importlib.import_module("market_locale")
        mode = str(args.get("mode", "architect")).strip().lower()
        ignored = [k for k in args if k not in {"mode", "niche", *AUDIENCE_FIELDS[mode]}]
        niche = tcore.resolve_niche(args["niche"])
        if mode != "market-intel" and args.get("daily_budget") in (None, ""):
            raise ValueError("tyrion_meta_audience: majburiy maydon berilmadi: daily_budget (haqiqiy kunlik byudjet; noma'lum bo'lsa foydalanuvchidan so'rang)")
        budget = tcore.require_number(args.get("daily_budget", 1.0), "daily_budget", min_val=1.0, max_val=1_000_000_000.0)
        aov = tcore.require_number(args["aov"], "aov", min_val=0.01) if args.get("aov") is not None else None
        margin_pct = tcore.require_number(args["margin_pct"], "margin_pct", min_val=0.01, max_val=100.0) if args.get("margin_pct") is not None else None
        usd_rate = tcore.require_number(args["usd_rate"], "usd_rate", min_val=0.0001) if args.get("usd_rate") is not None else None
        cvr = tcore.require_number(args["lead_to_sale_cvr"], "lead_to_sale_cvr", min_val=0.01, max_val=100.0) if args.get("lead_to_sale_cvr") is not None else None
        comp_list = [str(c) for c in args["competitors"]] if isinstance(args.get("competitors"), list) else None
        target_cpa = tcore.require_number(args["target_cpa"], "target_cpa", min_val=0.01) if args.get("target_cpa") is not None else None
        measured_cpa = tcore.require_number(args["measured_cpa"], "measured_cpa", min_val=0.01) if args.get("measured_cpa") is not None else None

        def reply(res: dict[str, Any]) -> dict[str, Any]:
            return {**res, "ignored_args": {"fields": ignored, "note": f"'{mode}' rejimi bu maydonlarni ishlatmaydi: natijaga ta'sir qilmadi"}} if ignored else res

        if mode == "market-intel":
            return reply(ma.analyze_audience_competitors_and_offers(
                product=str(args.get("product", "") or f"{niche} offer"),
                niche=niche,
                competitors=comp_list,
                price=aov,
                country=mloc.country_code(args.get("geo", "")),
                currency=str(args.get("currency", "") or "USD"),
                problem_solved=str(args.get("problem", "")),
                unique_mechanism=str(args.get("mechanism", "")),
                proof_point=str(args.get("proof", "")),
            ))
        if mode == "launch-blueprint":
            return reply(ma.build_launch_blueprint(
                product=str(args.get("product", "") or f"{niche} offer"),
                niche=niche,
                daily_budget=budget,
                aov=aov,
                margin_pct=margin_pct,
                lead_to_sale_cvr=cvr,
                country=mloc.country_code(args.get("geo", "")),
                currency=str(args.get("currency", "") or "USD"),
                problem_solved=str(args.get("problem", "")),
                unique_mechanism=str(args.get("mechanism", "")),
                proof_point=str(args.get("proof", "")),
                competitors=comp_list,
                target_cpa=target_cpa,
                measured_cpa=measured_cpa,
                usd_rate=usd_rate,
            ))
        return reply(ma.build_architecture(
            niche=niche,
            daily_budget=budget,
            geo=str(args.get("geo", "") or "global"),
            target_cpa=target_cpa,
            measured_cpa=measured_cpa,
            aov=aov,
            margin_pct=margin_pct,
            lead_to_sale_cvr=cvr,
            currency=str(args.get("currency", "") or "USD"),
            usd_rate=usd_rate,
        ))
    if name == "tyrion_meta_live_insights":
        mis = importlib.import_module("meta-insights-sync")
        raw_json_arg = str(args.get("from_raw_json", "")).strip()
        raw_path: Path | None = None
        if raw_json_arg:
            # Operator snapshots live in the project folder; bundled demo files live in the plugin folder.
            work = tcore.workspace_root()
            given = Path(raw_json_arg)
            candidate = given if given.is_absolute() else next(
                (base / given for base in (work, VAULT) if (base / given).is_file()), work / given)
            root = VAULT if candidate.resolve().is_relative_to(VAULT.resolve()) else work
            raw_path = tcore.validate_safe_path(candidate, allowed_root=root)
        return mis.sync_and_analyze(
            account_id=str(args.get("account_id", "")),
            level=str(args.get("level", "adset")),
            date_preset=str(args.get("date_preset", "last_7d")),
            target_cpa=tcore.require_number(args["target_cpa"], "target_cpa", min_val=0.01) if args.get("target_cpa") is not None else None,
            breakeven_roas=(tcore.require_number(args["breakeven_roas"], "breakeven_roas", min_val=0.01)
                            if args.get("breakeven_roas") is not None else None),
            primary_conversion=str(args.get("primary_conversion", "auto")),
            currency_override=str(args.get("currency", "")),
            max_pages=tcore.safe_int(args.get("max_pages", 20), default=20, min_val=1, max_val=100, field_name="max_pages"),
            from_raw_json=raw_path,
        )
    if name == "tyrion_breakdown_effect":
        ae = importlib.import_module("ad-export-analyzer")
        return ae.analyze_breakdown_effect(
            str(args["seg_a_name"]),
            tcore.require_number(args["seg_a_spend"], "seg_a_spend", min_val=0.0),
            tcore.safe_int(args["seg_a_conv"], min_val=0, field_name="seg_a_conv"),
            str(args["seg_b_name"]),
            tcore.require_number(args["seg_b_spend"], "seg_b_spend", min_val=0.0),
            tcore.safe_int(args["seg_b_conv"], min_val=0, field_name="seg_b_conv"),
        )
    if name == "tyrion_creative_matrix":
        cm = importlib.import_module("creative-matrix")
        mode = str(args.get("mode", "matrix")).strip().lower()
        if mode == "iterate":
            def _num(d: Any, k: str) -> float | None:
                v = (d or {}).get(k) if isinstance(d, dict) else None
                return None if v is None else tcore.require_number(v, k, min_val=0.0)
            keys = ("hook_rate", "hold_rate", "outbound_ctr", "lp_cvr", "qualified_lead_rate")
            cpa_v = args.get("cpa")
            be_v = args.get("breakeven_cpa")
            imp_v = args.get("impressions")
            return cm.diagnose_creative_iteration(
                {k: _num(args.get("metrics"), k) for k in keys},
                {k: _num(args.get("baselines"), k) for k in keys},
                cpa=None if cpa_v is None else tcore.require_number(cpa_v, "cpa", min_val=0.0),
                breakeven_cpa=None if be_v is None else tcore.require_number(be_v, "breakeven_cpa", min_val=0.0),
                impressions=None if imp_v is None else int(tcore.require_number(imp_v, "impressions", min_val=0.0)),
            )
        product = str(args.get("product", "")).strip()
        if not product:
            raise ValueError("'product' bo'sh bo'lishi mumkin emas")
        price_raw = args.get("price")
        price = None if price_raw in (None, "", 0) else tcore.require_number(price_raw, "price", min_val=0.0)
        niche = str(args.get("niche", "ecom"))
        market = str(args.get("market", "global"))
        currency = str(args.get("currency", ""))
        language = str(args.get("language", "uz_latin"))
        if mode == "video-script":
            res = cm.generate_video_script(
                niche=niche, product=product, problem=str(args.get("problem", "")),
                format_name=str(args.get("format", "ugc_reaction_demo")),
                duration_sec=int(tcore.require_number(args.get("duration", 30), "duration", min_val=5.0, max_val=180.0)),
                price=price, market=market, currency=currency, language=language,
            )
        elif mode == "pda-matrix":
            res = cm.build_pda_diversity_plan(niche=niche, product=product, price=price, market=market, currency=currency)
        elif mode == "ad-copy":
            res = cm.generate_ad_copy_pack(
                platform=str(args.get("platform", "meta")), product=product,
                problem=str(args.get("problem", "")), proof=str(args.get("proof", "")),
                language=language, market=market, price=price, currency=currency,
            )
        else:
            res = cm.build_matrix(niche, product, price, market=market, currency=currency)
        if isinstance(res, dict):
            res["claim_safety"] = cm.lint_unverified_claims(res)
        return res
    if name == "tyrion_capi_utm":
        cu = importlib.import_module("capi-utm-builder")
        if str(args.get("mode", "utm")).strip().lower() == "capi-payload":
            event = args.get("event")
            if not isinstance(event, dict) or not str(event.get("event_name") or "").strip():
                raise ValueError("mode='capi-payload' uchun 'event' obyekti va unda 'event_name' majburiy.")
            unknown = sorted(set(event) - set(inspect.signature(cu.build_capi_payload).parameters))
            if unknown:
                raise ValueError(f"'event' ichida noma'lum maydonlar: {', '.join(unknown)}")
            return cu.build_capi_payload(**event)
        if not str(args.get("url") or "").strip():
            raise ValueError("'url' majburiy: reklama olib boradigan sahifa manzili.")
        return cu.build_utm_links(
            str(args["url"]),
            str(args.get("platform", "meta")),
            str(args.get("campaign", "launch")),
            str(args.get("bot", "")),
        )
    if name == "tyrion_media_calculator":
        calc = importlib.import_module("calculator")
        price = tcore.require_number(args.get("price"), "price", min_val=0.01)
        cogs = tcore.require_number(args.get("cogs"), "cogs", min_val=0.0)
        shipping = tcore.require_number(args.get("shipping", 0.0), "shipping", min_val=0.0)
        return calc.calc_breakeven(price, cogs, shipping)
    if name == "tyrion_spend_guard":
        sg = importlib.import_module("spend-guard")
        new_launch = bool(args.get("new_launch", False))
        if new_launch and args.get("current_daily") not in (None, "", 0):
            raise ValueError("tyrion_spend_guard: new_launch=true va current_daily birga kelmaydi. Kampaniya ishlayotgan bo'lsa new_launch'ni olib tashlang: 20% qoidasi tekshiriladi")
        if not new_launch and args.get("current_daily") in (None, ""):
            raise ValueError("tyrion_spend_guard: current_daily berilmadi. Yangi kampaniya bo'lsa (oldingi byudjet yo'q) new_launch=true yuboring")
        curr = None if new_launch else tcore.require_number(args.get("current_daily"), "current_daily", min_val=0.01)
        prop = tcore.require_number(args.get("proposed_daily"), "proposed_daily", min_val=0.01)
        raw_cap = args.get("max_daily_cap")
        cap = None if raw_cap in (None, "") else tcore.require_number(raw_cap, "max_daily_cap", min_val=0.01)
        return sg.check_budget_change(curr, prop, cap, currency=args.get("currency"), new_launch=new_launch)
    if name == "tyrion_brain_search":
        q = str(args.get("query", "")).strip()[:200]
        if not q:
            raise ValueError("'query' bo'sh bo'lishi mumkin emas")
        proc = subprocess.run(
            [sys.executable, str(TOOLS / "brain-search.py"), "search", q, "--top", "5"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
        )
        return {"output": proc.stdout.strip()}
    raise KeyError(f"Unknown MCP tool: {name}")


# Server faqat `tools` (matn kontenti + isError) ishlatadi — bu to'plam barcha quyidagi versiyalarda bir xil.
SUPPORTED_PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def _negotiate_protocol(requested: Any) -> str:
    """Mijoz so'ragan versiyani qo'llasak shuni qaytaradi; aks holda eng yangisini (spetsifikatsiya: server taklif qiladi)."""
    return requested if isinstance(requested, str) and requested in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]


def handle_request(req: Any) -> dict[str, Any] | None:
    if not isinstance(req, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
    method = req.get("method", "")
    req_id = req.get("id")
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": _negotiate_protocol((req.get("params") or {}).get("protocolVersion") if isinstance(req.get("params"), dict) else None),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "tyrion-mcp-server", "version": SERVER_VERSION},
            },
        }
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}
    if method == "tools/call":
        params = req.get("params")
        if not isinstance(params, dict):
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": "Invalid params"}}
        tname = str(params.get("name", ""))
        targs = params.get("arguments") or {}
        if tname not in {t["name"] for t in MCP_TOOLS}:
            # Noma'lum asbob — protokol xatosi (MCP spetsifikatsiyasi: Unknown tools -> JSON-RPC error)
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602, "message": f"Unknown MCP tool: {tname}"}}
        try:
            payload = call_tool(tname, targs)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False)}]},
            }
        except Exception as exc:  # noqa: BLE001
            # Asbob xatosi — oddiy `result` + `isError: true`: model xabarni o'qib, o'zini to'g'rilay oladi.
            # JSON-RPC `error` faqat protokol muammolari uchun (parse, method, noma'lum asbob).
            kind = "validation" if isinstance(exc, (ValueError, KeyError, TypeError, PermissionError)) else "execution"
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"{kind}_error: {tcore.redact_secrets(str(exc))}"}],
                },
            }
    if req_id is not None:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return None


def process_raw_line(raw_line: str) -> dict[str, Any] | None:
    raw_line = raw_line.lstrip("﻿")  # some Windows shells prefix the first line with a UTF-8 BOM
    if len(raw_line.encode("utf-8", errors="replace")) > tcore.MAX_RPC_LINE_BYTES:
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Payload exceeds 1 MB limit"}}
    try:
        req = json.loads(raw_line)
    except json.JSONDecodeError as exc:
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc.msg}"}}
    return handle_request(req)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tyrion-mcp-server.py", description="Tyrion v10.2.0 Native STDIO MCP Server")
    parser.add_argument("--list-tools", action="store_true", help="Mavjud MCP tool'lar ro'yxatini JSON formatda chiqarish")
    args = parser.parse_args(argv)
    if args.list_tools:
        print(json.dumps({"server": "tyrion-mcp-server", "version": SERVER_VERSION, "tools": MCP_TOOLS}, ensure_ascii=False, indent=2))
        return 0
    for line in sys.stdin:
        stripped = line.strip()
        if not stripped:
            continue
        resp = process_raw_line(stripped)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
