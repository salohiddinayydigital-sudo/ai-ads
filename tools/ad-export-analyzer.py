#!/usr/bin/env python3
"""Tyrion v10.2 Ad Export Analyzer & Breakdown Effect Engine (0 token).

Yangi imkoniyatlar (Audit #1 va #2 yechimi):
1. `account_currency` va ko'p valyutali (`USD`, `UZS`, `EUR`, `KZT`) aniqlik — valyutani ko'r-ko'rona USD deb belgilamaydi.
2. Konversiya oilalarini (`PURCHASE`, `LEAD`, `CALL`, `MESSAGING`, `UNSPECIFIED`) ajratish — turli maqsaddagi
   kampaniyalarni (masalan, Xarid va Lid) bitta "Blended CPA" qozoniga aralashtirib yuborishning oldini oladi (`summary_by_conversion_family`).
3. `analyze`          : Meta / Google / Telegram / Yandex CSV yoki JSON eksportini (EN/RU/UZ sarlavhalar) o'qib,
                        kunlik va kesim qatorlarini jamlab, eng chuqur daraja (reklama > ad set > kampaniya) bo'yicha Kill / Watch / Keep / Scale jadvalini,
                        har qarorning statistik dalil kuchini va isrof bo'lgan sarfni chiqaradi.
                        `--target-cpa` berilmasa maqsad o'ylab topilmaydi: akkauntning o'z o'rtacha CPA'si bilan solishtiriladi.
4. `breakdown-effect` : Meta Ads'dagi "Breakdown Effect" (Marginal vs Average CPA) tuzog'ini aniqlaydi (to'qima prognozsiz).

Ishlatish:
  python3 tools/ad-export-analyzer.py analyze --file examples/demo-brand/assets/meta_performance.json --target-cpa 15 --breakeven-roas 2.5
  python3 tools/ad-export-analyzer.py analyze --file export.json --primary-conversion purchase --currency UZS
  python3 tools/ad-export-analyzer.py breakdown-effect --seg-a-name "Instagram Reels" --seg-a-spend 750 --seg-a-conv 50 --seg-b-name "Facebook Feed" --seg-b-spend 150 --seg-b-conv 12
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
import unicodedata
from datetime import date as _date
from pathlib import Path
from typing import Any
import goal_events as ge
import tyrion_core as tcore

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # pragma: no cover
            pass


class ExportFormatError(ValueError):
    """Eksport fayli tahlil qilib bo'lmaydigan shaklda (spend ustuni yo'q, bo'sh fayl va h.k.). CLI exit kodi: 2."""


class TargetCurrencyError(ExportFormatError):
    """Maqsad CPA boshqa valyutada berilganga o'xshaydi. `currency` — eksportning haqiqiy valyutasi."""

    def __init__(self, message: str, currency: str) -> None:
        super().__init__(message)
        self.currency = currency


def _num(val: object, default: float = 0.0) -> float:
    parsed = tcore.parse_localized_number(val)
    return default if parsed is None else parsed


# --- Sarlavha normallashtirish -------------------------------------------------------------------------------------
# Kanonik maydon -> normallashtirilgan sarlavha taxalluslari (ro'yxat tartibi = ustuvorlik).
# Normallashtirish: registr, bo'shliq, qavs ichidagi izoh va valyuta qo'shimchasi olib tashlanadi, `_`/`-` bo'shliqqa aylanadi.
HEADER_ALIASES: dict[str, list[str]] = {
    # Ierarxiya alohida saqlanadi: uchala ustun ham bo'lsa, qaror eng chuqur darajada (reklama) chiqadi.
    "ad": ["ad name", "ad title", "название объявления", "объявление", "заголовок объявления", "reklama nomi", "e'lon nomi"],
    "adset": [
        "ad set name", "adset name", "ad set", "ad group name", "ad group", "adgroup name", "название группы объявлений",
        "группа объявлений", "название группы", "reklama guruhi", "reklama guruhi nomi", "guruh nomi",
    ],
    "campaign": ["campaign name", "campaign", "название кампании", "кампания", "kampaniya nomi", "kampaniya"],
    "search_term": ["search term", "search query", "search terms", "поисковый запрос", "qidiruv so'rovi"],
    "name": ["name", "title", "название", "nomi"],
    "spend": [
        "spend", "amount spent", "cost", "spent", "total spend", "budget spent", "total cost", "расход", "расходы", "затраты",
        "потрачено", "сумма расходов", "сумма затрат", "потраченная сумма", "израсходовано", "стоимость", "расход с ндс",
        "расход руб", "sarflangan summa", "sarf", "xarajat", "sarflangan",
    ],
    "conversions": [
        "conversions", "results", "conversion", "conv", "actions", "all conversions", "конверсии", "результаты",
        "результат", "достижения целей", "количество конверсий", "natijalar", "natija", "konversiyalar",
    ],
    "purchases": ["purchases", "purchase", "website purchases", "покупки", "покупки на сайте", "заказы", "xaridlar"],
    "leads": ["leads", "lead", "website leads", "on facebook leads", "лиды", "заявки", "lidlar"],
    # Qo'ng'iroq va Direct kampaniyalari: bu ustunlar ham natija (o'qilmasa "0 natija, o'chiring" degan yolg'on chiqadi)
    "calls": ["phone calls placed", "calls placed", "phone calls", "calls", "click to call", "совершенные телефонные звонки", "телефонные звонки",
              "совершенные звонки", "звонки", "qo'ng'iroqlar", "qo'ng'iroq"],
    "messages": ["messaging conversations started", "messaging conversations started 7 day", "conversations started", "new messaging conversations",
                 "messages", "начатые переписки", "начало переписки", "начатые переписки в сообщениях", "новые переписки", "переписки", "сообщения",
                 "boshlangan yozishmalar", "yozishmalar", "xabarlar"],
    "call_20s": ["20 second phone calls", "20 second calls", "phone calls 20 seconds", "20 секундные звонки", "20 секундные телефонные звонки",
                 "звонки длительностью 20 секунд", "звонки от 20 секунд"],
    "call_60s": ["60 second phone calls", "60 second calls", "phone calls 60 seconds", "60 секундные звонки", "60 секундные телефонные звонки",
                 "звонки длительностью 60 секунд", "звонки от 60 секунд"],
    "revenue": [
        "revenue", "purchase value", "purchases conversion value", "website purchases conversion value",
        "conversion value", "conv value", "conversions value", "total conversion value", "доход", "выручка",
        "ценность конверсий", "ценность конверсии покупки", "сумма конверсий", "доходы", "daromad", "tushum",
    ],
    "impressions": ["impressions", "impr", "views", "показы", "просмотры", "ko'rsatishlar", "ko'rishlar"],
    "clicks": [
        "clicks", "link clicks", "inline link clicks", "clicks all", "клики", "клики по ссылке", "переходы",
        "клики все", "bosishlar", "havola bosishlari",
    ],
    "reach": ["reach", "охват", "qamrov"],
    "frequency": ["frequency", "avg frequency", "частота", "chastota"],
    "roas": ["roas", "purchase roas", "website purchase roas", "return on ad spend", "рентабельность инвестиций в рекламу roas"],
    "ctr": ["ctr", "link click through rate", "click through rate"],
    "cpm": ["cpm", "avg cpm"],
    "currency": ["currency", "account currency", "currency code", "валюта", "код валюты", "valyuta"],
    "conversion_family": ["conversion family"],
    "conversion_action_type": [
        "conversion action type", "result type", "result indicator", "optimization goal", "conversion action",
        "conversion action name", "тип результата", "индикатор результата", "цель оптимизации",
    ],
    "conversions_by_family": ["conversions by family"],
    "date_start": ["reporting starts", "date start", "day", "date", "дата начала отчетности", "начало отчетного периода", "день", "дата"],
    "date_end": ["reporting ends", "date stop", "date end", "дата окончания отчетности", "окончание отчетного периода"],
    # Hosila ko'rsatkichlar: tanilgan, lekin qayta hisoblanadi (unmapped emas)
    "cpa": ["cpa", "cost per result", "cost per conversion", "cost conv", "cost per purchase", "cost per lead",
            "цена конверсии", "цена цели", "цена за результат", "цена за лид"],
}
_ENTITY_LEVELS = ("search_term", "ad", "adset", "campaign")  # chuqurdan yuqoriga
_ALIAS_INDEX: dict[str, tuple[str, int]] = {
    alias: (field, rank) for field, aliases in HEADER_ALIASES.items() for rank, alias in enumerate(aliases)
}
_CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "₽": "RUB", "£": "GBP", "₸": "KZT", "₴": "UAH", "сум": "UZS", "so'm": "UZS", "руб": "RUB", "тг": "KZT", "тенге": "KZT"}
_CURRENCY_RE = re.compile(r"(?:[\(\[]\s*|[,\-–—/]\s*|\s)([A-Za-z]{3}|[$€₽£₸₴]|сум|руб|тг|тенге|so['ʻʼ’‘`]m)\.?\s*[\)\]]?\s*$", re.I)
_BRACKET_RE = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_KNOWN_CCY = {"USD", "EUR", "UZS", "RUB", "KZT", "GBP", "UAH", "TRY", "AED", "INR", "BRL", "JPY", "PLN", "CAD", "AUD", "TON", "KGS", "AZN", "GEL"}


def normalize_header(header: object) -> tuple[str, str | None]:
    """Sarlavhani (kalit, valyuta) ga ajratadi: "Amount spent (USD)" -> ("amount spent", "USD")."""
    text = unicodedata.normalize("NFKC", str(header or "")).replace("\ufeff", "").strip()
    currency: str | None = None
    m = _CURRENCY_RE.search(text)
    if m:
        tok = re.sub(r"[ʻʼ’‘`]", "'", m.group(1))
        cand = _CURRENCY_SYMBOLS.get(tok.lower(), _CURRENCY_SYMBOLS.get(tok)) or tok.upper()
        if cand in _KNOWN_CCY or tok in _CURRENCY_SYMBOLS or tok.lower() in _CURRENCY_SYMBOLS:
            currency = cand
    else:
        for inner in re.findall(r"[\(\[]\s*([A-Za-z]{3})\s*[\)\]]", text):
            if inner.upper() in _KNOWN_CCY:
                currency = inner.upper()
    # qavs ichidagi izohlar ("(cost per 1,000 impressions)", "(USD)") olib tashlanadi
    base = _BRACKET_RE.sub(" ", text)
    base = re.sub(r"[ʻʼ’‘`]", "'", base)
    key = re.sub(r"[^\w']+", " ", base.lower().replace("_", " ").replace("ё", "е")).strip()
    key = re.sub(r"\s+", " ", key)
    if currency and key.endswith(" " + currency.lower()):
        key = key[: -(len(currency) + 1)].strip()
    for suffix in (" руб", " usd", " uzs", " eur", " rub", " kzt"):
        if key.endswith(suffix) and key[: -len(suffix)] in _ALIAS_INDEX:
            if currency is None:
                currency = suffix.strip().upper() if suffix.strip() != "руб" else "RUB"
            key = key[: -len(suffix)]
            break
    return key, currency


