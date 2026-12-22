#!/usr/bin/env python3
"""search-ads — Google Ads va Yandex Direct qidiruv reklamasi dvigateli (0 token, faqat o'qiydi).

Oddiy hisobot CSV faylidan beshta savolga javob beradi:
  terms      Qaysi qidiruv so'zlari pulni behuda yeyapti? (n-gramm bo'yicha, sotayotgan so'zlarni himoyalab)
  negatives  Google Ads Editor yoki Yandex Direct uchun tayyor minus-so'zlar fayli
  share      Ko'rsatish ulushi nega yo'qolyapti: pul yetmayaptimi yoki reyting pastmi?
  pmax       Performance Max puli qaysi kanalga ketyapti?
  shopping   Qaysi tovar pul yeyapti, qaysi biri umuman ko'rinmayapti, qaysi biri savdo qilyapti?

Ishlatish:
  python3 tools/search-ads.py terms --file terms.csv --target-cpa 5 [--keywords keywords.csv] [--brand "tyrion"] [--lang uz|ru|en]
  python3 tools/search-ads.py negatives --file terms.csv --target-cpa 5 --out minus.csv [--format google|yandex]
  python3 tools/search-ads.py share --file campaigns.csv --target-cpa 5
  python3 tools/search-ads.py pmax --file channels.csv
  python3 tools/search-ads.py shopping --file products.csv --breakeven-roas 2.5

Tamoyillar:
  * Konversiya bergan so'rovdagi so'z HECH QACHON minusga taklif qilinmaydi; mavjud kalit so'zni bloklaydigan minus ham.
  * "0 konversiya" o'zi dalil emas: hisobning o'z konversiya foizida shuncha klikdan 0 chiqish ehtimoli hisoblanadi.
  * Hisobga hech narsa yozilmaydi: fayl tayyorlanadi, uni foydalanuvchi o'zi ko'rib yuklaydi.
"""

from __future__ import annotations

import argparse
import csv
import importlib
import io
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

aea = importlib.import_module("ad-export-analyzer")

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # pragma: no cover
            pass

SCHEMA = "tyrion.search_ads/v1"
P0_BLOCK = 0.05    # shuncha klikdan 0 konversiya tasodifan chiqish ehtimoli 5% dan past -> dalil yetarli
P0_WATCH = 0.20
MIN_CLICKS = 10    # bundan kam klik — hech qanday hukm yo'q
BLOCK_COST_X = 2.0
LOST_IS_MIN = 0.10

EXTRA_ALIASES: dict[str, tuple[str, ...]] = {
    "keyword": ("keyword", "search keyword", "ключевое слово", "ключевая фраза", "ключевые слова", "условие показа", "kalit so'z"),
    "match_type": ("match type", "search terms match type", "тип соответствия", "moslik turi"),
    "status": ("added excluded", "добавлено исключено"),
    "lost_budget": ("search lost is", "search lost is budget", "lost is budget", "search lost impression share budget",
                    "процент потерянных показов в поисковой сети бюджет"),
    "lost_rank": ("search lost is rank", "lost is rank", "search lost impression share rank",
                  "процент потерянных показов в поисковой сети рейтинг"),
    "impr_share": ("search impr share", "search impression share", "impr share", "процент полученных показов в поисковой сети"),
    "channel": ("channel", "channels", "network", "network with search partners", "канал", "сеть", "тип площадки", "kanal"),
    "item_id": ("item id", "product item id", "id товара", "идентификатор товара", "offer id", "tovar id"),
    "product": ("product title", "title", "product", "название товара", "товар", "tovar", "tovar nomi"),
    "is_negative": ("is negative", "criterion type", "type", "тип"),
    "term": ("search term", "search terms", "search query", "query", "поисковый запрос", "запрос", "поисковые запросы", "qidiruv so'rovi"),
}

STOPWORDS = frozenset(
    "va bilan uchun yoki bu shu bir da ga dan ni ning ham qanday the and for with of to in on a an is are my near me "
    "и в на для с по из к от или как что это не за у о до при the".split()
)

# Boshqa niyatni bildiradigan so'zlar (bepul, ish qidirish, yuklab olish). HEURISTIC_PRIOR_MODEL: taklifingizga mos bo'lsa olib tashlang.
INTENT_WORDS: dict[str, tuple[str, ...]] = {
    "free": ("bepul", "tekin", "tekinga", "bepulga", "бесплатно", "бесплатный", "бесплатные", "бесплатная", "бесплатных", "даром", "free", "бепул", "текин"),
    "jobs": ("vakansiya", "vakansiyalar", "maosh", "oylik", "rezyume", "работа", "вакансия", "вакансии", "зарплата", "резюме", "job", "jobs", "salary", "vacancy", "career", "internship", "вакансиялар", "маош"),
    "download": ("skachat", "yuklab", "pdf", "torrent", "скачать", "торрент", "пдф", "download", "crack", "юклаб", "apk"),
    "diy": ("реферат", "referat", "wikipedia", "википедия", "vikipediya", "своими", "meaning", "diy"),
    "used": ("б/у", "бу", "ishlatilgan", "авито", "olx", "used", "secondhand"),
}
_INTENT_INDEX = {w: k for k, ws in INTENT_WORDS.items() for w in ws}

