"""meta_mcp_reader.py: official Meta Ads MCP `ads_get_ad_entities` answer -> rows for `normalize.py` (library, no CLI).

source_status: verified against 163 real answers (1828 rows, 2026-12-24); only shapes were kept, no account data.
What the server really sends:
- `{"ad_entities": "<JSON string>", "client_conversation_id": ...}`: the rows are a JSON string inside the JSON answer;
- money is `{"value": "27.54", "unit": "USD"}` in currency units (not cents); counters are digit strings or null;
- `results` is `{"indicator": "actions:<type>", "values": [{"attribution_windows": ["default"], "value": "9"}]}` or
  `{"indicator": ..., "value": "Not available"}` when there was no result;
- calls appear in `results` and `cost_per_action_type:<type>` only; 20 s / 60 s calls only as a cost;
- `date_start` / `date_stop` exist only when `time_increment` was asked for; a breakdown adds a plain column (`region`, `age` ...);
- `ad_drafts` instead of `ad_entities` for drafts; a too large answer is saved to a file and replaced by a notice.
"""

from __future__ import annotations

import json
import math
import re
from datetime import date, timedelta
from typing import Any

import tyrion_core as tcore

LEVELS = ("campaign", "adset", "ad")
ROW_KEYS = ("ad_entities", "data", "rows", "entities", "results")

# metrics.v1 event -> Meta action types, first match wins (a total comes before its parts, so nothing is added twice)
EVENT_ACTIONS: dict[str, tuple[str, ...]] = {
    "purchase": ("purchase", "omni_purchase", "offsite_conversion.fb_pixel_purchase", "onsite_conversion.purchase"),
    "lead": ("lead", "offsite_conversion.fb_pixel_lead", "leadgen.other", "leadgen_grouped", "onsite_conversion.lead_grouped"),
    "messaging": ("onsite_conversion.messaging_conversation_started_7d",),
    "call": ("click_to_call_native_call_placed", "click_to_call_call_confirm"),
}
QUALITY_ACTIONS = {
    "call_20s": "click_to_call_native_20s_call_connect",
    "call_60s": "click_to_call_native_60s_call_connect",
    "messaging_first_reply": "onsite_conversion.messaging_first_reply",
    "messaging_depth_2": "onsite_conversion.messaging_user_depth_2_message_send",
    "messaging_depth_3": "onsite_conversion.messaging_user_depth_3_message_send",
    "messaging_depth_5": "onsite_conversion.messaging_user_depth_5_message_send",
    "messaging_block": "onsite_conversion.messaging_block",
}
# Results Meta optimises for that are attention, not a customer action: never counted as conversions.
UPPER_FUNNEL = {
    "reach", "impressions", "total_profile_visits", "profile_visit_view", "link_click", "estimated_ad_recallers", "landing_page_view",
    "omni_landing_page_view", "offsite_conversion.fb_pixel_view_content", "view_content", "omni_view_content", "post_engagement",
    "page_engagement", "like", "video_view",
}
GOAL_EVENT = {"QUALITY_CALL": "call", "CONVERSATIONS": "messaging", "LEAD_GENERATION": "lead", "QUALITY_LEAD": "lead"}
COST_LABEL_EVENT = (("call", re.compile(r"\bcalls?\b", re.I)), ("messaging", re.compile(r"messag", re.I)),
                    ("lead", re.compile(r"\bleads?\b", re.I)), ("purchase", re.compile(r"purchase", re.I)),
                    ("upper_funnel", re.compile(r"visits?|views?|clicks?|reach|recall|thruplay", re.I)))

BREAKDOWNS = {"age", "gender", "country", "region", "dma", "publisher_platform", "platform_position", "impression_device", "device_platform",
              "product_id", "hourly_stats_aggregated_by_advertiser_time_zone", "hourly_stats_aggregated_by_audience_time_zone",
              "frequency_value", "user_segment_key", "body_asset", "title_asset", "image_asset", "video_asset", "link_url_asset",
              "call_to_action_asset", "description_asset", "ad_format_asset"}
IDENTITY = ("id", "name", "level", "account_id", "campaign_id", "campaign_name", "adset_id", "adset_name", "ad_id", "ad_name",
            "date_start", "date_stop", "date", "account_currency", "currency", "entity_id", "entity_name")