# Bitta reklamani bir nechta qatorga bo'ladigan kesimlar (normalize_header shaklida). Qiymati alohida obyekt emas, obyektning bir bo'lagi.
BREAKDOWN_HEADERS = {
    "age", "gender", "placement", "platform position", "publisher platform", "device platform", "impression device", "conversion device", "device",
    "region", "dma region", "country", "time of day", "hour", "hour of day", "day of the week", "hourly stats aggregated by advertiser time zone",
    "возраст", "пол", "плейсмент", "место размещения", "платформа устройства", "устройство", "устройство показа", "тип устройства", "регион",
    "страна", "время суток", "час", "день недели", "yosh", "jins", "joylashuv", "qurilma", "hudud", "viloyat", "mamlakat", "soat",
}
_META_APPS = {"facebook", "instagram", "messenger", "audience network", "audience_network", "threads", "whatsapp", "unknown", ""}


def breakdown_columns(headers: list[str], rows: list[dict]) -> list[str]:
    out = []
    for h in headers:
        key = normalize_header(h)[0]
        # "Platform" umumiy jadvalda reklama tizimini (meta, google) bildiradi: faqat Meta ilovalari bo'lsa kesim
        apps = key in ("platform", "платформа") and {str(r.get(h) or "").strip().lower() for r in rows} <= _META_APPS
        if (key in BREAKDOWN_HEADERS or apps) and any(str(r.get(h) or "").strip() for r in rows):
            out.append(h)
    return out


def id_columns(headers: list[str]) -> list[str]:
    ids = {"ad id", "ad set id", "adset id", "ad group id", "campaign id", "идентификатор объявления", "идентификатор группы объявлений",
           "идентификатор кампании", "номер кампании", "номер группы", "номер объявления"}
    return [h for h in headers if normalize_header(h)[0] in ids]


def map_headers(headers: list[str]) -> tuple[dict[str, str], dict[str, str | None], list[str]]:
    """Asl sarlavhalarni kanonik maydonlarga moslaydi. (asl->kanonik, asl->valyuta, tanilmaganlar)."""
    best: dict[str, tuple[int, str]] = {}
    ccy: dict[str, str | None] = {}
    for h in headers:
        key, currency = normalize_header(h)
        ccy[h] = currency
        hit = _ALIAS_INDEX.get(key)
        if hit and (hit[0] not in best or hit[1] < best[hit[0]][0]):
            best[hit[0]] = (hit[1], h)
    chosen = {orig: field for field, (_, orig) in best.items() for orig in [orig]}
    unmapped = [h for h in headers if h not in chosen and str(h).strip()]
    return chosen, ccy, unmapped


def _decode_bytes(raw: bytes) -> str:
    return tcore.decode_text(raw)


def detect_delimiter(header_line: str) -> str:
    best, best_n = ",", 1
    for d in (",", ";", "\t", "|"):
        try:
            n = len(next(csv.reader([header_line], delimiter=d)))
        except (csv.Error, StopIteration):
            continue
        if n > best_n:
            best, best_n = d, n
    return best


_SPEND_KEYS = set(HEADER_ALIASES["spend"])
_TOTAL_ROW_RE = re.compile(
    r"^\s*(?:grand\s+total|totals?|всего|итого|общий\s+итог|jami|umumiy)\s*(?:$|[:\-–—(])", re.IGNORECASE)

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    "янв": 1, "фев": 2, "мар": 3, "апр": 4, "мая": 5, "май": 5, "июн": 6, "июл": 7, "авг": 8, "сен": 9, "окт": 10, "ноя": 11, "дек": 12,
    "yan": 1, "fev": 2, "iyun": 6, "iyul": 7, "avg": 8, "sen": 9, "okt": 10, "noy": 11, "dek": 12,
}
_DATE_TOKEN_RE = re.compile(
    r"\d{4}-\d{1,2}-\d{1,2}|\d{1,2}\.\d{1,2}\.\d{4}"
    r"|[A-Za-zА-Яа-яЁё]{3,}\.?\s+\d{1,2},?\s+\d{4}|\d{1,2}[\s-]+[A-Za-zА-Яа-яЁё]{3,}\.?,?\s+\d{4}")


def parse_loose_date(raw: object) -> str | None:
    """ISO sana: `2026-12-01`, `01.12.2026`, `Dec 1, 2026`, `December 1, 2026`, `1 декабря 2026 г.`, `1-dekabr 2026`."""
    text = str(raw or "").strip()
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if m:
        y, mo, d = (int(x) for x in m.groups())
    elif (m := re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})", text)):
        d, mo, y = (int(x) for x in m.groups())
    else:
        m = re.match(r"^([^\W\d_]{3,})\.?\s+(\d{1,2}),?\s+(\d{4})", text)
        if m:
            word, d, y = m.group(1), int(m.group(2)), int(m.group(3))
        else:
            m = re.match(r"^(\d{1,2})[\s-]+([^\W\d_]{3,})\.?,?\s+(\d{4})", text)
            if not m:
                return None
            word, d, y = m.group(2), int(m.group(1)), int(m.group(3))
        w = word.lower()
        mo = _MONTHS.get(w[:4]) or _MONTHS.get(w[:3]) or 0
    try:
        return _date(y, mo, d).isoformat()
    except ValueError:
        return None


def _preamble_period(lines: list[str]) -> tuple[str, str] | None:
    """Google Ads eksporti sarlavha ustidagi satrlarda hisobot davrini yozadi."""
    for ln in lines:
        found = [d for d in (parse_loose_date(t) for t in _DATE_TOKEN_RE.findall(ln)) if d]
        if len(found) >= 2 and found[0] <= found[1]:
            return found[0], found[1]
        if len(found) == 1:
            return found[0], found[0]
    return None


_COMMA_DECIMAL_RE = re.compile(r"^-?\d{1,3}(?:[ \u00a0\u202f.]?\d{3})*,(?:\d{1,2}|\d{4,})\s*%?$")
_DOT_DECIMAL_RE = re.compile(r"^-?\d{1,3}(?:[ ,\u00a0\u202f]?\d{3})*\.(?:\d{1,2}|\d{4,})\s*%?$")


def _apply_decimal_convention(rows: list[dict], delim: str) -> None:
    """Vergul-o'nlik fayllarda "2,035" = 2.035 va "1.234" = 1234 (aks holda chastota/CPM 1000 barobar xato o'qilardi).

    Faqat bir xil belgi butun faylda isbotlansa qo'llanadi: kamida bitta aniq vergul-o'nlik katak bor va bironta ham
    aniq nuqta-o'nlik katak yo'q."""
    if delim == ",":
        return
    cells = [str(v).strip() for r in rows for v in r.values() if v]
    if not any(_COMMA_DECIMAL_RE.match(c) for c in cells) or any(_DOT_DECIMAL_RE.match(c) for c in cells):
        return
    for r in rows:
        for k, v in r.items():
            c = str(v).strip()
            if re.match(r"^-?\d{1,3}(?:[ \u00a0\u202f]\d{3})*,\d{3}\s*%?$", c):
                r[k] = re.sub(r"[ \u00a0\u202f]", "", c).replace(",", ".")
            elif re.match(r"^-?\d{1,3}(?:\.\d{3})+\s*%?$", c):
                r[k] = c.replace(".", "")


def _is_total_row(row: dict) -> bool:
    """`Total: Account`, `Итого`, `Jami` — qaysi ustunda turishidan qat'i nazar (Google uni birinchi ustunga yozadi)."""
    for v in list(row.values())[:4]:
        text = str(v or "").strip()
        if text and _TOTAL_ROW_RE.match(text):
            return True
    return False


def summary_row(rows: list[dict], spend_col: str, name_cols: list[str]) -> dict | None:
    """Meta "summary row": nom ustunlari bo'sh, sarf esa qolganlarning yig'indisi. Qo'shilsa sarf ikki baravar chiqadi."""
    blank = [r for r in rows if not any(str(r.get(c) or "").strip() for c in name_cols)] if name_cols and len(rows) > 1 else []
    if len(blank) != 1:
        return None
    rest = sum(_num(r.get(spend_col)) for r in rows if r is not blank[0])
    if len(rows) == 2 and round(_num(blank[0].get(spend_col)), 2) != round(rest, 2):  # bitta kampaniya: jami aynan teng bo'lishi kerak
        return None
    return blank[0] if rest > 0 and abs(_num(blank[0].get(spend_col)) - rest) <= max(0.02 * rest, 0.05) else None


def _parse_csv_text(text: str) -> tuple[list[dict], tuple[str, str] | None]:
    text = text.replace("\ufeff", "")
    lines = text.splitlines()
    # Sarlavha qatori: birinchi 12 qator ichida spend taxallusi bor qator (Google Ads oldidan sarlavha/sana qatorlari qo'yadi)
    start = None
    nonblank = [(i, ln) for i, ln in enumerate(lines) if ln.strip()]
    for i, ln in nonblank[:12]:
        delim = detect_delimiter(ln)
        cells = next(csv.reader([ln], delimiter=delim), [])
        if any(normalize_header(c)[0] in _SPEND_KEYS for c in cells):
            start = i
            break
    if start is None:
        if not nonblank:
            raise ExportFormatError("Eksport fayli bo'sh.")
        start = nonblank[0][0]
    delim = detect_delimiter(lines[start])
    reader = csv.reader(io.StringIO("\n".join(lines[start:])), delimiter=delim)
    try:
        headers = [h.strip() for h in next(reader)]
    except StopIteration:
        raise ExportFormatError("Eksport fayli bo'sh.") from None
    rows: list[dict] = []
    for cells in reader:
        if not any(c.strip() for c in cells):
            continue
        rows.append({h: (cells[i].strip() if i < len(cells) else "") for i, h in enumerate(headers)})
    _apply_decimal_convention(rows, delim)
    return rows, _preamble_period(lines[:start])


def load_export(path: Path) -> tuple[list[dict], tuple[str, str] | None]:
    """(qatorlar, hisobot davri yoki None). Davr faqat Google uslubidagi sarlavha-usti satridan olinadi."""
    if not path.is_file():
        raise FileNotFoundError(f"Fayl topilmadi: {path}")
    if path.stat().st_size > tcore.MAX_FILE_BYTES:
        raise ValueError(f"Fayl hajmi ruxsat etilgan 25 MB chegaradan katta: {path.stat().st_size} bayt")
    if path.stat().st_size == 0:
        raise ExportFormatError("Eksport fayli bo'sh.")
    raw_bytes = path.read_bytes()
    if raw_bytes[:4] == b"PK\x03\x04":
        raise ExportFormatError("Bu Excel (.xlsx) fayl. Ads Manager'da 'Export table data' → CSV tanlang yoki Excel'da 'CSV UTF-8' qilib saqlang.")
    text = _decode_bytes(raw_bytes)
    if path.suffix.lower() == ".json":
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ExportFormatError(f"JSON o'qib bo'lmadi: {exc.msg} (qator {exc.lineno})") from None
        if isinstance(raw, list):
            return raw, None
        if isinstance(raw, dict):
            for k in ("campaigns", "ad_sets", "adsets", "ads", "rows", "data"):
                if isinstance(raw.get(k), list):
                    return raw[k], None
            return [raw], None
        raise ExportFormatError("JSON ildizi ro'yxat yoki obyekt bo'lishi shart.")
    return _parse_csv_text(text)