T: dict[str, dict[str, str]] = {
    "uz": {
        "terms_title": "Qidiruv so'zlari tahlili", "totals": "Jami: sarf {spend}, klik {clicks}, konversiya {conv}, o'rtacha CPA {cpa}",
        "waste": "Behuda sarf: {amt} ({pct}% byudjet), minusga tayyor {n} ta ibora", "block": "MINUSGA TAKLIF", "intent": "BOSHQA NIYAT (taklifingizga mosligini tekshiring)",
        "watch": "KUZATISH (dalil hali kam)", "conflict": "TEGMANG: sotayotgan yoki kalit so'z ichida bor", "expand": "YANGI KALIT SO'Z NOMZODLARI",
        "row": "«{g}»: {cost}, {clicks} klik, 0 konversiya{why}", "why_p": " (tasodif ehtimoli {p}%)", "why_c": " (maqsadli CPA dan {x}x)",
        "no_conv": "Hisobotda birorta konversiya yo'q. Avval konversiya o'lchovini tekshiring: sifat bo'yicha hukm chiqarib bo'lmaydi.",
        "no_target": "Maqsadli CPA berilmagan: hisobning o'z o'rtacha CPA si ishlatildi. Aniqroq bo'lishi uchun --target-cpa bering.",
        "nothing": "Hech narsa topilmadi: bu yaxshi natija.", "forms_g": "Google minus so'zni boshqa shakllarga yoymaydi (bepul ≠ bepulga): har shaklni alohida kiriting.",
        "next": "Keyingi qadam: `search-ads negatives` bilan faylni oling, Google Ads Editor'da ko'rib chiqing va o'zingiz yuklang.",
        "conv_word": "konversiya",
        "share_title": "Ko'rsatish ulushi", "lost": "yo'qotish:", "lb": "byudjet", "lr": "reyting", "v_BUDGET": "PUL YETMAYAPTI: CPA maqsadda, byudjetni oshirish nomzodi (Spend-Guard orqali)",
        "v_FIX_FIRST": "Byudjet cheklagan, lekin CPA yomon: avval samarani tuzating, pul qo'shmang", "v_RANK": "REYTING past: stavka, e'lon sifati va landing mosligini yaxshilang",
        "v_HEALTHY": "Sezilarli yo'qotish yo'q", "v_NO_DATA": "Ko'rsatish ulushi ustunlari bo'sh", "v_BUDGET_UNPROVEN": "Byudjet cheklagan, lekin konversiya kam: oshirishdan oldin dalil to'plang",
        "pmax_title": "Performance Max kanallari", "p_CHECK": "TEKSHIRING: sarf ulushi katta, natija ulushi past", "p_OK": "Joyida", "p_LOW": "Ma'lumot kam",
        "pmax_note": "PMax kanal bo'yicha CPA o'rtacha qiymat, marjinal emas: kanalni faqat shu jadvalga qarab o'chirmang. Avval joylashuv istisnolari, brend istisnosi va kreativlarni tekshiring.",
        "shop_title": "Tovarlar", "s_BLEEDER": "PUL YEYAPTI", "s_ZOMBIE": "KO'RINMAYAPTI", "s_HERO": "SAVDONI TORTYAPTI", "s_summary": "Tovar {n} ta: pul yeyotgan {b}, ko'rinmayotgan {z}, savdoning 80% ini beradigan {h}",
    },
    "ru": {
        "terms_title": "Анализ поисковых запросов", "totals": "Итого: расход {spend}, клики {clicks}, конверсии {conv}, средний CPA {cpa}",
        "waste": "Впустую: {amt} ({pct}% бюджета), готово к минусации фраз: {n}", "block": "В МИНУС", "intent": "ДРУГОЕ НАМЕРЕНИЕ (сверьте со своим предложением)",
        "watch": "НАБЛЮДАТЬ (данных пока мало)", "conflict": "НЕ ТРОГАТЬ: есть в продающих запросах или ключах", "expand": "КАНДИДАТЫ В НОВЫЕ КЛЮЧИ",
        "row": "«{g}»: {cost}, {clicks} кл., 0 конверсий{why}", "why_p": " (вероятность случайности {p}%)", "why_c": " ({x}x от целевого CPA)",
        "no_conv": "В отчёте нет ни одной конверсии. Сначала проверьте отслеживание: судить о качестве запросов нельзя.",
        "no_target": "Целевой CPA не задан: взят средний CPA аккаунта. Для точности укажите --target-cpa.",
        "nothing": "Ничего не найдено, и это хороший результат.", "forms_g": "Google не расширяет минус-слово на другие формы (бесплатно ≠ бесплатный): добавляйте каждую форму отдельно.",
        "next": "Дальше: получите файл через `search-ads negatives`, проверьте в Google Ads Editor и загрузите сами.",
        "conv_word": "конв.",
        "share_title": "Доля показов", "lost": "потери:", "lb": "бюджет", "lr": "рейтинг", "v_BUDGET": "НЕ ХВАТАЕТ БЮДЖЕТА: CPA в цели, кандидат на увеличение (через Spend-Guard)",
        "v_FIX_FIRST": "Ограничен бюджетом, но CPA плохой: сначала почините эффективность", "v_RANK": "НИЗКИЙ РЕЙТИНГ: ставка, качество объявления, соответствие лендинга",
        "v_HEALTHY": "Существенных потерь нет", "v_NO_DATA": "Колонки доли показов пусты", "v_BUDGET_UNPROVEN": "Ограничен бюджетом, но конверсий мало: сначала соберите данные",
        "pmax_title": "Каналы Performance Max", "p_CHECK": "ПРОВЕРИТЬ: доля расхода высокая, доля результата низкая", "p_OK": "В порядке", "p_LOW": "Мало данных",
        "pmax_note": "CPA по каналу PMax средний, а не предельный: не отключайте канал только по этой таблице. Сначала проверьте исключения площадок, исключение бренда и креативы.",
        "shop_title": "Товары", "s_BLEEDER": "СЛИВАЕТ БЮДЖЕТ", "s_ZOMBIE": "НЕ ПОКАЗЫВАЕТСЯ", "s_HERO": "ТЯНЕТ ПРОДАЖИ", "s_summary": "Товаров {n}: сливают {b}, не показываются {z}, дают 80% продаж {h}",
    },
    "en": {
        "terms_title": "Search term analysis", "totals": "Total: spend {spend}, clicks {clicks}, conversions {conv}, average CPA {cpa}",
        "waste": "Wasted: {amt} ({pct}% of budget), phrases ready to exclude: {n}", "block": "EXCLUDE", "intent": "DIFFERENT INTENT (check against your offer)",
        "watch": "WATCH (not enough evidence yet)", "conflict": "DO NOT TOUCH: part of converting terms or keywords", "expand": "NEW KEYWORD CANDIDATES",
        "row": "“{g}”: {cost}, {clicks} clicks, 0 conversions{why}", "why_p": " ({p}% chance this is luck)", "why_c": " ({x}x target CPA)",
        "no_conv": "The report has no conversions at all. Check conversion tracking first: term quality cannot be judged.",
        "no_target": "No target CPA given: the account's own average was used. Pass --target-cpa for a sharper answer.",
        "nothing": "Nothing found, which is a good result.", "forms_g": "Google negatives do not expand to other word forms (job ≠ jobs): add each form separately.",
        "next": "Next: export the file with `search-ads negatives`, review it in Google Ads Editor and post it yourself.",
        "conv_word": "conv.",
        "share_title": "Impression share", "lost": "lost:", "lb": "budget", "lr": "rank", "v_BUDGET": "BUDGET-LIMITED: CPA is on target, candidate for more budget (through Spend-Guard)",
        "v_FIX_FIRST": "Budget-limited but CPA is poor: fix efficiency first, do not add money", "v_RANK": "RANK-LIMITED: improve bid, ad quality and landing relevance",
        "v_HEALTHY": "No material loss", "v_NO_DATA": "Impression share columns are empty", "v_BUDGET_UNPROVEN": "Budget-limited but few conversions: gather evidence before raising",
        "pmax_title": "Performance Max channels", "p_CHECK": "CHECK: high share of spend, low share of results", "p_OK": "Fine", "p_LOW": "Little data",
        "pmax_note": "Channel CPA in PMax is an average, not marginal: do not cut a channel from this table alone. Check placement exclusions, brand exclusions and creative first.",
        "shop_title": "Products", "s_BLEEDER": "BURNING MONEY", "s_ZOMBIE": "NOT SHOWING", "s_HERO": "DRIVING SALES", "s_summary": "{n} products: {b} burning money, {z} not showing, {h} make 80% of sales",
    },
}


