#!/usr/bin/env python3
"""report-html.py — mijoz hisoboti: bitta mustaqil HTML (+ Markdown), CDN yo'q, light/dark, print CSS.

Kirishlar (hammasi ixtiyoriy, faqat stdlib; noma'lum kalitlarga chidamli):
  state.json    — schemas/client-state.v1.json (maqsadlar: goals.target_cpa / target_roas, next_steps[])
  metrics.json  — schemas/metrics.v1.json ({"rows":[...]} yoki massiv)
  ledger.jsonl  — experiments.py: har qator bir eksperiment (name/id, status, verdict, win_probability|p_win ...)
  pulse.json    — pulse.py: {"findings"|"alerts"|"checks":[{severity, check|title, evidence, next_step, needs_approval}]} yoki massiv

    python3 tools/report-html.py --client demo --root clients --lang uz --out report.html [--md report.md]
    python3 tools/report-html.py --state s.json --metrics m.json --ledger l.jsonl --pulse p.json --out r.html
"""

from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import goal_events as ge  # noqa: E402
import pulse as pulse_mod  # noqa: E402
import tyrion_core as tcore  # noqa: E402

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
LOCALES = ROOT / "locales"
MIN_CONV = 10  # kreativ reytingida minimal konversiya (HEURISTIC_PRIOR_MODEL)
SEV_ORDER = {"critical": 0, "high": 0, "warning": 1, "medium": 1, "warn": 1, "info": 2, "low": 2}


def load_labels(lang: str) -> dict:
    out: dict = {}
    for code in ("en", lang):
        p = LOCALES / code / "report.json"
        if p.is_file():
            out.update(json.loads(p.read_text(encoding="utf-8")))
    return out


def _read_json(path: str | None, default):
    if not path:
        return default
    p = Path(path)
    if not p.is_file():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return default


def _read_jsonl(path: str | None) -> list[dict]:
    if not path or not Path(path).is_file():
        return []
    out = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln:
            try:
                v = json.loads(ln)
                if isinstance(v, dict):
                    out.append(v)
            except ValueError:
                pass
    return out


_f = ge.number


def _rows(data) -> list[dict]:
    rows = data.get("rows") if isinstance(data, dict) else data
    return [r for r in (rows or []) if isinstance(r, dict)]


def _agg(rows: list[dict], event: str | None, owner: dict) -> dict:
    """Sarf va CTR hamma qatordan; natija, CPA va ROAS faqat shu maqsadga ketgan puldan (goal_events)."""
    a = dict(spend=0.0, goal_spend=0.0, imp=0.0, clk=0.0, conv=0.0, value=0.0)
    for r in rows:
        a["spend"] += _f(r.get("spend"))
        a["imp"] += _f(r.get("impressions"))
        a["clk"] += _f(r.get("link_clicks")) or _f(r.get("clicks"))
        if owner[ge.entity(r)] == event:
            a["goal_spend"] += _f(r.get("spend"))
            a["conv"] += ge.count(r, event)
            a["value"] += _f(r.get("conversion_value"))
    has_clicks = any(r.get("link_clicks") is not None or r.get("clicks") is not None for r in rows)
    a["cpa"] = a["goal_spend"] / a["conv"] if a["conv"] else None
    a["ctr"] = a["clk"] / a["imp"] if a["imp"] and has_clicks else None
    a["roas"] = a["value"] / a["goal_spend"] if a["goal_spend"] and a["value"] else None
    return a


def _event_label(event: str | None, L: dict) -> str:
    return L["all_results"] if not event else L["events"].get(ge.UPPER_FUNNEL if event == ge.UPPER_FUNNEL else ge.canon(event), event)