def load_rows(path: Path) -> list[dict]:
    return load_export(path)[0]


def _canonical_row(row: dict, mapping: dict[str, str] | None = None, ccy: dict[str, str | None] | None = None) -> dict:
    """Asl satrni kanonik kalitli lug'atga aylantiradi (mapping berilmasa shu satr sarlavhalaridan tuziladi)."""
    if mapping is None or ccy is None:
        mapping, ccy, _ = map_headers([str(k) for k in row.keys()])
    out: dict[str, Any] = {}
    header_ccy: str | None = None
    for orig, field in mapping.items():
        if orig in row:
            out[field] = row[orig]
        if field == "spend" and ccy.get(orig):
            header_ccy = ccy[orig]
    if header_ccy and not str(out.get("currency") or "").strip():
        out["currency"] = header_ccy
    return out


_FAMILY_FIELD = {"PURCHASE": "purchases", "LEAD": "leads", "CALL": "calls", "MESSAGING": "messages"}
_CONTACT = ("CALL", "MESSAGING")
FAMILIES = tuple(f.lower() for f in _FAMILY_FIELD)
RESULT_FIELDS = ("conversions", *_FAMILY_FIELD.values(), "conversions_by_family")
_CALL_RE = re.compile(r"call_placed|calls? placed|quality_call|phone[ _]?calls?|click_to_call|^calls?$|звон|qo'ng'iroq")
# Meta "Results" kampaniya maqsadiga bog'liq: trafik kampaniyasida natija = havola bosish. Ularni CPA bilan baholab bo'lmaydi.
_UPPER_FUNNEL_TOKENS = ("link_click", "landing_page_view", "reach", "impression", "post_engagement", "page_engagement",
                        "video_view", "thruplay", "like", "profile_visit", "ad_recall")
UPPER_FUNNEL = "UPPER_FUNNEL"


def _family_from_action(action_type: str) -> str:
    if not action_type:
        return ""
    if "purchase" in action_type or "покупк" in action_type:
        return "PURCHASE"
    if "lead" in action_type or "лид" in action_type or "complete_registration" in action_type:
        return "LEAD"
    if _CALL_RE.search(action_type):
        return "CALL"
    if "messaging" in action_type or "conversation" in action_type or "contact" in action_type or "переписк" in action_type:
        return "MESSAGING"
    if any(t in action_type.replace(" ", "_") for t in _UPPER_FUNNEL_TOKENS):
        return UPPER_FUNNEL
    return ""


def _infer_conversion_family(row: dict[str, Any], primary_conversion: str = "auto") -> tuple[str, int, str]:
    """Satrdagi konversiya oilasini (PURCHASE, LEAD, CALL, MESSAGING, UPPER_FUNNEL, UNSPECIFIED, NONE) va sonini aniqlaydi.

    `row` — kanonik kalitli satr (`_canonical_row` natijasi). Oila ma'lum bo'lsa, 0 konversiyali satr ham o'sha oilada
    qoladi: aks holda uning sarfi oila CPA'sidan tushib qolib, CPA sun'iy arzon ko'rinadi."""
    req = str(primary_conversion or "auto").strip().lower()
    by_fam = row.get("conversions_by_family")
    if isinstance(by_fam, dict) and req in FAMILIES:
        fam_key = req.upper()
        return fam_key, int(_num(by_fam.get(fam_key, 0))), f"filtered:{req}"

    action_type = str(row.get("conversion_action_type") or "").strip().lower()
    explicit = str(row.get("conversion_family") or "").strip().upper() or _family_from_action(action_type)
    own = {fam: int(round(_num(row.get(fld)))) for fam, fld in _FAMILY_FIELD.items() if fld in row}
    generic = int(round(_num(row.get("conversions")))) if "conversions" in row else None

    if req in FAMILIES:
        target = req.upper()
        if target in own:
            return target, own[target], f"column:{_FAMILY_FIELD[target]}"
        if explicit and explicit not in (target, "NONE"):
            return "EXCLUDED", 0, f"excluded_non_{req}"
        return target, generic or 0, action_type or "direct_field"

    if explicit and explicit != "NONE":
        count = own.get(explicit) if generic is None else generic
        return explicit, int(count or 0), action_type or "direct_field"
    # Indikator yo'q, lekin "Results" qo'ng'iroq yoki yozishma ustuni bilan bir xil: kampaniya o'shanga optimallangan
    same = next((fam for fam in _CONTACT if generic and own.get(fam) == generic), None)
    if same:
        return same, generic or 0, f"column:{_FAMILY_FIELD[same]}"
    # Voronkaning eng chuqur hodisasi ustun: xarid > lid > umumiy "Results"
    for fam in ("PURCHASE", "LEAD"):
        if own.get(fam):
            return fam, own[fam], f"column:{_FAMILY_FIELD[fam]}"
    if generic:
        return "UNSPECIFIED", generic, action_type or "direct_field"
    contact = max(_CONTACT, key=lambda fam: own.get(fam, 0))
    if own.get(contact):
        return contact, own[contact], f"column:{_FAMILY_FIELD[contact]}"
    if len(own) == 1:
        return next(iter(own)), 0, "column"
    return "NONE", 0, action_type or "none"


def _opt(c: dict, field: str) -> float | None:
    return tcore.parse_localized_number(c.get(field))


def normalize_row(
    row: dict,
    idx: int,
    primary_conversion: str = "auto",
    default_currency: str = "USD",
    mapping: dict[str, str] | None = None,
    ccy: dict[str, str | None] | None = None,
) -> dict:
    return _item(_canonical_row(row, mapping, ccy), idx, primary_conversion, default_currency)


_SUMMED = ("spend", "conversions", *_FAMILY_FIELD.values(), "call_20s", "call_60s", "revenue", "impressions", "clicks")
_NOT_ADDITIVE = ("frequency", "reach", "roas", "ctr", "cpm", "cpa")  # kunlar yoki segmentlar bo'yicha qo'shib bo'lmaydi


def _merge_rows(parts: list[dict]) -> dict:
    """Bitta reklamaning kunlik yoki kesim qatorlari -> bitta qator. Qaror obyekt bo'yicha chiqadi: bir kunlik 0 natija "o'chiring" degani emas."""
    if len(parts) == 1:
        return parts[0]
    out: dict[str, Any] = {}
    for c in parts:
        for k, v in c.items():
            if k not in _NOT_ADDITIVE and k not in _SUMMED and not str(out.get(k) or "").strip():
                out[k] = v
    for k in _SUMMED:
        if any(k in c for c in parts):
            out[k] = sum(_num(c.get(k)) for c in parts)
    actions: dict[str, float] = {}
    for c in parts:
        a = str(c.get("conversion_action_type") or "").strip()
        if a:
            actions[a] = actions.get(a, 0.0) + _num(c.get("conversions"))
    if actions:
        out["conversion_action_type"] = max(actions, key=lambda a: actions[a])
    by_fam = [c["conversions_by_family"] for c in parts if isinstance(c.get("conversions_by_family"), dict)]
    if by_fam:
        out["conversions_by_family"] = {f: sum(_num(d.get(f)) for d in by_fam) for d0 in by_fam for f in d0}
    starts = [d for d in (parse_loose_date(c.get("date_start")) for c in parts) if d]
    ends = [d for d in (parse_loose_date(c.get("date_end")) or parse_loose_date(c.get("date_start")) for c in parts) if d]
    if starts:
        out["date_start"], out["date_end"] = min(starts), max(ends)
    return out


def _group_rows(rows: list[dict], canon: list[dict], breakdowns: list[str], ids: list[str]) -> list[list[int]]:
    """Qaysi qatorlar bitta obyektniki. Kun yoki kesim bilan farqlansa bitta; nomi, davri va kesimi bir xil bo'lsa, bular boshqa-boshqa obyekt."""
    groups: list[tuple[set, list[int]]] = []
    index: dict[tuple, list[int]] = {}
    for i, (r, c) in enumerate(zip(rows, canon)):
        path = tuple(str(c.get(lv) or "").strip() for lv in _ENTITY_LEVELS) + tuple(str(r.get(h) or "").strip() for h in ids)
        if not any(path):
            path = (str(c.get("name") or "").strip(),)
        slot = (str(c.get("date_start") or ""), str(c.get("date_end") or ""), *(str(r.get(h) or "").strip() for h in breakdowns))
        key = (*path, str(c.get("currency") or ""))
        home = next((g for g in index.get(key, []) if any(path) and any(slot) and slot not in groups[g][0]), None)
        if home is None:
            home = len(groups)
            groups.append((set(), []))
            index.setdefault(key, []).append(home)
        groups[home][0].add(slot)
        groups[home][1].append(i)
    return [members for _, members in groups]


def _family_count(c: dict, family: str) -> int:
    fld = _FAMILY_FIELD.get(family)
    return int(round(_num(c.get(fld if fld and fld in c else "conversions"))))


def segment_table(parts: list[tuple[str, str, float, float]], by: list[str]) -> dict | None:
    """Kesim jadvali: (natija turi, segment) bo'yicha sarf, natija va CPA. Hukmsiz: segmentni o'rtacha CPA bo'yicha o'chirib bo'lmaydi."""
    agg: dict[tuple[str, str], list[float]] = {}
    for family, segment, spend, conv in parts:
        a = agg.setdefault((family, segment or "—"), [0.0, 0.0])
        a[0] += spend
        a[1] += conv
    total = sum(a[0] for a in agg.values())
    if not by or not agg:
        return None
    rows = [{"segment": seg, "conversion_family": fam, "spend": round(sp, 2), "conversions": int(round(n)), "cpa": round(sp / n, 2) if n > 0 else None,
             "spend_share_pct": round(100 * sp / total, 1) if total > 0 else 0.0} for (fam, seg), (sp, n) in agg.items()]
    return {"by": by, "rows": sorted(rows, key=lambda x: -x["spend"])}


def _item(c: dict, idx: int, primary_conversion: str = "auto", default_currency: str = "USD") -> dict:
    path = {lv: str(c.get(lv) or "").strip() for lv in _ENTITY_LEVELS}
    level = next((lv for lv in _ENTITY_LEVELS if path[lv]), None)
    name = (path[level] if level else "") or str(c.get("name") or "").strip() or f"Row_{idx}"
    currency = str(c.get("currency") or default_currency or "USD").strip().upper() or "USD"

    spend = _num(c.get("spend"))
    conv_family, conv, conv_action_type = _infer_conversion_family(c, primary_conversion=primary_conversion)
    rev = _num(c.get("revenue"))
    impr = _num(c.get("impressions"))
    clicks = _num(c.get("clicks"))
    reach = _num(c.get("reach"))
    freq = _opt(c, "frequency")
    if freq is None and reach > 0 and impr > 0:
        freq = impr / reach
    cpa = round(spend / conv, 2) if conv > 0 else None
    roas = round(rev / spend, 2) if spend > 0 and rev > 0 else _num(c.get("roas"))
    ctr = round((clicks / impr) * 100.0, 2) if impr > 0 and clicks > 0 else _num(c.get("ctr"))
    cpm = round((spend / impr) * 1000.0, 2) if impr > 0 and spend > 0 else _num(c.get("cpm"))

    out = {
        "name": name,
        "currency": currency,
        "spend": round(spend, 2),
        "spend_usd": round(spend, 2) if currency == "USD" else None,
        "conversions": int(conv),
        "conversion_family": conv_family,
        "conversion_action_type": conv_action_type,
        "revenue": round(rev, 2),
        "cpa": cpa,
        "cpa_usd": cpa if currency == "USD" else None,
        "roas": roas,
        "ctr": ctr,
        "cpm": cpm,
        "frequency": round(freq, 2) if freq is not None else None,
    }
    if level:
        out["level"] = level
        parents = {lv: path[lv] for lv in ("campaign", "adset") if path[lv] and lv != level}
        if parents:
            out["parents"] = parents
    quality = {k: int(_num(c.get(k))) for k in ("call_20s", "call_60s") if _num(c.get(k))}
    if quality:
        out["quality"] = quality
    if isinstance(c.get("conversions_by_family"), dict):
        out["conversions_by_family"] = c["conversions_by_family"]
    start, end = parse_loose_date(c.get("date_start")), parse_loose_date(c.get("date_end"))
    if start:
        out["_period"] = (start, end or start)
    return out



