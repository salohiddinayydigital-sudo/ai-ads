"""goal_events.py: which result does this account pay for, and which money belongs to it (library, no CLI).

A small account runs click-to-call, Instagram Direct and lead campaigns side by side. Adding a $0.40 conversation to a
$5 call gives a "cost per result" that is true for neither, so every tool that divides spend by results uses the same rules:

  * the goal saved for the client wins ("Lead", "lead" and "Contact" find the event the data really has);
  * a goal the data never had is replaced by the event with the most money behind it, and the caller is told;
  * money spent on another goal is left out of this goal's cost and shown on its own line.
"""

from __future__ import annotations

import re

FINAL = ("purchase", "lead", "call", "messaging")
UPPER_FUNNEL = "upper_funnel"
# How people name a goal -> the events of metrics.v1 it can mean, best match first
_MEANS = {
    "purchases": ("purchase",), "sale": ("purchase",), "sales": ("purchase",), "order": ("purchase",), "sotuv": ("purchase",), "xarid": ("purchase",),
    "покупка": ("purchase",), "покупки": ("purchase",), "продажи": ("purchase",),
    "leads": ("lead",), "lid": ("lead",), "lidlar": ("lead",), "ariza": ("lead",), "лид": ("lead",), "лиды": ("lead",), "заявка": ("lead",), "заявки": ("lead",),
    "calls": ("call",), "phonecall": ("call",), "phonecalls": ("call",), "qongiroq": ("call",), "qongiroqlar": ("call",), "звонок": ("call",), "звонки": ("call",),
    "message": ("messaging",), "messages": ("messaging",), "conversation": ("messaging",), "conversations": ("messaging",), "direct": ("messaging",),
    "dm": ("messaging",), "xabar": ("messaging",), "xabarlar": ("messaging",), "переписка": ("messaging",), "переписки": ("messaging",),
    "сообщения": ("messaging",),
    "contact": ("call", "messaging", "lead"), "contacts": ("call", "messaging", "lead"),
}


def canon(name: object) -> str:
    return re.sub(r"[^\w]|_", "", str(name or "").lower())


def number(value: object) -> float:
    try:
        n = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0
    return n if n == n and abs(n) != float("inf") else 0.0


def match_event(wanted: object, have) -> str | None:
    """The name `wanted` goes by in the data, or None when the data has no such event."""
    names = {canon(h): h for h in sorted(have, reverse=True)}
    if wanted in have:
        return str(wanted)
    key = canon(wanted)
    return next((names[k] for k in (key, *_MEANS.get(key, ())) if k in names), None)


def conversions(row: dict) -> dict[str, float]:
    c = row.get("conversions")
    return {str(k): number(v) for k, v in c.items() if number(v)} if isinstance(c, dict) else {}


def count(row: dict, event: str | None) -> float:
    """Results of one kind. Without an event there is nothing to divide by, so callers pick one first."""
    key = canon(event)
    return sum(v for k, v in conversions(row).items() if canon(k) == key) if event else 0.0


def entity(row: dict) -> tuple:
    return (row.get("platform"), row.get("account_id"), row.get("level"), str(row.get("entity_id") or row.get("entity_name") or ""))


def _profiles(rows: list[dict]) -> dict[tuple, dict]:
    out: dict[tuple, dict] = {}
    for r in rows:
        p = out.setdefault(entity(r), {"spend": 0.0, "events": {}, "goal": None})
        p["spend"] += number(r.get("spend"))
        p["goal"] = r.get("result_event") or p["goal"]
        for k, v in conversions(r).items():
            p["events"][k] = p["events"].get(k, 0.0) + v
    return out


def _own(profile: dict, preferred: str | None) -> str | None:
    """The one event an entity is judged by; None when nothing says what it was bought for."""
    events, goal = profile["events"], profile["goal"]
    if goal and (canon(goal) in FINAL or (goal == UPPER_FUNNEL and not events)):
        return goal
    if preferred and any(canon(k) == canon(preferred) for k in events):
        return preferred
    deep = [k for k in events if canon(k) in ("purchase", "lead")]
    pool = deep or list(events)
    return max(pool, key=lambda k: events[k]) if pool else None


