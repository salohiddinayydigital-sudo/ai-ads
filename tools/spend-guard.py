#!/usr/bin/env python3
"""Tyrion Spend-Guard — safety and account-change controller.

Rule: rules/40-xavfsizlik-va-hisob.md (read-only default, 6 gates).
No live account is ever modified. Recommendations are strictly validated:
  1. Budget change: <= 20% per 24 hours (machine learning / smart bidding stability)
  2. Daily limit: must not exceed the max daily spend ceiling
  3. Change Packet integrity: Rollback / Teskari qadam and Stop-loss must be sections or `label: value` fields with a
     real value (a keyword in passing or an unfilled template does not count); baseline, risk and approval are reported
  4. Copy policy: Telegram Ads 160 characters, max 1 emoji, no ALL CAPS; Google Ads RSA
  5. Tracking: CAPI event_id deduplication, fbp/fbc, hashed user data

Exit codes: 0 = passed · 1 = gate BLOCKED · 2 = validation error (nan/inf, negative, missing file).

Commands:
  python3 tools/spend-guard.py budget --current 100 --proposed 115 --max-cap 200
  python3 tools/spend-guard.py packet path/to/change-packet.md
  python3 tools/spend-guard.py copy --platform telegram --text "Matn..."
  python3 tools/spend-guard.py tracking --pixel --capi [--no-event-id] [--unhashed] [--emq 7.5]
  python3 tools/spend-guard.py live status|draft|approve|verify|rollback-draft …   (change-packet.v2, opt-in)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
import tyrion_core as tcore

# Exit codes (tyrion_core): 0 = passed, 1 = gate BLOCKED, 2 = validation error (nan/inf, negative, missing file).

# Windows UTF-8
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def check_budget_change(
    current_daily: float,
    proposed_daily: float,
    max_daily_cap: float | None = None,
    target_cpa: float | None = None,
    currency: str | None = None,
) -> dict:
    """Byudjet o'zgarishini 40-qoida va platforma qonunlari bo'yicha tekshiradi.

    `max_daily_cap` majburiy: jimgina 500 ga tushmaydi (UZS da 500 hamma narsani bloklardi, USD da
    esa behuda keng bo'lardi). Valyuta natijada ko'rsatiladi (`currency`).
    """
    errors: list[str] = []
    warnings: list[str] = []
    cur_code = str(currency).strip().upper() if currency not in (None, "") else None
    if cur_code is not None and not re.fullmatch(r"[A-Z]{3}", cur_code):
        msg = f"valyuta kodi noto'g'ri: {currency!r} (ISO 4217, masalan UZS, USD, EUR)"
        return {"passed": False, "error": msg, "errors": [msg], "warnings": warnings, "currency": None}

    # Barcha pul argumentlari yagona validatordan o'tadi (nan/inf/manfiy -> BLOCKED, exit 2)
    try:
        current_daily = tcore.require_number(current_daily, "joriy kunlik byudjet (--current)", positive=True)
        proposed_daily = tcore.require_number(proposed_daily, "taklif qilingan byudjet (--proposed)", positive=True)
        if max_daily_cap is not None:
            max_daily_cap = tcore.require_number(max_daily_cap, "maksimal limit (--max-cap)", positive=True)
        if target_cpa is not None:
            target_cpa = tcore.require_number(target_cpa, "maqsadli CPA (--target-cpa)", positive=True)
    except tcore.NumberValidationError as exc:
        return {"passed": False, "error": str(exc), "errors": [str(exc)], "warnings": warnings, "currency": cur_code}

    if max_daily_cap is None:
        msg = ("Kunlik maksimal limit (--max-cap / max_daily_cap) majburiy: standart qiymat yo'q, chunki "
               "limit valyutaga bog'liq (UZS va USD uchun bir xil son mantiqsiz). Mijoz valyutasida limitni kiriting"
               + (f" ({cur_code})." if cur_code else " va --currency ni ham ko'rsating."))
        return {"passed": False, "error": msg, "errors": [msg], "warnings": warnings, "currency": cur_code,
                "max_daily_cap": None}

    ratio = proposed_daily / current_daily
    percent_change = (ratio - 1.0) * 100.0

    if percent_change > 20.0:
        max_allowed = current_daily * 1.20
        errors.append(
            f"Byudjet oshishi +{percent_change:.1f}% (> 20%). "
            f"Bu Meta o'rganish fazasini (learning phase) yoki Google Smart Bidding algoritmini "
            f"qaytadan boshlaydi (reset). Maksimal ruxsat: +20% (≤ {max_allowed:.2f})."
        )
    elif percent_change < -50.0:
        warnings.append(
            f"Byudjet keskin kamaytirildi ({percent_change:.1f}%). "
            "Auksiondagi yutuq ulushi (impression share) va yetkazib berish barqarorligi yo'qolishi mumkin."
        )

    # 2. Hard Ceiling (Kunlik ship)
    if proposed_daily > max_daily_cap:
        errors.append(
            f"Taklif qilingan kunlik byudjet ({proposed_daily:.2f}) ruxsat etilgan "
            f"maksimal limitdan ({max_daily_cap:.2f}) oshib ketdi."
        )

    # 3. Minimum Learning Volume (recommended for Meta)
    if target_cpa and target_cpa > 0:
        # A single ad set needs at least 1.5-2x target CPA per day (>= 50 conversions per week)
        min_healthy_daily = (target_cpa * 50) / 7.0
        if proposed_daily < min_healthy_daily:
            warnings.append(
                f"Taklif qilingan byudjet ({proposed_daily:.2f}/kun) 50 ta konversiya/hafta talabini "
                f"qondirish uchun ozlik qilishi mumkin (tavsiya etilgan minimum: {min_healthy_daily:.2f}/kun, "
                f"target CPA {target_cpa:.2f} asosida)."
            )

    passed = len(errors) == 0
    return {
        "passed": passed,
        "current_daily": current_daily,
        "proposed_daily": proposed_daily,
        "percent_change": round(percent_change, 2),
        "max_daily_cap": max_daily_cap,
        "currency": cur_code,
        "errors": errors,
        "warnings": warnings,
    }


def render_json_packet(content: str) -> str:
    """`change-packet.v1` JSON bo'lsa, tekshiruvchi tushunadigan matnga aylantiradi; aks holda o'zgarishsiz qaytaradi."""
    try:
        doc = json.loads(content)
    except ValueError:
        return content
    if not isinstance(doc, dict) or doc.get("schema") != "change-packet.v1":
        return content
    base = doc.get("baseline")
    approved = "foydalanuvchi tasdiqi: ha" if doc.get("approved_by_user") is True else "foydalanuvchi tasdiqi: yo'q"
    lines = []
    if str(doc.get("rollback") or "").strip():
        lines.append(f"Teskari qadam (rollback): {doc['rollback']}")
    if str(doc.get("stop_loss") or "").strip():
        lines.append(f"Stop-loss (to'xtatish mezoni): {doc['stop_loss']}")
    if base:
        lines.append(f"Boshlang'ich (baseline): {json.dumps(base, ensure_ascii=False)}")
    if str(doc.get("risk") or "").strip():
        lines.append(f"Xavf (risk): {doc['risk']}")
    lines.append(approved)
    return "\n".join(lines)


# check key -> (label pattern, label shown to the user, is it an error when the section is absent)
_PACKET_SECTIONS: dict[str, tuple[str, str, bool]] = {
    "rollback_instructions": (r"rollback|teskari\s+qadam|qaytarish|qaytish|ortga", "Teskari qadam (Rollback)", True),
    "stop_loss": (r"stop[- ]?loss|stop[- ]?condition|to'xtatish\s+(?:mezoni|chegarasi)|kill\s+qoida", "To'xtatish mezoni (Stop-loss)", True),
    "baseline_metrics": (r"boshlang'ich|baseline|(?:hozirgi|joriy)\s+(?:holat|ko'rsatkich)", "Boshlang'ich ko'rsatkichlar (Baseline)", False),
    "risk_assessment": (r"xavf|risk", "Xavf darajasi (Risk)", False),
    "human_approval_mention": (r"tasdi[qg]|approval|ruxsat", "Odam tasdig'i (Approval)", False),
}
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
_FIELD_RE = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?\**([^:\n*`]{2,80}?)\**\s*:\s*\**\s*(.*)$")


def _is_placeholder(value: str) -> bool:
    """Bo'sh, `[andoza]`, TBD yoki `$0.00`: hali to'ldirilmagan qiymat."""
    v = re.sub(r"[*_`]+", "", value).strip(" .-–—")
    return (not v or bool(re.fullmatch(r"(?:\[[^\]]*\]\s*)+", v)) or bool(re.fullmatch(r"(?i)tbd|todo|…|\?+", v))
            or bool(re.match(r"[$€£]\s*0+(?:[.,]0+)?(?![\d.,])", v)))


def _packet_pairs(content: str) -> list[tuple[str, list[str]]]:
    """Packet matnidan (sarlavha yoki maydon nomi, qiymat satrlari) juftliklari."""
    pairs: list[tuple[str, list[str]]] = []
    heading: list[str] | None = None
    in_fence = False
    for line in re.sub(r"[\u2018\u2019\u02bb\u02bc]", "'", content).splitlines():
        if line.strip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        line = line.replace("`", "")
        h = None if in_fence else _HEADING_RE.match(line)
        if h:
            heading = []
            pairs.append((h.group(1), heading))
            continue
        f = None if in_fence else _FIELD_RE.match(line)
        if f:  # "Xavf: past. Stop-loss: CPA > 20" — bir satrda bir nechta maydon bo'lishi mumkin
            for part in re.split(r"(?<=[.;])\s+(?=[^.:;]{2,60}:\s)", line):
                m = _FIELD_RE.match(part)
                if m:
                    pairs.append((m.group(1), [m.group(2)]))
        if heading is not None and line.strip() and not re.fullmatch(r"\s*[-*_]{3,}\s*", line):
            heading.append(f.group(2) if f else line)
    return pairs


def check_change_packet(content: str) -> dict:
    """Change Packet tuzilmasini tekshiradi: har bo'limning nomi emas, to'ldirilgan qiymati hisobga olinadi.

    Rollback va stop-loss yo'q bo'lsa — xato. Baseline, xavf va tasdiq yo'q bo'lsa — ogohlantirish (paket tasdiqdan oldin
    ham tekshiriladi; tasdiqsiz ijroni `spend_gate` bloklaydi). Bo'lim bor-u, andoza holatida qolgan bo'lsa — xato."""
    pairs = _packet_pairs(render_json_packet(content))
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, bool] = {}
    for key, (pattern, label, required) in _PACKET_SECTIONS.items():
        values = [v for name, v in pairs if re.search(pattern, name, re.IGNORECASE)]
        # "Rollback: yo'q" is not a rollback plan, while "Xavf: yo'q" is a valid answer
        refused = r"(?i)\W*(?:yo'q|n/?a|none|нет)\W*" if required else r"(?!)"
        filled = [v for v in values if any(not _is_placeholder(line) and not re.fullmatch(refused, line) for line in v)]
        if key == "human_approval_mention":
            text = " ".join(line for v in filled for line in v)
            checks[key] = bool(filled) and not re.search(r"\[\s\]|\byo'q\b", text)
            if not checks[key]:
                warnings.append("Odam tasdig'i hali yo'q: bu paket qoralama, tasdiqsiz bajarilmaydi.")
            continue
        checks[key] = bool(filled)
        if filled:
            continue
        if values:
            errors.append(f"{label} bo'limi bor, lekin to'ldirilmagan (bo'sh yoki andoza holatida).")
        elif required:
            errors.append(f"{label} topilmadi. Sarlavha yoki 'Nomi: qiymat' ko'rinishida yozing, masalan "
                          + ("'Teskari qadam: byudjetni 100 $ ga qaytarish'." if key == "rollback_instructions"
                             else "'Stop-loss: 50 $ sarflanib 0 xarid bo'lsa to'xtatish'."))
        else:
            warnings.append(f"{label} ko'rsatilmagan.")
    return {"passed": not errors, "checks": checks, "errors": errors, "warnings": warnings}


# One emoji as the reader sees it: a flag, a keycap, or a base character with its variation selector, skin tone and ZWJ tail.
_EMOJI_BASE = (r"(?:[\U0001F004\U0001F0CF\U0001F170-\U0001F19A\U0001F201-\U0001F251\U0001F300-\U0001FAFF\u2600-\u27BF"
               r"\u231A\u231B\u23E9-\u23F3\u2B1B\u2B1C\u2B50\u2B55]|[^\s0-9#*](?=\uFE0F))")
_EMOJI_TAIL = r"\uFE0F?[\U0001F3FB-\U0001F3FF]?"
_EMOJI_RE = re.compile(rf"[\U0001F1E6-\U0001F1FF]{{2}}|[0-9#*]\uFE0F?\u20E3|{_EMOJI_BASE}{_EMOJI_TAIL}(?:\u200D{_EMOJI_BASE}{_EMOJI_TAIL})*")


def check_ad_copy(platform: str, text: str, headline: str = "", destination_url: str = "") -> dict:
    """Platforma qoidalariga ko'ra reklama matnini tekshiradi."""
    errors: list[str] = []
    warnings: list[str] = []
    platform = platform.lower()

    if platform in ("telegram", "tg"):
        # Telegram Ads qoidalari
        char_count = len(text)
        if char_count > 160:
            errors.append(f"Telegram Ads matni 160 belgidan oshmasligi shart (hozirda: {char_count} belgi).")
        elif char_count == 0:
            errors.append("Reklama matni bo'sh bo'lishi mumkin emas.")

        # Emoji siyosati (maksimal 1 ta kontekstga mos emoji)
        emojis = _EMOJI_RE.findall(text)
        if len(emojis) > 1:
            errors.append(f"Telegram Ads siyosati bo'yicha ko'pi bilan 1 ta emoji ruxsat etiladi (hozirda: {len(emojis)} ta: {' '.join(emojis)}).")

        # ALL CAPS tekshiruvi (faqat qisqartmalar ruxsat etiladi)
        allowed_acronyms = {"CRM", "AI", "B2B", "B2C", "ROI", "ROAS", "CPA", "CPL", "CTR", "CPC", "CPM", "TON", "USD", "UZS", "EUR", "SEO", "PMAX", "CBO", "ABO", "ASC", "SMS", "API"}
        words = re.findall(r"\b[^\W\d_]{2,}\b", text)  # har qanday alifbo: Ў, Қ, Ғ, Ҳ ham
        forbidden_caps = [w for w in words if w.isupper() and w not in allowed_acronyms]
        if forbidden_caps:
            errors.append(f"Telegram Ads ALL CAPS so'zlarni taqiqlaydi: {', '.join(forbidden_caps)}. Kichik harflar bilan yozing.")

        # Havola tekshiruvi
        if destination_url:
            valid_dest = destination_url.startswith(("https://t.me/", "t.me/", "@", "https://"))
            if not valid_dest:
                warnings.append("Telegram Ads manzili 't.me/...', '@kanal', yoki tasdiqlangan HTTPS domen bo'lishi kerak.")

    elif platform in ("meta", "facebook", "instagram"):
        # Meta Ads matn qoidalari
        if headline and len(headline) > 40:
            warnings.append(f"Meta sarlavhasi (Headline) 40 belgidan oshsa mobil ekranda kesilib qolishi mumkin (hozirda: {len(headline)}).")
        if len(text) > 250:
            warnings.append("Birlamchi matn (Primary Text) 125 belgidan keyin 'See more' orqasiga yashirinadi. Eng kuchli hook birinchi 120 belgida bo'lsin.")

        # Taqiqlangan / Shubhali iboralar
        banned_phrases = [
            "tezda boyib ketish", "100% kafolat", "oson daromad", "hech qanday xavfsiz",
            "быстро разбогатеть", "100% гарантия", "гарантированный доход", "легкий заработок", "легкие деньги",
            "get rich quick", "100% guaranteed", "guaranteed income", "easy money",
        ]
        low = f"{headline} {text}".lower().replace("ё", "е")
        for phrase in banned_phrases:
            if phrase in low:
                errors.append(f"Meta siyosatiga zid shubhali va'da: '{phrase}'. Meta hisobni cheklashi mumkin.")

    elif platform in ("google", "google_ads", "gads"):
        # Google Ads Responsive Search Ads (RSA)
        if headline and len(headline) > 30:
            errors.append(f"Google Ads sarlavhasi 30 belgidan oshmasligi shart (hozirda: {len(headline)}).")
        if text and len(text) > 90:
            errors.append(f"Google Ads tavsifi (Description) 90 belgidan oshmasligi shart (hozirda: {len(text)}).")

    passed = len(errors) == 0
    return {
        "passed": passed,
        "platform": platform,
        "errors": errors,
        "warnings": warnings,
    }


def check_tracking_setup(
    has_browser_pixel: bool,
    has_server_capi: bool,
    event_id_present: bool = True,
    user_data_hashed: bool = True,
    emq_score: float | None = None,
) -> dict:
    """Kuzatuv va Konversiya API sozlamalarini tekshiradi."""
    errors: list[str] = []
    warnings: list[str] = []

    if emq_score is not None:
        try:
            emq_score = tcore.require_number(emq_score, "EMQ ball (--emq)", min_val=0.0, max_val=10.0)
        except tcore.NumberValidationError as exc:
            return {"passed": False, "error": str(exc), "errors": [str(exc)], "warnings": warnings}

    if not has_browser_pixel and not has_server_capi:
        errors.append("Hech qanday kuzatuv vositasi (na Pixel, na Server CAPI) mavjud emas.")

    if has_browser_pixel and has_server_capi:
        if not event_id_present:
            errors.append(
                "Pixel va CAPI ikkalasi ham faol, lekin 'event_id' deduplikatsiya parametri yo'q! "
                "Bu har bir xaridni ikki marta (double counting) hisoblash xavfini tug'diradi."
            )
    elif has_browser_pixel and not has_server_capi:
        warnings.append("Faqat brauzer Pixel o'rnatilgan. AdBlock va iOS 14+ tufayli ~20-30% xaridlar yo'qolishi mumkin. CAPI server integratsiyasini qo'shish tavsiya etiladi.")

    if has_server_capi and not user_data_hashed:
        errors.append("CAPI orqali yuborilayotgan foydalanuvchi ma'lumotlari (email/telefon) SHA-256 bilan xeshlanmagan! Maxfiylik qoidasi buzilmoqda.")

    if emq_score is not None:
        if emq_score < 6.0:
            warnings.append(f"Event Match Quality (EMQ) ko'rsatkichi juda past ({emq_score:.1f}/10). Kamida 7.0+ bo'lishi lozim.")

    passed = len(errors) == 0
    return {
        "passed": passed,
        "errors": errors,
        "warnings": warnings,
    }


# --------------------------------------------------------------------------- live execution CLI (change-packet.v2)
def _load_json_arg(value: str, what: str):
    """JSON text, or a path to a JSON file."""
    text = value
    p = Path(value)
    if len(value) < 260 and not value.lstrip().startswith(("{", "[")) and p.is_file():
        text = p.read_text(encoding="utf-8-sig")
    try:
        return json.loads(text)
    except ValueError as exc:
        raise ValueError(f"{what}: JSON o'qib bo'lmadi ({exc})") from None


def _load_packet(path: Path) -> dict:
    if not path.is_file():
        raise ValueError(f"packet topilmadi: {path}")
    doc = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(doc, dict) or doc.get("schema") != "change-packet.v2":
        raise ValueError("bu change-packet.v2 emas")
    return doc


def _human(packet: dict) -> str:
    ent = packet.get("entity") or {}
    pre, post = packet.get("pre_state") or {}, packet.get("expected_post_state") or {}
    rb = packet.get("rollback") or {}
    lines = [f"Packet {packet.get('id')} ({packet.get('client')}) — {packet.get('change_type')}",
             f"  Obyekt: {ent.get('level', '')} {ent.get('name', '')} [{ent.get('id', 'yangi')}]",
             f"  Sabab: {packet.get('reason')} · dalil: {(packet.get('evidence') or {}).get('label')}"]
    for k, v in post.items():
        lines.append(f"  {k}: {pre.get(k, '—')} → {v}")
    lines.append(f"  Chaqiruv: {(packet.get('call') or {}).get('tool')} · sha256 {str(packet.get('call_sha256'))[:12]}…")
    lines.append(f"  Rollback: {rb.get('tool') or rb.get('note')}")
    lines.append(f"  Muddati: {packet.get('expires_at')}")
    return "\n".join(lines)


def cmd_live(args: argparse.Namespace) -> int:
    import datetime as _dt
    import spend_gate as sg  # noqa: PLC0415

    now = _dt.datetime.now(_dt.timezone.utc)
    mode, source = sg.live_mode()
    out: dict = {"live_execution": mode, "mode_source": source}
    try:
        if args.live_cmd == "status":
            root = Path(args.clients_dir) if args.clients_dir else tcore.clients_root()
            out["limits"] = sg.live_limits()
            clients = []
            for cdir in sorted(p for p in root.glob("*") if (p / "changes").is_dir()):
                if args.client and cdir.name != tcore.safe_slug(args.client):
                    continue
                pending, drafts = [], []
                for f in sorted((cdir / "changes").glob("*.json")):
                    try:
                        pk = json.loads(f.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        continue
                    if not isinstance(pk, dict) or pk.get("schema") != sg.V2 or sg.is_executed(pk) or sg.validate_v2(pk, now):
                        continue
                    (drafts if sg.approval_errors(pk) else pending).append(pk.get("id"))
                clients.append({"client": cdir.name, "executed_today": len(sg.executed_today(cdir, now)),
                                "approved_waiting": pending, "drafts": drafts})
            out["clients"] = clients
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return tcore.EXIT_OK
        if args.live_cmd in ("draft", "rollback-draft"):
            if args.live_cmd == "draft":
                spec = _load_json_arg(args.spec, "--spec")
                if not isinstance(spec, dict):
                    raise ValueError("--spec JSON obyekt bo'lishi kerak")
                client = tcore.safe_slug(args.client)
            else:
                src = _load_packet(Path(args.packet))
                if not sg.is_executed(src):
                    raise ValueError("faqat bajarilgan packet uchun rollback tuziladi")
                spec = sg.rollback_spec(src)
                client = tcore.safe_slug(str(src.get("client") or "unknown"))
            packet = sg.build_v2(spec, client, now, args.ttl_hours)
            errs = sg.validate_v2(packet, now)
            if errs:
                out.update({"written": None, "errors": errs})
                print(json.dumps(out, ensure_ascii=False, indent=2))
                return tcore.EXIT_VALIDATION
            root = Path(args.clients_dir) if args.clients_dir else tcore.clients_root()
            target = root / client / "changes" / f"{packet['id']}.json"
            if target.exists():
                raise ValueError(f"packet allaqachon bor: {target}")
            tcore.atomic_write_json(target, packet)
            out.update({"written": target.as_posix(), "packet_id": packet["id"], "call_sha256": packet["call_sha256"],
                        "summary": _human(packet),
                        "next": "Xulosani foydalanuvchiga ko'rsating; u rozi bo'lsa so'zma-so'z javobi bilan `spend-guard live approve`."})
            if mode != "approve":
                out["note"] = "live_execution=off: packet faqat qoralama; ijro uchun foydalanuvchi rejimni 'approve' ga o'tkazishi kerak."
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return tcore.EXIT_OK
        path = Path(args.packet)
        packet = _load_packet(path)
        if args.live_cmd == "approve":
            if mode != "approve":
                out["errors"] = ["live_execution=off — tasdiqlash o'chirilgan. Yoqish: plagin sozlamasi live_execution=approve "
                                 "yoki <loyiha>/.tyrion/config.json {\"live_execution\": \"approve\"}."]
                print(json.dumps(out, ensure_ascii=False, indent=2))
                return tcore.EXIT_GATE_BLOCKED
            errs = sg.validate_v2(packet, now)
            if sg.is_executed(packet):
                errs.append("packet allaqachon bajarilgan")
            if not args.user_reply.strip():
                errs.append("--user-reply bo'sh: foydalanuvchining so'zma-so'z javobini yozing")
            if errs:
                out["errors"] = errs
                print(json.dumps(out, ensure_ascii=False, indent=2))
                return tcore.EXIT_GATE_BLOCKED
            packet["approval"] = {"approved_by_user": True, "approved_at": now.isoformat(),
                                  "approved_call_sha256": sg.call_sha256(*sg._call(packet)),
                                  "user_reply": args.user_reply.strip()[:500]}
            tcore.atomic_write_json(path, packet)
            out.update({"approved": packet["id"], "call": packet["call"],
                        "next": "Endi MCP asbobini AYNAN shu call.tool va call.args bilan chaqiring; Claude Code yana so'raydi."})
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return tcore.EXIT_OK
        if args.live_cmd == "verify":
            observed = _load_json_arg(args.observed, "--observed")
            if not isinstance(observed, dict):
                raise ValueError("--observed JSON obyekt bo'lishi kerak")
            if not sg.is_executed(packet):
                raise ValueError("packet hali bajarilmagan")
            res = sg.verify_packet(packet, observed)
            packet["verification"] = {"verified_at": now.isoformat(), **res}
            tcore.atomic_write_json(path, packet)
            sg.append_ledger(path.parent.parent, {"ts": now.isoformat(), "event": "verified", "packet": packet.get("id"),
                                                  "client": packet.get("client"), "ok": res["ok"],
                                                  "entity": str((packet.get("entity") or {}).get("id") or "")})
            out.update(res)
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return tcore.EXIT_OK if res["ok"] else tcore.EXIT_GATE_BLOCKED
    except (ValueError, OSError) as exc:
        out["error"] = str(exc)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return tcore.EXIT_VALIDATION
    return tcore.EXIT_VALIDATION


def main() -> int:
    parser = argparse.ArgumentParser(description="Tyrion Spend-Guard — Xavfsizlik va Hisob O'zgarishi Nazoratchisi")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Byudjet buyrug'i
    p_budget = subparsers.add_parser("budget", help="Byudjet o'zgarishini tekshirish")
    p_budget.add_argument("--current", type=str, required=True, help="Joriy kunlik byudjet")
    p_budget.add_argument("--proposed", type=str, required=True, help="Taklif qilingan kunlik byudjet")
    p_budget.add_argument("--max-cap", type=str, default=None, help="Maksimal ruxsat etilgan kunlik byudjet (MAJBURIY, mijoz valyutasida; standart yo'q)")
    p_budget.add_argument("--currency", type=str, default=None, help="Valyuta kodi (UZS, USD, EUR...) — natijada ko'rsatiladi")
    p_budget.add_argument("--target-cpa", type=str, default=None, help="Maqsadli CPA (ixtiyoriy)")
    p_budget.add_argument("--json", action="store_true", help="JSON formatida chiqarish")

    # Packet buyrug'i
    p_packet = subparsers.add_parser("packet", help="Change Packet faylini tekshirish")
    p_packet.add_argument("file", type=Path, help="Markdown yoki matn fayl yo'li")
    p_packet.add_argument("--json", action="store_true", help="JSON formatida chiqarish")

    # Copy buyrug'i
    p_copy = subparsers.add_parser("copy", help="Reklama matnini platforma qoidalari bo'yicha tekshirish")
    p_copy.add_argument("--platform", choices=["telegram", "meta", "google"], required=True, help="Platforma")
    p_copy.add_argument("--text", type=str, required=True, help="Reklama matni")
    p_copy.add_argument("--headline", type=str, default="", help="Sarlavha")
    p_copy.add_argument("--url", type=str, default="", help="Havola (URL)")
    p_copy.add_argument("--json", action="store_true", help="JSON formatida chiqarish")

    # Tracking buyrug'i
    p_track = subparsers.add_parser("tracking", help="Tracking va CAPI sozlamalarini tekshirish")
    p_track.add_argument("--pixel", action="store_true", help="Pixel mavjudligi")
    p_track.add_argument("--capi", action="store_true", help="Server CAPI mavjudligi")
    p_track.add_argument("--no-event-id", action="store_true", help="event_id yo'qligini bildiradi")
    p_track.add_argument("--unhashed", action="store_true", help="Foydalanuvchi ma'lumotlari xeshlanmagan")
    p_track.add_argument("--emq", type=str, default=None, help="EMQ ball (0-10)")
    p_track.add_argument("--json", action="store_true", help="JSON formatida chiqarish")

    p_live = subparsers.add_parser("live", help="Jonli ijro (change-packet.v2): draft|approve|verify|status|rollback-draft")
    live_sub = p_live.add_subparsers(dest="live_cmd", required=True)
    l_draft = live_sub.add_parser("draft", help="spec JSON dan change-packet.v2 qoralamasi (tasdiqsiz)")
    l_draft.add_argument("--client", required=True)
    l_draft.add_argument("--spec", required=True, help="JSON matn yoki fayl: change_type, reason, evidence, entity, pre_state, call{tool,args}, expected_post_state, rollback")
    l_draft.add_argument("--ttl-hours", type=float, default=24.0)
    l_draft.add_argument("--clients-dir", default=None)
    l_appr = live_sub.add_parser("approve", help="foydalanuvchi roziligini packetga yozish (faqat live_execution=approve)")
    l_appr.add_argument("--packet", required=True)
    l_appr.add_argument("--user-reply", required=True, help="foydalanuvchining chatdagi so'zma-so'z javobi")
    l_ver = live_sub.add_parser("verify", help="bajarilgandan keyin o'qilgan holatni expected_post_state bilan solishtirish")
    l_ver.add_argument("--packet", required=True)
    l_ver.add_argument("--observed", required=True, help="ads_get_ad_entities dan o'qilgan maydonlar (JSON matn yoki fayl)")
    l_stat = live_sub.add_parser("status", help="rejim, limitlar, bugungi o'zgarishlar va kutayotgan packetlar")
    l_stat.add_argument("--client", default=None)
    l_stat.add_argument("--clients-dir", default=None)
    l_rb = live_sub.add_parser("rollback-draft", help="bajarilgan packet uchun teskari packet qoralamasi")
    l_rb.add_argument("--packet", required=True)
    l_rb.add_argument("--ttl-hours", type=float, default=24.0)
    l_rb.add_argument("--clients-dir", default=None)

    args = parser.parse_args()
    if args.command == "live":
        return cmd_live(args)

    res: dict = {}
    if args.command == "budget":
        res = check_budget_change(args.current, args.proposed, args.max_cap, args.target_cpa, currency=args.currency)
    elif args.command == "packet":
        if not args.file.is_file():
            print(f"Xato: fayl topilmadi: {args.file}", file=sys.stderr)
            return tcore.EXIT_VALIDATION
        content = args.file.read_text(encoding="utf-8", errors="replace")
        res = check_change_packet(content)
    elif args.command == "copy":
        res = check_ad_copy(args.platform, args.text, args.headline, args.url)
    elif args.command == "tracking":
        res = check_tracking_setup(
            has_browser_pixel=args.pixel,
            has_server_capi=args.capi,
            event_id_present=not args.no_event_id,
            user_data_hashed=not args.unhashed,
            emq_score=args.emq,
        )

    if getattr(args, "json", False):
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return tcore.exit_code_for_result(res, gate=True)

    # Inson o'qiydigan chiroyli xulosa
    passed = res.get("passed", False)
    status_icon = "✓ PASSED" if passed else "✗ BLOCKED"
    print(f"\n[Spend-Guard] {status_icon} — {args.command.upper()}")

    if "percent_change" in res:
        cur_txt = f" {res['currency']}" if res.get("currency") else " (valyuta ko'rsatilmagan)"
        print(f"  O'zgarish: {res['percent_change']:+g}% ({res['current_daily']} -> {res['proposed_daily']}{cur_txt}; limit {res['max_daily_cap']})")

    if res.get("error"):
        print(f"  VALIDATSIYA XATOSI: {res['error']}")
    if res.get("errors") and not res.get("error"):
        print("  Xatolar (Taqiqlangan):")
        for err in res["errors"]:
            print(f"    - 🛑 {err}")

    if res.get("warnings"):
        print("  Ogohlantirishlar:")
        for warn in res["warnings"]:
            print(f"    - ⚠ {warn}")

    if passed and not res.get("warnings"):
        print(f"  {args.command}: tekshirilgan qoidalar bo'yicha to'siq topilmadi.")

    print()
    return tcore.exit_code_for_result(res, gate=True)


if __name__ == "__main__":
    sys.exit(main())