def _load_metrics_rows(path: str | Path) -> list[dict]:
    """`--metrics`: tools/normalize.py (metrics.v1) orqali yuklaydi; xato bo'lsa ValueError."""
    import importlib.util as _ilu
    spec = _ilu.spec_from_file_location("_tyrion_normalize", Path(__file__).resolve().parent / "normalize.py")
    mod = _ilu.module_from_spec(spec)  # type: ignore[arg-type]
    sys.modules.setdefault("_tyrion_normalize", mod)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    try:
        return mod.load_metrics_file(path)
    except Exception as exc:  # NormalizeError va fayl xatolari
        raise ValueError(str(exc)) from exc


def last_days(rows: list[dict], days: int) -> tuple[list[dict], dict]:
    """Keep the last `days` calendar days of metrics.v1 rows, counted back from the newest date in the file."""
    dates = sorted({str(r.get("date")) for r in rows if r.get("date")})
    if not dates:
        return rows, {}
    import datetime as _dt
    end = _dt.date.fromisoformat(dates[-1])
    start = end - _dt.timedelta(days=days - 1)
    kept = [r for r in rows if r.get("date") and start <= _dt.date.fromisoformat(str(r["date"])) <= end]
    whole = next((r for r in kept if str(r.get("period_end") or r["date"]) > str(r["date"])), None)
    if whole:
        raise ValueError(f"qatorlar {whole['date']}..{whole['period_end']} davrini jamlagan: undan oxirgi {days} kunni ajratib bo'lmaydi. Kunlik ma'lumot oling yoki --days siz ishlating")
    return kept, {"days": days, "since": str(start), "until": str(end), "rows": len(kept)}


def _metrics_span(rows: list[dict]) -> int | None:
    dates = [d for r in rows for d in (r.get("date"), r.get("period_end")) if d]
    if not dates:
        return None
    return (_date.fromisoformat(max(dates)) - _date.fromisoformat(min(dates))).days + 1


# goal_events nomi -> metrics.v1 dan yig'ilgan xom qatorda qaysi ustunga yoziladi
_RAW_COLUMN = {"PURCHASE": "Purchases", "LEAD": "Leads", "CALL": "Phone calls placed", "MESSAGING": "Messaging conversations started"}


def metrics_to_raw_rows(rows: list[dict]) -> list[dict]:
    """metrics.v1 qatorlarini (sana x entity) entity bo'yicha jamlab, eksport-ko'rinishidagi xom qatorlarga aylantiradi."""
    header = {"ad": "Ad name", "adset": "Ad set name", "campaign": "Campaign name"}
    agg: dict[tuple, dict] = {}
    for r in ge.one_level(rows):
        key = (r.get("platform"), r.get("account_id"), r.get("currency"), r.get("level"), r.get("entity_id"))
        a = agg.setdefault(key, {
            "level": r.get("level") or "campaign", "name": r.get("entity_name") or r.get("entity_id"), "currency": r.get("currency"),
            "parents": {lv: r.get(f"{lv}_name") for lv in ("campaign", "adset") if r.get(f"{lv}_name")},
            "spend": 0.0, "impressions": 0.0, "clicks": 0.0, "revenue": 0.0, "conv": {}, "days": 0, "freq": None,
            "goal": None, "result_count": 0.0, "quality": {},
        })
        a["spend"] += float(r.get("spend") or 0)
        a["impressions"] += float(r.get("impressions") or 0)
        a["clicks"] += float(r.get("link_clicks") or r.get("clicks") or 0)
        a["revenue"] += float(r.get("conversion_value") or 0)
        a["days"] += 1
        a["freq"] = r.get("frequency")
        a["goal"] = r.get("result_event") or a["goal"]
        a["result_count"] += float(r.get("result_count") or 0)
        for ev, n in (r.get("conversions") or {}).items():
            fam = _family_from_action(str(ev).lower()) or "OTHER"
            a["conv"][fam] = a["conv"].get(fam, 0.0) + float(n)
        for k, n in (r.get("quality_events") or {}).items():
            a["quality"][k] = a["quality"].get(k, 0.0) + float(n)
    out: list[dict] = []
    for a in agg.values():
        row = {header.get(a["level"], "Campaign name"): a["name"], "Amount spent": round(a["spend"], 2), "Currency": a["currency"],
               "Impressions": a["impressions"], "Clicks": a["clicks"]}
        for lv, parent in a["parents"].items():
            row.setdefault(header[lv], parent)
        if a["revenue"]:
            row["Purchase value"] = round(a["revenue"], 2)
        for fam, column in _RAW_COLUMN.items():
            if a["conv"].get(fam):
                row[column] = a["conv"][fam]
        goal = str(a["goal"] or "").upper()
        if goal in _RAW_COLUMN:  # Meta aytgan maqsad: DM reklamasidagi bitta tasodifiy lid uni "lid kampaniyasi" qilmaydi
            row["Results"], row["Result indicator"] = a["conv"].get(goal, 0.0), goal.lower()
        elif goal == UPPER_FUNNEL and not any(a["conv"].values()):
            row["Results"], row["Result indicator"] = a["result_count"], "link_click"
        elif a["conv"].get("OTHER") and not any(a["conv"].get(f) for f in _RAW_COLUMN):
            row["Results"] = a["conv"]["OTHER"]
        for k, column in (("call_20s", "20-second phone calls"), ("call_60s", "60-second phone calls")):
            if a["quality"].get(k):
                row[column] = a["quality"][k]
        # Qamrov kunlar bo'yicha qo'shilmaydi: kunlik chastotalar o'rtachasi davr chastotasi emas, shuning uchun
        # bir necha kunlik qatorda chastota noma'lum deb qoldiriladi (kreativ charchoqni pulse kunma-kun tekshiradi).
        if a["days"] == 1 and a["freq"] is not None:
            row["Frequency"] = a["freq"]
        out.append(row)
    return out


_LEVELS_NOTE = {
    "uz": "Faylda bir nechta daraja bor (kampaniya va uning ichidagi reklamalar): bitta pul ikki marta sanalmasligi uchun eng yuqori daraja olindi.",
    "ru": "В файле несколько уровней (кампания и её объявления): чтобы не считать одни деньги дважды, взят верхний уровень.",
    "en": "The file holds several levels (a campaign and its own ads): the top level is used so the same money is not counted twice.",
}


def metrics_segments(rows: list[dict]) -> dict | None:
    """Kesimli metrics.v1 (yosh, viloyat, joylashuv ...) uchun segment jadvali."""
    split = ge.one_level([r for r in rows if r.get("breakdown")])
    event = ge.pick_event(split, None)[0]
    owner = ge.assign(split, event)
    parts = [(_family_from_action(str(owner[ge.entity(r)] or "").lower()) or "UNSPECIFIED", " / ".join(str(v) for v in r["breakdown"].values()),
              ge.number(r.get("spend")), ge.count(r, owner[ge.entity(r)])) for r in split]
    return segment_table(parts, sorted({k for r in split for k in r["breakdown"]}))


def poisson_cdf(k: int, lam: float) -> float:
    """P(X <= k), X ~ Poisson(lam). Katta lam uchun ham barqaror (log-fazo)."""
    if lam <= 0 or k < 0:
        return 1.0 if lam <= 0 else 0.0
    if k > 2000 or lam > 2000:  # katta sonlarda yig'indi soatlab aylanardi: Wilson–Hilferty yaqinlashuvi (xato < 0.001)
        c = 1.0 / (9.0 * (k + 1))
        z = ((lam / (k + 1)) ** (1.0 / 3.0) - (1.0 - c)) / math.sqrt(c)
        return 0.5 * math.erfc(z / math.sqrt(2.0))
    total = sum(math.exp(-lam + i * math.log(lam) - math.lgamma(i + 1)) for i in range(int(k) + 1))
    return min(1.0, total)


def evidence_strength(conv: int, spend: float, target_cpa: float) -> dict:
    """Natija tasodif bo'lishi mumkinmi? Haqiqiy CPA maqsadga teng bo'lganda kuzatilgandan ham yomon (yoki yaxshi)
    natija chiqish ehtimoli. Bu "3 ta lid bilan g'olib" yoki "erta o'chirilgan yaxshi reklama" xatosining oldini oladi."""
    lam = spend / target_cpa if target_cpa > 0 else 0.0
    worse = poisson_cdf(conv, lam)
    better = 1.0 - (poisson_cdf(conv - 1, lam) if conv > 0 else 0.0)
    p = worse if conv < lam else better
    level = "strong" if p <= 0.05 else "moderate" if p <= 0.20 else "weak"
    return {"expected_conversions_at_target": round(lam, 1), "chance_pct": round(p * 100.0, 1), "level": level}


KILL_ZERO_X = 2.0          # playbook: skills/budget/references/daily-triage-kill-scale.md
WATCH_ZERO_X = 1.5
KILL_ZERO_X_RELATIVE = 3.0  # maqsad berilmagan (akkaunt o'rtachasi bilan solishtirish) — ehtiyotkorroq
HIGH_CPA_X = 1.35
SCALE_CPA_X = 0.85
SCALE_MIN_CONV = 15
SCALE_MAX_FREQ = 2.8

