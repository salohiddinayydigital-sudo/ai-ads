#!/usr/bin/env python3
"""quick-audit — bitta buyruqda to'liq tekshiruv: eksportlar + landing -> puli bo'yicha tartiblangan ishlar ro'yxati (0 token).

Fayl turini o'zi taniydi: Meta/Google/Yandex kampaniya eksporti, qidiruv so'rovlari, ko'rsatish ulushi, PMax kanallari, Shopping tovarlari.

  python3 tools/quick-audit.py --files meta.csv terms.csv --target-cpa 5 [--breakeven-roas 2.5] [--url https://sayt.uz --ad-text "..."]
                               [--signal emq=6.4 --signal capi=yes --signal dedup=yes --signal pixel=yes] [--lang uz|ru|en] [--html audit.html] [--pdf audit.pdf] [--json]

Natija: 1) hozir nima qilish kerak (yo'qotilayotgan pul bo'yicha), 2) nimani ko'paytirish mumkin, 3) nimani bilolmadik va qaysi ma'lumot kerak.
Halollik: bir pul ikki hisobotda ko'rinsa, qo'shib yuborilmaydi; dalil yetmasa ball chiqmaydi; hisobga hech narsa yozilmaydi.
"""

from __future__ import annotations

import argparse
import html
import importlib
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tyrion_core as tcore  # noqa: E402

aea = importlib.import_module("ad-export-analyzer")
sa = importlib.import_module("search-ads")
la = importlib.import_module("landing-audit")
scoring = importlib.import_module("audit_scoring")

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # pragma: no cover
            pass

MIN_COVERAGE = 60
LANGS = ("uz", "ru", "en")
SIGNALS = ("pixel", "capi", "dedup", "emq")