SCALARS = {"amount_spent": "spend", "spend": "spend", "impressions": "impressions", "reach": "reach", "frequency": "frequency",
           "clicks": "clicks", "link_click": "inline_link_clicks", "inline_link_clicks": "inline_link_clicks"}
VALUE_FIELDS = ("omni_purchase_values", "offsite_conversion_fb_pixel_purchase_values")
TEXT_EXTRAS = ("campaign_name", "adset_name", "effective_status", "optimization_goal", "destination_type", "creative_id", "objective")
MARKERS = ("amount_spent", "link_click", "omni_purchase", "lead", "results", "onsite_conversion_lead_grouped", "cost_per_result")
# Read or derivable, but without a slot in metrics.v1.
IGNORED = {
    "ctr", "cpm", "cpc", "cpp", "cost_per_result", "cost_per_lead", "cost_per_link_click", "cost_per_action_type", "status", "delivery",
    "result_roas", "purchase_roas", "website_purchase_roas", "outbound_clicks_ctr", "unique_link_clicks_ctr", "website_ctr", "pagination",
    "daily_budget", "lifetime_budget", "budget_remaining", "bid_strategy", "learning_stage_info", "results", "result_values", "time_range",
    "day", "synthetic", "created_time", "updated_time", "start_time", "end_time", "stop_time", "buying_type", "billing_event",
    "attribution_setting", "targeting", "promoted_object", "pacing_type", "timezone_name", "is_dynamic_creative", "creative_fatigued_ads",
    "daily_min_spend_target", "special_ad_category_country", "quality_ranking", "engagement_rate_ranking", "conversion_rate_ranking",
    "post_shares", "post_save", "like", "comment", "video_p25_watched_actions", "video_p50_watched_actions", "video_p75_watched_actions",
    "video_p95_watched_actions", "video_p100_watched_actions", "video_thruplay_watched_actions", "3_second_video_plays",
}


class McpShapeError(ValueError):
    """The answer has no usable metric rows; the message says what to ask the server for."""


# --------------------------------------------------------------------------- values
def scalar(v: Any) -> float | None:
    """Number behind a counter, `{"value"}` money or a `{"values": [...]}` list (the `default` attribution window)."""
    if isinstance(v, dict):
        vals = v.get("values")
        if isinstance(vals, list):
            items = [x for x in vals if isinstance(x, dict)]
            pick = next((x for x in items if "default" in (x.get("attribution_windows") or [])), items[0] if items else None)
            return scalar(pick.get("value")) if pick else None
        return scalar(v.get("value")) if "value" in v else None
    if isinstance(v, (list, bool)) or v is None:
        return None
    if isinstance(v, str) and (not v.strip() or v.strip().lower().startswith("not available")):
        return None
    return tcore.parse_localized_number(v)


def _count_from_cost(spend: float | None, cost: Any) -> int | None:
    """Whole number of actions behind `spend / cost`, or None when the rounded cost fits more than one number."""
    raw = cost.get("value") if isinstance(cost, dict) else cost
    c = scalar(raw)
    if not spend or not c or spend <= 0 or c <= 0:
        return None
    decimals = len(str(raw).split(".")[1]) if "." in str(raw) else 0  # the server strips trailing zeros: "3" means 3.00
    tolerance = 0.5 * 10 ** -max(decimals, 2) * 1.0001
    n = round(spend / c)

    def fits(k: int) -> bool:
        return k > 0 and abs(spend / k - c) <= tolerance + 0.005 / k
    return n if fits(n) and not fits(n - 1) and not fits(n + 1) else None


def _action_count(r: dict, action: str, spend: float | None) -> tuple[float | None, bool]:
    """(count, derived): an explicit field first, else spend divided by the reported cost."""
    flat = action.replace(".", "_")
    for key in (f"actions:{action}", action, flat):
        n = scalar(r.get(key))
        if n is not None:
            return n, False
    for key in (f"cost_per_action_type:{action}", f"cost_per_{flat}"):
        n = _count_from_cost(spend, r.get(key))
        if n is not None:
            return n, True
    return None, False


