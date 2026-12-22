#!/usr/bin/env python3
"""spend_gate.py — PreToolUse gate for MCP write tools (the core of the Spend-Guard hook).

The hook (`hooks/tyrion-hook.py spend`) passes the Claude Code stdin payload here. Decision:

  read-only tool / minimal profile / gate disabled   -> allow (silent pass-through, normal permission flow continues)
  approved, fresh, matching change packet present   -> allow
  packet missing or invalid                         -> strict: deny · standard: ask

Packet: `clients/<slug>/changes/<id>.json`, schema `change-packet.v1` (`experiments.py packet` builds this format):
  approved_by_user: true · newer than 24 hours (approved_at, falling back to created_at) · rollback text required ·
  matches the id in the entity payload (for create tools, proposed_tool == tool name) ·
  passes the `spend-guard.py packet` check.

Live execution (v9, opt-in): with `live_execution=approve` (env TYRION_LIVE_EXECUTION, plugin option
`live_execution`, or `<project>/.tyrion/config.json`) the gate switches to change-packet.v2: the exact call
(sha256 of tool + args) must be approved, unexpired and not yet executed; deletes are refused; budgets move at
most +20% per entity per day; executed changes per client per day are capped. Matching calls get "ask" (Claude
Code always prompts), anything else "deny". `record_execution` (PostToolUse) writes `changes/log.jsonl`.

HONEST LIMIT: `approved_by_user` is just a flag in a file; the model can write it too. The gate cannot prove human
approval cryptographically: it catches the "write without approval" mistake, while real consent remains Claude
Code's own permission prompt (we never return "allow" for ask-cases, so that prompt is preserved). The official
Meta MCP has no undo.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib
import json
import math
import os
import re
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

MAX_AGE_HOURS = 24
FUTURE_SKEW_MIN = 5

# Write tools of the official Meta (ads_*) and Google Ads (assets_*, labels_manage_*) MCP servers.
WRITE_RE = re.compile(
    r"(?:^|__)(?:ads_(?:create|update|activate|apply|duplicate|delete|boost|finalize|"
    r"creative_(?:create|update|delete|upload)|"
    r"catalog_(?:create|update|delete|product_create|product_feed_delete|product_set_delete|event_source_(?:connect|disconnect))|"
    r"pixel_(?:event|parameter)_(?:create|update|delete)|dataset_(?:create|update|send)|"
    r"experiment_(?:abtest|lift)_(?:create|update)|permission_preview_set)|"
    r"assets_(?:create|upload)|labels_manage)\w*$"
)
CREATE_RE = re.compile(r"ads_(?:create|duplicate|boost|experiment_|catalog_create|catalog_product_create|dataset_(?:create|send)|pixel_)|"
                       r"assets_(?:create|upload)|_permission_manager$")
ID_KEY_RE = re.compile(r"(?:(?:^|_)(?:id|ids)|^object_selection)$", re.I)

# Tools that only read until one argument is true: the official Meta MCP then messages a creator, which cannot be undone.
SEND_FLAGS = {"ads_fb_partner_permission_manager": "send_request", "ads_ig_partnership_permission_manager": "send_permission_request"}

# Any other ad-platform MCP server (third-party Google/Meta/TikTok/Yandex connectors): its tool names are not known in
# advance, so a tool counts as a write when a write verb comes before any read verb in its name.
AD_SERVER_RE = re.compile(r"(?:^|[^a-z])(?:(?:google|meta|fb|facebook|tiktok|yandex|linkedin|microsoft|bing|snapchat|snap|reddit|pinterest|"
                          r"amazon|apple|vk|twitter)?_?ads|adwords|facebook|meta|yandex_?direct)(?![a-z])")
WRITE_VERBS = frozenset("""create update edit modify delete remove pause unpause enable disable activate deactivate resume mutate apply duplicate copy
    clone launch publish upload archive set add change adjust increase decrease raise lower boost send start stop manage toggle submit rename link unlink
    assign unassign attach detach connect disconnect import execute patch put post replace move restore approve grant revoke""".split())
READ_VERBS = frozenset("""get list search read fetch find check describe preview query validate estimate download export analyze analyse audit report
    compare count show view lookup suggest forecast diagnose inspect explain insights history""".split())
NEW_OBJECT_VERBS = frozenset("create duplicate copy clone launch publish upload add boost import post send".split())


def base_tool_name(tool_name: str) -> str:
    return (tool_name or "").split("__")[-1]


def _snake(name: str) -> str:
    """GoogleAds-updateCampaign -> google_ads_update_campaign."""
    return re.sub(r"[^a-z0-9]+", "_", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name or "").lower()).strip("_")


def _first_verb(base: str) -> str:
    """Birinchi fe'l yozish fe'li bo'lsa o'sha, o'qish fe'li (yoki fe'l yo'q) bo'lsa bo'sh satr."""
    words = re.sub(r"(?:^|_)ad_set(?=_|$)", "_adset", _snake(base)).strip("_").split("_")  # `ad_set` ot, `set` fe'l emas
    for i, w in enumerate(words):
        if w in READ_VERBS:
            return ""
        if w == "execute" and {"query", "gaql", "search", "report"} & set(words[i + 1:]):
            return ""
        if w == "change" and words[i + 1:i + 2] and words[i + 1] in ("history", "event", "events", "log", "logs"):
            return ""
        if w in WRITE_VERBS:
            return "" if w in NEW_OBJECT_VERBS and "report" in words[i + 1:] else w  # create_report hisobni o'zgartirmaydi
    return ""


def is_write_call(base: str, tool_input=None) -> bool:
    """Asbob nomi (serversiz) va argumentlar bo'yicha: bu chaqiruv hisobni o'zgartiradimi?"""
    if base in SEND_FLAGS:
        flag = tool_input.get(SEND_FLAGS[base]) if isinstance(tool_input, dict) else None
        return flag not in (None, False, "", 0, "false", "False")
    return bool(WRITE_RE.search(base) or _first_verb(base))


def is_write_tool(tool_name: str, tool_input=None) -> bool:
    if not isinstance(tool_name, str):
        return False
    base = base_tool_name(tool_name)
    if base in SEND_FLAGS or WRITE_RE.search(tool_name):
        return is_write_call(base, tool_input)
    server = _snake("_".join(tool_name.split("__")[1:-1])) if tool_name.startswith("mcp__") else ""
    # `ads_` — rasmiy Meta nomlari: keyin qo'shiladigan yozish asboblari ham fe'l bo'yicha ushlanadi.
    return bool((AD_SERVER_RE.search(server) or base.startswith("ads_")) and _first_verb(base))


def is_create_tool(base: str) -> bool:
    return bool(CREATE_RE.search(base) or (not base.startswith("ads_") and _first_verb(base) in NEW_OBJECT_VERBS))


def _collect_ids(obj, out: set[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if ID_KEY_RE.search(str(k)):
                if isinstance(v, (str, int)):
                    out.add(str(v))
                elif isinstance(v, list):
                    out.update(str(x) for x in v if isinstance(x, (str, int)))
            _collect_ids(v, out)
    elif isinstance(obj, list):
        for x in obj:
            _collect_ids(x, out)


def payload_entity_ids(tool_input) -> set[str]:
    ids: set[str] = set()
    _collect_ids(tool_input, ids)
    return ids


def _parse_ts(value) -> dt.datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    s = value.strip().replace("Z", "+00:00")
    try:
        d = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def _spend_guard():
    return importlib.import_module("spend-guard")


def validate_packet(packet: dict, tool_name: str, ids: set[str], now: dt.datetime) -> list[str]:
    """Bo'sh ro'yxat = packet shu chaqiruv uchun yaroqli; aks holda sabablar."""
    why: list[str] = []
    if packet.get("schema") != "change-packet.v1":
        return ["schema != change-packet.v1"]
    if packet.get("approved_by_user") is not True:
        why.append("approved_by_user: true emas")
    ts = _parse_ts(packet.get("approved_at")) or _parse_ts(packet.get("created_at"))
    if ts is None:
        why.append("approved_at/created_at yo'q")
    else:
        age = now - ts
        if age > dt.timedelta(hours=MAX_AGE_HOURS):
            why.append(f"packet eskirgan ({age.total_seconds() / 3600:.0f} soat > {MAX_AGE_HOURS})")
        if age < -dt.timedelta(minutes=FUTURE_SKEW_MIN):
            why.append("packet vaqti kelajakda")
    if not str(packet.get("rollback") or "").strip():
        why.append("rollback rejasi yo'q (rasmiy Meta MCP'da undo yo'q)")
    entity = packet.get("entity")
    entities = {str(e) for e in (entity if isinstance(entity, list) else [entity]) if e not in (None, "")}
    base = base_tool_name(tool_name)
    if not entities:
        why.append("entity ko'rsatilmagan")
    elif not (entities & ids):
        creating = is_create_tool(base)
        if not (creating and packet.get("proposed_tool") == base):
            why.append(f"entity mos emas (packet: {sorted(entities)[:3]}, chaqiruv: {sorted(ids)[:3] or 'id yo`q'})")
    if not why:
        try:
            sg = _spend_guard().check_change_packet(json.dumps(packet, ensure_ascii=False))
            if not sg.get("passed"):
                why.extend("spend-guard: " + e for e in sg.get("errors", []))
            prop = packet.get("proposal") or {}
            cur, new = prop.get("current_daily"), prop.get("proposed_daily")
            if cur is not None or new is not None:
                # Any budget field present -> run the full check. Invalid values (nan/inf, zero, negative,
                # non-numeric, or only one side given) are reported instead of silently skipping the 20% rule.
                # Paketda max_daily_cap bo'lmasa qattiq ship tekshirilmaydi (faqat +20% qoidasi): standart 500 yo'q.
                cap = packet.get("max_daily_cap")
                if cap in (None, "") and isinstance(cur, (int, float)) and isinstance(new, (int, float)) \
                        and not isinstance(cur, bool) and not isinstance(new, bool) and cur == cur and new == new:
                    cap = max(cur, new, 1.0)
                bd = _spend_guard().check_budget_change(cur, new, cap, currency=packet.get("currency"))
                if not bd.get("passed"):
                    why.extend("budget: " + e for e in (bd.get("errors") or [bd.get("error", "invalid budget")]))
        except Exception as exc:  # noqa: BLE001 — the gate fails closed
            why.append(f"spend-guard tekshiruvi bajarilmadi: {exc}")
    return why


def find_packets(roots: list[Path]) -> list[tuple[Path, dict]]:
    found: list[tuple[Path, dict]] = []
    for root in roots:
        for p in sorted(root.glob("*/changes/*.json")):
            try:
                doc = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(doc, dict):
                found.append((p, doc))
    return found


def evaluate(payload: dict, profile: str = "standard", now: dt.datetime | None = None, clients_dir: Path | None = None) -> dict:
    """Qaytaradi: {decision: allow|ask|deny, reason, packet?}."""
    tool = str(payload.get("tool_name") or "")
    if not is_write_tool(tool, payload.get("tool_input")):
        return {"decision": "allow", "reason": "yozish asbobi emas"}
    now = now or dt.datetime.now(dt.timezone.utc)
    if live_mode()[0] == "approve":  # explicit opt-in: v2 contract applies on every profile
        return evaluate_live(payload, now, clients_dir)
    if profile == "minimal":
        return {"decision": "allow", "reason": "darvoza o'chirilgan (minimal profil)"}
    ids = payload_entity_ids(payload.get("tool_input") or {})
    cwd = Path(payload.get("cwd") or os.getcwd())
    env_dir = os.environ.get("TYRION_CLIENTS_DIR")
    roots = [clients_dir] if clients_dir else ([Path(env_dir)] if env_dir else [cwd / "clients"])
    reasons: list[str] = []
    for path, packet in find_packets([r for r in roots if r.is_dir()]):
        why = validate_packet(packet, tool, ids, now)
        if not why:
            return {"decision": "allow", "reason": f"tasdiqlangan change packet: {path.parent.parent.name}/{path.name}", "packet": str(path)}
        reasons.append(f"{path.name}: {'; '.join(why)}")
    base = (f"Spend-Guard: '{base_tool_name(tool)}' hisobni o'zgartiradi, lekin tasdiqlangan change packet topilmadi "
            f"(clients/<slug>/changes/<id>.json: approved_by_user, <{MAX_AGE_HOURS}s, rollback, entity). "
            f"Avval `tyrion_run spend-guard packet <fayl>` va foydalanuvchi tasdig'i.")
    if reasons:
        base += " Rad etilgan: " + " | ".join(reasons[:3])
    return {"decision": "deny" if profile == "strict" else "ask", "reason": base}


# =========================================================================== live execution (change-packet.v2)
# Opt-in (default off). In `approve` mode a Meta/Google MCP write is let through to Claude Code's own
# permission prompt only when an approved, unexpired, not-yet-executed change-packet.v2 holds the EXACT call
# (sha256 of tool + args). Deletes are refused, budget steps are capped at +20% per entity per day (cumulative)
# and the number of executed changes per client per day is capped. The PostToolUse hook records the result in
# clients/<slug>/changes/log.jsonl and marks the packet executed; `spend-guard live verify` closes the loop.
# HONEST LIMIT (unchanged): the approval is a field in a file. The human gate is Claude Code's prompt, which this
# mode always raises ("ask"), even for tools the user had auto-allowed.
LIVE_MODES = ("off", "approve")
V2 = "change-packet.v2"
DEFAULT_MAX_CHANGES_PER_DAY = 10
MAX_BUDGET_STEP_PCT = 20.0
PACKET_TTL_HOURS = 24
DELETE_RE = re.compile(r"(?:^|_)(?:delete|disconnect|remove|archive)(?:_|$)")
BUDGET_KEYS = ("daily_budget", "lifetime_budget", "budget", "budget_amount", "budget_micros", "amount_micros", "daily_budget_micros")
EVIDENCE_LABELS = ("MEASURED_ACCOUNT_DATA", "HEURISTIC_PRIOR_MODEL", "UNVERIFIED")
CHANGE_TYPES = ("pause", "activate", "budget", "bid", "update", "create", "duplicate")
# Per-call metadata the official Meta MCP asks for on every call (conversation id, model, the advertiser's words,
# job label ...). It changes between drafting and executing, so it is not part of the approved change.
VOLATILE_ARG_KEYS = frozenset({"client_conversation_id", "client_model", "advertiser_request", "advertiser_job",
                               "scheduled_task_run", "hide_ui"})
IRREVERSIBLE_STATUSES = ("DELETED", "ARCHIVED", "REMOVED")


def _tcore():
    import tyrion_core  # noqa: PLC0415

    return tyrion_core


def _workspace_config(workspace: Path | None = None) -> tuple[dict, Path]:
    ws = workspace or _tcore().workspace_root()
    path = ws / ".tyrion" / "config.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    return (data if isinstance(data, dict) else {}), path


def live_mode(workspace: Path | None = None) -> tuple[str, str]:
    """(mode, source). Env TYRION_LIVE_EXECUTION > plugin option > <workspace>/.tyrion/config.json > off."""
    for env in ("TYRION_LIVE_EXECUTION", "CLAUDE_PLUGIN_OPTION_LIVE_EXECUTION"):
        v = os.environ.get(env, "").strip().lower()
        if v:
            return (v if v in LIVE_MODES else "off"), env
    data, path = _workspace_config(workspace)
    v = str(data.get("live_execution") or "").strip().lower()
    if v:
        return (v if v in LIVE_MODES else "off"), str(path)
    return "off", "default"


def live_limits(workspace: Path | None = None) -> dict:
    data, _p = _workspace_config(workspace)
    try:
        n = int(data.get("max_changes_per_day", DEFAULT_MAX_CHANGES_PER_DAY))
    except (TypeError, ValueError):
        n = DEFAULT_MAX_CHANGES_PER_DAY
    return {"max_changes_per_day": max(1, min(n, 100)), "max_budget_step_pct": MAX_BUDGET_STEP_PCT,
            "packet_ttl_hours": PACKET_TTL_HOURS, "deletes": "refused"}


def _canon(obj, top: bool = False):
    """Semantic form of MCP args: drop per-call metadata, decode JSON-in-a-string (`fields` is sent as text)."""
    if isinstance(obj, dict):
        return {str(k): _canon(v) for k, v in obj.items() if not (top and k in VOLATILE_ARG_KEYS)}
    if isinstance(obj, list):
        return [_canon(x) for x in obj]
    if isinstance(obj, str) and obj.strip()[:1] in ("{", "["):
        try:
            return _canon(json.loads(obj))
        except ValueError:
            return obj
    return obj


def canonical_args(args) -> dict:
    c = _canon(args if args is not None else {}, top=True)
    return c if isinstance(c, dict) else {"_": c}


def canonical_call(tool: str, args) -> str:
    return json.dumps({"tool": base_tool_name(tool), "args": canonical_args(args)},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _find_key(obj, key: str, out: list) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                out.append(v)
            _find_key(v, key, out)
    elif isinstance(obj, list):
        for x in obj:
            _find_key(x, key, out)


def destructive_reasons(tool: str, args) -> list[str]:
    """Deletes, archives and draft discards cannot be undone through the MCP: never executed in approve mode."""
    base = base_tool_name(tool)
    why = []
    if DELETE_RE.search(_snake(base)):
        why.append(f"'{base}' o'chiradi")
    c = canonical_args(args)
    removed: list = []
    _find_key(c, "remove", removed)  # Google Ads mutate: {"operations": [{"remove": "customers/1/campaigns/2"}]}
    if any(removed):
        why.append("'remove' amali o'chiradi")
    statuses: list = []
    _find_key(c, "status", statuses)
    bad = sorted({str(s).upper() for s in statuses if str(s).upper() in IRREVERSIBLE_STATUSES})
    if bad:
        why.append(f"status {'/'.join(bad)} qaytarib bo'lmaydi")
    if c.get("discard_draft_changes"):
        why.append("draft o'zgarishlarini tashlash qaytarib bo'lmaydi")
    return why


def call_sha256(tool: str, args) -> str:
    return hashlib.sha256(canonical_call(tool, args).encode("utf-8")).hexdigest()


def _find_budget(obj, out: dict) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if _snake(str(k)) in BUDGET_KEYS and not isinstance(v, (dict, list, bool)):
                try:
                    out.setdefault(k, float(v))
                except (TypeError, ValueError):
                    out.setdefault(k, float("nan"))
            else:
                _find_budget(v, out)
    elif isinstance(obj, list):
        for x in obj:
            _find_budget(x, out)


def budget_fields(args) -> dict[str, float]:
    out: dict[str, float] = {}
    _find_budget(canonical_args(args), out)
    return out


def _call(packet: dict) -> tuple[str, object]:
    c = packet.get("call") if isinstance(packet.get("call"), dict) else {}
    return str(c.get("tool") or ""), c.get("args")


def validate_v2(packet: dict, now: dt.datetime) -> list[str]:
    """Static checks of a v2 packet (independent of the call being made). Empty list = well-formed and in date."""
    if not isinstance(packet, dict) or packet.get("schema") != V2:
        return [f"schema != {V2}"]
    why: list[str] = []
    for key in ("id", "client", "reason"):
        if not str(packet.get(key) or "").strip():
            why.append(f"{key} yo'q")
    if packet.get("change_type") not in CHANGE_TYPES:
        why.append(f"change_type {CHANGE_TYPES} dan biri emas")
    ev = packet.get("evidence") if isinstance(packet.get("evidence"), dict) else {}
    if ev.get("label") not in EVIDENCE_LABELS:
        why.append("evidence.label (MEASURED_ACCOUNT_DATA | HEURISTIC_PRIOR_MODEL | UNVERIFIED) yo'q")
    tool, args = _call(packet)
    base = base_tool_name(tool)
    if not tool or not isinstance(args, dict):
        why.append("call {tool, args{}} yo'q")
    elif not is_write_call(base, args):
        why.append(f"call.tool '{base}' hisobni o'zgartiradigan asbob emas")
    else:
        why.extend(f"jonli ijroda taqiqlangan: {r} — pauza qiling" for r in destructive_reasons(tool, args))
    if tool and isinstance(args, dict) and packet.get("call_sha256") != call_sha256(tool, args):
        why.append("call_sha256 call bilan mos emas (chaqiruv o'zgartirilgan)")
    creating = is_create_tool(base)
    ent = packet.get("entity") if isinstance(packet.get("entity"), dict) else {}
    eid = str(ent.get("id") or "").strip()
    if not creating:
        if not eid:
            why.append("entity.id yo'q")
        elif isinstance(args, dict) and eid not in payload_entity_ids(args):
            why.append(f"entity.id {eid} call.args ichida yo'q")
        if not isinstance(packet.get("pre_state"), dict) or not packet.get("pre_state"):
            why.append("pre_state yo'q (o'zgarishdan oldingi holat MCP'dan o'qilishi shart)")
    if not isinstance(packet.get("expected_post_state"), dict) or not packet.get("expected_post_state"):
        why.append("expected_post_state yo'q")
    rb = packet.get("rollback") if isinstance(packet.get("rollback"), dict) else {}
    rb_tool = str(rb.get("tool") or "")
    if creating:
        if not (rb_tool or str(rb.get("note") or "").strip()):
            why.append("rollback yo'q (yaratilgan obyektni pauza qilish rejasi)")
    elif not rb_tool or not isinstance(rb.get("args"), dict):
        why.append("rollback {tool, args} yo'q (rasmiy Meta MCP'da undo yo'q)")
    if rb_tool and DELETE_RE.search(_snake(base_tool_name(rb_tool))):
        why.append("rollback o'chirish bo'lmasligi kerak")
    created, expires = _parse_ts(packet.get("created_at")), _parse_ts(packet.get("expires_at"))
    if created is None or expires is None:
        why.append("created_at/expires_at yo'q")
    else:
        if expires - created > dt.timedelta(hours=PACKET_TTL_HOURS, minutes=1):
            why.append(f"amal muddati {PACKET_TTL_HOURS} soatdan uzun")
        if now >= expires:
            why.append("packet muddati o'tgan")
        if created - now > dt.timedelta(minutes=FUTURE_SKEW_MIN):
            why.append("packet vaqti kelajakda")
    new_b = budget_fields(args) if isinstance(args, dict) else {}
    if new_b:
        pre = packet.get("pre_state") if isinstance(packet.get("pre_state"), dict) else {}
        for key, new in new_b.items():
            if key not in pre:
                why.append(f"pre_state.{key} yo'q (byudjet o'zgarishi oldingi qiymatsiz tekshirilmaydi)")
                continue
            cap = packet.get("max_daily_cap") or max(new, 1.0)
            bd = _spend_guard().check_budget_change(pre.get(key), new, cap, currency=packet.get("currency"))
            if not bd.get("passed"):
                why.extend(f"budget {key}: " + e for e in (bd.get("errors") or [bd.get("error", "invalid")]))
    return why


def approval_errors(packet: dict) -> list[str]:
    a = packet.get("approval") if isinstance(packet.get("approval"), dict) else {}
    why: list[str] = []
    if a.get("approved_by_user") is not True:
        why.append("tasdiqlanmagan (`spend-guard live approve`)")
    if a.get("approved_call_sha256") != packet.get("call_sha256"):
        why.append("tasdiqlangan chaqiruv xeshi hozirgisiga mos emas")
    if _parse_ts(a.get("approved_at")) is None:
        why.append("approved_at yo'q")
    if not str(a.get("user_reply") or "").strip():
        why.append("foydalanuvchining so'zma-so'z javobi (user_reply) yo'q")
    return why


def is_executed(packet: dict) -> bool:
    ex = packet.get("execution") if isinstance(packet.get("execution"), dict) else {}
    return bool(ex.get("executed_at"))


def _ledger_path(client_dir: Path) -> Path:
    return client_dir / "changes" / "log.jsonl"


def read_ledger(client_dir: Path) -> list[dict]:
    p = _ledger_path(client_dir)
    out: list[dict] = []
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict):
            out.append(d)
    return out


def append_ledger(client_dir: Path, entry: dict) -> None:
    p = _ledger_path(client_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")


def executed_today(client_dir: Path, now: dt.datetime) -> list[dict]:
    day = now.astimezone(dt.timezone.utc).date()
    out = []
    for e in read_ledger(client_dir):
        ts = _parse_ts(e.get("ts"))
        if e.get("event") == "executed" and ts and ts.astimezone(dt.timezone.utc).date() == day:
            out.append(e)
    return out


def cap_errors(packet: dict, client_dir: Path, now: dt.datetime, limits: dict | None = None) -> list[str]:
    limits = limits or live_limits()
    today = executed_today(client_dir, now)
    why: list[str] = []
    if len(today) >= limits["max_changes_per_day"]:
        why.append(f"bugungi limit: {len(today)}/{limits['max_changes_per_day']} o'zgarish bajarilgan")
    _tool, args = _call(packet)
    eid = str((packet.get("entity") or {}).get("id") or "")
    for key, new in budget_fields(args).items():
        firsts = [e for e in today if e.get("entity") == eid and isinstance(e.get("budget_before"), dict)
                  and key in e["budget_before"]]
        if firsts:
            base = float(firsts[0]["budget_before"][key])
            if base > 0 and (new / base - 1) * 100 > limits["max_budget_step_pct"] + 1e-9:
                why.append(f"bugun {eid} {key} jami +{(new / base - 1) * 100:.1f}% bo'ladi (> {limits['max_budget_step_pct']:.0f}%/kun)")
    return why


def _packet_roots(payload: dict, clients_dir: Path | None) -> list[Path]:
    if clients_dir:
        return [clients_dir]
    env_dir = os.environ.get("TYRION_CLIENTS_DIR")
    if env_dir:
        return [Path(env_dir)]
    roots = [Path(payload.get("cwd") or os.getcwd()) / "clients", _tcore().clients_root()]
    out: list[Path] = []
    for r in roots:
        if r.is_dir() and all(r.resolve() != o.resolve() for o in out):
            out.append(r)
    return out


def _summary(packet: dict) -> str:
    ent = packet.get("entity") or {}
    pre, post = packet.get("pre_state") or {}, packet.get("expected_post_state") or {}
    rb = packet.get("rollback") or {}
    changes = ", ".join(f"{k}: {pre.get(k, '?')} → {v}" for k, v in post.items())
    return (f"Tyrion change-packet.v2 {packet.get('id')} ({packet.get('client')}): {packet.get('change_type')} "
            f"{ent.get('level', '')} {ent.get('name') or ent.get('id', '')} — {changes}. Sabab: {packet.get('reason')}. "
            f"Rollback: {base_tool_name(str(rb.get('tool') or '')) or rb.get('note', '')}. "
            f"Tasdiq: \"{(packet.get('approval') or {}).get('user_reply', '')}\". Faqat shu aniq chaqiruv ruxsat etiladi.")


def evaluate_live(payload: dict, now: dt.datetime, clients_dir: Path | None = None) -> dict:
    tool = str(payload.get("tool_name") or "")
    base = base_tool_name(tool)
    bad = destructive_reasons(tool, payload.get("tool_input") or {})
    if bad:
        return {"decision": "deny", "reason": f"Tyrion live_execution=approve: {'; '.join(bad)} — jonli ijroda taqiqlangan; "
                                                "pauza (status: PAUSED) qiling yoki Ads Manager'da o'zingiz bajaring."}
    h = call_sha256(tool, payload.get("tool_input") or {})
    reasons: list[str] = []
    for path, packet in find_packets(_packet_roots(payload, clients_dir)):
        if packet.get("schema") != V2 or packet.get("call_sha256") != h:
            continue
        why = validate_v2(packet, now) + approval_errors(packet)
        if is_executed(packet):
            why.append("allaqachon bajarilgan (packet bir martalik)")
        if not why:
            why = cap_errors(packet, path.parent.parent, now)
        if not why:
            return {"decision": "ask", "reason": _summary(packet), "packet": str(path)}
        reasons.append(f"{path.name}: {'; '.join(why)}")
    msg = (f"Tyrion live_execution=approve: '{base}' uchun aynan shu chaqiruvga (sha256 {h[:12]}…) mos, tasdiqlangan "
           f"change-packet.v2 yo'q. Tartib: `tyrion_run spend-guard live draft` → foydalanuvchi tasdig'i → "
           f"`tyrion_run spend-guard live approve` → aynan packetdagi call.args bilan chaqiring.")
    if reasons:
        msg += " Rad etilgan: " + " | ".join(reasons[:3])
    return {"decision": "deny", "reason": msg}


def _response_ok(resp) -> bool:
    if isinstance(resp, dict):
        if resp.get("is_error") is True or resp.get("isError") is True or resp.get("error"):
            return False
    if isinstance(resp, str) and re.search(r"\"?(?:is_?[Ee]rror)\"?\s*:\s*true", resp):
        return False
    return True


def record_execution(payload: dict, now: dt.datetime | None = None, clients_dir: Path | None = None) -> dict | None:
    """PostToolUse: mark the matching approved packet executed and append to the client's ledger. None = nothing to do."""
    tool = str(payload.get("tool_name") or "")
    if not is_write_tool(tool, payload.get("tool_input")) or live_mode()[0] != "approve":
        return None
    now = now or dt.datetime.now(dt.timezone.utc)
    h = call_sha256(tool, payload.get("tool_input") or {})
    resp = payload.get("tool_response")
    ok = _response_ok(resp)
    excerpt = _tcore().redact_secrets(resp if isinstance(resp, str) else json.dumps(resp, ensure_ascii=False, default=str))[:2000]
    for path, packet in find_packets(_packet_roots(payload, clients_dir)):
        if packet.get("schema") != V2 or packet.get("call_sha256") != h or is_executed(packet) or approval_errors(packet):
            continue
        client_dir = path.parent.parent
        _t, args = _call(packet)
        pre = packet.get("pre_state") or {}
        new_b = budget_fields(args)
        entry = {"ts": now.isoformat(), "event": "executed" if ok else "failed", "packet": packet.get("id"),
                 "client": packet.get("client"), "tool": base_tool_name(tool), "call_sha256": h,
                 "entity": str((packet.get("entity") or {}).get("id") or ""), "ok": ok}
        if new_b:
            entry["budget_before"] = {k: pre.get(k) for k in new_b}
            entry["budget_after"] = new_b
        packet["execution"] = {("executed_at" if ok else "attempted_at"): now.isoformat(), "ok": ok, "response_excerpt": excerpt}
        _tcore().atomic_write_json(path, packet)
        append_ledger(client_dir, entry)
        rb = packet.get("rollback") or {}
        if ok:
            note = (f"Tyrion: {packet.get('id')} bajarildi va changes/log.jsonl ga yozildi. Endi tekshiring: "
                    f"`ads_get_ad_entities` bilan {(packet.get('entity') or {}).get('id', 'yangi obyekt')} holatini o'qing va "
                    f"`tyrion_run spend-guard live verify --packet {path.as_posix()} --observed '<o'qilgan maydonlar JSON>'`. "
                    f"Qaytarish kerak bo'lsa: `tyrion_run spend-guard live rollback-draft --packet {path.as_posix()}` "
                    f"(rollback: {base_tool_name(str(rb.get('tool') or '')) or rb.get('note', '')}).")
        else:
            note = (f"Tyrion: {packet.get('id')} chaqiruvi xato qaytardi (packet bajarilgan deb belgilanmadi; muddati ichida "
                    f"qayta urinish mumkin). Xatoni foydalanuvchiga ko'rsating, taxmin qilmang.")
        return {"packet": str(path), "ok": ok, "note": note}
    return None


