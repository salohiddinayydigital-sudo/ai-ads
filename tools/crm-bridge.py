#!/usr/bin/env python3
"""crm-bridge.py — CRM lid sifati → Meta CAPI (Lead Quality Loop). Stdlib, 0 token.

Kirish: AmoCRM JSON, Bitrix24 JSON, generic/Google Sheets CSV.
Buyruqlar:
  report  --input F --format amocrm|bitrix24|csv --stage-map M.json   lead→qualified hisoboti
  payload --input F ... [--out P.json]                                 CAPI batch (dry-run, standart)
  send    --input F ... --dataset-id ID --confirm                      faqat --confirm + env META_CAPI_TOKEN

Xavfsizlik: PII (telefon, email, ism) hech qachon chop etilmaydi/log qilinmaydi — faqat SHA-256 xeshlar
payload'da. Consent yo'q lidlar tashlanadi. Standart rejim dry-run.

source_status: unverified — `action_source: "system_generated"` va `custom_data.lead_event_source`/
`event_source: "CRM"` maydonlari Meta rasmiy "Conversion Leads / CRM events" hujjatidan bu muhitda
tasdiqlanmadi (developers.facebook.com ochilmaydi); ishlatishdan oldin hujjat bilan solishtiring.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import tyrion_core as tcore  # noqa: E402

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

STAGES = ["Lead", "QualifiedLead", "Appointment", "Shown", "Purchase"]
EVENT_NAMES = {"Lead": "Lead", "QualifiedLead": "QualifiedLead", "Appointment": "Schedule", "Shown": "Shown", "Purchase": "Purchase"}
ACTION_SOURCE = "system_generated"  # unverified, modul docstring'iga qarang
TRUE = {"1", "true", "yes", "ha", "да", "y", "granted"}


def _load_capi():
    spec = importlib.util.spec_from_file_location("capi_utm_builder", TOOLS / "capi-utm-builder.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_norm(val: str) -> str:
    return hashlib.sha256((val or "").strip().lower().encode("utf-8")).hexdigest()


def normalize_phone(phone: str) -> str:
    """Faqat raqamlar; +998 / 998 / 9 xonali mahalliy / 0-bilan boshlanuvchi formatlar → 998XXXXXXXXX."""
    if re.search(r"\d\s*[eE]\s*\+?\d", str(phone or "")):
        return ""  # Excel "9,98901E+11" ko'rinishi: raqamlar yo'qolgan, noto'g'ri xesh yuborilmaydi
    d = re.sub(r"\D+", "", str(phone or ""))
    if d.startswith("00"):
        d = d[2:]
    if len(d) == 10 and d.startswith("0"):
        d = d[1:]
    if len(d) == 9:
        d = "998" + d
    return d


# Kuchli ajratgichdan kuchsiziga. Butun bo'lak bitta raqam bo'lsa ("90/123/45/67"), u bo'linmaydi.
_PHONE_SPLITS = (r"[^\W\d_]+|[;|\r\n]+|\s(?=\+)", r",\s+|\s[,/]\s|(?<=\d{9})\s+(?=\d{9})", r",", r"/")


def phone_numbers(raw: str) -> list[str]:
    """Bir katakdagi bir nechta raqam ("90 123 45 67, 97 700 11 22") alohida-alohida; juda qisqa yoki uzun yozuv telefon emas."""
    text = str(raw or "")
    if re.search(r"\d\s*[eE]\s*\+?\d", text):
        return []

    def read(chunk: str, level: int) -> list[str]:
        one = normalize_phone(chunk)
        if level == len(_PHONE_SPLITS):
            return [one] if 9 <= len(one) <= 15 else []
        if level and 11 <= len(one) <= 13:
            return [one]
        return [p for part in re.split(_PHONE_SPLITS[level], chunk) for p in read(part, level + 1)]

    return list(dict.fromkeys(read(text, 0)))


def _custom(fields: list, *keys: str) -> str:
    for f in fields or []:
        k = str(f.get("field_code") or f.get("field_name") or "").lower()
        if k in keys:
            vals = f.get("values") or []
            if vals:
                return str(vals[0].get("value", ""))
    return ""


def _amount(raw) -> tuple[float, bool]:
    """(summa, o'qilmadimi). "450 000", "1 500 000,00" kabi yozuvlar ham o'qiladi; bo'sh = 0; o'qib bo'lmasa jim 0 emas, belgi qo'yiladi."""
    if raw is None or str(raw).strip() == "":
        return 0.0, False
    val = tcore.parse_localized_number(raw)
    return (0.0, True) if val is None else (val, False)


def parse_amocrm(data: dict) -> list[dict]:
    leads = (data.get("_embedded") or {}).get("leads") or data.get("leads") or []
    out = []
    for l in leads:
        cf = l.get("custom_fields_values") or []
        value, bad = _amount(l.get("price"))
        out.append({
            "lead_id": str(l.get("id", "")), "stage": str(l.get("status_id", l.get("status", ""))),
            "value": value, "value_unreadable": bad, "phone": _custom(cf, "phone"), "email": _custom(cf, "email"),
            "first_name": str(l.get("name", "")).split(" ")[0], "city": _custom(cf, "city"),
            "consent": _custom(cf, "consent"), "campaign": _custom(cf, "utm_campaign"),
            "adset": _custom(cf, "utm_term"), "ad": _custom(cf, "utm_content"), "form": _custom(cf, "form"),
            "event_time": tcore.parse_epoch(l.get("updated_at") or l.get("created_at")),
            "meta_lead_id": _custom(cf, "meta_lead_id"),
        })
    return out


def parse_bitrix24(data: dict) -> list[dict]:
    rows = data.get("result") or []
    first = lambda arr: str((arr or [{}])[0].get("VALUE", ""))  # noqa: E731
    out = []
    for r in rows:
        value, bad = _amount(r.get("OPPORTUNITY"))
        out.append({
            "lead_id": str(r.get("ID", "")), "stage": str(r.get("STAGE_ID") or r.get("STATUS_ID") or ""),
            "value": value, "value_unreadable": bad, "phone": first(r.get("PHONE")), "email": first(r.get("EMAIL")),
            "first_name": str(r.get("NAME", "")), "city": str(r.get("CITY", "")),
            "consent": str(r.get("UF_CRM_CONSENT", "")), "campaign": str(r.get("UTM_CAMPAIGN", "")),
            "adset": str(r.get("UTM_TERM", "")), "ad": str(r.get("UTM_CONTENT", "")), "form": str(r.get("UF_CRM_FORM", "")),
            "event_time": tcore.parse_epoch(r.get("UF_CRM_EVENT_TS") or r.get("DATE_MODIFY") or r.get("DATE_CREATE")), "meta_lead_id": str(r.get("UF_CRM_META_LEAD_ID", "")),
        })
    return out


# CSV ustunlari: Tyrion nomi -> CRM eksportlarida uchraydigan EN/RU/UZ nomlar (qatorda birinchi to'ldirilgani olinadi).
CSV_COLUMNS: dict[str, tuple[str, ...]] = {
    "lead_id": ("lead_id", "lead id", "id", "id сделки", "id лида", "номер сделки", "lid id"),
    "stage": ("stage", "status", "этап сделки", "этап", "стадия сделки", "стадия", "статус сделки", "статус лида", "статус", "bosqich", "holat"),
    "value": ("value", "amount", "price", "opportunity", "бюджет сделки", "бюджет", "сумма сделки", "сумма", "summa", "narx"),
    "phone": ("phone", "phone number", "телефон", "рабочий телефон", "мобильный телефон", "telefon", "telefon raqami"),
    "email": ("email", "e-mail", "рабочий email", "рабочий e-mail", "личный email", "частный e-mail", "почта"),
    "first_name": ("first_name", "first name", "имя", "ism"),
    "city": ("city", "город", "shahar"),
    "consent": ("consent", "согласие", "согласие на обработку персональных данных", "rozilik"),
    "campaign": ("campaign", "utm_campaign", "utm campaign", "кампания", "kampaniya"),
    "adset": ("adset", "utm_term", "utm term"),
    "ad": ("ad", "utm_content", "utm content"),
    "form": ("form", "form_name", "форма", "название формы", "forma"),
    "event_time": ("event_time", "updated_at", "дата изменения", "дата редактирования", "дата последнего изменения", "closed_at", "дата закрытия",
                   "created_at", "дата создания", "sana"),
    "meta_lead_id": ("meta_lead_id", "leadgen_id", "facebook lead id"),
}


def _column(name: str) -> str:
    """"Бюджет, сум" / "Рабочий телефон (контакт)" -> "бюджет" / "рабочий телефон"."""
    return re.sub(r"\s+", " ", re.split(r"[,(\[]", name, maxsplit=1)[0]).strip(" .:₽$")


def parse_csv(path: Path) -> list[dict]:
    rows = [{**{_column(k): v for k, v in reversed(r.items()) if v}, **{k: v for k, v in r.items() if v}} for r in tcore.read_csv_dicts(path)]
    seen = {k for r in rows for k in r}
    if rows and not seen & set(CSV_COLUMNS["stage"]):
        raise ValueError(f"CSV'da bosqich ustuni topilmadi (kerak: stage / Этап сделки / Стадия / Статус / bosqich). Fayldagi ustunlar: {', '.join(sorted(seen))[:300]}")
    out = []
    for r in rows:
        lead = {field: next((r[n] for n in names if r.get(n)), "") for field, names in CSV_COLUMNS.items()}
        value, bad = _amount(lead["value"])
        out.append({**lead, "value": value, "value_unreadable": bad, "event_time": tcore.parse_epoch(lead["event_time"])})
    return out


def load_leads(path: Path, fmt: str) -> list[dict]:
    if fmt == "csv":
        return parse_csv(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    return parse_amocrm(data) if fmt == "amocrm" else parse_bitrix24(data)


def apply_stage_map(leads: list[dict], stage_map: dict) -> list[dict]:
    """CRM bosqichini kanonik bosqichga (STAGES) o'giradi; xaritada yo'qlari 'unmapped' bo'ladi."""
    out = []
    known = {str(k).strip().lower(): v for k, v in stage_map.items()}
    for l in leads:
        s = known.get(str(l["stage"]).strip().lower())
        s = s if isinstance(s, str) else None
        l = dict(l)
        l["canon"] = s if s in STAGES else None
        l["stage_known"] = s in STAGES or s == "ignore"
        out.append(l)
    return out


def build_payload(leads: list[dict], currency: str = "UZS") -> dict:
    """CAPI batch. Dedup: event_id = crm_<lead_id>_<Event>. Consent yo'q → tashlanadi. PII faqat xesh."""
    events, seen, skipped = [], set(), defaultdict(int)
    for l in leads:
        if l.get("canon") is None:
            skipped["unmapped_stage"] += 1
            continue
        if str(l.get("consent", "")).strip().lower() not in TRUE:
            skipped["no_consent"] += 1
            continue
        if l.get("value_unreadable"):
            skipped["unreadable_value"] += 1  # noto'g'ri summa yuborilgandan ko'ra umuman yuborilmagani yaxshi
            continue
        if not l.get("event_time"):
            skipped["no_event_time"] += 1  # vaqtsiz bitta hodisa Meta'da butun paketni rad ettiradi
            continue
        if not re.search(r"[A-Za-z0-9]", str(l["lead_id"])):
            skipped["no_lead_id"] += 1  # ID'siz hodisalar bitta event_id ga tushib, bir-birini "takror" deb o'chirardi
            continue
        name = EVENT_NAMES[l["canon"]]
        eid = f"crm_{re.sub(r'[^A-Za-z0-9]+', '', l['lead_id'])}_{name}"
        if eid in seen:
            skipped["duplicate"] += 1
            continue
        ud: dict = {}
        phones = phone_numbers(l.get("phone", ""))
        if phones:
            ud["ph"] = [sha256_norm(p) for p in phones]
        if l.get("email"):
            ud["em"] = [sha256_norm(l["email"])]
        if l.get("first_name"):
            ud["fn"] = [sha256_norm(l["first_name"])]
        if l.get("city"):
            ud["ct"] = [sha256_norm(l["city"])]
        ud["country"] = [sha256_norm("uz")]
        if l.get("meta_lead_id"):
            ud["lead_id"] = l["meta_lead_id"]
        if len(ud) <= 1:
            skipped["no_identifiers"] += 1
            continue
        seen.add(eid)
        ev = {
            "event_name": name, "event_time": int(l.get("event_time") or 0), "action_source": ACTION_SOURCE,
            "event_id": eid, "user_data": ud,
            "custom_data": {"lead_event_source": "CRM", "event_source": "crm", "stage": l["canon"]},
        }
        if l["canon"] == "Purchase" or l["value"]:
            ev["custom_data"].update({"value": round(l["value"], 2), "currency": currency})
        events.append(ev)
    return {"synthetic_note": "dry-run; PII xeshlangan", "data": events, "skipped": dict(skipped),
            "source_status": "unverified"}


def report(leads: list[dict]) -> dict:
    out: dict = {"label": "MEASURED_ACCOUNT_DATA (CRM eksporti)", "totals": {}}
    qual_set = {"QualifiedLead", "Appointment", "Shown", "Purchase"}

    def agg(key: str) -> list[dict]:
        g: dict = defaultdict(lambda: {"leads": 0, "qualified": 0, "purchases": 0, "revenue": 0.0})
        for l in leads:
            if l.get("canon") is None:
                continue
            b = g[l.get(key) or "(yo'q)"]
            b["leads"] += 1
            b["qualified"] += l["canon"] in qual_set
            if l["canon"] == "Purchase":
                b["purchases"] += 1
                b["revenue"] += l["value"]
        rows = []
        for k, b in sorted(g.items()):
            rows.append({key: k, **b, "revenue": round(b["revenue"], 2),
                         "lead_to_qualified": round(b["qualified"] / b["leads"], 4) if b["leads"] else None})
        return rows

    for dim in ("campaign", "adset", "ad", "form"):
        out[f"by_{dim}"] = agg(dim)
    n = sum(1 for l in leads if l.get("canon"))
    q = sum(1 for l in leads if l.get("canon") in qual_set)
    out["totals"] = {"leads": n, "qualified": q, "lead_to_qualified": round(q / n, 4) if n else None,
                     "unmapped": sum(1 for l in leads if not l.get("canon")),
                     "unreadable_values": sum(1 for l in leads if l.get("value_unreadable"))}
    missing = Counter(str(l.get("stage") or "(bo'sh)") for l in leads if not l.get("stage_known", True))
    if missing:
        out["unmapped_stages"] = dict(missing.most_common(20))
        out["note"] = "unmapped_stages dagi bosqichlar --stage-map da yo'q: qo'shing (kerak emasini \"ignore\" qiling), aks holda bu lidlar hisobga kirmaydi."
    return out


def send(payload: dict, dataset_id: str, version: str = "v26.0") -> dict:
    token = os.environ.get("META_CAPI_TOKEN", "")
    if not token:
        return {"error": "META_CAPI_TOKEN env o'rnatilmagan"}
    body = json.dumps({"data": payload["data"]}).encode()
    req = urllib.request.Request(f"https://graph.facebook.com/{version}/{dataset_id}/events?access_token={token}",
                                 data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310
            return {"status": r.status, "events_sent": len(payload["data"])}
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}"}
    except urllib.error.URLError as e:
        return {"error": f"tarmoq: {type(e.reason).__name__}"}


@tcore.clean_input_errors
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="CRM → Meta CAPI lid sifati ko'prigi")
    ap.add_argument("cmd", choices=["report", "payload", "send"])
    ap.add_argument("--input", required=True)
    ap.add_argument("--format", choices=["amocrm", "bitrix24", "csv"], default="csv")
    ap.add_argument("--stage-map", required=True, help="JSON: CRM bosqich → Lead|QualifiedLead|Appointment|Shown|Purchase")
    ap.add_argument("--currency", default="UZS")
    ap.add_argument("--out")
    ap.add_argument("--dataset-id")
    ap.add_argument("--confirm", action="store_true")
    a = ap.parse_args(argv)
    try:
        leads = apply_stage_map(load_leads(Path(a.input), a.format), json.loads(Path(a.stage_map).read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError) as e:
        print(f"xato: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    if a.cmd == "report":
        print(json.dumps(report(leads), ensure_ascii=False, indent=2))
        return 0
    payload = build_payload(leads, a.currency)
    if a.cmd == "payload" or not a.confirm:
        if a.cmd == "send":
            payload["dry_run"] = True
            payload["note"] = "--confirm berilmadi: yuborilmadi"
        if a.out:
            Path(a.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    if not a.dataset_id:
        print("xato: --dataset-id kerak", file=sys.stderr)
        return 2
    res = send(payload, a.dataset_id)
    print(json.dumps(res))
    return 2 if "error" in res else 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows cp1252 konsolida --help/hisobotdagi '→' kabi belgilar yiqilmasin
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