T: dict[str, dict[str, str]] = {
    "uz": {
        "title": "Reklama hisobi tekshiruvi", "now": "Hozir qiling", "grow": "Ko'paytirish mumkin", "unk": "Bilolmadik: shu ma'lumot kerak", "ok": "Joyida", "files": "Ko'rilgan ma'lumot",
        "waste": "Behuda ketayotgan pul: kamida {items}", "no_waste": "Aniq behuda sarf topilmadi", "waste_unknown": "Behuda sarf hisoblanmadi: buning uchun xarajat va natija ustunlari bor hisobot kerak", "zero_head": "{spend} sarflangan, bitta ham natija yozilmagan", "zero_contact": "{f}: qo'ng'iroq ham, yozishma ham yo'q. Reklamadagi telefon raqami, qo'ng'iroq tugmasi va Direct ishlashini o'z telefoningizdan sinab ko'ring", "no_results": "{f}: natija ustuni o'qilmadi, shuning uchun behuda sarf hisoblanmadi. Ads Manager'da 'Results' (Natijalar) ustunini qo'shib qayta eksport qiling. O'qilmagan ustunlar: {cols}", "zero_all": "{f}: hech qaysi reklamada natija yo'q. Avval o'lchovni tekshiring (Pixel, konversiya sozlamasi). U ishlayotgan bo'lsa, bu pulning hammasi natijasiz ketgan", "score": "Hisob holati: {h}/100 (tekshirilgan qismi {c}%)", "no_score": "Umumiy ball chiqarilmadi: bandlarning atigi {c}% i tekshirildi",
        "overlap": "Bir pul bir nechta hisobotda ko'rinishi mumkin, shuning uchun summalar qo'shilmagan: eng kattasi olingan.",
        "safe": "Hisobga hech narsa yozilmadi. Har o'zgarishni o'zingiz tasdiqlaysiz.", "err": "o'qilmadi", "bad_target": "{f}: hisob {cur} da, unga maqsadli CPA berilmagan. O'z o'rtachasiga solishtirildi. Aniqroq bo'lishi uchun {cur} dagi maqsadni ham bering, masalan --target-cpa USD=7,{cur}=…", "e_missing": "fayl topilmadi", "e_format": "kerakli ustunlar topilmadi yoki fayl buzilgan", "no_target": "Maqsadli CPA berilmadi: hisobning o'z o'rtachasiga solishtirildi. Aniqroq bo'lishi uchun --target-cpa bering.",
        "kill": "«{n}»: {spend} sarf, {conv} natija{cpa}. To'xtating yoki kreativ va taklifni yangilang.", "watch": "«{n}» ni kuzating: {spend} sarf, {conv} natija. Hukm uchun hali erta.",
        "scale": "«{n}»: CPA {cpa}, {conv} natija. Byudjetni har 48 soatda ko'pi bilan 20% oshiring.", "term": "«{n}» so'zini minusga qo'shing: {spend}, 0 konversiya.",
        "product": "«{n}» tovarini Shopping'dan chiqaring yoki stavkasini tushiring: {spend}, ROAS {roas}.", "zombie": "{n} ta tovar umuman ko'rinmayapti: sarlavha, rasm va narxni tekshiring.",
        "BUDGET": "«{n}»: byudjet tugab, ko'rsatishlarning {lost}% i yo'qolyapti, CPA esa maqsadda. Byudjetni har 48 soatda ko'pi bilan 20% oshiring.", "FIX_FIRST": "«{n}» ga pul qo'shmang: byudjet cheklagan, lekin CPA yomon.",
        "RANK": "«{n}»: past reyting sabab ko'rsatishlarning {lost}% i yo'qolyapti. E'lon va landing mosligini yaxshilang.", "CHECK": "PMax «{n}» kanali: sarfning {cs}% i, natijaning {rs}% i. Joylashuv istisnolarini tekshiring.",
        "landing": "Sahifa: {fix}", "emq": "Event Match Quality {v}: telefon, email va fbp/fbc parametrlarini CAPI bilan yuboring (kamida 6).",
        "pixel": "Meta Pixel ishlamayapti yoki o'rnatilmagan.", "capi": "CAPI ulanmagan: brauzer yo'qotgan konversiyalar qaytmayapti.", "dedup": "Pixel va CAPI bir hodisani ikki marta sanayapti: event_id ni moslang.",
        "need_export": "Kampaniya eksporti (CSV)", "need_terms": "Google/Yandex qidiruv so'rovlari hisoboti", "need_share": "Ko'rsatish ulushi ustunlari bilan kampaniyalar hisoboti", "need_landing": "Reklama olib boradigan sahifa havolasi",
        "need_signals": "Events Manager'dagi holat: Pixel, CAPI, takror hisoblash, EMQ",
        "c_waste": "Behuda sarf 10% dan kam", "c_terms": "Qidiruv so'zlari toza", "c_share": "Yaxshi kampaniyalar byudjetga tiqilmagan", "c_shop": "Zarar keltiradigan tovar yo'q", "c_landing": "Reklama sahifasi sog'lom",
        "c_pixel": "Meta Pixel ishlayapti", "c_capi": "CAPI ulangan", "c_dedup": "Hodisalar bir marta sanaladi", "c_emq": "EMQ kamida 6",
    },
    "ru": {
        "title": "Проверка рекламного аккаунта", "now": "Сделайте сейчас", "grow": "Можно усилить", "unk": "Не смогли проверить: нужны данные", "ok": "В порядке", "files": "Изученные данные",
        "waste": "Уходит впустую: минимум {items}", "no_waste": "Явных пустых расходов не найдено", "waste_unknown": "Пустые расходы не посчитаны: нужен отчёт со столбцами расхода и результатов", "zero_head": "Потрачено {spend}, ни одного результата не записано", "zero_contact": "{f}: нет ни звонков, ни переписок. Проверьте со своего телефона номер в объявлении, кнопку звонка и Direct", "no_results": "{f}: столбец с результатами не распознан, поэтому пустые расходы не посчитаны. Добавьте в Ads Manager столбец 'Результаты' и выгрузите заново. Нераспознанные столбцы: {cols}", "zero_all": "{f}: ни у одного объявления нет результата. Сначала проверьте отслеживание (пиксель, настройку конверсии). Если оно работает, все эти деньги ушли без результата", "score": "Состояние аккаунта: {h}/100 (проверено {c}%)", "no_score": "Общий балл не выставлен: проверено лишь {c}% пунктов",
        "overlap": "Одни и те же деньги видны в разных отчётах, поэтому суммы не складываются: взята наибольшая.",
        "safe": "В аккаунт ничего не записано. Каждое изменение подтверждаете вы.", "err": "не прочитан", "bad_target": "{f}: аккаунт в {cur}, целевой CPA в этой валюте не задан. Сравнили с его собственным средним. Для точности добавьте цель в {cur}, например --target-cpa USD=7,{cur}=…", "e_missing": "файл не найден", "e_format": "не найдены нужные столбцы или файл повреждён", "no_target": "Целевой CPA не задан: сравнение со средним по аккаунту. Для точности укажите --target-cpa.",
        "kill": "«{n}»: расход {spend}, результат {conv}{cpa}. Остановите или обновите креатив и оффер.", "watch": "Наблюдайте «{n}»: расход {spend}, результат {conv}. Для вывода рано.",
        "scale": "«{n}»: CPA {cpa}, результатов {conv}. Повышайте бюджет не более чем на 20% раз в 48 часов.", "term": "Добавьте «{n}» в минус-слова: {spend}, 0 конверсий.",
        "product": "Уберите товар «{n}» из Shopping или снизьте ставку: {spend}, ROAS {roas}.", "zombie": "Товаров без показов: {n}. Проверьте названия, фото и цены.",
        "BUDGET": "«{n}»: бюджет заканчивается, теряется {lost}% показов при CPA в цели. Повышайте бюджет не более чем на 20% раз в 48 часов.", "FIX_FIRST": "Не добавляйте деньги в «{n}»: бюджет ограничен, но CPA плохой.",
        "RANK": "«{n}»: из-за низкого рейтинга теряется {lost}% показов. Улучшите объявления и соответствие лендинга.", "CHECK": "Канал PMax «{n}»: {cs}% расхода и {rs}% результата. Проверьте исключения площадок.",
        "landing": "Страница: {fix}", "emq": "Event Match Quality {v}: передавайте через CAPI телефон, email и fbp/fbc (минимум 6).",
        "pixel": "Meta Pixel не работает или не установлен.", "capi": "CAPI не подключён: потерянные браузером конверсии не возвращаются.", "dedup": "Pixel и CAPI считают событие дважды: согласуйте event_id.",
        "need_export": "Экспорт кампаний (CSV)", "need_terms": "Отчёт по поисковым запросам Google/Яндекс", "need_share": "Отчёт по кампаниям с колонками доли показов", "need_landing": "Ссылка на посадочную страницу",
        "need_signals": "Данные из Events Manager: Pixel, CAPI, дедупликация, EMQ",
        "c_waste": "Пустой расход меньше 10%", "c_terms": "Поисковые запросы чистые", "c_share": "Хорошие кампании не упираются в бюджет", "c_shop": "Нет убыточных товаров", "c_landing": "Посадочная страница здорова",
        "c_pixel": "Meta Pixel работает", "c_capi": "CAPI подключён", "c_dedup": "События считаются один раз", "c_emq": "EMQ не ниже 6",
    },
    "en": {
        "title": "Ad account check", "now": "Do now", "grow": "Room to grow", "unk": "Could not check: data needed", "ok": "Fine", "files": "Data reviewed",
        "waste": "Money being wasted: at least {items}", "no_waste": "No clear waste found", "waste_unknown": "Waste was not calculated: this needs a report with cost and result columns", "zero_head": "{spend} spent, not a single result recorded", "zero_contact": "{f}: no calls and no conversations. Test the phone number, the call button and Direct from your own phone", "no_results": "{f}: no results column was recognised, so waste was not calculated. Add the 'Results' column in Ads Manager and export again. Columns not read: {cols}", "zero_all": "{f}: no ad has a result. Check tracking first (pixel, conversion setup). If it works, all of this money brought nothing", "score": "Account health: {h}/100 ({c}% of checks assessed)", "no_score": "No overall score: only {c}% of checks could be assessed",
        "overlap": "The same money can appear in several reports, so amounts are not added up: the largest is shown.",
        "safe": "Nothing was written to the account. You approve every change.", "err": "could not be read", "bad_target": "{f}: this account is in {cur} and has no target CPA in that currency. Compared with its own average. For a sharper answer add a {cur} target, e.g. --target-cpa USD=7,{cur}=…", "e_missing": "file not found", "e_format": "required columns are missing or the file is damaged", "no_target": "No target CPA given: compared with the account's own average. Pass --target-cpa for a sharper answer.",
        "kill": "“{n}”: {spend} spent, {conv} results{cpa}. Stop it or refresh the creative and offer.", "watch": "Watch “{n}”: {spend} spent, {conv} results. Too early to judge.",
        "scale": "“{n}”: CPA {cpa}, {conv} results. Raise budget by at most 20% every 48 hours.", "term": "Add “{n}” as a negative keyword: {spend}, 0 conversions.",
        "product": "Remove “{n}” from Shopping or lower its bid: {spend}, ROAS {roas}.", "zombie": "{n} products get no impressions: check titles, images and prices.",
        "BUDGET": "“{n}”: budget runs out and {lost}% of impressions are lost while CPA is on target. Raise budget by at most 20% every 48 hours.", "FIX_FIRST": "Do not add money to “{n}”: it is budget-limited but CPA is poor.",
        "RANK": "“{n}”: low ad rank loses {lost}% of impressions. Improve ad and landing relevance.", "CHECK": "PMax channel “{n}”: {cs}% of spend, {rs}% of results. Check placement exclusions.",
        "landing": "Page: {fix}", "emq": "Event Match Quality {v}: send phone, email and fbp/fbc through CAPI (at least 6).",
        "pixel": "Meta Pixel is not working or not installed.", "capi": "CAPI is not connected: conversions lost by the browser are not recovered.", "dedup": "Pixel and CAPI count the same event twice: align event_id.",
        "need_export": "Campaign export (CSV)", "need_terms": "Google/Yandex search terms report", "need_share": "Campaign report with impression share columns", "need_landing": "Link to the landing page",
        "need_signals": "Events Manager status: Pixel, CAPI, deduplication, EMQ",
        "c_waste": "Wasted spend under 10%", "c_terms": "Search terms are clean", "c_share": "Good campaigns are not budget-capped", "c_shop": "No loss-making products", "c_landing": "Landing page is healthy",
        "c_pixel": "Meta Pixel works", "c_capi": "CAPI connected", "c_dedup": "Events counted once", "c_emq": "EMQ is at least 6",
    },
}