def pick_event(rows: list[dict], goals: dict | None) -> tuple[str | None, str]:
    """(event to judge by, the saved goal's name if the data never had it, else "")."""
    goals = goals or {}
    wanted = goals.get("conversion_event") or goals.get("primary_event")
    profiles = _profiles(rows).values()
    have = {k for p in profiles for k in p["events"]} | {p["goal"] for p in profiles if p["goal"] and canon(p["goal"]) in FINAL}
    if wanted:
        found = match_event(wanted, have)
        if found:
            return found, ""
    money: dict[str, float] = {}
    for p in profiles:
        own = _own(p, None)
        if own and own != UPPER_FUNNEL:
            money[own] = money.get(own, 0.0) + p["spend"]
    if not money:
        return (str(wanted) if wanted else None), ""
    return max(sorted(money), key=lambda k: money[k]), str(wanted or "")


def assign(rows: list[dict], event: str | None) -> dict[tuple, str | None]:
    """Entity -> the event its money was spent on. Money with no result and no known goal stays with `event`:
    leaving it out would make the goal look cheaper than it was."""
    out = {}
    for key, p in _profiles(rows).items():
        own = _own(p, event) or event
        out[key] = event if own and event and canon(own) == canon(event) else own
    return out


def own_rows(rows: list[dict], event: str | None) -> list[dict]:
    owner = assign(rows, event)
    return [r for r in rows if owner[entity(r)] == event]


def by_goal(rows: list[dict], event: str | None) -> list[dict]:
    """One line per kind of result: [{event, spend, conv, cpa}], the chosen goal first, then by spend."""
    owner = assign(rows, event)
    groups: dict[str | None, dict] = {}
    for r in rows:
        ev = owner[entity(r)]
        g = groups.setdefault(ev, {"event": ev, "spend": 0.0, "conv": 0.0})
        g["spend"] += number(r.get("spend"))
        g["conv"] += 0.0 if ev == UPPER_FUNNEL else count(r, ev)
    for g in groups.values():
        g["cpa"] = g["spend"] / g["conv"] if g["conv"] else None
    return sorted(groups.values(), key=lambda g: (g["event"] != event, -g["spend"]))


LEVELS = ("campaign", "adset", "ad")


def one_level(rows: list[dict], level: str | None = None) -> list[dict]:
    """A campaign row and the rows of its ads are the same money. Keep one level per account: campaign, else ad set, else ad.
    An "unknown" account is the platform's only named one, if there is exactly one."""
    if level:
        return [r for r in rows if r.get("level") == level]
    named: dict[object, set] = {}
    for r in rows:
        if r.get("account_id") not in (None, "", "unknown"):
            named.setdefault(r.get("platform"), set()).add(r["account_id"])

    def place(r: dict) -> tuple:
        known = named.get(r.get("platform"), set())
        acc = r.get("account_id")
        return r.get("platform"), next(iter(known)) if acc in (None, "", "unknown") and len(known) == 1 else acc

    def rank(r: dict) -> int:
        return LEVELS.index(r["level"]) if r.get("level") in LEVELS else len(LEVELS)

    top: dict[tuple, int] = {}
    for r in rows:
        top[place(r)] = min(rank(r), top.get(place(r), len(LEVELS)))
    return [r for r in rows if rank(r) == top[place(r)]]


def one_currency(rows: list[dict]) -> str:
    """The currency of the rows ("" when none is written). Two currencies cannot be added, so they are an error."""
    found = sorted({str(r["currency"]).upper() for r in rows if r.get("currency")})
    if len(found) > 1:
        raise ValueError(f"ma'lumotda bir nechta valyuta bor ({', '.join(found)}): ularni qo'shib bo'lmaydi. "
                         "Har bir valyutadagi hisobni alohida faylga oling (normalize --out boshqa nom bilan)")
    return found[0] if found else ""


def split_blocks_daily(row: dict) -> bool:
    """Kesimli qator kunlik tarixga yaramaydimi? Meta natijani kesimlar bo'yicha qayta taqsimlaydi (bir qismi hech qaysi kesimga tushmaydi);
    Google va Yandex'da qurilma/hudud kesimlari oddiy qo'shiladi."""
    return bool(row.get("breakdown")) and str(row.get("platform") or "meta").lower() == "meta"