class SearchAdsError(ValueError):
    """Foydalanuvchiga tushunarli kirish xatosi (exit 2)."""


def _key(header: str) -> str:
    raw = str(header or "").lower().replace("ё", "е")
    raw = re.sub(r"[ʻʼ’‘`]", "'", raw)
    return re.sub(r"\s+", " ", re.sub(r"[^\w']+", " ", raw)).strip()


def _extra_map(headers: list[str]) -> dict[str, str]:
    """Bu dvigatelga xos ustunlar. Qavs ichi saqlanadi: "Search lost IS (budget)" va "(rank)" farqlanishi shart."""
    out: dict[str, str] = {}
    for field, names in EXTRA_ALIASES.items():
        for n in names:
            hit = next((h for h in headers if _key(h) == n), None)
            if hit is not None:
                out[field] = hit
                break
    return out


def _pct(raw: object) -> float | None:
    """"12.5%", "< 10%", "> 90%", "--", 0.125 -> ulush (0..1)."""
    text = str(raw if raw is not None else "").strip().replace("\u00a0", "")
    m = re.search(r"\d+(?:[.,]\d+)?", text)
    if not m or text in ("--", "—"):
        return None
    val = float(m.group(0).replace(",", "."))
    share = val / 100 if ("%" in text or val > 1) else val
    return min(share, 1.0)


