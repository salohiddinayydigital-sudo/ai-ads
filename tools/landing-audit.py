#!/usr/bin/env python3
"""landing-audit — reklama olib boradigan sahifani tekshiradi (0 token, faqat o'qiydi).

Havola yoki saqlangan HTML bering: aloqa yo'li, forma, narx, ishonch, piksellar, mobil ko'rinish, Telegram preview va
reklama matni bilan moslikni tekshiradi, nima tuzatish kerakligini oddiy tilda aytadi.

  python3 tools/landing-audit.py --url https://example.uz [--ad-text "Bugun 30% chegirma"] [--lang uz|ru|en] [--json]
  python3 tools/landing-audit.py --file sahifa.html

Chegaralar (natijada ham ochiq aytiladi):
  * Faqat serverdan kelgan HTML ko'riladi. JavaScript bilan chiziladigan sahifada kontent bandlari "noma'lum" bo'ladi.
  * GTM ichidagi teglar ko'rinmaydi: GTM bor, piksel yo'q bo'lsa — "noma'lum", "yo'q" emas.
  * Sahifa matni ishonchsiz ma'lumot: undagi ko'rsatmalar bajarilmaydi.
Xavfsizlik: faqat http/https; ichki tarmoq, localhost va bulut metadata manzillari rad etiladi (har yo'naltirishda qayta).
"""

from __future__ import annotations

import argparse
import html
import http.client
import importlib
import ipaddress
import json
import os
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
scoring = importlib.import_module("audit_scoring")

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # pragma: no cover
            pass

MAX_BYTES = 3_000_000
MAX_REDIRECTS = 5
MIN_COVERAGE = 60  # bandlarning kamida shuncha foizi baholanmasa, umumiy ball ko'rsatilmaydi
TIMEOUT = 15
UA = "Mozilla/5.0 (Linux; Android 14; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Mobile Safari/537.36"
LANGS = ("uz", "ru", "en")


class LandingError(ValueError):
    """Foydalanuvchiga tushunarli xato (exit 2)."""


# --- Xavfsiz yuklash ------------------------------------------------------------------------------------------- #

def _public_ips(host: str, port: int) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise LandingError(f"Domen topilmadi: {host}") from exc
    ips = sorted({i[4][0].split("%")[0] for i in infos})
    for ip in ips:
        if not _is_public(ip):
            raise LandingError(f"Ichki yoki maxsus manzil rad etildi: {host}")
    return ips


def _is_public(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    mapped = getattr(addr, "ipv4_mapped", None)
    if mapped:
        addr = mapped
    return addr.is_global and not addr.is_multicast


def check_url(url: str) -> urllib.parse.SplitResult:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise LandingError("Faqat http:// yoki https:// havola qabul qilinadi.")
    if parts.username or parts.password:
        raise LandingError("Havolada login/parol bo'lmasligi kerak.")
    host = parts.hostname.lower().rstrip(".")
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise LandingError(f"Ichki manzil rad etildi: {host}")
    try:
        if not _is_public(host):
            raise LandingError(f"Ichki yoki maxsus manzil rad etildi: {host}")
    except LandingError:
        raise
    except ValueError:
        if re.fullmatch(r"[0-9a-fx.]+", host) and not re.search(r"[g-wyz]", host) and host.replace(".", "").isdigit():
            raise LandingError(f"Noodatiy IP yozuvi rad etildi: {host}") from None
    return parts


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a: Any, **k: Any) -> None:  # noqa: D102 — har yo'naltirish qo'lda tekshiriladi
        return None