def _channel(platform: str, rows: list[dict], goals: dict, event: str | None, owner: dict, L: dict) -> dict:
    """Kanal o'z natijasi bilan baholanadi: Google eksporti oddiygina `conversion` yozadi, uni "lid 0 ta" deb ko'rsatish yolg'on bo'lardi."""
    own = event
    if event and not any(owner[ge.entity(r)] == event for r in rows):
        own = ge.pick_event(rows, goals)[0] or event
        owner = ge.assign(rows, own)
    return {"platform": platform if own == event else f"{platform} · {_event_label(own, L)}", **_agg(rows, own, owner)}


def build_model(state: dict, metrics: list[dict], ledger: list[dict], pulse, lang: str) -> dict:
    L = load_labels(lang)
    goals = state.get("goals") or {}
    currency = ge.one_currency(metrics)
    rows = ge.one_level(metrics)
    event, missing_goal = ge.pick_event(rows, goals)
    owner = ge.assign(rows, event)
    total = _agg(rows, event, owner)
    dates = sorted({r["date"] for r in rows if isinstance(r.get("date"), str)})
    last_day = max((str(r.get("period_end") or r["date"]) for r in rows if isinstance(r.get("date"), str)), default="")
    by_day = []
    for d in dates:
        a = _agg([r for r in rows if r.get("date") == d], event, owner)
        by_day.append({"date": d, "spend": a["spend"], "conv": a["conv"], "cpa": a["cpa"]})
    by_plat: dict[str, list[dict]] = {}
    for r in rows:
        by_plat.setdefault(str(r.get("platform") or "?"), []).append(r)
    channels = [_channel(k, v, goals, event, owner, L) for k, v in sorted(by_plat.items())]
    ads = [r for r in metrics if r.get("level") == "ad"]
    by_ad: dict[str, list[dict]] = {}
    for r in ads:
        by_ad.setdefault(str(r.get("entity_name") or r.get("entity_id")), []).append(r)
    ad_owner = ge.assign(ads, event)
    creatives = []
    for k, v in by_ad.items():
        own = ad_owner[ge.entity(v[0])]  # reklama o'z maqsadi bilan baholanadi: arzon yozishma qimmat qo'ng'iroqdan "yaxshi" emas
        a = _agg(v, own, ad_owner)
        creatives.append({"name": k if own == event else f"{k} · {_event_label(own, L)}", **a, "event": own, "small_sample": a["conv"] < MIN_CONV})
    creatives.sort(key=lambda c: (c["event"] != event, c["cpa"] is None, c["small_sample"], c["cpa"] or 0))
    if isinstance(pulse, dict):
        items = pulse.get("findings") or pulse.get("alerts") or pulse.get("checks") or []
    else:
        items = pulse or []
    currency = currency or str(goals.get("currency") or "")
    alerts = []
    for it in items:
        if isinstance(it, dict):
            x = pulse_mod.explain(it, lang, currency)
            alerts.append({"severity": str(it.get("severity", "info")).lower(), "severity_text": x["severity"],
                           "title": x["title"], "evidence": x["evidence"], "next_step": x["step"],
                           "needs_approval": bool(it.get("needs_approval")), "owner": it.get("owner"), "metric": it.get("metric")})
    alerts.sort(key=lambda a: SEV_ORDER.get(a["severity"], 3))
    steps = [dict(s) for s in (state.get("next_steps") or []) if isinstance(s, dict)]
    for a in alerts:
        if a["next_step"]:
            steps.append({"action": a["next_step"], "owner": a["owner"], "metric": a["metric"], "due": ""})
    exps = []
    for e in ledger:
        p = e.get("win_probability", e.get("p_win", e.get("prob_win")))
        exps.append({"name": str(e.get("name") or e.get("id") or e.get("hypothesis") or "—"), "status": str(e.get("status") or ""),
                     "verdict": str(e.get("verdict") or ""), "p_win": p if isinstance(p, (int, float)) else None})
    return {"L": L, "lang": lang, "name": state.get("name") or state.get("slug") or "Client",
            "synthetic": bool(state.get("synthetic")) or any(r.get("synthetic") for r in metrics[:50]),
            "period": (dates[0], last_day) if dates else None, "currency": currency,
            "target_cpa": goals.get("target_cpa"), "target_roas": goals.get("target_roas"), "event": _event_label(event, L),
            "goal_note": L["goal_missing"].format(goal=missing_goal, event=_event_label(event, L)) if missing_goal else "",
            "by_goal": ge.by_goal(rows, event), "total": total, "by_day": by_day, "channels": channels, "creatives": creatives, "experiments": exps,
            "alerts": alerts, "steps": steps, "baseline": state.get("baseline") or {}}