_TEXT: dict[str, dict[str, tuple[str, str]]] = {
    "uz": {
        "KILL_ZERO_CONV": ("{spend} sarflandi ({tg} {x} barobari), 0 konversiya. Tasodif bo'lish ehtimoli {p}%",
                           "Pauza qiling (Spend-Guard tasdig'i bilan), byudjetni ishlayotganiga o'tkazing."),
        "WATCH_ZERO_CONV": ("{spend} sarflandi ({tg} {x} barobari), hali 0 konversiya. Tasodif bo'lish ehtimoli {p}% — xulosa uchun erta",
                            "Sarf {kill_at} ga yetguncha kuting; shunda ham 0 bo'lsa o'chiring."),
        "KILL_OR_REBUILD": ("CPA {cpa}, {tn} {target} ({x}x). Tasodif bo'lish ehtimoli {p}%",
                            "Hook/offerni yangilang yoki to'xtating."),
        "WATCH_HIGH_CPA": ("CPA {cpa}, {tn} {target} — qimmat, lekin atigi {conv} konversiya: tasodif bo'lish ehtimoli {p}%",
                           "Hozir o'chirmang; sarf {kill_at} ga yetguncha kuzating (shu pulga {need} ta konversiya kutiladi)."),
        "SCALE (+20% / 48h)": ("CPA {cpa} ({tn} {target}), {conv} konversiya, chastota {freq}",
                               "Har 48 soatda byudjetni ko'pi bilan +20% oshiring (Spend-Guard)."),
        "KEEP_AND_MONITOR": ("CPA {cpa}, {conv} konversiya — me'yor yoki ma'lumot hali kam", "O'zgartirmang, kuzating."),
        "NOT_JUDGED_UPPER_FUNNEL": ("Natija turi ({action}) lid/xarid emas, CPA bilan baholanmaydi",
                                    "CTR, CPM va keyingi bosqich (lid/xarid) bo'yicha alohida baholang."),
        "NOT_JUDGED_NO_TARGET": ("Maqsad CPA berilmagan va akkauntda konversiya yo'q — solishtirish uchun asos yo'q",
                                 "`--target-cpa` bering (calculator breakeven hisoblab beradi)."),
        "NOT_JUDGED_NO_RESULTS": ("{spend} sarflangan, lekin faylda natija ustuni o'qilmadi, shuning uchun baho yo'q",
                                  "Ads Manager'da 'Results' (Natijalar) ustunini qo'shib, qayta eksport qiling."),
        "EXCLUDED": ("Boshqa konversiya maqsadi (filtrdan tashqari)", "—"),
    },
    "ru": {
        "KILL_ZERO_CONV": ("Потрачено {spend} ({x}x {tg}), 0 конверсий. Вероятность случайности {p}%",
                           "Поставьте на паузу (через Spend-Guard), бюджет — в работающие."),
        "WATCH_ZERO_CONV": ("Потрачено {spend} ({x}x {tg}), пока 0 конверсий. Вероятность случайности {p}% — рано судить",
                            "Подождите расхода {kill_at}; если всё ещё 0 — отключайте."),
        "KILL_OR_REBUILD": ("CPA {cpa}, {tn} {target} ({x}x). Вероятность случайности {p}%", "Обновите хук/оффер или остановите."),
        "WATCH_HIGH_CPA": ("CPA {cpa}, {tn} {target} — дорого, но всего {conv} конв.: вероятность случайности {p}%",
                           "Пока не отключайте; наблюдайте до расхода {kill_at} (ожидается {need} конв.)."),
        "SCALE (+20% / 48h)": ("CPA {cpa} ({tn} {target}), {conv} конв., частота {freq}", "Поднимайте бюджет не более +20% раз в 48 ч (Spend-Guard)."),
        "KEEP_AND_MONITOR": ("CPA {cpa}, {conv} конв. — норма или мало данных", "Не менять, наблюдать."),
        "NOT_JUDGED_UPPER_FUNNEL": ("Тип результата ({action}) — не лид/покупка, по CPA не оценивается", "Оценивайте по CTR, CPM и следующему шагу воронки."),
        "NOT_JUDGED_NO_TARGET": ("Целевой CPA не задан и конверсий в аккаунте нет — не с чем сравнить", "Задайте `--target-cpa` (calculator breakeven)."),
        "NOT_JUDGED_NO_RESULTS": ("Потрачено {spend}, но столбец с результатами в файле не распознан, поэтому оценки нет",
                                  "Добавьте в Ads Manager столбец 'Результаты' и выгрузите файл заново."),
        "EXCLUDED": ("Другая цель конверсии (вне фильтра)", "—"),
    },
    "en": {
        "KILL_ZERO_CONV": ("Spent {spend} ({x}x the {tn}) with 0 conversions. Chance this is bad luck: {p}%",
                           "Pause it (Spend-Guard approval) and move budget to what works."),
        "WATCH_ZERO_CONV": ("Spent {spend} ({x}x the {tn}), still 0 conversions. Chance this is bad luck: {p}% — too early to call",
                            "Wait until spend reaches {kill_at}; if still 0, stop it."),
        "KILL_OR_REBUILD": ("CPA {cpa} vs {tn} {target} ({x}x). Chance this is bad luck: {p}%", "Refresh the hook/offer or stop it."),
        "WATCH_HIGH_CPA": ("CPA {cpa} vs {tn} {target} is high, but only {conv} conversions: chance this is bad luck {p}%",
                           "Do not kill yet; watch until spend {kill_at} ({need} conversions expected)."),
        "SCALE (+20% / 48h)": ("CPA {cpa} ({tn} {target}), {conv} conversions, frequency {freq}", "Raise budget by at most +20% every 48h (Spend-Guard)."),
        "KEEP_AND_MONITOR": ("CPA {cpa}, {conv} conversions — normal or not enough data yet", "Leave it alone and monitor."),
        "NOT_JUDGED_UPPER_FUNNEL": ("Result type ({action}) is not a lead/purchase, so CPA does not apply", "Judge by CTR, CPM and the next funnel step."),
        "NOT_JUDGED_NO_TARGET": ("No target CPA given and no conversions in the account: nothing to compare against", "Pass `--target-cpa` (see calculator breakeven)."),
        "NOT_JUDGED_NO_RESULTS": ("Spent {spend}, but no results column was recognised in the file, so there is no verdict",
                                  "Add the 'Results' column in Ads Manager and export again."),
        "EXCLUDED": ("Different conversion goal (outside the filter)", "—"),
    },
}
# Google/Yandex qidiruvida "hook" yo'q: maslahat so'rov, sahifa va kanalga qaratiladi
_SEARCH_TEXT: dict[str, dict[str, tuple[str, str]]] = {
    "uz": {
        "SEARCH_REBUILD": ("", "Avval qidiruv so'rovlarini tozalang (`search-ads terms`: minus so'zlar), keyin sayt sahifasini tekshiring (`landing-audit`). Yordam bermasa to'xtating."),
        "PMAX_REBUILD": ("", "Avval pul qaysi kanal va tovarga ketganini ko'ring (`search-ads pmax`, `search-ads shopping`), brend so'rovlarini chiqarib tashlang. Yordam bermasa to'xtating."),
        "BRAND_KEEP": ("CPA {cpa}, {conv} konversiya. Brend so'rovi: odam sizni allaqachon bilib qidirgan, shuning uchun arzon",
                       "Byudjetni faqat brend ko'rsatishlari pul yetmay yo'qolayotgan bo'lsa oshiring (`search-ads share`). Yangi mijoz uchun brendsiz kampaniyani kengaytiring."),
    },
    "ru": {
        "SEARCH_REBUILD": ("", "Сначала почистите поисковые запросы (`search-ads terms`: минус-слова), затем проверьте страницу (`landing-audit`). Не помогло — остановите."),
        "PMAX_REBUILD": ("", "Сначала посмотрите, на какие каналы и товары ушли деньги (`search-ads pmax`, `search-ads shopping`), исключите брендовые запросы. Не помогло — остановите."),
        "BRAND_KEEP": ("CPA {cpa}, {conv} конв. Брендовый запрос: человек уже знает вас и ищет сам, поэтому дёшево",
                       "Повышайте бюджет, только если брендовые показы теряются из-за бюджета (`search-ads share`). За новыми клиентами расширяйте небрендовую кампанию."),
    },
    "en": {
        "SEARCH_REBUILD": ("", "First clean up the search terms (`search-ads terms`: negatives), then check the page (`landing-audit`). If that does not help, stop it."),
        "PMAX_REBUILD": ("", "First see which channels and products took the money (`search-ads pmax`, `search-ads shopping`) and exclude brand queries. If that does not help, stop it."),
        "BRAND_KEEP": ("CPA {cpa}, {conv} conversions. Brand query: these people already know you and searched for you, so it is cheap",
                       "Raise the budget only if brand impressions are lost to budget (`search-ads share`). For new customers, expand a non-brand campaign."),
    },
}
_SEARCH_HEADERS = re.compile(r"impr\.? share|lost is|cost ?/ ?conv|campaign type|match type|search term|тип кампании|доля показов|тип соответствия|поисковый запрос|стоимость конв", re.I)
_PMAX = re.compile(r"\bp-?max\b|performance max|максимальная эффективность", re.I)
_BRAND = re.compile(r"(?<!\w)(?<!non-)(?<!non )(?<!не)(?:brand|brend|бренд)", re.I)
LANGS = tuple(_TEXT)
# (maqsad berilgan, akkaunt o'rtachasi) × (nominativ, qaratqich)
_TARGET_NAME = {
    "uz": (("maqsadli CPA", "maqsadli CPA'ning"), ("akkaunt o'rtachasi", "akkaunt o'rtacha CPA'sining")),
    "ru": (("цель", "целевого CPA"), ("среднее по аккаунту", "среднего CPA аккаунта")),
    "en": (("target CPA", "target CPA"), ("account average CPA", "account average CPA")),
}
_WARN = {
    "uz": {
        "relative": "Maqsad CPA berilmagan: qarorlar akkauntning o'rtacha CPA'siga ({cpa}) nisbatan. Bu foyda-zarar emas, faqat ichki solishtirish. `--target-cpa` bering.",
        "no_basis": "Maqsad CPA berilmagan va konversiya yo'q: o'chirish/oshirish qarori chiqarilmadi.",
        "roas": "Break-even ROAS berilmagan: 2.0 taxmini (HEURISTIC_PRIOR_MODEL) ishlatildi. `calculator breakeven` bilan aniqlang.",
        "unparsed": "{n} qatorda sarf raqami o'qilmadi — jami kam chiqqan bo'lishi mumkin.",
        "search": "Bu qidiruv so'zlari hisoboti. Minus-so'zlar va n-gram isrofi uchun: `tyrion_run search-ads terms --file <fayl>`.",
        "short": "Davr atigi {n} kun: kunlik tebranish va kechikkan konversiyalar sababli qaror ishonchsiz.",
        "mixed": "Turli konversiyalar aralash ({f}). Ularni bitta CPA'ga qo'shib bo'lmaydi: quyidagi alohida CPA'larga qarang yoki `--primary-conversion purchase|lead|call|messaging` bering.",
        "currency": "Faylda valyuta ko'rsatilmagan: USD deb olindi. Boshqa valyuta bo'lsa `--currency UZS` kabi bering.",
        "no_results": "Natija ustuni o'qilmadi, hech bir reklama baholanmadi. O'qilmagan ustunlar: {cols}.",
    },
    "ru": {
        "relative": "Целевой CPA не задан: решения относительно среднего CPA аккаунта ({cpa}). Это не прибыльность, а внутреннее сравнение. Укажите `--target-cpa`.",
        "no_basis": "Целевой CPA не задан и конверсий нет: решения об отключении/масштабе не выданы.",
        "roas": "Break-even ROAS не задан: взято допущение 2.0 (HEURISTIC_PRIOR_MODEL). Уточните через `calculator breakeven`.",
        "unparsed": "В {n} строках не прочитан расход — итог может быть занижен.",
        "search": "Это отчёт по поисковым запросам. Минус-слова и n-граммы: `tyrion_run search-ads terms --file <файл>`.",
        "short": "Период всего {n} дн.: из-за дневных колебаний и запаздывания конверсий решение ненадёжно.",
        "mixed": "Смешаны разные конверсии ({f}). Их нельзя складывать в один CPA: смотрите CPA по типам ниже или задайте `--primary-conversion purchase|lead|call|messaging`.",
        "currency": "В файле не указана валюта: взят USD. Если валюта другая, укажите, например, `--currency UZS`.",
        "no_results": "Столбец с результатами не распознан, ни одна реклама не оценена. Нераспознанные столбцы: {cols}.",
    },
    "en": {
        "relative": "No target CPA given: decisions are relative to the account's average CPA ({cpa}). That is an internal comparison, not profitability. Pass `--target-cpa`.",
        "no_basis": "No target CPA and no conversions: no stop/scale decision was made.",
        "roas": "No break-even ROAS given: assumed 2.0 (HEURISTIC_PRIOR_MODEL). Get yours from `calculator breakeven`.",
        "unparsed": "Spend could not be read in {n} rows — the total may be too low.",
        "search": "This is a search terms report. For negatives and n-gram waste: `tyrion_run search-ads terms --file <file>`.",
        "short": "The period is only {n} day(s): daily noise and delayed conversions make the decision unreliable.",
        "mixed": "Different conversion types are mixed ({f}). They cannot share one CPA: see the separate CPAs below or pass `--primary-conversion purchase|lead|call|messaging`.",
        "currency": "The file does not name a currency: USD was assumed. If it is another one, pass for example `--currency UZS`.",
        "no_results": "No results column was recognised, so no ad was judged. Columns that were not read: {cols}.",
    },
}