def load(path: str | Path) -> list[dict[str, Any]]:
    rows, _period = aea.load_export(Path(path))
    if not rows:
        raise SearchAdsError("Hisobotda ma'lumot qatori yo'q.")
    headers = [str(h) for h in rows[0]]
    mapping, ccy, _ = aea.map_headers(headers)
    extra = _extra_map(headers)
    out = []
    for i, r in enumerate(rows, 1):
        if aea._is_total_row(r):
            continue
        c = aea._canonical_row(r, mapping, ccy)
        out.append({
            "campaign": str(c.get("campaign") or "").strip(), "adgroup": str(c.get("adset") or "").strip(),
            "cost": aea._num(c.get("spend")), "clicks": aea._num(c.get("clicks")), "impressions": aea._num(c.get("impressions")),
            "conv": aea._num(c.get("conversions")), "value": aea._num(c.get("revenue")),
            "currency": str(c.get("currency") or "").strip().upper(), "line": i,
            **{f: str(r.get(h) or "").strip() for f, h in extra.items()},
        })
    currencies = {r["currency"] for r in out if r["currency"]}
    if len(currencies) > 1:
        raise SearchAdsError(f"Hisobotda bir nechta valyuta bor ({', '.join(sorted(currencies))}). Har birini alohida eksport qiling.")
    if not mapping_has(mapping, "spend"):
        raise SearchAdsError("Sarf (Cost / Расход) ustuni topilmadi.")
    return out


def mapping_has(mapping: dict[str, str], field: str) -> bool:
    return field in mapping.values()


def words(text: str) -> list[str]:
    text = re.sub(r"[ʻʼ’‘`]", "'", str(text or "").lower().replace("ё", "е"))
    return re.findall(r"[^\W_]+(?:['/][^\W_]+)*", text)


def ngrams(term: str, size: int = 3) -> set[tuple[str, ...]]:
    ws = words(term)
    out: set[tuple[str, ...]] = set()
    for n in range(1, size + 1):
        for i in range(len(ws) - n + 1):
            g = tuple(ws[i: i + n])
            if g[0] in STOPWORDS or g[-1] in STOPWORDS or all(w.isdigit() for w in g) or (n == 1 and len(g[0]) < 3 and g[0] not in _INTENT_INDEX):
                continue
            out.add(g)
    return out


def _contains(hay: list[str], needle: tuple[str, ...]) -> bool:
    n = len(needle)
    return any(tuple(hay[i: i + n]) == needle for i in range(len(hay) - n + 1))