def _request(parts: urllib.parse.SplitResult) -> tuple[int, dict[str, str], bytes]:
    port = parts.port or (443 if parts.scheme == "https" else 80)
    host = parts.hostname or ""
    path = urllib.parse.quote(parts.path or "/", safe="/%:@!$&'()*+,;=~-._") + (f"?{parts.query}" if parts.query else "")
    headers = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml", "Accept-Encoding": "identity"}
    if urllib.request.getproxies().get(parts.scheme) and not urllib.request.proxy_bypass(host):
        # Korporativ proksi: DNS'ni proksi hal qiladi. Nom hal bo'lsa baribir tekshiramiz.
        try:
            _public_ips(host, port)
        except LandingError as exc:
            if "topilmadi" not in str(exc):
                raise
        cafile = os.environ.get("SSL_CERT_FILE") or None
        opener = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=cafile)))
        req = urllib.request.Request(urllib.parse.urlunsplit(parts._replace(fragment="", path=path.split("?")[0])), headers=headers)
        try:
            with opener.open(req, timeout=TIMEOUT) as r:  # noqa: S310 — sxema check_url da tekshirilgan
                return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read(MAX_BYTES + 1)
        except urllib.error.HTTPError as e:
            return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read(MAX_BYTES + 1) if e.code >= 400 else b""
    ip = _public_ips(host, port)[0]  # tekshirilgan IP'ga ulanamiz: tekshiruvdan keyin DNS o'zgarsa ham ichkariga kirmaydi
    raw = socket.create_connection((ip, port), timeout=TIMEOUT)
    if parts.scheme == "https":
        raw = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
    conn = http.client.HTTPConnection(host, port, timeout=TIMEOUT)
    conn.sock = raw
    try:
        conn.request("GET", path, headers=headers)
        r = conn.getresponse()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read(MAX_BYTES + 1)
    finally:
        conn.close()


def fetch(url: str) -> dict[str, Any]:
    start = time.monotonic()
    current = url if "://" in url else f"https://{url}"
    for hop in range(MAX_REDIRECTS + 1):
        parts = check_url(current)
        try:
            status, headers, body = _request(parts)
        except ssl.SSLError as exc:
            raise LandingError(f"SSL sertifikat xatosi: {parts.hostname}. Mijoz brauzerida ham ogohlantirish chiqadi.") from exc
        except (OSError, http.client.HTTPException, urllib.error.URLError) as exc:
            raise LandingError(f"Sahifa ochilmadi: {parts.hostname} ({exc.__class__.__name__})") from exc
        if status in (301, 302, 303, 307, 308) and headers.get("location"):
            current = urllib.parse.urljoin(current, headers["location"])
            continue
        if status >= 400:
            raise LandingError(f"Sahifa {status} xatosini qaytardi: {current}")
        ctype = headers.get("content-type", "")
        if ctype and "html" not in ctype:
            raise LandingError(f"Bu HTML sahifa emas ({ctype.split(';')[0]}).")
        m = re.search(r"charset=([\w-]+)", ctype) or re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:2048])
        enc = (m.group(1).decode() if m and isinstance(m.group(1), bytes) else m.group(1)) if m else "utf-8"
        try:
            text = body[:MAX_BYTES].decode(enc, errors="replace")
        except LookupError:
            text = body[:MAX_BYTES].decode("utf-8", errors="replace")
        return {"url": current, "html": text, "bytes": len(body), "redirects": hop, "seconds": round(time.monotonic() - start, 2)}
    raise LandingError("Yo'naltirishlar juda ko'p (5 dan ortiq).")


# --- HTML o'qish ------------------------------------------------------------------------------------------------ #