def _fmt(v, nd=2, pct=False) -> str:
    if v is None:
        return "—"
    return f"{v * 100:.{nd}f}%" if pct else f"{v:,.{nd}f}"


def _money(v, m: dict) -> str:
    return "—" if v is None else pulse_mod.money(v, m["currency"])


def _tiles(m: dict) -> list[dict]:
    t, L = m["total"], m["L"]

    def goal(val, target, lower_better):
        if not target:
            return "na", L["no_target"]
        shown = f"{L['target']}: {_money(target, m) if lower_better else _fmt(target)}"
        if val is None:
            return "na", shown
        return ("good" if (val <= target if lower_better else val >= target) else "bad"), shown

    s_cpa, n_cpa = goal(t["cpa"], m["target_cpa"], True)
    s_roas, n_roas = goal(t["roas"], m["target_roas"], False)
    return [
        {"k": L["spend"], "v": _money(t["spend"], m), "s": "na", "n": ""},
        {"k": L["conversions"], "v": _fmt(t["conv"], 0), "s": "na", "n": m["event"]},
        {"k": L["cpa"], "v": _money(t["cpa"], m), "s": s_cpa, "n": n_cpa},
        {"k": L["roas"], "v": _fmt(t["roas"]), "s": s_roas, "n": n_roas},
        {"k": L["ctr"], "v": _fmt(t["ctr"], 2, True), "s": "na", "n": ""},
    ]


def _svg_trend(m: dict, key: str, color_var: str) -> str:
    """Kunlik chiziq: natijasiz kunda uziladi, har kun ustida qiymati chiqadi (brauzer tooltip'i), ostida sana va eng kam/ko'p qiymat."""
    days, L, e = m["by_day"], m["L"], html.escape
    pts = [(i, d[key]) for i, d in enumerate(days) if d.get(key) is not None]
    if len(pts) < 2:
        return ""
    w, h, pad = 1000, 120, 8
    lo, hi = min(pts, key=lambda p: p[1]), max(pts, key=lambda p: p[1])
    span, step = (hi[1] - lo[1]) or 1.0, (w - 2 * pad) / max(len(days) - 1, 1)
    segments: list[list[str]] = []
    prev = None
    for i, v in pts:
        if prev is None or i != prev + 1:
            segments.append([])
        segments[-1].append(f"{pad + i * step:.1f},{h - pad - (v - lo[1]) / span * (h - 2 * pad):.1f}")
        prev = i
    lines = "".join(f'<polyline fill="none" stroke="var({color_var})" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
                    f'vector-effect="non-scaling-stroke" points="{" ".join(g if len(g) > 1 else g * 2)}"/>' for g in segments)
    hover = "".join(f'<rect class="day" x="{pad + (i - .5) * step:.1f}" y="0" width="{step:.1f}" height="{h}">'
                    f'<title>{e(d["date"])}: {e(_money(d.get(key), m))}</title></rect>' for i, d in enumerate(days))
    notes = [f"{L['low']} {_money(lo[1], m)} ({days[lo[0]]['date']})", f"{L['high']} {_money(hi[1], m)} ({days[hi[0]]['date']})"]
    if len(pts) < len(days):
        notes.append(L["no_result_days"].format(n=len(days) - len(pts)))
    return (f'<figure><figcaption><b>{e(L[key])}</b> <span>{e(" · ".join(notes))}</span></figcaption>'
            f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" role="img" aria-label="{e(L[key] + ": " + ", ".join(notes))}" class="spark">{lines}{hover}</svg>'
            f'<div class="axis"><span>{e(days[0]["date"])}</span><span>{e(days[-1]["date"])}</span></div></figure>')