# --------------------------------------------------------------------------- what the entity was optimised for
def event_of(indicator: str) -> str:
    """`results.indicator` -> metrics.v1 event | `upper_funnel` | `conversion` (a real result of an unlisted type)."""
    name = indicator.split(":", 1)[-1]
    for event, actions in EVENT_ACTIONS.items():
        if name in actions:
            return event
    return "upper_funnel" if name in UPPER_FUNNEL or name.startswith("video_") else "conversion"


def _result(r: dict) -> tuple[str | None, str | None, float | None]:
    """(event, indicator, count). Count is None when the answer does not tell it, 0 when Meta says there was none."""
    res = r.get("results")
    indicator = str(res.get("indicator") or "") if isinstance(res, dict) else ""
    count = scalar(res)
    if count is None and isinstance(res, dict) and str(res.get("value") or "").lower().startswith("not available"):
        count = 0
    if indicator:
        return event_of(indicator), indicator, count
    cost = r.get("cost_per_result")
    label = " ".join(str(cost.get(k) or "") for k in ("conversion_type", "value")) if isinstance(cost, dict) else ""
    event = next((ev for ev, rx in COST_LABEL_EVENT if rx.search(label)), None) or GOAL_EVENT.get(str(r.get("optimization_goal") or ""))
    return event, None, count


def events(r: dict, spend: float | None) -> dict[str, Any]:
    """conversions / quality_events / derived_events / result_* fields of one entity row."""
    conv: dict[str, float] = {}
    quality: dict[str, float] = {}
    derived: list[str] = []
    for event, actions in EVENT_ACTIONS.items():
        found = [(n, d) for n, d in (_action_count(r, a, spend) for a in actions) if n]
        best = next((f for f in found if not f[1]), found[0] if found else None)
        if best:
            conv[event] = best[0]
            derived += [event] if best[1] else []
    event, indicator, count = _result(r)
    if event in EVENT_ACTIONS and count:
        conv[event] = count  # what Ads Manager shows as "Results"
        derived = [d for d in derived if d != event]
    elif event == "conversion" and count:
        conv["conversion"] = count
    elif event is None and count and not conv:
        conv["conversion"] = count
    for label, action in QUALITY_ACTIONS.items():
        n, was_derived = _action_count(r, action, spend)
        if n:
            quality[label] = n
            derived += [label] if was_derived else []
    out: dict[str, Any] = {"conversions": conv, "quality_events": quality, "derived_events": derived}
    if event:
        out["result_event"] = event
        if count is not None:
            out["result_count"] = count
        elif event in conv:
            out["result_count"] = conv[event]
    if indicator:
        out["result_indicator"] = indicator
    return out


# --------------------------------------------------------------------------- envelopes
def _decode(text: Any) -> Any:
    if not isinstance(text, str):
        return text
    try:
        return json.loads(text)
    except ValueError:
        return text


def _text_part(parts: Any) -> Any:
    """`[{"type": "text", "text": "{...}"}]` -> the parsed text of the first readable part, else None."""
    for part in parts if isinstance(parts, list) else []:
        if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str):
            doc = _decode(part["text"])
            if not isinstance(doc, str):
                return doc
    return None


def _unwrap(raw: Any) -> Any:
    """Undo the wrappers an answer picks up on its way to a file: JSON strings, MCP `content`, text parts."""
    for _ in range(4):
        if isinstance(raw, str):
            nxt = _decode(raw)
        elif isinstance(raw, dict) and not raw.get("ad_entities") and isinstance(raw.get("content"), list):
            nxt = _text_part(raw["content"])
        elif isinstance(raw, list):
            nxt = _text_part(raw)
        else:
            break
        if nxt is None or nxt is raw or (isinstance(nxt, str) and nxt == raw):
            break
        raw = nxt
    return raw