def load_keywords(path: str | Path) -> list[str]:
    """Faol (ijobiy) kalit so'zlar ro'yxati: CSV hisobot yoki har qatorda bitta so'z yozilgan oddiy matn."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"Fayl topilmadi: {p}")
    text = aea._decode_bytes(p.read_bytes())
    lines = [ln for ln in text.splitlines() if ln.strip()]
    for i, ln in enumerate(lines[:12]):
        delim = aea.detect_delimiter(ln)
        cells = next(csv.reader([ln], delimiter=delim), [])
        extra = _extra_map(cells)
        if "keyword" in extra:
            got = []
            for r in csv.DictReader(io.StringIO("\n".join(lines[i:])), delimiter=delim):
                if "negative" in str(r.get(extra.get("is_negative", ""), "") or "").lower():
                    continue
                if r.get(extra["keyword"]):
                    got.append(str(r[extra["keyword"]]))
            return got
    return [ln.strip().strip('"[]+') for ln in lines]


def analyze_terms(rows: list[dict[str, Any]], target_cpa: float | None = None, brand: list[str] | None = None,
                  keywords: list[str] | None = None, min_clicks: int = MIN_CLICKS) -> dict[str, Any]:
    rows = [r for r in rows if r.get("term")]
    if not rows:
        raise SearchAdsError("Qidiruv so'rovi (Search term / Поисковый запрос) ustuni topilmadi. Google Ads: Insights and reports → Search terms → Download.")
    spend, clicks, conv = (sum(r[k] for r in rows) for k in ("cost", "clicks", "conv"))
    cvr = conv / clicks if clicks else 0.0
    account_cpa = spend / conv if conv else None
    target = target_cpa or account_cpa
    kw_source = keywords if keywords is not None else [r["keyword"] for r in rows if r.get("keyword")]
    kw_words = [words(k) for k in {k for k in kw_source if k}]
    brand_words = {w for b in (brand or []) for w in words(b)}
    good = [words(r["term"]) for r in rows if r["conv"] > 0]

    stats: dict[tuple[str, ...], dict[str, Any]] = {}
    for idx, r in enumerate(rows):
        for g in ngrams(r["term"]):
            s = stats.setdefault(g, {"cost": 0.0, "clicks": 0.0, "conv": 0.0, "terms": set(), "campaigns": set()})
            s["cost"] += r["cost"]
            s["clicks"] += r["clicks"]
            s["conv"] += r["conv"]
            s["terms"].add(idx)
            s["campaigns"].add(r["campaign"])

    # Bir klikda bir nechta konversiya sanalsa (Google "Every"), CVR 100% dan oshadi: 1 - cvr manfiy bo'lib ketardi
    miss = 1.0 if cvr <= 0 else 1 - cvr if cvr < 1 else math.exp(-cvr)
    block, intent, watch, conflicts = [], [], [], []
    for g, s in stats.items():
        if s["conv"] > 0 or s["cost"] <= 0:
            continue
        kind = next((_INTENT_INDEX[w] for w in g if w in _INTENT_INDEX), None) if len(g) == 1 else None
        p0 = miss ** s["clicks"]
        cost_x = s["cost"] / target if target else 0.0
        # Yuzlab ibora birdan sinaladi, shuning uchun faqat ehtimol yetmaydi: pul ham maqsadli CPA dan oshgan bo'lishi kerak.
        proven = conv > 0 and s["clicks"] >= min_clicks and ((p0 <= P0_BLOCK and cost_x >= 1.0) or (cost_x >= BLOCK_COST_X and p0 <= P0_WATCH))
        maybe = conv > 0 and s["clicks"] >= min_clicks and (p0 <= P0_WATCH or cost_x >= 1.0)
        if not (proven or maybe or kind):
            continue
        item = {"ngram": " ".join(g), "words": len(g), "cost": round(s["cost"], 2), "clicks": int(s["clicks"]), "terms": len(s["terms"]),
                "campaigns": sorted(c for c in s["campaigns"] if c), "p_zero_by_chance": round(p0, 3), "cost_vs_target_cpa": round(cost_x, 2),
                "intent": kind, "_idx": s["terms"]}
        if any(w in brand_words for w in g):
            conflicts.append({**item, "reason": "brand"})
        elif any(_contains(k, g) for k in kw_words):
            conflicts.append({**item, "reason": "keyword"})
        elif any(_contains(t, g) for t in good):  # conv>0 filtri buni allaqachon ushlaydi; himoya ikki qavatli
            conflicts.append({**item, "reason": "converting_term"})
        elif proven:
            block.append(item)
        elif kind:
            intent.append(item)
        else:
            watch.append(item)

    def prune(items: list[dict[str, Any]], covered: set[int]) -> list[dict[str, Any]]:
        """Eng ko'p pulni qoplaydigan qisqa iborani qoldiradi: bir sarf ikki marta sanalmaydi."""
        kept = []
        for it in sorted(items, key=lambda x: (-x["cost"], x["words"], x["intent"] is None, x["ngram"])):
            fresh = it["_idx"] - covered
            if not fresh:
                continue
            it["new_cost"] = round(sum(rows[i]["cost"] for i in fresh), 2)
            covered |= it["_idx"]
            kept.append(it)
        return kept

    covered: set[int] = set()
    block = prune(block, covered)
    wasted = sum(rows[i]["cost"] for i in covered)
    intent = prune(intent, covered)
    watch = prune(watch, covered)
    expand = [
        {"term": r["term"], "conv": round(r["conv"], 2), "cpa": round(r["cost"] / r["conv"], 2), "campaign": r["campaign"], "adgroup": r["adgroup"]}
        for r in rows
        if r["conv"] >= 2 and (not target or r["cost"] / r["conv"] <= target) and words(r["term"]) not in kw_words
        and str(r.get("status") or "none").lower() in ("none", "нет", "не добавлено", "")
    ]
    for lst in (block, intent, watch, conflicts):
        for it in lst:
            it.pop("_idx", None)
    return {
        "schema": SCHEMA, "command": "terms", "currency": next((r["currency"] for r in rows if r["currency"]), ""),
        "totals": {"terms": len(rows), "spend": round(spend, 2), "clicks": int(clicks), "conversions": round(conv, 2),
                   "cpa": round(account_cpa, 2) if account_cpa else None, "cvr": round(cvr, 4)},
        "target_cpa": round(target, 2) if target else None, "target_source": "user" if target_cpa else ("account_average" if target else "none"),
        "wasted_spend": round(wasted, 2), "wasted_share": round(wasted / spend, 4) if spend else 0.0,
        "block": block, "intent_mismatch": intent, "watch": watch,
        "conflicts": sorted(conflicts, key=lambda x: -x["cost"])[:20], "expand": sorted(expand, key=lambda x: -x["conv"])[:20],
        "keyword_inventory": len(kw_words), "evidence": {"totals": "MEASURED_ACCOUNT_DATA", "intent_mismatch": "HEURISTIC_PRIOR_MODEL"},
        "sources": ["https://support.google.com/google-ads/answer/2453972"],
    }