def post_hook_output(result: dict | None) -> dict | None:
    if not result:
        return None
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": result["note"]}}


def _num_eq(a, b) -> bool:
    try:
        fa, fb = float(a), float(b)
    except (TypeError, ValueError):
        return str(a).strip().upper() == str(b).strip().upper()
    return math.isclose(fa, fb, rel_tol=1e-9, abs_tol=1e-9)


def verify_packet(packet: dict, observed: dict) -> dict:
    exp = packet.get("expected_post_state") or {}
    mismatches = []
    for k, v in exp.items():
        if k not in observed:
            mismatches.append({"field": k, "expected": v, "observed": None})
        elif not _num_eq(v, observed[k]):
            mismatches.append({"field": k, "expected": v, "observed": observed[k]})
    return {"ok": not mismatches, "mismatches": mismatches, "checked": sorted(exp)}


def build_v2(spec: dict, client: str, now: dt.datetime, ttl_hours: float = PACKET_TTL_HOURS) -> dict:
    tool, args = (spec.get("call") or {}).get("tool"), (spec.get("call") or {}).get("args")
    h = call_sha256(str(tool or ""), args) if tool else ""
    pid = f"{now.strftime('%Y%m%d-%H%M%S')}-{h[:6] or 'nocall'}"
    packet = {
        "schema": V2, "id": pid, "client": client, "created_at": now.isoformat(),
        "expires_at": (now + dt.timedelta(hours=min(float(ttl_hours), PACKET_TTL_HOURS))).isoformat(),
        "change_type": spec.get("change_type"), "reason": spec.get("reason"),
        "evidence": spec.get("evidence"), "entity": spec.get("entity") or {},
        "pre_state": spec.get("pre_state"), "call": {"tool": base_tool_name(str(tool or "")), "args": args},
        "call_sha256": call_sha256(base_tool_name(str(tool or "")), args) if tool else "",
        "expected_post_state": spec.get("expected_post_state"), "rollback": spec.get("rollback"),
        "approval": {"approved_by_user": False},
    }
    if spec.get("max_daily_cap") is not None:
        packet["max_daily_cap"] = spec["max_daily_cap"]
    if spec.get("synthetic") is True:
        packet["synthetic"] = True
    return packet