def fmt_money(value: float | None, currency: str) -> str:
    if value is None:
        return "—"
    text = f"{value:,.0f}" if abs(value) >= 1000 or float(value).is_integer() else f"{value:,.2f}"
    return f"${text}" if currency == "USD" else f"{text.replace(',', ' ')} {currency}"


def _chance(pct: float | None) -> str:
    """0.0% "bo'lishi mumkin emas" deb o'qiladi; aslida juda kichik son."""
    return "—" if pct is None else ("<0.1" if pct < 0.1 else f"{pct:g}")


def _decide(x: dict, target: float | None, breakeven_roas: float, relative: bool) -> str:
    conv, spend, cpa, roas, freq = x["conversions"], x["spend"], x["cpa"], x["roas"], x["frequency"]
    if x["conversion_family"] == "EXCLUDED":
        return "EXCLUDED"
    if x["conversion_family"] == UPPER_FUNNEL:
        return "NOT_JUDGED_UPPER_FUNNEL"
    if not target:
        return "NOT_JUDGED_NO_TARGET"
    if conv <= 0:  # Google konversiyani qaytarib olganda (retraction) son manfiy ham bo'ladi
        if spend >= target * (KILL_ZERO_X_RELATIVE if relative else KILL_ZERO_X):
            return "KILL_ZERO_CONV"
        return "WATCH_ZERO_CONV" if spend >= target * WATCH_ZERO_X else "KEEP_AND_MONITOR"
    if cpa > target * HIGH_CPA_X and (roas == 0 or roas < breakeven_roas):
        return "WATCH_HIGH_CPA" if x["evidence"]["level"] == "weak" else "KILL_OR_REBUILD"
    if (cpa <= target * SCALE_CPA_X and conv >= SCALE_MIN_CONV and (freq is None or freq < SCALE_MAX_FREQ)
            and (roas == 0 or roas >= breakeven_roas)):
        return "SCALE (+20% / 48h)"
    return "KEEP_AND_MONITOR"


def analyze_export(
    path: Path | None,
    target_cpa: float | None = None,
    breakeven_roas: float | None = None,
    primary_conversion: str = "auto",
    default_currency: str | None = None,
    raw_rows_override: list[dict] | None = None,
    only_currency: str | None = None,
    window_days: int | None = None,
    lang: str = "uz",
) -> dict:
    period: tuple[str, str] | None = None
    if raw_rows_override is not None:
        raw_rows = [r for r in raw_rows_override if isinstance(r, dict)]
    else:
        loaded, period = load_export(path)
        raw_rows = [r for r in loaded if isinstance(r, dict)]
    all_headers: list[str] = []
    for r in raw_rows:
        for k in r.keys():
            if k not in all_headers:
                all_headers.append(str(k))
    mapping, ccy, unmapped = map_headers(all_headers)
    if "spend" not in mapping.values():
        raise ExportFormatError(
            "Spend (xarajat) ustuni topilmadi. Kutilgan sarlavhalar: "
            + ", ".join(HEADER_ALIASES["spend"][:6] + ["сумма затрат", "sarflangan summa"])
            + f". Faylda topilgan ustunlar: {', '.join(all_headers) or '(yo`q)'}"
        )
    spend_col = next(o for o, f in mapping.items() if f == "spend")
    before = len(raw_rows)
    raw_rows = [
        r for r in raw_rows
        if not _is_total_row(r)
        and not (str(r.get(spend_col, "")).strip() == "" and not any(str(v).strip() for v in r.values()))
    ]
    skipped_total = before - len(raw_rows)
    total = summary_row(raw_rows, spend_col, [o for o, f in mapping.items() if f in (*_ENTITY_LEVELS, "name")])
    if total is not None:
        raw_rows = [r for r in raw_rows if r is not total]
        skipped_total += 1
    if not raw_rows:
        raise ExportFormatError("Eksport faylida ma'lumot qatorlari yo'q (faqat sarlavha yoki bo'sh).")
    canon = [_canonical_row(r, mapping, ccy) for r in raw_rows]
    breakdowns, ids = breakdown_columns(all_headers, raw_rows), id_columns(all_headers)
    groups = _group_rows(raw_rows, canon, breakdowns, ids)
    # Natija ustuni umuman o'qilmagan: "0 natija" emas, "noma'lum" (metrics.v1 yo'lida natija alohida maydonda keladi)
    results_known = raw_rows_override is not None or any(f in RESULT_FIELDS for f in mapping.values())
    items = []
    for n, members in enumerate(groups, 1):
        item = _item(_merge_rows([canon[i] for i in members]), n, primary_conversion, default_currency or "USD")
        if breakdowns:
            item["_parts"] = [(" / ".join(str(raw_rows[i].get(h) or "—") for h in breakdowns), canon[i]) for i in members]
        items.append(item)
    unparseable_spend_rows = sum(
        1 for r in raw_rows if str(r.get(spend_col, "")).strip() and tcore.parse_localized_number(r.get(spend_col)) is None
    )
    if only_currency:
        items = [x for x in items if x["currency"] == only_currency.upper()]
        if not items:
            raise ExportFormatError(f"{only_currency.upper()} valyutasida qator yo'q.")
    currencies = sorted({x["currency"] for x in items if x.get("currency")})
    if len(currencies) > 1:
        raise ExportFormatError(
            f"Faylda bir nechta valyuta bor ({', '.join(currencies)}). Ularni qo'shib bo'lmaydi: "
            f"`--only-currency {currencies[0]}` bilan har birini alohida tahlil qiling.")
    ccy_code = currencies[0] if currencies else (default_currency or "USD").upper()
    currency_assumed = default_currency is None and not any(str(c.get("currency") or "").strip() for c in canon)

    # Hisobot davri: qatorlardagi sanalar > Google sarlavha satri > --days
    starts = [x["_period"][0] for x in items if x.get("_period")]
    ends = [x["_period"][1] for x in items if x.get("_period")]
    for x in items:
        x.pop("_period", None)
    if starts:
        period = (min(starts), max(ends))
    days = window_days or ((_date.fromisoformat(period[1]) - _date.fromisoformat(period[0])).days + 1 if period else None)

    # 0 konversiyali, oilasi noma'lum qatorlar: akkauntda bitta oila bo'lsa, sarfi o'sha oilaga tegishli
    judged = [x for x in items if x["conversion_family"] not in ("EXCLUDED", UPPER_FUNNEL)]
    active_families = sorted({x["conversion_family"] for x in judged if x["conversions"] > 0})
    if len(active_families) == 1:
        for x in judged:
            if x["conversion_family"] == "NONE":
                x["conversion_family"] = active_families[0]
                x["conversion_family_inferred"] = True
    mixed_conversion_types = len(active_families) > 1
    segments = segment_table([(x["conversion_family"], seg, _num(c.get("spend")), _family_count(c, x["conversion_family"]))
                              for x in items for seg, c in x.pop("_parts", [])], breakdowns)

    family_groups: dict[str, dict[str, Any]] = {}
    for x in items:
        g = family_groups.setdefault(x["conversion_family"], {"items_count": 0, "spend": 0.0, "conversions": 0, "revenue": 0.0})
        g["items_count"] += 1
        g["spend"] = round(g["spend"] + x["spend"], 2)
        g["conversions"] += x["conversions"]
        g["revenue"] = round(g["revenue"] + x["revenue"], 2)
    for g in family_groups.values():
        g["cpa"] = round(g["spend"] / g["conversions"], 2) if g["conversions"] > 0 else None
        g["roas"] = round(g["revenue"] / g["spend"], 2) if g["spend"] > 0 and g["revenue"] > 0 else 0.0

    total_spend = round(sum(x["spend"] for x in items), 2)
    judged_spend = round(sum(x["spend"] for x in items if x["conversion_family"] != "EXCLUDED"), 2)
    total_conv = sum(x["conversions"] for x in judged)
    total_rev = round(sum(x["revenue"] for x in items), 2)
    blended_roas = round(total_rev / judged_spend, 2) if judged_spend > 0 and total_rev > 0 else 0.0
    raw_blended_cpa = round(judged_spend / total_conv, 2) if total_conv > 0 else None

    warnings: list[str] = []
    relative = target_cpa is None
    account_cpa = round(sum(x["spend"] for x in judged) / total_conv, 2) if total_conv > 0 else None
    strong = ccy_code in ("USD", "EUR", "GBP", "CHF")
    if not relative and account_cpa and ((not strong and account_cpa > target_cpa * 200) or (strong and target_cpa > account_cpa * 200)):
        raise TargetCurrencyError(
            f"Maqsad CPA ({target_cpa:g}) eksport valyutasi {ccy_code} ga mos emasga o'xshaydi: akkaunt CPA'si "
            f"{account_cpa:,.0f} {ccy_code}. `--target-cpa` ni {ccy_code} da bering.", ccy_code)
    wt = _WARN.get(lang, _WARN["uz"])
    if relative:
        warnings.append(wt["relative"].format(cpa=fmt_money(account_cpa, ccy_code)) if account_cpa else wt["no_basis"])
    be_roas = 2.0 if breakeven_roas is None else breakeven_roas
    if breakeven_roas is None and total_rev > 0:
        warnings.append(wt["roas"])
    if unparseable_spend_rows:
        warnings.append(wt["unparsed"].format(n=unparseable_spend_rows))
    if "search_term" in mapping.values():
        warnings.append(wt["search"])
    if currency_assumed:
        warnings.append(wt["currency"])
    if not results_known:
        unread = [h for h in unmapped if h not in ids and h not in breakdowns]
        warnings.append(wt["no_results"].format(cols=", ".join(unread) or "—"))
    if days and days < 3:
        warnings.append(wt["short"].format(n=days))

    search_ads = any(_SEARCH_HEADERS.search(h) for h in all_headers)
    type_col = next((h for h in all_headers if re.fullmatch(r"\s*(campaign type|тип кампании)\s*", h, re.I)), None)
    name_col = next((o for o, f in mapping.items() if f == "campaign"), None)
    campaign_types = {str(r.get(name_col) or "").strip(): str(r.get(type_col) or "") for r in raw_rows} if type_col and name_col else {}

    wasted_spend = 0.0
    learning_limited_count = 0
    decisions: list[dict] = []
    txt = _TEXT.get(lang, _TEXT["uz"])
    names = _TARGET_NAME.get(lang, _TARGET_NAME["uz"])[int(relative)]
    for x in items:
        fam_cpa = (family_groups.get(x["conversion_family"]) or {}).get("cpa")
        target = target_cpa if not relative else fam_cpa
        conv, spend = x["conversions"], x["spend"]
        judgeable = results_known and bool(target) and x["conversion_family"] not in ("EXCLUDED", UPPER_FUNNEL)
        if judgeable:
            x["evidence"] = evidence_strength(conv, spend, float(target))
        verdict = _decide(x, target, be_roas, relative) if results_known else "NOT_JUDGED_NO_RESULTS"
        if verdict == "KILL_ZERO_CONV":
            wasted_spend += spend
        elif verdict == "KILL_OR_REBUILD":
            wasted_spend += max(0.0, spend - conv * float(target))
        conv7 = round(conv * 7.0 / days, 1) if days and days >= 7 else None
        learning = judgeable and spend > 0 and (conv7 if conv7 is not None else conv) < 50
        learning_limited_count += int(learning)
        kill_x = KILL_ZERO_X_RELATIVE if relative else KILL_ZERO_X
        kill_at = None
        if target:
            kill_at = target * (kill_x if conv <= 0 else 5.0)
        texts = txt[verdict]
        if search_ads:
            label = f"{x.get('name', '')} {campaign_types.get(x.get('name', ''), '')}"
            stxt = _SEARCH_TEXT.get(lang, _SEARCH_TEXT["uz"])
            if verdict == "KILL_OR_REBUILD":
                texts = (texts[0], stxt["PMAX_REBUILD" if _PMAX.search(label) else "SEARCH_REBUILD"][1])
            elif verdict.startswith("SCALE") and _BRAND.search(label):
                verdict, texts = "KEEP_AND_MONITOR", stxt["BRAND_KEEP"]
        if x["frequency"] is None:
            texts = (re.sub(r", (chastota|частота|frequency) \{freq\}", "", texts[0]), texts[1])
        reason, action = (t.format(
            spend=fmt_money(spend, ccy_code), cpa=fmt_money(x["cpa"], ccy_code), target=fmt_money(target, ccy_code), conv=conv,
            x=(f"{(spend / target if conv <= 0 else x['cpa'] / target):.1f}" if target else "—"),
            p=_chance((x.get("evidence") or {}).get("chance_pct")), kill_at=fmt_money(kill_at, ccy_code), need=5,
            tn=names[0], tg=names[1],
            freq=x["frequency"] if x["frequency"] is not None else "—", action=x["conversion_action_type"]) for t in texts)
        decisions.append({
            **x,
            "target_cpa": round(float(target), 2) if judgeable else None,
            "conversions_per_7d": conv7,
            "learning_status": ("LEARNING_ACTIVE_OR_LIMITED (<50 conv / 7d)" if learning else
                                "LEARNING_GRADUATED (>=50 conv / 7d)" if judgeable else "NOT_APPLICABLE"),
            "verdict": verdict,
            "reason": reason,
            "action": action,
        })

    usd = ccy_code == "USD"
    return {
        "source_file": str(path) if path else None,
        "total_items": len(items),
        "source_rows": len(raw_rows),
        "level": next((lv for lv in _ENTITY_LEVELS if any(x.get("level") == lv for x in items)), None),
        "period": {"since": period[0], "until": period[1], "days": days} if period else ({"days": days} if days else None),
        "skipped_total_rows": skipped_total,
        "unmapped_columns": unmapped,
        "recognized_columns": {orig: field for orig, field in mapping.items()},
        "unparseable_spend_rows": unparseable_spend_rows,
        "currency": ccy_code,
        "currencies_detected": currencies,
        "target_cpa_basis": "USER_PROVIDED" if not relative else ("ACCOUNT_BLENDED_CPA" if account_cpa else "NONE"),
        "warnings": warnings,
        "primary_conversion_filter": primary_conversion,
        "mixed_conversion_types_detected": mixed_conversion_types,
        "active_conversion_families": active_families,
        "mixed_conversion_warning": wt["mixed"].format(f=", ".join(active_families)) if mixed_conversion_types else None,
        "summary_by_conversion_family": family_groups,
        "results_column_found": results_known,
        "currency_assumed": currency_assumed,
        "segments": segments,
        "summary": {
            "currency": ccy_code,
            "total_spend": total_spend,
            "total_spend_usd": total_spend if usd else None,
            "total_conversions": None if mixed_conversion_types else total_conv,
            "raw_unfiltered_conversions_sum": total_conv,
            "total_revenue": total_rev,
            "total_revenue_usd": total_rev if usd else None,
            "blended_cpa": None if mixed_conversion_types else raw_blended_cpa,
            "blended_cpa_usd": raw_blended_cpa if usd and not mixed_conversion_types else None,
            "blended_roas": blended_roas,
            "estimated_wasted_spend": round(wasted_spend, 2),
            "estimated_wasted_spend_usd": round(wasted_spend, 2) if usd else None,
            "wasted_spend_pct": round((wasted_spend / total_spend) * 100.0, 1) if total_spend > 0 else 0.0,
            "learning_limited_items": learning_limited_count,
        },
        "decisions": decisions,
    }