def negatives_csv(res: dict[str, Any], fmt: str = "google", include_intent: bool = False) -> tuple[str, dict[str, Any]]:
    """Google Ads Editor CSV yoki Yandex uchun matn. Kalit so'z ro'yxati bo'lmasa — rad etadi (o'z kalitini bloklash xavfi)."""
    if not res["keyword_inventory"]:
        raise SearchAdsError("Kalit so'zlar ro'yxati yo'q: minus so'z o'z kalitingizni bloklashi mumkin. `Keyword` ustunli hisobot oling yoki --keywords bering.")
    items = res["block"] + (res["intent_mismatch"] if include_intent else [])
    skipped = []
    if fmt == "yandex":
        return "".join(f"-{it['ngram']}\n" for it in items), {"rows": len(items), "skipped": skipped}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(["Campaign", "Keyword", "Criterion Type"])
    n = 0
    for it in items:
        if not it["campaigns"]:
            skipped.append({"ngram": it["ngram"], "reason": "campaign_unknown"})
        for camp in it["campaigns"]:
            if camp[:1] in "=+-@\t\r":  # jadval dasturi formula deb o'qiydi; nomni o'zgartirsak Editor kampaniyani topolmaydi
                skipped.append({"ngram": it["ngram"], "campaign": camp, "reason": "unsafe_campaign_name"})
                continue
            w.writerow([camp, it["ngram"], "Campaign Negative Phrase"])
            n += 1
    return buf.getvalue(), {"rows": n, "skipped": skipped}


def analyze_share(rows: list[dict[str, Any]], target_cpa: float | None = None) -> dict[str, Any]:
    if not any("lost_budget" in r or "lost_rank" in r for r in rows):
        raise SearchAdsError("`Search lost IS (budget)` va `Search lost IS (rank)` ustunlari yo'q. Google Ads: Campaigns → Columns → Competitive metrics.")
    conv, spend = sum(r["conv"] for r in rows), sum(r["cost"] for r in rows)
    target = target_cpa or (spend / conv if conv else None)
    out = []
    for r in rows:
        lb, lr = _pct(r.get("lost_budget")), _pct(r.get("lost_rank"))
        cpa = r["cost"] / r["conv"] if r["conv"] else None
        if lb is None and lr is None:
            verdict = "NO_DATA"
        elif (lb or 0) >= LOST_IS_MIN and (lb or 0) >= (lr or 0):
            if cpa is None or r["conv"] < 5:
                verdict = "BUDGET_UNPROVEN" if not (target and r["cost"] >= 2 * target and r["conv"] <= 0) else "FIX_FIRST"
            else:
                verdict = "BUDGET" if target and cpa <= target else "FIX_FIRST"
        elif (lr or 0) >= LOST_IS_MIN:
            verdict = "RANK"
        else:
            verdict = "HEALTHY"
        out.append({"campaign": r["campaign"] or f"#{r['line']}", "cost": round(r["cost"], 2), "conversions": round(r["conv"], 2),
                    "cpa": round(cpa, 2) if cpa else None, "impression_share": _pct(r.get("impr_share")), "lost_budget": lb, "lost_rank": lr, "verdict": verdict})
    return {"schema": SCHEMA, "command": "share", "currency": next((r["currency"] for r in rows if r["currency"]), ""),
            "target_cpa": round(target, 2) if target else None, "target_source": "user" if target_cpa else "account_average",
            "campaigns": sorted(out, key=lambda x: -x["cost"]), "evidence": "MEASURED_ACCOUNT_DATA"}