# control id -> (severity, qaysi ma'lumot kerak)
CONTROLS = {
    "waste": ("critical", "need_export"), "terms": ("high", "need_terms"), "share": ("medium", "need_share"), "shop": ("medium", None),
    "landing": ("high", "need_landing"), "pixel": ("critical", "need_signals"), "capi": ("high", "need_signals"), "dedup": ("high", "need_signals"), "emq": ("medium", "need_signals"),
}


def detect_kinds(path: Path) -> list[str]:
    rows, _ = aea.load_export(path)
    if not rows:
        return []
    ex = sa._extra_map([str(h) for h in rows[0]])
    if "term" in ex:
        return ["terms"]
    if "item_id" in ex or "product" in ex:
        return ["shopping"]
    mapping = aea.map_headers([str(h) for h in rows[0]])[0]
    if "channel" in ex and not {"campaign", "adset", "ad"} & set(mapping.values()):
        return ["pmax"]
    return ["export"] + (["share"] if "lost_budget" in ex or "lost_rank" in ex else [])


def _signal(raw: list[str] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for item in raw or []:
        k, sep, v = item.partition("=")
        k, v = k.strip().lower(), v.strip().lower()
        if not sep or k not in SIGNALS:
            raise ValueError(f"--signal faqat {', '.join(SIGNALS)} ni qabul qiladi (masalan emq=6.4, capi=yes). Topildi: {item!r}")
        if k == "emq":
            out[k] = tcore.require_number(v, "emq", min_val=0.0, max_val=10.0)
        elif v in ("yes", "ha", "да", "true", "1"):
            out[k] = True
        elif v in ("no", "yo'q", "yoq", "нет", "false", "0"):
            out[k] = False
        else:
            raise ValueError(f"--signal {k}: yes yoki no yozing. Topildi: {v!r}")
    return out


def parse_target(raw: str | None) -> float | dict[str, float] | None:
    """`7` yoki `USD=7,UZS=90000` (hisoblar turli valyutada bo'lsa)."""
    if raw is None or not str(raw).strip():
        return None
    out: dict[str, float] = {}
    for part in str(raw).split(","):
        cur, _, val = part.strip().rpartition("=")
        try:
            num = float(val)
        except ValueError:
            num = float("nan")
        if not (0 < num < float("inf")) or (cur and not (len(cur.strip()) == 3 and cur.strip().isalpha())) or (not cur and "," in str(raw)):
            raise ValueError("--target-cpa: musbat son (7) yoki valyuta bo'yicha USD=7,UZS=90000 ko'rinishida bering.")
        out[cur.strip().upper()] = num
    return out[""] if "" in out else out


def run_audit(files: list[str], target_cpa: float | dict[str, float] | None = None, breakeven_roas: float | None = None, url: str = "", landing_file: str = "",
              ad_text: str = "", signals: dict[str, Any] | None = None, brand: list[str] | None = None, lang: str = "uz") -> dict[str, Any]:
    t = T[lang]
    items: list[dict[str, Any]] = []
    grow: list[dict[str, Any]] = []
    seen_files, errors = [], []
    wastes: list[tuple[float, float, str, str]] = []  # (summa, ulush, valyuta, fayl)
    status: dict[str, tuple[str, str]] = {}
    relative = no_pixel_on_page = False

    def add(kind: str, money: float, cur: str, src: str, text: str, sev: str = "high", target: list | None = None, name: str = "") -> None:
        (items if target is None else target).append({"kind": kind, "name": name, "money": round(money, 2), "currency": cur, "source": src, "severity": sev, "text": text,
                                                       "needs_approval": kind in ("kill", "scale", "term", "product", "BUDGET")})

    def fm(v: float | None, cur: str) -> str:
        return aea.fmt_money(v, cur) if v is not None else "—"

    notes: list[str] = []
    spent: dict[str, float] = {}  # valyuta bo'yicha eng katta hisobot sarfi: turli valyutadagi summalarni solishtirish uchun

    def target_for(cur: str) -> float | None:
        return target_cpa.get(cur) if isinstance(target_cpa, dict) else target_cpa

    def export(p: Path) -> dict[str, Any]:
        kw = {"breakeven_roas": breakeven_roas, "lang": lang}
        if isinstance(target_cpa, dict):
            r = aea.analyze_export(p, target_cpa=None, **kw)
            if target_for(r["currency"]) is None:
                notes.append(t["bad_target"].format(f=p.name, cur=r["currency"]))
                return r
            return aea.analyze_export(p, target_cpa=target_for(r["currency"]), **kw)
        try:
            return aea.analyze_export(p, target_cpa=target_cpa, **kw)
        except aea.TargetCurrencyError as exc:
            notes.append(t["bad_target"].format(f=p.name, cur=exc.currency))
            return aea.analyze_export(p, target_cpa=None, **kw)

    def rows_and_target(p: Path) -> tuple[list[dict[str, Any]], float | None]:
        rows = sa.load(p)
        return rows, target_for(next((x["currency"] for x in rows if x["currency"]), "USD"))

    for f in files:
        p = Path(f)
        try:
            kinds = detect_kinds(p)
            for kind in kinds:
                if kind == "export":
                    r = export(p)
                    cur, s = r["currency"], r["summary"]
                    spent[cur] = max(spent.get(cur, 0.0), s["total_spend"])
                    relative = relative or r["target_cpa_basis"] != "USER_PROVIDED"
                    for d in r["decisions"]:
                        v = str(d["verdict"])
                        cpa = f", CPA {fm(d['cpa'], cur)}" if d["cpa"] else ""
                        kw = {"n": d["name"], "spend": fm(d["spend"], cur), "conv": d["conversions"], "cpa": cpa}
                        tgt = d.get("target_cpa") or 0
                        if v.startswith("KILL"):
                            add("kill", max(0.0, d["spend"] - d["conversions"] * tgt), cur, p.name, t["kill"].format(**kw), "critical", name=d["name"])
                        elif v.startswith("WATCH"):
                            add("watch", 0, cur, p.name, t["watch"].format(**kw), "low")
                        elif v.startswith("SCALE"):
                            add("scale", d["spend"], cur, p.name, t["scale"].format(**{**kw, "cpa": fm(d["cpa"], cur)}), "medium", grow, d["name"])
                    wp = s.get("wasted_spend_pct")
                    # Turli natijalar aralash bo'lsa total_conversions=None: bu "nol" emas
                    results, kinds_seen = s["raw_unfiltered_conversions_sum"], {d["conversion_family"] for d in r["decisions"]}
                    if not r["results_column_found"]:
                        notes.append(t["no_results"].format(f=p.name, cols=", ".join(r["unmapped_columns"]) or "—"))
                    elif results and wp is not None:
                        if s["estimated_wasted_spend"]:
                            wastes.append((s["estimated_wasted_spend"], wp, cur, p.name))
                        status["waste"] = ("pass" if wp < 10 else ("warn" if wp < 25 else "fail"), f"{wp:g}%")
                    elif s["total_spend"] and kinds_seen - {aea.UPPER_FUNNEL, "EXCLUDED"}:  # faqat trafik/qamrov bo'lsa lid kutilmagan
                        contact = kinds_seen & {"CALL", "MESSAGING"} and not kinds_seen & {"LEAD", "PURCHASE", "UNSPECIFIED"}
                        add("zero_all", s["total_spend"], cur, p.name, t["zero_contact" if contact else "zero_all"].format(f=p.name, spend=fm(s["total_spend"], cur)), "critical")
                        status["waste"] = ("fail", "")
                elif kind == "share":
                    r = sa.analyze_share(*rows_and_target(p))
                    for c in r["campaigns"]:
                        v = c["verdict"]
                        if v in ("BUDGET", "FIX_FIRST", "RANK"):
                            lost = round(100 * ((c["lost_rank"] if v == "RANK" else c["lost_budget"]) or 0))
                            add(v, 0, r["currency"], p.name, t[v].format(n=c["campaign"], lost=lost), "medium", grow if v == "BUDGET" else None, c["campaign"])
                    vs = {c["verdict"] for c in r["campaigns"]}
                    status["share"] = ("warn" if "BUDGET" in vs else "pass", "")
                elif kind == "terms":
                    r = sa.analyze_terms(*rows_and_target(p), brand)
                    spent[r["currency"]] = max(spent.get(r["currency"], 0.0), r["totals"]["spend"])
                    for b in r["block"]:
                        add("term", b["new_cost"], r["currency"], p.name, t["term"].format(n=b["ngram"], spend=fm(b["cost"], r["currency"])))
                    if r["totals"]["conversions"]:
                        wp = round(100 * r["wasted_share"], 1)
                        if r["wasted_spend"]:
                            wastes.append((r["wasted_spend"], wp, r["currency"], p.name))
                        status["terms"] = ("pass" if wp < 10 else ("warn" if wp < 25 else "fail"), f"{wp:g}%")
                elif kind == "shopping":
                    rows, tgt_cpa = rows_and_target(p)
                    r = sa.analyze_shopping(rows, breakeven_roas, tgt_cpa)
                    spent[r["currency"]] = max(spent.get(r["currency"], 0.0), r["spend"])
                    lost_total = 0.0
                    for x in r["products"]:
                        if x["verdict"] == "BLEEDER":
                            # Qaytargan qismi ayiriladi: ROAS 1.5, zararsiz 2 bo'lsa, sarfning chorak qismi yo'qotilgan
                            lost_money = x["cost"] * (1 - min(1.0, (x["roas"] or 0) / breakeven_roas)) if breakeven_roas else x["cost"]
                            lost_total += lost_money
                            add("product", lost_money, r["currency"], p.name, t["product"].format(n=x["title"], spend=fm(x["cost"], r["currency"]), roas=x["roas"] if x["roas"] is not None else 0))
                    if lost_total and r["spend"]:
                        wastes.append((lost_total, round(100 * lost_total / r["spend"], 1), r["currency"], p.name))
                    if r["counts"]["ZOMBIE"]:
                        add("zombie", 0, r["currency"], p.name, t["zombie"].format(n=r["counts"]["ZOMBIE"]), "low")
                    status["shop"] = ("fail" if r["counts"]["BLEEDER"] else "pass", "")
                else:
                    r = sa.analyze_pmax(sa.load(p))
                    for c in r["channels"]:
                        if c["verdict"] == "CHECK":
                            add("CHECK", 0, r["currency"], p.name, t["CHECK"].format(n=c["channel"], cs=round(100 * c["cost_share"]), rs=round(100 * c["result_share"])), "medium")
            seen_files.append({"file": p.name, "kinds": kinds})
        except (ValueError, OSError) as exc:
            errors.append({"file": p.name, "error": str(exc) if lang == "uz" else t["e_missing" if not p.is_file() else "e_format"], "detail": str(exc)})

    if url or landing_file:
        try:
            if url:
                got = la.fetch(url)
                r = la.audit(got["html"], got["url"], ad_text, got)
            else:
                r = la.audit(Path(landing_file).read_text(encoding="utf-8", errors="replace"), "", ad_text)
            for c in r["checks"]:
                if c["status"] in ("fail", "warn") and c["severity"] in ("critical", "high"):
                    fix = la.CHECKS[c["id"].split(".", 1)[1]][1][lang][1]
                    add("landing", 0, "", r["url"] or landing_file, t["landing"].format(fix=fix), "critical" if c["status"] == "fail" and c["severity"] == "critical" else "medium")
            no_pixel_on_page = any(c["id"] == "landing.tracking" and c["status"] == "fail" for c in r["checks"])
            sc = r["score"]
            if sc["health"] is not None and sc["evidence_coverage_pct"] >= la.MIN_COVERAGE:
                status["landing"] = ("pass" if sc["health"] >= 80 else ("warn" if sc["health"] >= 55 else "fail"), f"{sc['health']:g}/100")
            seen_files.append({"file": r["url"] or landing_file, "kinds": ["landing"]})
        except (ValueError, OSError) as exc:
            errors.append({"file": url or landing_file, "error": str(exc)})

    for k, v in (signals or {}).items():
        good = v >= 6 if k == "emq" else bool(v)
        status[k] = ("pass" if good else "fail", f"{v:g}" if k == "emq" else "")
        if not good:
            add(k, 0, "", "events_manager", t[k].format(v=v), CONTROLS[k][0])

    if no_pixel_on_page and status.get("pixel", ("",))[0] == "pass":
        del status["pixel"]  # "ishlayapti" deyilgan, lekin sahifada ko'rinmadi: ziddiyat hal bo'lguncha noma'lum
    checks = [{"id": f"quick.{c}", "status": status.get(c, ("unknown" if need else "n_a", ""))[0], "severity": sev, "note": status.get(c, ("", ""))[1],
               "evidence_label": ("USER_PROVIDED" if c in SIGNALS else ("OBSERVED" if c == "landing" else "MEASURED_ACCOUNT_DATA")) if c in status else "UNVERIFIED"}
              for c, (sev, need) in CONTROLS.items()]
    # Bitta kampaniya haqida bitta gap: to'xtatish tavsiyasi bor joyda "pul qo'shmang" ortiqcha; byudjet yo'qotishi aniqroq gap
    killed = {x["name"] for x in items if x["kind"] == "kill"}
    items = [x for x in items if not (x["kind"] in ("FIX_FIRST", "RANK") and x["name"] in killed)]
    capped = {x["name"]: x for x in grow if x["kind"] == "BUDGET"}
    for x in grow:
        if x["kind"] == "scale" and x["name"] in capped:
            capped[x["name"]]["money"] = x["money"]
    grow = [x for x in grow if not (x["kind"] == "scale" and x["name"] in capped)]
    sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    share = lambda x: x["money"] / (spent.get(x["currency"]) or 1.0) if len(spent) > 1 else x["money"]  # noqa: E731
    items.sort(key=lambda x: (x["kind"] == "watch", -share(x), sev_rank[x["severity"]]))
    grow.sort(key=lambda x: -share(x))
    need = [CONTROLS[c][1] for c in CONTROLS if c not in status and CONTROLS[c][1]]
    # Har valyutadan bittadan (eng kattasi); birinchi o'rinda sarfga nisbatan eng katta yo'qotish
    tops = sorted((max(w for w in wastes if w[2] == cur) for cur in {w[2] for w in wastes}), key=lambda w: -w[0] / (spent.get(w[2]) or w[0]))
    heads = [{"amount": round(w[0], 2), "pct": w[1], "currency": w[2], "source": w[3]} for w in tops]
    return {
        "schema": "tyrion.quick_audit/v1", "date": date.today().isoformat(), "lang": lang, "target_cpa": target_cpa, "relative_target": relative and target_cpa is None and not notes,
        "headline_waste": heads[0] if heads else None, "waste_by_currency": heads, "notes": notes, "waste_reports": len(wastes), "waste_measured": bool({"waste", "terms"} & set(status)),
        "do_now": items, "grow": grow, "checks": checks, "score": scoring.score(checks), "missing": list(dict.fromkeys(need)), "inputs": seen_files, "errors": errors,
        "mutations": 0,
    }


def _blocks(res: dict[str, Any], limit: int) -> dict[str, Any]:
    t = T[res["lang"]]
    sc, hw = res["score"], res["headline_waste"]
    cov = sc["evidence_coverage_pct"] or 0
    zero = next((t["zero_head"].format(spend=aea.fmt_money(x["money"], x["currency"])) for x in res["do_now"] if x["kind"] == "zero_all"), None)
    return {
        "t": t,
        "waste": t["waste"].format(items=" · ".join(f"{aea.fmt_money(w['amount'], w['currency'])} ({w['source']}, {w['pct']:g}%)" for w in res["waste_by_currency"])) if hw else zero or (t["no_waste"] if res["waste_measured"] else t["waste_unknown"]),
        "score": t["score"].format(h=round(sc["health"]), c=round(cov)) if sc["health"] is not None and cov >= MIN_COVERAGE else t["no_score"].format(c=round(cov)),
        "now": res["do_now"][:limit], "grow": res["grow"][:6], "ok": [t["c_" + c["id"][6:]] for c in res["checks"] if c["status"] == "pass"], "missing": [t[m] for m in res["missing"]],
    }


def render(res: dict[str, Any], limit: int = 10) -> str:
    b = _blocks(res, limit)
    t = b["t"]
    L = [f"## {t['title']}", "", f"**{b['waste']}**", b["score"]]
    if res["waste_reports"] > 1:
        L.append(t["overlap"])
    if res["relative_target"]:
        L.append(t["no_target"])
    for title, rows in ((t["now"], b["now"]), (t["grow"], b["grow"])):
        if rows:
            L += ["", f"**{title}**"] + [f"{i}. {x['text']}" for i, x in enumerate(rows, 1)]
    if b["ok"]:
        L += ["", f"**{t['ok']}**: " + "; ".join(b["ok"])]
    if b["missing"]:
        L += ["", f"**{t['unk']}**"] + [f"- {m}" for m in b["missing"]]
    if res["notes"]:
        L += [""] + [f"- {n}" for n in res["notes"]]
    if res["errors"]:
        L += [""] + [f"- {e['file']} {t['err']}: {e['error']}" for e in res["errors"]]
    L += ["", t["safe"]]
    return "\n".join(L)


def render_html(res: dict[str, Any]) -> str:
    rh = importlib.import_module("report-html")
    b, e = _blocks(res, 30), html.escape
    t = b["t"]
    sevs = {"critical": "critical", "high": "high", "medium": "medium", "low": "low"}
    li = lambda rows: "".join(f"<li><span class='sev {sevs[x['severity']]}'>●</span> {e(x['text'])} <span class='small'>{e(str(x['source']))}</span></li>" for x in rows)  # noqa: E731
    parts = [f"<h1>{e(t['title'])}</h1><p class='meta'>{res['date']}</p>",
             f"<div class='tiles'><div class='tile bad'><div class='v' style='font-size:1.15rem'>{e(b['waste'])}</div></div><div class='tile'><div class='v' style='font-size:1.15rem'>{e(b['score'])}</div></div></div>"]
    notes = ([t["overlap"]] if res["waste_reports"] > 1 else []) + ([t["no_target"]] if res["relative_target"] else [])
    parts += [f"<p class='small'>{e(n)}</p>" for n in notes]
    for title, rows in ((t["now"], b["now"]), (t["grow"], b["grow"])):
        if rows:
            parts.append(f"<h2>{e(title)}</h2><ol>{li(rows)}</ol>")
    if b["ok"]:
        parts.append(f"<h2>{e(t['ok'])}</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in b["ok"]) + "</ul>")
    if b["missing"]:
        parts.append(f"<h2>{e(t['unk'])}</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in b["missing"]) + "</ul>")
    if res["notes"]:
        parts.append("<ul>" + "".join(f"<li>{e(n)}</li>" for n in res["notes"]) + "</ul>")
    parts.append(f"<h2>{e(t['files'])}</h2><p class='small'>" + e(", ".join(x["file"] for x in res["inputs"]) or "—") + "".join(f"<br>{e(x['file'])} {e(t['err'])}: {e(x['error'])}" for x in res["errors"]) + "</p>")
    parts.append(f"<footer>{e(t['safe'])}</footer>")
    return (f"<!doctype html><html lang='{res['lang']}'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(t['title'])}</title><style>{rh.CSS}li{{margin:.45em 0}}</style></head><body><main>{''.join(parts)}</main></body></html>")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="quick-audit", description="Eksportlar + landing: bitta buyruqda to'liq tekshiruv (faqat o'qiydi)")
    ap.add_argument("--files", nargs="+", default=[], help="CSV/JSON eksportlar (turi o'zi aniqlanadi)")
    ap.add_argument("--target-cpa", help="bitta mijozga to'lashga tayyor summa: 7 yoki valyuta bo'yicha USD=7,UZS=90000"); ap.add_argument("--breakeven-roas", type=float)
    ap.add_argument("--url", default=""); ap.add_argument("--landing-file", default=""); ap.add_argument("--ad-text", default="")
    ap.add_argument("--signal", action="append", help="pixel|capi|dedup=yes/no, emq=0..10 (Events Manager'dan)")
    ap.add_argument("--brand", default="", help="minusga tushmaydigan brend so'zlari, vergul bilan")
    ap.add_argument("--lang", choices=LANGS, default="uz"); ap.add_argument("--html", help="HTML hisobot yo'li"); ap.add_argument("--pdf", help="PDF hisobot yo'li (kompyuterdagi Chrome yoki Edge bilan)"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if not (a.files or a.url or a.landing_file or a.signal):
            raise ValueError("Hech bo'lmasa bitta eksport fayli yoki sayt havolasini bering: --files eksport.csv yoki --url https://...")
        target = parse_target(a.target_cpa)
        if a.breakeven_roas is not None and not a.breakeven_roas > 0:
            raise ValueError("--breakeven-roas noldan katta bo'lishi kerak.")
        res = run_audit(a.files, target, a.breakeven_roas, a.url, a.landing_file, a.ad_text, _signal(a.signal), [b for b in a.brand.split(",") if b.strip()], a.lang)
    except ValueError as exc:
        print(f"XATO: {exc}", file=sys.stderr)
        return 2
    if a.pdf and not a.html:
        a.html = str(Path(a.pdf).with_suffix(".html"))
    if a.html:
        out = Path(a.html)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_html(res), encoding="utf-8")
        res["html"] = str(out)
    if a.pdf:
        try:
            res["pdf"] = importlib.import_module("report-html").to_pdf(a.html, a.pdf)
        except RuntimeError as exc:
            print(f"XATO: {exc}", file=sys.stderr)
            return 2
    print(json.dumps(res, ensure_ascii=False, indent=2) if a.json else render(res) + (f"\n\nHTML: {a.html}" if a.html else "") + (f"\nPDF: {a.pdf}" if a.pdf else ""))
    return 2 if res["errors"] and not res["inputs"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