CSS = """
:root{--bg:#fff;--fg:#1a1d23;--mut:#5b6472;--card:#f4f6f9;--line:#dde2ea;--good:#1a7f4b;--bad:#c0392b;--warn:#b7791f;--c1:#2563eb;--c2:#7c3aed}
@media (prefers-color-scheme:dark){:root{--bg:#12151a;--fg:#e8ebf0;--mut:#9aa4b2;--card:#1b2028;--line:#2b323d;--good:#4cc38a;--bad:#ff7b6b;--warn:#e8b04b;--c1:#6ea0ff;--c2:#b79bff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:980px;margin:0 auto;padding:24px 16px}h1{font-size:1.6rem;margin:.2em 0}h2{font-size:1.1rem;margin:1.6em 0 .6em;border-bottom:1px solid var(--line);padding-bottom:.3em}
.meta{color:var(--mut)}.banner{background:var(--warn);color:#000;padding:4px 10px;border-radius:6px;display:inline-block;font-weight:600;font-size:.8rem}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px}
.tile .k{color:var(--mut);font-size:.8rem}.tile .v{font-size:1.5rem;font-weight:700}.tile .n{font-size:.78rem;color:var(--mut)}.tile.good{border-left:4px solid var(--good)}.tile.bad{border-left:4px solid var(--bad)}
.tbl{overflow-x:auto}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);font-size:.9rem;vertical-align:top}th{color:var(--mut);font-weight:600}
.num{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.alert{border:1px solid var(--line);border-left:4px solid var(--mut);border-radius:8px;padding:10px 12px;margin:0 0 10px;break-inside:avoid}.alert p{margin:.3em 0 0}.alert.critical,.alert.high{border-left-color:var(--bad)}.alert.warning,.alert.warn,.alert.medium{border-left-color:var(--warn)}
.sev{font-weight:700;font-size:.8rem;margin-right:.5em}.sev.critical,.sev.high{color:var(--bad)}.sev.warning,.sev.warn,.sev.medium{color:var(--warn)}
figure{margin:0 0 14px}figcaption{font-size:.85rem;margin-bottom:4px}figcaption span,.axis{color:var(--mut);font-size:.8rem}.axis{display:flex;justify-content:space-between}
.spark{display:block;width:100%;height:110px;background:var(--card);border-radius:8px}.day{fill:transparent}.day:hover{fill:var(--line);fill-opacity:.6}ol.steps{padding-left:1.3em;margin:0}ol.steps li{margin:0 0 8px}.small{font-size:.85rem;color:var(--mut)}
@media (max-width:480px){main{padding:16px 12px}th,td{padding:6px 5px;font-size:.82rem}}
footer{margin-top:2em;color:var(--mut);font-size:.8rem}@media print{body{background:#fff;color:#000}main{max-width:none;padding:0}.tile,.spark{break-inside:avoid}h2{break-after:avoid}}
"""


def _table(head: list[str], rows: list[list[str]], num: tuple[int, ...] = ()) -> str:
    """`num` — raqamli ustunlar (o'ngga tekislanadi). Hech bir qatorda qiymati yo'q ustun chiqarilmaydi."""
    keep = [i for i in range(len(head)) if i == 0 or any(str(r[i]) not in ("", "—") for r in rows)]
    def cell(tag: str, i: int, v) -> str:
        cls = " class='num'" if i in num else ""
        return f"<{tag}{cls}>{html.escape(str(v))}</{tag}>"
    body = "".join("<tr>" + "".join(cell("td", i, r[i]) for i in keep) + "</tr>" for r in rows)
    return f"<div class='tbl'><table><thead><tr>{''.join(cell('th', i, head[i]) for i in keep)}</tr></thead><tbody>{body}</tbody></table></div>"