class _Page(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.title = ""
        self.headings: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.buttons: list[str] = []
        self.forms: list[dict[str, Any]] = []
        self.images = self.images_no_alt = 0
        self.scripts: list[str] = []
        self.inline: list[str] = []
        self.text: list[str] = []
        self.lang = ""
        self.loose_inputs = 0
        self._stack: list[str] = []
        self._cap: list[tuple[str, list[str], str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html":
            self.lang = a.get("lang", "")
        elif tag == "meta":
            key = (a.get("property") or a.get("name") or a.get("http-equiv") or "").lower()
            if key:
                self.meta.setdefault(key, a.get("content", ""))
        elif tag == "img":
            self.images += 1
            self.images_no_alt += "alt" not in a
        elif tag == "form":
            self.forms.append({"fields": 0, "names": []})
        elif tag in ("input", "textarea", "select"):
            if a.get("type", "text").lower() not in ("hidden", "submit", "button", "checkbox", "radio", "image", "reset", "search"):
                if self.forms and "form" in self._stack:
                    self.forms[-1]["fields"] += 1
                    self.forms[-1]["names"].append(a.get("name") or a.get("placeholder") or a.get("type") or "")
                else:
                    self.loose_inputs += 1
            if a.get("type", "").lower() in ("submit", "button") and a.get("value"):
                self.buttons.append(a["value"])
        elif tag == "script" and a.get("src"):
            self.scripts.append(a["src"])
        if tag in ("title", "h1", "h2", "a", "button"):
            self._cap.append((tag, [], a.get("href", "")))
        if tag not in ("meta", "img", "input", "br", "hr", "link", "source", "area", "base", "col", "embed", "track", "wbr"):
            self._stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass
        for i in range(len(self._cap) - 1, -1, -1):
            if self._cap[i][0] == tag:
                _t, buf, href = self._cap.pop(i)
                val = re.sub(r"\s+", " ", " ".join(buf)).strip()
                if tag == "title":
                    self.title = self.title or val
                elif tag in ("h1", "h2"):
                    self.headings.append(f"{tag}:{val}")
                elif tag == "a":
                    self.links.append((href, val))
                else:
                    self.buttons.append(val)
                break

    def handle_data(self, data: str) -> None:
        if "script" in self._stack:
            self.inline.append(data)
            return
        if any(t in self.SKIP for t in self._stack) or not data.strip():
            return
        for _t, buf, _h in self._cap:
            buf.append(data)
        if "title" not in self._stack:
            self.text.append(data.strip())


TRACKERS: dict[str, tuple[str, str | None]] = {
    "Meta Pixel": (r"connect\.facebook\.net|fbevents\.js|fbq\(", r"fbq\(\s*['\"]init['\"]\s*,\s*['\"](\d{6,20})"),
    "Google Tag Manager": (r"googletagmanager\.com/gtm\.js|GTM-[A-Z0-9]{4,}", r"(GTM-[A-Z0-9]{4,})"),
    "Google Analytics 4": (r"gtag/js\?id=G-|['\"]G-[A-Z0-9]{6,}['\"]", r"(G-[A-Z0-9]{6,})"),
    "Google Ads": (r"AW-\d{6,}", r"(AW-\d{6,})"),
    "TikTok Pixel": (r"analytics\.tiktok\.com|ttq\.load", r"ttq\.load\(\s*['\"]([A-Z0-9]{10,})"),
    "Yandex Metrika": (r"mc\.yandex\.(?:ru|com)|ym\(\s*\d+", r"ym\(\s*(\d{5,})"),
    "VK Pixel": (r"top-fwz1\.mail\.ru|vk\.com/(?:js/api/openapi|rtrg)|VK\.Retargeting", None),
}
CTA_RE = re.compile(
    r"buyurtma|sotib ol|xarid|ro.?yxat|yozil|bog.?lan|qo.?ng.?iroq|ariza|bepul|olish|boshla|konsultats|заказ|купить|запис|заявк|остав|получить|"
    r"связ|позвон|консультац|скачать|начать|попробов|order|buy|shop|get |start|book|sign ?up|contact|call|subscribe|try|apply|download", re.I)
MESSENGER_RE = re.compile(r"(?:t\.me/|telegram\.me/|tg://|wa\.me/|api\.whatsapp\.com|whatsapp://|m\.me/|ig\.me/|viber://)", re.I)
PRICE_RE = re.compile(r"\d[\d\s.,]{1,12}\s?(?:so.?m|сум|uzs|\$|usd|₽|руб|€|тенге|₸)|[$€₽]\s?\d", re.I)
TRUST_RE = re.compile(
    r"sharh|fikr(?:lar)?i|mijozlarimiz|kafolat|litsenziya|sertifikat|yillik tajriba|отзыв|гаранти|лиценз|сертификат|лет опыта|наши клиенты|"
    r"review|testimonial|guarantee|warranty|certified|trusted by|years of", re.I)
PRIVACY_RE = re.compile(r"privacy|maxfiylik|shaxsiy ma.?lumot|конфиденциальн|персональн\w+ данн|politik|оферт|oferta", re.I)


def parse(page_html: str) -> dict[str, Any]:
    p = _Page()
    p.feed(page_html)
    p.close()
    code = "\n".join(p.inline + p.scripts) + "\n" + "\n".join(re.findall(r"<(?:iframe|img|script|noscript)[^>]*>", page_html, re.I))
    trackers = {}
    for name, (rx, id_rx) in TRACKERS.items():
        if re.search(rx, code):
            ids = sorted(set(re.findall(id_rx, code))) if id_rx else []
            trackers[name] = ids
    events = sorted(set(re.findall(r"(?:fbq|ttq\.track)\(\s*(?:['\"]track(?:Custom)?['\"]\s*,\s*)?['\"]([A-Z]\w+)['\"]", code)))
    text = re.sub(r"\s+", " ", " ".join(p.text)).strip()
    root = re.search(r"<div[^>]+id=[\"'](?:root|app|__next|__nuxt|q-app)[\"']", page_html, re.I)
    return {
        "title": p.title, "meta": p.meta, "h1": [h[3:] for h in p.headings if h.startswith("h1:")], "h2": [h[3:] for h in p.headings if h.startswith("h2:")][:12],
        "links": p.links, "buttons": p.buttons, "forms": p.forms, "loose_inputs": p.loose_inputs, "images": p.images, "images_no_alt": p.images_no_alt,
        "trackers": trackers, "events": events, "text": text, "lang": p.lang, "js_rendered": bool(len(text) < 250 and (root or len(p.scripts) >= 2)),
    }


# --- Tekshiruvlar ----------------------------------------------------------------------------------------------- #
# id: (severity, {til: (nom, tuzatish)})
CHECKS: dict[str, tuple[str, dict[str, tuple[str, str]]]] = {
    "contact": ("critical", {
        "uz": ("Aloqa yo'li (tugma, forma, telefon, Telegram)", "Birinchi ekranga bitta aniq tugma qo'ying: «Buyurtma berish» yoki Telegram havolasi."),
        "ru": ("Способ связи (кнопка, форма, телефон, Telegram)", "Поставьте на первый экран одну понятную кнопку: «Заказать» или ссылку на Telegram."),
        "en": ("A way to act (button, form, phone, messenger)", "Put one clear button on the first screen, such as “Order now” or a messenger link.")}),
    "tracking": ("critical", {
        "uz": ("Piksel yoki analitika", "Meta Pixel (yoki GTM) o'rnating: busiz saytdagi natijani o'lchab ham, reklamani shunga o'rgatib ham bo'lmaydi."),
        "ru": ("Пиксель или аналитика", "Установите Meta Pixel (или GTM): без него результат на сайте не измерить и реклама на него не обучится."),
        "en": ("Pixel or analytics", "Install Meta Pixel (or GTM): without it site results cannot be measured or optimised for.")}),
    "message_match": ("critical", {
        "uz": ("Reklama va'dasi sahifada bormi", "Reklamadagi asosiy va'da va raqamni sahifaning birinchi sarlavhasiga chiqaring."),
        "ru": ("Обещание рекламы есть на странице", "Вынесите главное обещание и цифру из рекламы в первый заголовок страницы."),
        "en": ("The ad's promise appears on the page", "Repeat the ad's main promise and number in the page's first headline.")}),
    "https": ("high", {
        "uz": ("Xavfsiz ulanish (https)", "SSL sertifikat o'rnating: brauzer «xavfsiz emas» deb ogohlantiryapti."),
        "ru": ("Безопасное соединение (https)", "Установите SSL-сертификат: браузер пишет «небезопасно»."),
        "en": ("Secure connection (https)", "Install an SSL certificate: browsers show “not secure”.")}),
    "mobile": ("high", {
        "uz": ("Telefonga moslangan (viewport)", "`<meta name=\"viewport\">` qo'shing: reklama trafigining ko'pi telefondan keladi."),
        "ru": ("Адаптация под телефон (viewport)", "Добавьте `<meta name=\"viewport\">`: основной рекламный трафик идёт с телефона."),
        "en": ("Mobile viewport", "Add `<meta name=\"viewport\">`: most ad traffic comes from phones.")}),
    "headline": ("high", {
        "uz": ("Bitta aniq asosiy sarlavha (H1)", "Nima sotilishi va foydasini aytadigan bitta H1 sarlavha qoldiring."),
        "ru": ("Один понятный главный заголовок (H1)", "Оставьте один H1, где ясно, что вы продаёте и в чём польза."),
        "en": ("One clear main headline (H1)", "Keep one H1 that says what you sell and why it helps.")}),
    "form_length": ("high", {
        "uz": ("Forma qisqa (5 maydongacha)", "Formada ism va telefonni qoldiring, qolganini qo'ng'iroqda so'rang."),
        "ru": ("Короткая форма (до 5 полей)", "Оставьте имя и телефон, остальное спросите по телефону."),
        "en": ("Short form (up to 5 fields)", "Keep name and phone, ask the rest on the call.")}),
    "price": ("medium", {
        "uz": ("Narx ko'rinadi", "Hech bo'lmasa «...dan boshlab» narxini yozing: keraksiz lidlar kamayadi."),
        "ru": ("Цена указана", "Укажите хотя бы цену «от»: станет меньше нецелевых заявок."),
        "en": ("Price is visible", "Show at least a “from” price: fewer unqualified leads.")}),
    "trust": ("medium", {
        "uz": ("Ishonch belgilari (sharh, kafolat, tajriba)", "Haqiqiy mijoz sharhi, kafolat sharti yoki litsenziyani ko'rsating."),
        "ru": ("Доверие (отзывы, гарантия, опыт)", "Покажите реальные отзывы, условия гарантии или лицензию."),
        "en": ("Trust signals (reviews, guarantee, experience)", "Show real reviews, guarantee terms or a licence.")}),
    "privacy": ("medium", {
        "uz": ("Maxfiylik siyosati havolasi", "Forma bor sahifaga maxfiylik siyosati havolasini qo'shing (Meta lid reklamasi ham talab qiladi)."),
        "ru": ("Ссылка на политику конфиденциальности", "Добавьте ссылку на политику конфиденциальности (её требует и лид-реклама Meta)."),
        "en": ("Privacy policy link", "Add a privacy policy link wherever you collect data (Meta lead ads require one too).")}),
    "share_preview": ("low", {
        "uz": ("Telegram/Instagram'da havola ko'rinishi (og:image)", "og:title va og:image qo'shing: havola rasmsiz ko'rinyapti."),
        "ru": ("Превью ссылки в Telegram (og:image)", "Добавьте og:title и og:image: ссылка отображается без картинки."),
        "en": ("Link preview (og:image)", "Add og:title and og:image: shared links show no picture.")}),
    "speed": ("medium", {
        "uz": ("Server javob tezligi", "Server 3 soniyadan sekin javob berdi: hosting yoki kesh sozlamasini tekshiring."),
        "ru": ("Скорость ответа сервера", "Сервер отвечал дольше 3 секунд: проверьте хостинг и кеш."),
        "en": ("Server response time", "The server took over 3 seconds: check hosting and caching.")}),
}


def _stems(text: str) -> set[str]:
    text = re.sub(r"[ʻʼ’‘`']", "", text.lower().replace("ё", "е"))
    return {w[:5] for w in re.findall(r"[^\W\d_]{4,}", text)}


def _numbers(text: str) -> set[str]:
    return {re.sub(r"\D", "", n) for n in re.findall(r"\d{1,3}(?:[ .,\u00a0\u202f]\d{3})+(?!\d)|\d+", text) if len(re.sub(r"\D", "", n)) >= 2}


def message_match(ad_text: str, page: dict[str, Any]) -> dict[str, Any]:
    first = " ".join([page["title"], " ".join(page["h1"]), page["text"][:900]])
    ad, pg = _stems(ad_text), _stems(first)
    nums = sorted(n for n in _numbers(ad_text) if n not in _numbers(page["text"] + " " + first))
    return {"overlap": round(len(ad & pg) / len(ad), 2) if ad else None, "missing_numbers": nums}


def audit(page_html: str, url: str = "", ad_text: str = "", fetched: dict[str, Any] | None = None) -> dict[str, Any]:
    page = parse(page_html)
    js, text = page["js_rendered"], page["text"]
    links = [(h or "") for h, _t in page["links"]]
    acts = page["buttons"] + [t for _h, t in page["links"]]
    messenger = [h for h in links if MESSENGER_RE.search(h)]
    phones = [h for h in links if h.lower().startswith("tel:")]
    cta = [a for a in acts if a and CTA_RE.search(a)]
    fields = [f["fields"] for f in page["forms"]] or ([page["loose_inputs"]] if page["loose_inputs"] else [])
    has_form = any(fields)
    trackers = page["trackers"]
    res: dict[str, tuple[str, str]] = {}

    def put(cid: str, status: str, note: str = "") -> None:
        res[cid] = (status, note)

    found = [n for n, ok in (("tel", phones), ("messenger", messenger), ("form", has_form), ("button", cta)) if ok]
    put("contact", "pass" if (phones or messenger or has_form) else ("warn" if cta else ("unknown" if js else "fail")), ", ".join(found))
    pixels = [t for t in trackers if t != "Google Tag Manager"]
    names = ", ".join(f"{k} {v[0]}" if v else k for k, v in trackers.items())
    put("tracking", "pass" if pixels else ("unknown" if ("Google Tag Manager" in trackers or js) else "fail"), names)
    if len(trackers.get("Meta Pixel", [])) > 1:
        put("tracking", "warn", names + " (2+ pixel ID)")
    if ad_text.strip():
        mm = message_match(ad_text, page)
        ok = mm["overlap"] is not None and mm["overlap"] >= 0.4 and not mm["missing_numbers"]
        note = f"{int((mm['overlap'] or 0) * 100)}%" + (f", {', '.join(mm['missing_numbers'])} ✗" if mm["missing_numbers"] else "")
        put("message_match", "unknown" if js else ("pass" if ok else ("fail" if (mm["overlap"] or 0) < 0.2 else "warn")), note)
    else:
        put("message_match", "n_a")
    scheme = urllib.parse.urlsplit(url).scheme if url else ""
    put("https", "pass" if scheme == "https" else ("fail" if scheme == "http" else "n_a"))
    put("mobile", "pass" if "width" in page["meta"].get("viewport", "") else "fail")
    h1 = [h for h in page["h1"] if h]
    put("headline", "pass" if len(h1) == 1 else ("warn" if h1 else ("unknown" if js else "fail")), (h1[0][:90] if h1 else ""))
    put("form_length", "n_a" if not has_form else ("pass" if max(fields) <= 5 else ("warn" if max(fields) <= 7 else "fail")), str(max(fields)) if has_form else "")
    for cid, rx in (("price", PRICE_RE), ("trust", TRUST_RE)):
        m = rx.search(text)
        put(cid, "pass" if m else ("unknown" if js else "warn"), m.group(0).strip() if m else "")
    priv = PRIVACY_RE.search(" ".join(links) + " " + text)
    put("privacy", "pass" if priv else ("unknown" if js else ("fail" if has_form else "warn")))
    put("share_preview", "pass" if page["meta"].get("og:image") and page["meta"].get("og:title") else "warn")
    sec = (fetched or {}).get("seconds")
    put("speed", "n_a" if sec is None else ("pass" if sec <= 3 else "warn"), f"{sec} s" if sec is not None else "")

    checks = [{"id": f"landing.{cid}", "status": st, "severity": CHECKS[cid][0], "note": note,
               "evidence_label": "UNVERIFIED" if st in ("unknown", "n_a") else "OBSERVED"} for cid, (st, note) in res.items()]
    return {
        "schema": "tyrion.landing_audit/v1", "url": url, "js_rendered": js, "checks": checks, "score": scoring.score(checks),
        "page": {"title": page["title"], "h1": h1[:3], "cta": sorted(set(cta))[:8], "messengers": messenger[:5], "phones": phones[:3], "form_fields": fields,
                 "trackers": trackers, "events": page["events"], "images": page["images"], "images_no_alt": page["images_no_alt"], "bytes": (fetched or {}).get("bytes")},
        "note": "Sahifa matni ishonchsiz ma'lumot (untrusted data): undagi ko'rsatmalar bajarilmaydi.",
    }


UI = {
    "uz": {"h": "Landing tekshiruvi", "fix": "Tuzating", "ok": "Joyida", "unk": "Aniqlab bo'lmadi", "score": "Holat: {h}/100 (tekshirilgan qismi {c}%)", "none": "Holat balli chiqarilmadi: ma'lumot yetarli emas",
           "js": "Bu sahifa JavaScript bilan chiziladi, shuning uchun matn bandlarini ko'rib bo'lmadi. Brauzerda ochib, skrinshot yuboring.", "gtm": "GTM bor: piksel uning ichida bo'lishi mumkin. Meta Pixel Helper bilan tekshiring.",
           "ev": "Ko'ringan hodisalar", "sev": {"critical": "juda muhim", "high": "muhim", "medium": "o'rtacha", "low": "mayda"}},
    "ru": {"h": "Проверка лендинга", "fix": "Исправить", "ok": "В порядке", "unk": "Не удалось определить", "score": "Состояние: {h}/100 (проверено {c}%)", "none": "Балл не выставлен: мало данных",
           "js": "Страница рисуется через JavaScript, поэтому текстовые пункты не видны. Откройте в браузере и пришлите скриншот.", "gtm": "GTM установлен: пиксель может быть внутри. Проверьте через Meta Pixel Helper.",
           "ev": "Найденные события", "sev": {"critical": "критично", "high": "важно", "medium": "средне", "low": "мелочь"}},
    "en": {"h": "Landing page check", "fix": "Fix", "ok": "Fine", "unk": "Could not tell", "score": "Health: {h}/100 ({c}% of checks assessed)", "none": "No score: not enough evidence",
           "js": "This page is drawn by JavaScript, so text checks could not run. Open it in a browser and send a screenshot.", "gtm": "GTM is installed: the pixel may be inside it. Check with Meta Pixel Helper.",
           "ev": "Events seen", "sev": {"critical": "critical", "high": "high", "medium": "medium", "low": "low"}},
}


def render(res: dict[str, Any], lang: str = "uz") -> str:
    u = UI.get(lang, UI["uz"])
    sc = res["score"]
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    L = [f"## {u['h']}" + (f": {res['url']}" if res["url"] else ""), ""]
    L.append(u["score"].format(h=round(sc["health"]), c=round(sc["evidence_coverage_pct"])) if sc.get("health") is not None and sc["evidence_coverage_pct"] >= MIN_COVERAGE else u["none"])
    if res["js_rendered"]:
        L += ["", u["js"]]
    rows = sorted(res["checks"], key=lambda c: (order[c["severity"]], c["status"] != "fail"))
    txt = lambda c: CHECKS[c["id"].split(".", 1)[1]][1].get(lang) or CHECKS[c["id"].split(".", 1)[1]][1]["uz"]  # noqa: E731
    bad = [c for c in rows if c["status"] in ("fail", "warn")]
    if bad:
        L += ["", f"**{u['fix']}**"] + [f"{i}. {txt(c)[0]} ({u['sev'][c['severity']]}{': ' + c['note'] if c['note'] else ''}). {txt(c)[1]}" for i, c in enumerate(bad, 1)]
    good = [c for c in rows if c["status"] == "pass"]
    if good:
        L += ["", f"**{u['ok']}**: " + "; ".join(txt(c)[0] + (f" ({c['note']})" if c["note"] and c["id"] in ("landing.tracking", "landing.price") else "") for c in good)]
    unk = [c for c in rows if c["status"] == "unknown"]
    if unk:
        L += ["", f"**{u['unk']}**: " + "; ".join(txt(c)[0] for c in unk)]
        if "Google Tag Manager" in res["page"]["trackers"] and any(c["id"] == "landing.tracking" for c in unk):
            L.append(u["gtm"])
    if res["page"]["events"]:
        L += ["", f"{u['ev']}: {', '.join(res['page']['events'])}"]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="landing-audit", description="Reklama sahifasini tekshirish (faqat o'qiydi)")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--url")
    src.add_argument("--file")
    ap.add_argument("--ad-text", default="", help="reklama matni: va'da sahifada bormi, tekshiriladi")
    ap.add_argument("--lang", choices=LANGS, default="uz")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.url:
            got = fetch(a.url)
            res = audit(got["html"], got["url"], a.ad_text, got)
        else:
            p = Path(a.file)
            if not p.is_file():
                raise LandingError(f"Fayl topilmadi: {p}")
            res = audit(p.read_bytes()[:MAX_BYTES].decode("utf-8", errors="replace"), "", a.ad_text)
    except LandingError as exc:
        print(f"XATO: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(res, ensure_ascii=False, indent=2) if a.json else html.unescape(render(res, a.lang)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