_UI = {
    "uz": {"title": "EKSPORT TAHLILI", "period": "Davr", "spend": "Sarf", "conv": "Konversiya", "cpa": "CPA", "waste": "Isrof (taxminiy)",
           "days": "kun", "unknown": "noma'lum", "more": "yana {n} ta qator — to'liq ro'yxat uchun --json", "why": "Sabab", "do": "Harakat",
           "segments": "KESIM BO'YICHA", "quality": "20 soniyadan uzun: {a}, 60 soniyadan uzun: {b}", "seg_note": "Segmentni o'rtacha narxiga qarab o'chirmang (Breakdown Effect): Meta pulni keyingi natija arzonroq joyga beradi. Shubha bo'lsa alohida sinov qiling.",
           "groups": [("O'CHIRISH / QAYTA QURISH", "KILL"), ("KUZATISH (hali erta)", "WATCH"), ("KO'PAYTIRISH", "SCALE"),
                      ("TEGMASLIK", "KEEP"), ("BAHOLANMADI", "NOT_JUDGED")]},
    "ru": {"title": "АНАЛИЗ ВЫГРУЗКИ", "period": "Период", "spend": "Расход", "conv": "Конверсии", "cpa": "CPA", "waste": "Слив (оценка)",
           "days": "дн.", "unknown": "не указан", "more": "ещё {n} строк — полный список через --json", "why": "Почему", "do": "Действие",
           "segments": "ПО СЕГМЕНТАМ", "quality": "дольше 20 секунд: {a}, дольше 60 секунд: {b}", "seg_note": "Не отключайте сегмент по средней цене (Breakdown Effect): Meta отдаёт деньги туда, где следующий результат дешевле. Сомневаетесь — проверьте отдельным тестом.",
           "groups": [("ОТКЛЮЧИТЬ / ПЕРЕСОБРАТЬ", "KILL"), ("НАБЛЮДАТЬ (рано судить)", "WATCH"), ("МАСШТАБИРОВАТЬ", "SCALE"),
                      ("НЕ ТРОГАТЬ", "KEEP"), ("НЕ ОЦЕНЕНО", "NOT_JUDGED")]},
    "en": {"title": "EXPORT ANALYSIS", "period": "Period", "spend": "Spend", "conv": "Conversions", "cpa": "CPA", "waste": "Wasted (estimate)",
           "days": "days", "unknown": "unknown", "more": "{n} more rows — use --json for the full list", "why": "Why", "do": "Do",
           "segments": "BY SEGMENT", "quality": "longer than 20 seconds: {a}, longer than 60 seconds: {b}", "seg_note": "Do not switch a segment off by its average cost (Breakdown Effect): Meta sends money where the next result is cheaper. If in doubt, run a separate test.",
           "groups": [("STOP / REBUILD", "KILL"), ("WATCH (too early)", "WATCH"), ("SCALE", "SCALE"), ("LEAVE ALONE", "KEEP"),
                      ("NOT JUDGED", "NOT_JUDGED")]},
}


def render_text(res: dict, lang: str = "uz", per_group: int = 12) -> str:
    """Odam o'qiydigan qisqa hisobot (JSON emas): model konteksti va operator uchun arzonroq va tushunarliroq."""
    ui, cur, sm = _UI.get(lang, _UI["uz"]), res["currency"], res["summary"]
    per = res.get("period") or {}
    span = f"{per['since']} — {per['until']} ({per['days']} {ui['days']})" if per.get("since") else (
        f"{per['days']} {ui['days']}" if per.get("days") else ui["unknown"])
    out = [f"📊 {ui['title']}  ·  {ui['period']}: {span}  ·  [MEASURED_ACCOUNT_DATA]", ""]
    out.append(f"{ui['spend']}: {fmt_money(sm['total_spend'], cur)}   {ui['waste']}: {fmt_money(sm['estimated_wasted_spend'], cur)} ({sm['wasted_spend_pct']}%)")
    for fam, g in sorted(res["summary_by_conversion_family"].items(), key=lambda kv: -kv[1]["spend"]):
        roas = f"   ROAS: {g['roas']}" if g["roas"] else ""
        out.append(f"  {fam}: {ui['spend'].lower()} {fmt_money(g['spend'], cur)}, {ui['conv'].lower()} {g['conversions']}, {ui['cpa']} {fmt_money(g['cpa'], cur)}{roas}")
    for w in [*res["warnings"], *([res["mixed_conversion_warning"]] if res["mixed_conversion_warning"] else [])]:
        out.append(f"⚠ {w}")
    for label, prefix in ui["groups"]:
        group = sorted((d for d in res["decisions"] if d["verdict"].startswith(prefix)), key=lambda d: -d["spend"])
        if not group:
            continue
        out += ["", f"── {label} ({len(group)}) — {fmt_money(sum(d['spend'] for d in group), cur)}"]
        for d in group[:per_group]:
            parent = " / ".join((d.get("parents") or {}).values())
            out.append(f"• {d['name']}" + (f"  ({parent})" if parent else ""))
            out.append(f"    {ui['why']}: {d['reason']}")
            if prefix != "KEEP" or d["action"] != _TEXT.get(lang, _TEXT["uz"])["KEEP_AND_MONITOR"][1]:
                out.append(f"    {ui['do']}: {d['action']}")
            if d.get("quality"):
                out.append("    " + ui["quality"].format(a=d["quality"].get("call_20s", 0), b=d["quality"].get("call_60s", 0)))
        if len(group) > per_group:
            out.append("  " + ui["more"].format(n=len(group) - per_group))
    seg = res.get("segments")
    if seg:
        out += ["", f"── {ui['segments']}: {', '.join(seg['by'])}"]
        for s in seg["rows"][:per_group]:
            out.append(f"• {s['segment']}: {ui['spend'].lower()} {fmt_money(s['spend'], cur)} ({s['spend_share_pct']}%), {ui['conv'].lower()} {s['conversions']}, {ui['cpa']} {fmt_money(s['cpa'], cur)}")
        if len(seg["rows"]) > per_group:
            out.append("  " + ui["more"].format(n=len(seg["rows"]) - per_group))
        out.append("⚠ " + ui["seg_note"])
    return "\n".join(out)