def _step_note(s: dict, L: dict) -> str:
    return " · ".join(f"{L[k]}: {s[k]}" for k in ("owner", "metric", "due") if s.get(k) and s[k] != "—")


def _footer(m: dict) -> str:
    return m["L"]["footer_synthetic" if m["synthetic"] else "footer"]


def _goal_table(m: dict) -> list[list[str]]:
    """Bir nechta natija turi bo'lsagina: har birining o'z sarfi va narxi (ularni qo'shib bo'lmaydi)."""
    if len(m["by_goal"]) < 2:
        return []
    return [[_event_label(g["event"], m["L"]), _money(g["spend"], m), _fmt(g["conv"], 0) if g["event"] != ge.UPPER_FUNNEL else "—", _money(g["cpa"], m)]
            for g in m["by_goal"]]


def render_html(m: dict) -> str:
    L, e = m["L"], html.escape
    parts = [f"<h1>{e(L['title'])}: {e(m['name'])}</h1>"]
    if m["period"]:
        parts.append(f"<p class='meta'>{e(L['period'])}: {m['period'][0]} → {m['period'][1]} · {date.today().isoformat()}</p>")
    if m["synthetic"]:
        parts.append(f"<p><span class='banner'>{e(L['synthetic'])}</span></p>")
    parts.append(f"<h2>{e(L['kpi'])}</h2><div class='tiles'>" + "".join(
        f"<div class='tile {t['s']}'><div class='k'>{e(t['k'])}</div><div class='v'>{e(t['v'])}</div><div class='n'>{e(str(t['n']))}</div></div>" for t in _tiles(m)) + "</div>")
    if m["goal_note"]:
        parts.append(f"<p class='meta'>{e(m['goal_note'])}</p>")
    if _goal_table(m):
        parts.append(f"<h2>{e(L['by_goal'])}</h2>" + _table([L["result_kind"], L["spend"], L["conversions"], L["cpa"]], _goal_table(m), (1, 2, 3)))
    parts.append(f"<h2>{e(L['trend'])}</h2>")
    parts.append((_svg_trend(m, "spend", "--c1") + _svg_trend(m, "cpa", "--c2")) or f"<p>{e(L['no_data'])}</p>")
    parts.append(f"<h2>{e(L['channels'])}</h2>")
    parts.append(_table([L["platform"], L["spend"], L["conversions"], L["cpa"], L["ctr"]],
                        [[c["platform"], _money(c["spend"], m), _fmt(c["conv"], 0), _money(c["cpa"], m), _fmt(c["ctr"], 2, True)] for c in m["channels"]], (1, 2, 3, 4)) if m["channels"] else f"<p>{e(L['no_data'])}</p>")
    parts.append(f"<h2>{e(L['experiments'])}</h2>")
    parts.append(_table([L["experiments"], L["status"], L["verdict"], L["p_win"]],
                        [[x["name"], x["status"], x["verdict"], _fmt(x["p_win"], 0, True)] for x in m["experiments"]], (3,)) if m["experiments"] else f"<p>{e(L['no_experiments'])}</p>")
    parts.append(f"<h2>{e(L['creatives'])}</h2>")
    parts.append(_table([L["creative"], L["spend"], L["conversions"], L["cpa"], L["ctr"], ""],
                        [[c["name"], _money(c["spend"], m), _fmt(c["conv"], 0), _money(c["cpa"], m), _fmt(c["ctr"], 2, True),
                          L["min_sample"].format(n=MIN_CONV) if c["small_sample"] else ""] for c in m["creatives"][:10]], (1, 2, 3, 4)) if m["creatives"] else f"<p>{e(L['no_data'])}</p>")
    parts.append(f"<h2>{e(L['alerts'])}</h2>")
    parts.append("".join(f"<div class='alert {e(a['severity'])}'><span class='sev {e(a['severity'])}'>{e(a['severity_text'])}</span><b>{e(a['title'])}</b>"
                         + (f"<p>{e(a['evidence'])}</p>" if a["evidence"] else "") + "</div>" for a in m["alerts"]) or f"<p>{e(L['no_alerts'])}</p>")
    parts.append(f"<h2>{e(L['next_steps'])}</h2>")
    parts.append("<ol class='steps'>" + "".join(
        f"<li>{e(str(s.get('action') or ''))}" + (f"<br><span class='small'>{e(_step_note(s, L))}</span>" if _step_note(s, L) else "") + "</li>" for s in m["steps"]) + "</ol>"
        if m["steps"] else f"<p>{e(L['no_data'])}</p>")
    parts.append(f"<footer>{e(_footer(m))}</footer>")
    return (f"<!doctype html><html lang='{e(m['lang'])}'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(L['title'])} — {e(m['name'])}</title><style>{CSS}</style></head><body><main>{''.join(parts)}</main></body></html>")