def rollback_spec(packet: dict) -> dict:
    rb = packet.get("rollback") or {}
    if not rb.get("tool") or not isinstance(rb.get("args"), dict):
        raise ValueError("rollback {tool, args} yo'q: qaytarish chaqiruvini qo'lda tuzing")
    pre = packet.get("pre_state") or {}
    post = packet.get("expected_post_state") or {}
    return {
        "change_type": packet.get("change_type"), "reason": f"rollback of {packet.get('id')}",
        "evidence": {"label": "MEASURED_ACCOUNT_DATA", "source": f"changes/{packet.get('id')}.json"},
        "entity": packet.get("entity"), "pre_state": post or None,
        "call": {"tool": rb["tool"], "args": rb["args"]},
        "expected_post_state": {k: pre[k] for k in post if k in pre} or None,
        "rollback": packet.get("call"), "synthetic": packet.get("synthetic") is True,
    }


def hook_output(result: dict) -> dict | None:
    """Claude Code PreToolUse stdout JSON'i; allow = chiqish yo'q (normal ruxsat oqimi saqlanadi)."""
    if result["decision"] == "allow":
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": result["decision"],
                                   "permissionDecisionReason": result["reason"]}}


def main(argv: list[str] | None = None) -> int:
    raw = sys.stdin.read() if not sys.stdin.isatty() else ""
    try:
        payload = json.loads(raw) if raw.strip().startswith("{") else {}
    except ValueError:
        payload = {}
    profile = os.environ.get("TYRION_HOOK_PROFILE", "standard").strip().lower()
    out = hook_output(evaluate(payload, profile if profile in ("minimal", "standard", "strict") else "standard"))
    if out:
        print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows cp1252 konsolida --help/hisobotdagi '→' kabi belgilar yiqilmasin
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