def window_of(request: dict, captured_at: Any) -> tuple[str, str] | None:
    """The period an undated answer covers, from the request that produced it. None when it cannot be known."""
    tr = _decode(request.get("time_range"))
    if isinstance(tr, dict) and tr.get("since"):
        return str(tr["since"])[:10], str(tr.get("until") or tr["since"])[:10]
    preset = str(request.get("date_preset") or "")
    try:
        today = date.fromisoformat(str(captured_at)[:10])
    except ValueError:
        return None
    yesterday, first = today - timedelta(days=1), today.replace(day=1)
    if preset == "today":
        since, until = today, today
    elif preset == "yesterday":
        since, until = yesterday, yesterday
    elif re.fullmatch(r"last_\d+d", preset):  # Meta counts these up to yesterday
        since, until = today - timedelta(days=int(preset[5:-1])), yesterday
    elif preset == "this_month":
        since, until = first, today
    elif preset == "last_month":
        until = first - timedelta(days=1)
        since = until.replace(day=1)
    else:
        return None
    return since.isoformat(), until.isoformat()


PAGE_KEY = "_page"


def read_answers(raw: Any) -> tuple[list[Any], dict[str, Any]]:
    """Entity rows of one or many saved answers + hints (level, account, currency, window, next_cursor, warnings, synthetic)."""
    raw = _unwrap(raw)
    if isinstance(raw, dict) and isinstance(raw.get("pages"), list):
        pages, outer = raw["pages"], {k: v for k, v in raw.items() if k != "pages"}
    elif isinstance(raw, list) and raw and all(isinstance(x, (dict, str)) and not _is_row(x) for x in raw):
        pages, outer = raw, {}
    else:
        pages, outer = [raw], {}
    rows: list[Any] = []
    hints: dict[str, Any] = {"warnings": []}
    drafts = False
    _take_hints(outer, hints)
    levels: set[str] = set()
    for page in pages:
        page, start, own = _unwrap(page), len(rows), dict[str, Any]()
        if isinstance(page, dict) and "response" in page:  # snapshot wrapper: {request, captured_at, response}
            request = page["request"] if isinstance(page.get("request"), dict) else {}
            _take_hints(request, own)
            window = window_of(request, page.get("captured_at"))
            if window:
                own["window"] = window
            if page.get("synthetic") is True:
                hints["synthetic"] = True
            page = _unwrap(page["response"])
        if isinstance(page, list):
            rows.extend(page)
            _stamp(rows, start, own, hints, levels)
            continue
        if not isinstance(page, dict):
            raise McpShapeError("MCP javobi JSON obyekt emas: `ads_get_ad_entities` javobini o'zgartirmasdan saqlang")
        _take_hints(page, own)
        paging = page.get("pagination")
        hints["next_cursor"] = paging.get("next_cursor") if isinstance(paging, dict) else page.get("next_cursor")
        info = page.get("additional_info")
        if isinstance(info, dict) and info.get("unsupported_fields"):
            hints["warnings"].append("Meta ba'zi maydonlarni bermadi: " + str(info["unsupported_fields"]).split(". Supported")[0])
        for key in ROW_KEYS:
            found = _decode(page.get(key))
            if isinstance(found, list):
                rows.extend(found)
                break
        else:
            if "ad_drafts" in page:
                drafts = True
            elif _is_row(page):
                rows.append(page)
            else:
                raise McpShapeError("MCP javobida `ad_entities` topilmadi: `ads_get_ad_entities` javobini to'liq saqlang")
        _stamp(rows, start, own, hints, levels)
    if len(levels) > 1:
        raise McpShapeError(f"faylda har xil daraja bor ({', '.join(sorted(levels))}): bitta pul ikki marta sanaladi. Har darajani alohida fayl qiling")
    if not rows:
        raise McpShapeError("bu qoralama (ad_drafts) javobi, unda sarf va natija bo'lmaydi: so'rovni `object_state` siz takrorlang" if drafts else
                            "MCP javobi bo'sh: tanlangan davr va filtrga mos obyekt yo'q")
    return rows, hints


def _stamp(rows: list[Any], start: int, own: dict[str, Any], hints: dict[str, Any], levels: set[str]) -> None:
    """Rows remember the period, account and currency of the answer they came in: the first page must not decide for the others."""
    if own.get("synthetic"):
        hints["synthetic"] = True
    if own.get("level"):
        levels.add(str(own["level"]))
    for k, v in own.items():
        hints.setdefault(k, v)
    page = {k: v for k, v in own.items() if k not in ("synthetic", "level")}
    for i in range(start, len(rows) if page else start):
        if isinstance(rows[i], dict):
            rows[i] = {**rows[i], PAGE_KEY: page}