def analyze_breakdown_effect(
    seg_a_name: str,
    seg_a_spend: float,
    seg_a_conv: int,
    seg_b_name: str,
    seg_b_spend: float,
    seg_b_conv: int,
) -> dict:
    """Meta Ads 'Breakdown Effect' (Marginal vs Average CPA) diagnostikasi.

    O'rtacha CPA'dan marginal CPA'ni bilib bo'lmaydi, shuning uchun "o'chirsangiz CPA X bo'ladi" degan prognoz berilmaydi.
    O'rniga aniq arifmetika: byudjetni ko'chirish qachon foydali bo'lishining chegarasi."""
    cpa_a = round(seg_a_spend / seg_a_conv, 2) if seg_a_conv > 0 else None
    cpa_b = round(seg_b_spend / seg_b_conv, 2) if seg_b_conv > 0 else None
    total_spend = round(seg_a_spend + seg_b_spend, 2)
    total_conv = seg_a_conv + seg_b_conv
    blended_cpa = round(total_spend / total_conv, 2) if total_conv > 0 else None

    share_a = round((seg_a_spend / max(total_spend, 0.01)) * 100.0, 1)
    share_b = round((seg_b_spend / max(total_spend, 0.01)) * 100.0, 1)

    dom_is_a = share_a >= share_b
    dominant, minor = (seg_a_name, seg_b_name) if dom_is_a else (seg_b_name, seg_a_name)
    dom_spend, dom_conv, dom_cpa = (seg_a_spend, seg_a_conv, cpa_a) if dom_is_a else (seg_b_spend, seg_b_conv, cpa_b)
    min_spend, min_conv, min_cpa = (seg_b_spend, seg_b_conv, cpa_b) if dom_is_a else (seg_a_spend, seg_a_conv, cpa_a)
    trap_detected = bool(
        max(share_a, share_b) >= 65.0 and dom_cpa and min_cpa and dom_cpa > min_cpa and dom_conv > min_conv * 1.5)

    # Ko'chirilgan pul dominant segmentda dom_conv natija berardi. Shuncha natija olish uchun u dom_cpa dan arzon ishlashi shart.
    move = {
        "budget_multiplier_for_minor": round(total_spend / min_spend, 1) if min_spend > 0 else None,
        "max_marginal_cpa_to_pay_off": dom_cpa,
        "minor_cpa_may_rise_pct_before_loss": round((dom_cpa / min_cpa - 1.0) * 100.0, 1) if dom_cpa and min_cpa else None,
    }
    kind = "trap" if trap_detected else "balanced"
    if not trap_detected and max(share_a, share_b) >= 60.0 and min_conv > 0 and (dom_conv <= 0 or (dom_cpa or 0) > (min_cpa or 0) * HIGH_CPA_X):
        kind = "weak_leader"  # katta segment pulni olyapti, lekin hajm ham bermayapti: bu Breakdown Effect emas
    elif not trap_detected and not total_conv:
        kind = "no_results"
    doubt = evidence_strength(int(dom_conv), dom_spend, min_cpa)["chance_pct"] if kind == "weak_leader" and min_cpa else None
    explanation = {
        "trap": (
            f"DIQQAT — META BREAKDOWN EFFECT TUZOG'I ehtimoli! '{dominant}' byudjetning {max(share_a, share_b)}% qismini "
            f"olib, asosiy konversiya hajmini bermoqda. '{minor}' ning o'rtacha CPA'si pastroq, lekin bu arzon narx faqat kichik "
            f"hajmda o'lchangan. Butun byudjet ko'chirilsa, '{minor}' ga {move['budget_multiplier_for_minor']}x ko'p pul tushadi; "
            f"ko'chirish faqat qo'shimcha natijalar CPA'si {dom_cpa} dan arzon chiqsa foydali. Buni o'rtacha CPA ko'rsatmaydi — faqat test ko'rsatadi."),
        "weak_leader": (
            f"'{dominant}' byudjetning {max(share_a, share_b)}% ini oldi va {dom_conv} ta natija berdi, '{minor}' esa {min(share_a, share_b)}% pulga {min_conv} ta. "
            f"Buni Breakdown Effect bilan oqlab bo'lmaydi: katta segment hajm ham bermayapti. Farq tasodif bo'lish ehtimoli {_chance(doubt)}%."),
        "no_results": "Ikkala segmentda ham natija yo'q: solishtirish uchun asos yo'q.",
        "balanced": "Segmentlar taqsimoti mutanosib; Breakdown Effect anomaliyasi kuzatilmadi.",
    }[kind]
    action = {
        "trap": (
            f"'{dominant}' placement/segmentini shu jadvalga qarab O'CHIRMANG. Shubha bo'lsa, '{minor}' ni alohida kichik byudjet "
            f"bilan sinang yoki CPA'ni tushirish uchun yangi kreativ burchak (Angle) qo'shing."),
        "weak_leader": (
            f"'{dominant}' ni tekshiring: kreativ shu joyga mosmi, o'lchov ishlayaptimi. " + (
                f"Namuna hali kichik, qarorni '{dominant}' da yana sarf to'planguncha kuting." if (doubt or 0) > 5 else
                f"Sabab topilmasa, '{minor}' ga alohida byudjet berib solishtiring (Spend-Guard tasdig'i bilan).")),
        "no_results": "Avval o'lchov ishlayotganini va reklama ko'rsatilayotganini tekshiring.",
        "balanced": "Har ikki segmentni Target CPA mezonida kuzatishda davom eting.",
    }[kind]
    return {
        "breakdown_effect_trap_detected": trap_detected,
        "situation": kind,
        "blended_cpa": blended_cpa,
        "blended_cpa_usd": blended_cpa,
        "segments": [
            {"name": seg_a_name, "spend_usd": seg_a_spend, "spend_share_pct": share_a, "conversions": seg_a_conv, "average_cpa_usd": cpa_a},
            {"name": seg_b_name, "spend_usd": seg_b_spend, "spend_share_pct": share_b, "conversions": seg_b_conv, "average_cpa_usd": cpa_b},
        ],
        "reallocation_break_even": move,
        "explanation": explanation,
        "recommended_action": action,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ad-export-analyzer.py", description="Tyrion v10.2 CSV/JSON Ad Export & Breakdown Effect Analyzer")
    sub = parser.add_subparsers(dest="command", required=True)

    p_an = sub.add_parser("analyze", help="Meta/Google/Telegram CSV yoki JSON eksportni tahlil qilish")
    p_an.add_argument("--file", default=None, help="CSV yoki JSON fayl yo'li")
    p_an.add_argument("--metrics", default=None, help="metrics.v1 fayl (tools/normalize.py chiqishi); --file o'rniga")
    p_an.add_argument("--target-cpa", type=tcore.positive_float, default=None,
                      help="Maqsad CPA/CPL, eksport valyutasida. Berilmasa akkauntning o'rtacha CPA'si bilan solishtiriladi")
    p_an.add_argument("--breakeven-roas", type=tcore.positive_float, default=None)
    p_an.add_argument("--only-currency", default=None, help="Faylda bir nechta valyuta bo'lsa, faqat shu valyutani tahlil qilish")
    p_an.add_argument("--lang", choices=LANGS, default="uz", help="Hisobot tili")
    p_an.add_argument(
        "--primary-conversion",
        default="auto",
        choices=["auto", *FAMILIES],
        help="Tahlil qilinadigan asosiy konversiya oilasi (turli maqsaddagi kampaniyalar aralashib ketmasligi uchun)",
    )
    p_an.add_argument("--currency", default=None, help="Faylda valyuta yozilmagan bo'lsa: UZS, RUB … (berilmasa USD deb olinadi va bu aytiladi)")
    p_an.add_argument("--days", type=int, default=None,
                      help="--metrics bilan: faqat oxirgi N kun (fayldagi eng yangi sanadan sanaladi), masalan ertalabki triage uchun 1/3/7")
    p_an.add_argument("--json", action="store_true")

    p_bd = sub.add_parser("breakdown-effect", help="Meta Ads 'Breakdown Effect' (Marginal vs Average CPA) tekshiruvi")
    p_bd.add_argument("--seg-a-name", required=True)
    p_bd.add_argument("--seg-a-spend", type=tcore.non_negative_float, required=True)
    p_bd.add_argument("--seg-a-conv", type=int, required=True)
    p_bd.add_argument("--seg-b-name", required=True)
    p_bd.add_argument("--seg-b-spend", type=tcore.non_negative_float, required=True)
    p_bd.add_argument("--seg-b-conv", type=int, required=True)
    p_bd.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "analyze":
        if not args.file and not args.metrics:
            print("Xato: --file yoki --metrics kerak", file=sys.stderr)
            return tcore.EXIT_VALIDATION
        if args.days is not None and (args.days < 1 or not args.metrics):
            print("Xato: --days faqat --metrics bilan va >= 1 bo'lishi kerak", file=sys.stderr)
            return tcore.EXIT_VALIDATION
        try:
            window: dict = {}
            mrows = _load_metrics_rows(args.metrics) if args.metrics else None
            if mrows is not None and args.days:
                mrows, window = last_days(mrows, args.days)
            override = metrics_to_raw_rows(mrows) if mrows is not None else None
            res = analyze_export(
                Path(args.file) if args.file else None,
                raw_rows_override=override,
                target_cpa=args.target_cpa,
                breakeven_roas=args.breakeven_roas,
                primary_conversion=args.primary_conversion,
                default_currency=args.currency,
                only_currency=args.only_currency,
                window_days=(args.days or _metrics_span(mrows)) if mrows is not None else None,
                lang=args.lang,
            )
        except (FileNotFoundError, ExportFormatError, ValueError, OSError) as exc:
            print(f"Xato: {exc}", file=sys.stderr)
            return tcore.EXIT_VALIDATION
        if mrows is not None:
            res["segments"] = metrics_segments(mrows)
            if len(ge.one_level(mrows)) < len(mrows):
                res["warnings"].append(_LEVELS_NOTE[args.lang])
        if window:
            res["window"] = window
    elif args.command == "breakdown-effect":
        res = analyze_breakdown_effect(
            args.seg_a_name, args.seg_a_spend, args.seg_a_conv,
            args.seg_b_name, args.seg_b_spend, args.seg_b_conv,
        )
    else:
        return 2

    if getattr(args, "json", False):
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "analyze":
        print(render_text(res, args.lang))
        return 0
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