def find_browser() -> str | None:
    """PDF uchun kompyuterda bor Chrome/Edge/Chromium. `TYRION_CHROME` bilan aniq yo'l berish mumkin."""
    env = os.environ.get("TYRION_CHROME")
    names = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "msedge", "chrome")
    pf = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    paths = [env, *(shutil.which(n) for n in names),
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
             *(str(Path(d) / rel) for d in pf if d for rel in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"))]
    return next((p for p in paths if p and Path(p).is_file()), None)


def to_pdf(html_path: str | Path, pdf_path: str | Path) -> str:
    """HTML hisobotni PDF qiladi. Brauzer topilmasa RuntimeError: HTML ni ochib Ctrl+P -> PDF qilish yetarli."""
    browser = find_browser()
    hint = "HTML faylni brauzerda oching va Ctrl+P → 'PDF sifatida saqlash' ni tanlang."
    if not browser:
        raise RuntimeError(f"Chrome yoki Edge topilmadi. {hint}")
    out = Path(pdf_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as prof:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={prof}", "--no-pdf-header-footer", f"--print-to-pdf={out}"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            cmd.append("--no-sandbox")  # Chrome root ostida sandbox bilan ishga tushmaydi; faqat o'zimiz yozgan lokal fayl ochiladi
        try:
            subprocess.run([*cmd, Path(html_path).resolve().as_uri()], capture_output=True, timeout=90, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError(f"PDF tayyorlanmadi ({exc.__class__.__name__}). {hint}") from exc
    if not out.is_file() or out.stat().st_size < 500:
        raise RuntimeError(f"PDF tayyorlanmadi. {hint}")
    return str(out)


def render_md(m: dict) -> str:
    L = m["L"]
    o = [f"# {L['title']}: {m['name']}", ""]
    if m["period"]:
        o.append(f"{L['period']}: {m['period'][0]} → {m['period'][1]}")
    if m["synthetic"]:
        o.append(f"**{L['synthetic']}**")
    o += ["", f"## {L['kpi']}", ""] + [f"- **{t['k']}:** {t['v']}" + (f" ({t['n']})" if t["n"] else "") for t in _tiles(m)]
    if m["goal_note"]:
        o += ["", m["goal_note"]]
    if _goal_table(m):
        o += ["", f"## {L['by_goal']}", "", f"| {L['result_kind']} | {L['spend']} | {L['conversions']} | {L['cpa']} |", "|---|---|---|---|"]
        o += ["| " + " | ".join(row) + " |" for row in _goal_table(m)]
    o += ["", f"## {L['channels']}", "", f"| {L['platform']} | {L['spend']} | {L['conversions']} | {L['cpa']} |", "|---|---|---|---|"]
    o += [f"| {c['platform']} | {_money(c['spend'], m)} | {_fmt(c['conv'], 0)} | {_money(c['cpa'], m)} |" for c in m["channels"]]
    o += ["", f"## {L['experiments']}", ""] + ([f"- {x['name']}: {x['verdict'] or x['status']} ({L['p_win'].lower()}: {_fmt(x['p_win'], 0, True)})" for x in m["experiments"]] or [L["no_experiments"]])
    o += ["", f"## {L['creatives']}", ""] + [f"{i}. {c['name']} — {L['cpa']} {_money(c['cpa'], m)}" + (f" ({L['min_sample'].format(n=MIN_CONV)})" if c["small_sample"] else "") for i, c in enumerate(m["creatives"][:10], 1)]
    o += ["", f"## {L['alerts']}", ""] + ([f"- **{a['severity_text']}: {a['title']}.** {a['evidence']}".rstrip() for a in m["alerts"]] or [L["no_alerts"]])
    o += ["", f"## {L['next_steps']}", ""]
    o += [f"{i}. {s.get('action') or ''}" + (f" ({_step_note(s, L)})" if _step_note(s, L) else "") for i, s in enumerate(m["steps"], 1)] or [L["no_data"]]
    o += ["", f"_{_footer(m)}_", ""]
    return "\n".join(o)


@tcore.clean_input_errors
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Mijoz hisoboti (HTML + Markdown)")
    ap.add_argument("--client")
    sys.path.insert(0, str(TOOLS))
    ap.add_argument("--root", default=str(tcore.clients_root()))
    ap.add_argument("--state"); ap.add_argument("--metrics"); ap.add_argument("--ledger"); ap.add_argument("--pulse")
    ap.add_argument("--lang", choices=["uz", "ru", "en"], default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--md")
    ap.add_argument("--pdf", help="PDF nusxa (kompyuterdagi Chrome yoki Edge bilan)")
    args = ap.parse_args(argv)
    cdir = Path(args.root) / args.client if args.client else None
    def pick(explicit, rel):
        """Aniq yo'l, aks holda mijoz papkasidagi kanonik joy (v8: data/metrics.v1.json, pulse/<sana>.json)."""
        if explicit or not cdir:
            return explicit
        cands = {"data/metrics.json": ["data/metrics.v1.json", "data/metrics.json"],
                 "outputs/pulse.json": ["pulse/*.json", "outputs/pulse.json"]}.get(rel, [rel])
        for c in cands:
            hits = sorted(cdir.glob(c))
            if hits:
                return str(hits[-1])
        return str(cdir / rel)
    sp = pick(args.state, "state.json")
    if not (sp and Path(sp).is_file()) and not args.metrics and not (cdir and (cdir / "data").is_dir()):
        print("xato: state.json yoki metrics topilmadi", file=sys.stderr)
        return 2
    state = _read_json(sp, {})
    state = state if isinstance(state, dict) else {}
    lang = args.lang or ("uz" if state.get("language") in (None, "uz_cyrillic", "uz") else state.get("language"))
    if lang not in ("uz", "ru", "en"):
        lang = "uz"
    metrics = _rows(_read_json(pick(args.metrics, "data/metrics.json"), []))
    try:
        model = build_model(state, metrics, _read_jsonl(pick(args.ledger, "ledger.jsonl")), _read_json(pick(args.pulse, "outputs/pulse.json"), []), lang)
    except ValueError as exc:
        print(f"xato: {exc}", file=sys.stderr)
        return 2
    for target in (args.out, args.md, args.pdf):
        if target:
            Path(target).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(render_html(model), encoding="utf-8")
    if args.md:
        Path(args.md).write_text(render_md(model), encoding="utf-8")
    if args.pdf:
        try:
            to_pdf(args.out, args.pdf)
        except RuntimeError as exc:
            print(f"xato: {exc}", file=sys.stderr)
            return 2
    print(json.dumps({"html": args.out, "md": args.md, "pdf": args.pdf, "lang": lang, "rows": len(metrics)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows cp1252 konsolida --help/hisobotdagi '→' kabi belgilar yiqilmasin
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