def _is_row(x: Any) -> bool:
    return isinstance(x, dict) and (any(k in x for k in ("id", "entity_id", "campaign_id", "adset_id", "ad_id")) or any(k in x for k in MARKERS[:4]))


def _take_hints(src: dict, hints: dict[str, Any]) -> None:
    for k in ("level", "account_currency", "currency", "ad_account_id", "account_id"):
        if src.get(k) and k not in hints:
            hints[k] = src[k]
    if src.get("synthetic") is True:
        hints["synthetic"] = True


def saved_elsewhere(text: str) -> str | None:
    """Path named by Claude Code's "result exceeds maximum allowed tokens ... saved to <file>" notice."""
    m = re.search(r"(?:saved to|saved at)[:\s]+(.+?\.(?:txt|json))\b", text)
    return m.group(1).strip() if m else None


# --------------------------------------------------------------------------- one entity
def is_mcp_row(r: dict) -> bool:
    """False for Graph-shaped rows of older snapshots (`spend`, nested `insights`); a bare id/name/status listing is an MCP row."""
    return any(k in r for k in MARKERS) or not any(k in r for k in ("spend", "insights", "actions"))


def entity_to_graph(r: dict, unmapped: set[str], default_date: str | None) -> dict:
    """One entity -> the Graph-insights row `normalize_meta` reads, plus `_mcp` with what Graph rows do not carry."""
    if not is_mcp_row(r):
        return r  # already Graph-shaped (older snapshots, nested insights)
    out: dict[str, Any] = {k: r[k] for k in IDENTITY if r.get(k) is not None}
    if "date_start" not in out and "date" not in out:
        tr = r.get("time_range")
        out["date"] = r.get("day") or (tr.get("since") if isinstance(tr, dict) else None) or default_date
    for src, dst in SCALARS.items():
        val = scalar(r.get(src))
        if val is not None and dst not in out:
            out[dst] = val
    spend = out.get("spend")
    unit = r["amount_spent"].get("unit") if isinstance(r.get("amount_spent"), dict) else None
    extra = events(r, spend)
    extra["unit"] = str(unit).upper() if unit else None
    if "inline_link_clicks" not in out:
        n, was_derived = _action_count(r, "link_click", spend)
        if n is not None:
            out["inline_link_clicks"] = n
            extra["derived_events"] += ["link_clicks"] if was_derived else []
    for field, action, key in (("3_second_video_plays", "video_view", "video_3s"), ("video_thruplay_watched_actions", "video_thruplay_watched_actions", "thruplay")):
        n, was_derived = scalar(r.get(field)), False
        if n is None:
            n, was_derived = _action_count(r, action, spend)
        if n is not None:
            extra[key] = n
            extra["derived_events"] += [key] if was_derived else []
    value = next((v for v in (scalar(r.get(f)) for f in (*VALUE_FIELDS, "result_values")) if v), None)
    if value:
        extra["conversion_value"] = value
    for k in TEXT_EXTRAS:
        if r.get(k) not in (None, ""):
            extra[k] = str(r[k])
    budget = scalar(r.get("daily_budget"))
    if budget and math.isfinite(budget):
        extra["daily_budget"] = budget
    delivery = r.get("delivery")
    if isinstance(delivery, dict) and delivery.get("status"):
        extra["delivery_status"] = str(delivery["status"])
        reason = next((str(s) for s in delivery.get("substatuses") or [] if str(s) != extra["delivery_status"]), None)
        if reason:
            extra["delivery_reason"] = reason
    split = {k: str(r[k]) for k in r if k in BREAKDOWNS}
    if split:
        extra["breakdown"] = split
    known = {*IDENTITY, *SCALARS, *VALUE_FIELDS, *TEXT_EXTRAS, *IGNORED, *BREAKDOWNS}
    known |= {f for actions in (*EVENT_ACTIONS.values(), tuple(QUALITY_ACTIONS.values())) for a in actions for f in (a, a.replace(".", "_"))}
    unknown = {k for k in r if k not in known and not str(k).startswith(("actions:", "cost_per_action_type:", "action_values:"))}
    unmapped.update(unknown)
    extra["unknown"] = {k: str(r[k]) for k in sorted(unknown)}
    out["_mcp"] = extra
    return out