def analyze_pmax(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not any(r.get("channel") for r in rows):
        raise SearchAdsError("Kanal (Channel) ustuni yo'q. Google Ads: Insights and reports → Channel performance → Download.")
    agg: dict[str, dict[str, float]] = {}
    for r in rows:
        a = agg.setdefault(r.get("channel") or "?", {"cost": 0.0, "conv": 0.0, "value": 0.0, "clicks": 0.0})
        for src, dst in (("cost", "cost"), ("conv", "conv"), ("value", "value"), ("clicks", "clicks")):
            a[dst] += r[src]
    spend, conv, value = (sum(a[k] for a in agg.values()) for k in ("cost", "conv", "value"))
    basis = "value" if value else "conv"
    base_total = value if value else conv
    out = []
    for ch, a in sorted(agg.items(), key=lambda kv: -kv[1]["cost"]):
        s_cost = a["cost"] / spend if spend else 0
        s_res = a[basis] / base_total if base_total else 0
        enough = conv > 0 and a["cost"] >= 2 * (spend / conv)
        verdict = "LOW" if not enough else ("CHECK" if s_cost >= 0.10 and s_res < s_cost * 0.5 else "OK")
        out.append({"channel": ch, "cost": round(a["cost"], 2), "conversions": round(a["conv"], 2), "value": round(a["value"], 2),
                    "cost_share": round(s_cost, 4), "result_share": round(s_res, 4), "cpa": round(a["cost"] / a["conv"], 2) if a["conv"] else None, "verdict": verdict})
    return {"schema": SCHEMA, "command": "pmax", "currency": next((r["currency"] for r in rows if r["currency"]), ""),
            "result_basis": "conversion_value" if value else "conversions", "channels": out, "evidence": "MEASURED_ACCOUNT_DATA"}


def analyze_shopping(rows: list[dict[str, Any]], breakeven_roas: float | None = None, target_cpa: float | None = None) -> dict[str, Any]:
    if not any(r.get("item_id") or r.get("product") for r in rows):
        raise SearchAdsError("Tovar (Item ID / Product title) ustuni topilmadi.")
    agg: dict[str, dict[str, Any]] = {}
    for r in rows:
        k = r.get("item_id") or r.get("product") or f"#{r['line']}"
        a = agg.setdefault(k, {"item": k, "title": r.get("product") or k, "cost": 0.0, "conv": 0.0, "value": 0.0, "clicks": 0.0, "impressions": 0.0})
        for f in ("cost", "conv", "value", "clicks", "impressions"):
            a[f] += r[f]
    spend, conv, value = (sum(a[k] for a in agg.values()) for k in ("cost", "conv", "value"))
    target = target_cpa or (spend / conv if conv else None)
    heroes, run = set(), 0.0
    for a in sorted(agg.values(), key=lambda x: -x["value"]):
        if not value or a["value"] <= 0 or run >= 0.8 * value:
            break
        heroes.add(a["item"])
        run += a["value"]
    out = []
    for a in agg.values():
        roas = a["value"] / a["cost"] if a["cost"] else None
        zero_burn = a["conv"] <= 0 and target and a["cost"] >= BLOCK_COST_X * target
        below = a["conv"] >= 3 and breakeven_roas and roas is not None and roas < breakeven_roas
        verdict = "BLEEDER" if (zero_burn or below) else ("ZOMBIE" if a["impressions"] == 0 or (a["clicks"] == 0 and a["impressions"] < 100)
                                                          else ("HERO" if a["item"] in heroes else "OK"))
        out.append({**{k: (round(v, 2) if isinstance(v, float) else v) for k, v in a.items()}, "roas": round(roas, 2) if roas else None, "verdict": verdict})
    counts = {v: sum(1 for x in out if x["verdict"] == v) for v in ("BLEEDER", "ZOMBIE", "HERO", "OK")}
    return {"schema": SCHEMA, "command": "shopping", "currency": next((r["currency"] for r in rows if r["currency"]), ""),
            "target_cpa": round(target, 2) if target else None, "breakeven_roas": breakeven_roas, "counts": counts,
            "spend": round(spend, 2),
            "bleeder_cost": round(sum(x["cost"] for x in out if x["verdict"] == "BLEEDER"), 2),
            "products": sorted(out, key=lambda x: -x["cost"]), "evidence": "MEASURED_ACCOUNT_DATA"}


def render(res: dict[str, Any], lang: str = "uz", limit: int = 15) -> str:
    t = T.get(lang, T["uz"])
    cur = res.get("currency") or ""
    m = lambda v: aea.fmt_money(v, cur) if cur else (f"{v:,.2f}" if v is not None else "—")  # noqa: E731
    pct = lambda v: "—" if v is None else f"{v * 100:.0f}%"  # noqa: E731
    L: list[str] = []
    if res["command"] == "terms":
        tot = res["totals"]
        L += [f"## {t['terms_title']}", "", t["totals"].format(spend=m(tot["spend"]), clicks=tot["clicks"], conv=f"{tot['conversions']:g}", cpa=m(tot["cpa"]) if tot["cpa"] else "—")]
        if not tot["conversions"]:
            L += ["", t["no_conv"]]
        else:
            L.append(t["waste"].format(amt=m(res["wasted_spend"]), pct=f"{res['wasted_share'] * 100:.0f}", n=len(res["block"])))
        if res["target_source"] == "account_average":
            L.append(t["no_target"])
        for key, field in (("block", "block"), ("intent", "intent_mismatch"), ("watch", "watch"), ("conflict", "conflicts")):
            if not res[field]:
                continue
            L += ["", f"**{t[key]}**"]
            for it in res[field][: limit if key != "conflict" else 6]:
                why = ""
                if tot["conversions"] and key != "conflict":
                    why = t["why_c"].format(x=it["cost_vs_target_cpa"]) if it["cost_vs_target_cpa"] >= BLOCK_COST_X else t["why_p"].format(p=f"{it['p_zero_by_chance'] * 100:.0f}")
                L.append("- " + t["row"].format(g=it["ngram"], cost=m(it["cost"]), clicks=it["clicks"], why=why))
        if res["expand"]:
            L += ["", f"**{t['expand']}**"] + [f"- «{e['term']}»: {e['conv']:g} {t['conv_word']}, CPA {m(e['cpa'])}" for e in res["expand"][:limit]]
        if not (res["block"] or res["intent_mismatch"] or res["watch"]):
            L += ["", t["nothing"]]
        else:
            L += ["", t["forms_g"], t["next"]]
    elif res["command"] == "share":
        L += [f"## {t['share_title']}", ""]
        for c in res["campaigns"][:limit]:
            L.append(f"- **{c['campaign']}**: {t['v_' + c['verdict']]} ({t['lost']} {t['lb']} {pct(c['lost_budget'])}, {t['lr']} {pct(c['lost_rank'])}; CPA {m(c['cpa']) if c['cpa'] else '—'})")
    elif res["command"] == "pmax":
        L += [f"## {t['pmax_title']}", ""]
        L += [f"- **{c['channel']}**: {m(c['cost'])} ({pct(c['cost_share'])} → {pct(c['result_share'])}). {t['p_' + c['verdict']]}" for c in res["channels"]]
        L += ["", t["pmax_note"]]
    else:
        c = res["counts"]
        L += [f"## {t['shop_title']}", "", t["s_summary"].format(n=sum(c.values()), b=c["BLEEDER"], z=c["ZOMBIE"], h=c["HERO"])]
        for v in ("BLEEDER", "HERO", "ZOMBIE"):
            items = [p for p in res["products"] if p["verdict"] == v][:limit]
            if items:
                L += ["", f"**{t['s_' + v]}**"] + [f"- {p['title']}: {m(p['cost'])}, {p['conv']:g} {t['conv_word']}, ROAS {p['roas'] if p['roas'] is not None else '—'}" for p in items]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="search-ads", description="Google/Yandex qidiruv reklamasi dvigateli (faqat o'qiydi)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("terms", "negatives", "share", "pmax", "shopping"):
        p = sub.add_parser(name)
        p.add_argument("--file", required=True, help="CSV yoki JSON hisobot")
        p.add_argument("--lang", choices=tuple(T), default="uz")
        p.add_argument("--json", action="store_true")
        p.add_argument("--target-cpa", type=float)
        if name in ("terms", "negatives"):
            p.add_argument("--keywords", help="faol kalit so'zlar (CSV yoki .txt)")
            p.add_argument("--brand", default="", help="himoyalanadigan brend so'zlari, vergul bilan")
            p.add_argument("--min-clicks", type=int, default=MIN_CLICKS)
        if name == "negatives":
            p.add_argument("--format", choices=("google", "yandex"), default="google")
            p.add_argument("--include-intent", action="store_true", help="'boshqa niyat' so'zlarini ham qo'shish")
            p.add_argument("--out", help="fayl yo'li (berilmasa ekranga)")
        if name == "shopping":
            p.add_argument("--breakeven-roas", type=float)
    a = ap.parse_args(argv)
    try:
        if a.target_cpa is not None and a.target_cpa <= 0:
            raise SearchAdsError("--target-cpa noldan katta bo'lishi kerak.")
        rows = load(a.file)
        if a.cmd in ("terms", "negatives"):
            kws = load_keywords(a.keywords) if a.keywords else None
            res = analyze_terms(rows, a.target_cpa, [b for b in a.brand.split(",") if b.strip()], kws, max(1, a.min_clicks))
            if a.cmd == "negatives":
                text, meta = negatives_csv(res, a.format, a.include_intent)
                if a.out:
                    out = Path(a.out)
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_bytes(("\ufeff" + text).encode("utf-8") if a.format == "google" else text.encode("utf-8"))
                    print(json.dumps({"written": str(out), **meta}, ensure_ascii=False))
                else:
                    print(text, end="")
                    if meta["skipped"]:
                        print(json.dumps({"skipped": meta["skipped"]}, ensure_ascii=False), file=sys.stderr)
                return 0
        elif a.cmd == "share":
            res = analyze_share(rows, a.target_cpa)
        elif a.cmd == "pmax":
            res = analyze_pmax(rows)
        else:
            res = analyze_shopping(rows, a.breakeven_roas, a.target_cpa)
    except (ValueError, OSError) as exc:
        print(f"XATO: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(res, ensure_ascii=False, indent=2) if a.json else render(res, a.lang))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
