#!/usr/bin/env python3
"""brain-search — LLM'siz (deterministik) bilim qidiruvi. Token tejamkor.

Muammo: grafik (`graphify`) yangilash LLM talab qiladi (kalit yoki katta lokal model),
sekin va qimmat. Ko'p savolga esa oddiy matn qidiruvi yetadi.

Yechim: fayl tizimidan deterministik indeks (frontmatter + wikilinklar) — 0 token,
0 API, darhol javob. Grafik faqat munosabat (path/explain) kerak bo'lganda.

Buyruqlar:
  python3 tools/brain-search.py search "katta byudjet meta scaling" --top 5
  python3 tools/brain-search.py show <nom>
  python3 tools/brain-search.py links <nom>
  python3 tools/brain-search.py hubs --top 10
  python3 tools/brain-search.py stats

Chiqish: qisqa qatorlar (token tejamkor). Kod: 0 — topildi, 1 — topilmadi, 2 — xato.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from collections import Counter
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # pragma: no cover
            pass

SKIP = {".git", ".obsidian", ".smart-env", "graphify-out", ".code-review-graph",
        "node_modules", "__pycache__", "output", "tmp", ".claude", ".codebuddy",
        ".cursor", ".gemini", ".qoder", ".agents", "archive"}
# Qidiruv natijasi bo'lmaydigan joylar: sinov savollari, eski nusxalar, o'zgarishlar jurnali
NOT_KNOWLEDGE = {"evals", "tests", "history", "legacy-agents", "CHANGELOG.md", "LOG.md", "MIGRATION.md"}
FM = re.compile(r"\A---\r?\n(.*?)\r?\n---", re.S)
WIKILINK = re.compile(r"\[\[([^\]\|#]+)(?:#[^\]\|]*)?(?:\|[^\]]*)?\]\]")
HEADING = re.compile(r"^#\s+(.+)$", re.M)
FENCED = re.compile(r"```.*?```", re.S)
INLINE = re.compile(r"`[^`\n]*`")
WORD = re.compile(r"[a-zA-Zа-яА-ЯёЁʻʼ'\u0400-\u04FF]+", re.UNICODE)

# Qidiruvda ma'nosiz so'zlar
STOP = {"va", "bilan", "uchun", "bu", "shu", "bir", "eng", "yoki", "ham", "the",
        "and", "for", "with", "of", "to", "in", "on", "a", "is", "are", "bo", "deb",
        "qancha", "qanday", "qanaqa", "nima", "nega", "necha", "kerak", "qilish", "qilib", "haqida", "how", "what", "why", "much", "my",
        "как", "что", "чем", "почему", "сколько", "для", "на", "по", "и", "в", "не", "мой", "моя"}


def _layer(rel: str) -> str:
    p = rel.replace("\\", "/")
    if p.startswith("wiki/"):
        return "wiki"
    if p.startswith("playbooks/"):
        return "playbook"
    if p.startswith("contexts/"):
        return "context"
    if p.startswith("rules/"):
        return "rule"
    if p.startswith("agents/"):
        return "agent"
    if p.startswith("skills/"):
        return "skill"
    if p.startswith("commands/"):
        return "command"
    if p in ("INDEX.md", "AGENTS.md", "CLAUDE.md", "MEMORY.md", "README.md"):
        return "root"
    return "other"


def _fm_value(block: str, key: str) -> str:
    m = re.search(rf'^{key}:\s*"?(.*?)"?\s*$', block, re.M)
    return m.group(1).strip() if m else ""


def load_items() -> list[dict]:
    items: list[dict] = []
    for p in VAULT.rglob("*.md"):
        rel = p.relative_to(VAULT).as_posix()
        if any(part in SKIP for part in p.relative_to(VAULT).parts):
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        fm = FM.match(text)
        block = fm.group(1) if fm else ""
        body = text[fm.end():] if fm else text
        clean = INLINE.sub(" ", FENCED.sub(" ", body))
        items.append({
            "name": p.parent.name if p.name == "SKILL.md" else p.stem,
            "path": rel,
            "layer": _layer(rel),
            "description": _fm_value(block, "description") or (h.group(1).strip() if (h := HEADING.search(body)) else ""),
            "tags": _fm_value(block, "tags"),
            "source": _fm_value(block, "source"),
            "updated": _fm_value(block, "updated"),
            "links": {x.strip().split("/")[-1].replace(".md", "") for x in WIKILINK.findall(clean)},
            "text": clean,
        })
    return items


# Bitta tushuncha — bitta teg (tests/test_note_tags.py). Boshqa yozilishi qidiruvda shu tegga olib boradi.
TAG_ALIASES = {
    "agents": "agent", "agentlar": "agent", "aios": "agent-os", "budget": "byudjet", "context": "kontekst", "copy": "kopirayting",
    "copywriting": "kopirayting", "kopirayter": "kopirayting", "creative": "kreativ", "diagnostic": "diagnostika", "funnel": "voronka",
    "lead": "leadgen", "metrics": "metrika", "o'sish": "osish", "positioning": "pozitsiyalash", "proof": "dalil", "qoida": "rules",
    "qoidalar": "rules", "raqobatchi": "raqobat", "scale": "scaling", "shablon": "template", "ta'sir": "tasir", "uzbekistan": "ozbekiston",
}


# Bilim qaydlari o'zbekcha: ruscha va inglizcha so'rov so'zi o'zbekcha tengdoshi bilan ham qidiriladi.
SYNONYMS = {
    "цена": "narx", "цену": "narx", "стоимость": "narx", "price": "narx", "pricing": "narx", "cost": "narx", "продаж": "sotuv", "sales": "sotuv",
    "заявк": "lid", "leads": "lid", "lead": "lid", "lid": "lead", "расход": "sarf", "spend": "sarf", "снизить": "arzon", "дорог": "qimmat",
    "expensive": "qimmat", "выгоран": "charchoq", "выгорел": "charchoq", "fatigue": "charchoq", "chastota": "frequency", "частота": "frequency",
    "конкурент": "raqobat", "competitor": "raqobat", "качеств": "sifat", "quality": "sifat", "объявлен": "reklama", "текст": "matn",
    "copy": "matn", "отчет": "hisobot", "отчёт": "hisobot", "report": "hisobot", "сайт": "landing", "sayt": "landing", "бюджет": "byudjet",
    "budget": "byudjet", "креатив": "kreativ", "creative": "kreativ", "воронк": "voronka", "funnel": "voronka", "блогер": "bloger",
    "skript": "script", "скрипт": "script", "сценари": "ssenariy", "script": "ssenariy", "блокир": "blok", "banned": "blok", "масштаб": "scaling",
    "недвижимост": "kochmas", "клиник": "klinika", "возражен": "etiroz", "objection": "etiroz",
}
for _en, _uz in (("sales", "sotuv"), ("price", "narx"), ("spend", "sarf"), ("fatigue", "charchoq"), ("competitor", "raqobat"), ("quality", "sifat"),
                 ("report", "hisobot"), ("budget", "byudjet"), ("creative", "kreativ"), ("funnel", "voronka"), ("objection", "etiroz")):
    SYNONYMS.setdefault(_uz, _en)  # skill va reference'larning bir qismi inglizcha
_CYR = str.maketrans({
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "x", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "",
    "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya", "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h"})
_SUFFIXES = ("larning", "larini", "larni", "larga", "ning", "imiz", "ingiz", "lari", "dan", "lar", "ini", "iga", "ida", "ga", "da", "ni", "si", "im", "i",
             "ов", "ами", "ах", "ам", "ы", "и", "а", "у", "е")
LAYER_WEIGHT = {"wiki": 1.0, "playbook": 1.0, "skill": 1.0, "agent": 0.8, "command": 0.7, "rule": 0.7}


def tokens(value: str) -> list[str]:
    return [w.lower() for w in WORD.findall(value) if len(w) > 1 and w.lower() not in STOP]


def _norm(text: str) -> str:
    return re.sub(r"[ʻʼ'‘’`]", "", text.lower())


def _variants(token: str) -> list[tuple[str, float]]:
    """So'zning qidiriladigan ko'rinishlari va ishonchi: o'zi, qo'shimchasiz o'zagi, lotin yozuvi, o'zbekcha tengdoshi."""
    out: dict[str, float] = {}

    def add(word: str, weight: float) -> None:
        if len(word) > 2 or word == token:
            out[word] = max(out.get(word, 0.0), weight)
    t = _norm(token)
    stem = next((t[: -len(x)] for x in _SUFFIXES if t.endswith(x) and len(t) - len(x) >= 3), "")
    for word, weight in ((t, 1.0), (stem, 0.85)):
        if word:
            add(word, weight)
            add(word.translate(_CYR), weight * 0.95)
    for word in (t, stem):
        for key, target in SYNONYMS.items():
            if word and (word == key or (len(key) > 4 and word.startswith(key))):
                add(target, 0.8)
        if word in TAG_ALIASES:
            add(_norm(TAG_ALIASES[word]), 0.8)
    return list(out.items())


def _fields(item: dict) -> dict[str, str]:
    if "_fields" not in item:
        item["_fields"] = {k: re.sub(r"[\W_]+", " ", _norm(item[k])).strip() for k in ("name", "tags", "description", "text")}
    return item["_fields"]


def _token_score(item: dict, forms: list[tuple[re.Pattern, float]]) -> float:
    """Faqat so'z boshidan mos keladi: "lid" → "lidlar" ha, "va-lid-ate" yo'q. Nomi aynan shu haqda bo'lgan qayd ustun."""
    f, best = _fields(item), 0.0
    for pattern, trust in forms:
        s = 0.0
        in_name = len(pattern.findall(f["name"]))
        if in_name:
            s += 3 + 5 * in_name / len(f["name"].split())
        if pattern.search(f["tags"]):
            s += 3
        if pattern.search(f["description"]):
            s += 3
        c = len(pattern.findall(f["text"]))
        if c:
            s += 1 + math.log(1 + c)
        best = max(best, s * trust)
    return best


def rank(items: list[dict], query: str) -> list[tuple[float, dict]]:
    """Kam uchraydigan so'z ko'proq vaznga ega, so'rovning hamma so'zi topilgan qayd yuqoriga chiqadi. Deterministik, LLM'siz."""
    toks = list(dict.fromkeys(tokens(query)))
    forms = [[(re.compile(r"(?<!\w)" + re.escape(w)), trust) for w, trust in _variants(t)] for t in toks]
    table = [[_token_score(i, f) for f in forms] for i in items]
    n = len(items)
    idf = [math.log((n + 1) / (sum(1 for row in table if row[k] > 0) + 1)) + 0.4 for k in range(len(toks))]
    pairs = [(f"{_norm(x)} {_norm(y)}", (idf[k] + idf[k + 1]) * 1.5) for k, (x, y) in enumerate(zip(toks, toks[1:]))]
    out = []
    for item, row in zip(items, table):
        total = sum(v * f for v, f in zip(row, idf))
        if total > 0:
            total += sum(bonus for pair, bonus in pairs if any(pair in v for v in _fields(item).values()))
            covered = sum(1 for v in row if v > 0) / len(toks)
            out.append((total * (0.4 + 0.6 * covered) * LAYER_WEIGHT.get(item["layer"], 0.6), item))
    return sorted(out, key=lambda x: (-x[0], x[1]["path"]))


def cmd_search(args: argparse.Namespace) -> int:
    if not tokens(args.query):
        print("✗ so'rov bo'sh")
        return 2
    seen: set[str] = set()
    hits = []
    for score, i in rank([i for i in load_items() if not NOT_KNOWLEDGE & set(i["path"].split("/"))], args.query):
        if i["name"] not in seen or i["layer"] != "other":  # markets/*/playbooks — playbooks/ ning nusxasi: bir marta ko'rsatiladi
            hits.append((score, i))
        seen.add(i["name"])
        if len(hits) >= args.top:
            break
    if not hits:
        print("✗ mos qayd topilmadi — INDEX.md ga qarang yoki so'rovni o'zgartiring")
        return 1
    print(f"Topildi {len(hits)} (so'rov: {args.query}):")
    for _score, i in hits:
        print(f"  [{i['layer']:5}] {i['name']:34} {i['description'][:110]}")
        print(f"          {i['path']}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    items = {i["name"]: i for i in load_items()}
    i = items.get(args.name) or items.get(args.name.replace(".md", ""))
    if not i:
        # qisman moslik
        cand = [k for k in items if args.name.lower() in k.lower()]
        if len(cand) == 1:
            i = items[cand[0]]
        else:
            print(f"✗ topilmadi: {args.name}" + (f" (o'xshash: {', '.join(cand[:5])})" if cand else ""))
            return 1
    print(f"{i['name']}  [{i['layer']}]")
    print(f"  yo'l: {i['path']}")
    print(f"  tavsif: {i['description']}")
    if i["tags"]:
        print(f"  teglar: {i['tags']}")
    if i["source"]:
        print(f"  manba: {i['source'][:110]}")
    if i["updated"]:
        print(f"  yangilangan: {i['updated']}")
    print(f"  havolalar ({len(i['links'])}): {', '.join(sorted(i['links'])[:12]) or '—'}")
    return 0


def cmd_links(args: argparse.Namespace) -> int:
    items = load_items()
    target = args.name.replace(".md", "")
    out = next((i["links"] for i in items if i["name"] == target), set())
    inbound = sorted({i["name"] for i in items if target in i["links"]})
    print(f"{target}")
    print(f"  chiquvchi ({len(out)}): {', '.join(sorted(out)) or '—'}")
    print(f"  kiruvchi ({len(inbound)}): {', '.join(inbound) or '—'}")
    return 0


def cmd_hubs(args: argparse.Namespace) -> int:
    items = load_items()
    indeg: Counter[str] = Counter()
    for i in items:
        for l in i["links"]:
            indeg[l] += 1
    print(f"Kiruvchi havola bo'yicha hublar (top {args.top}):")
    for name, c in indeg.most_common(args.top):
        print(f"  {c:3}  {name}")
    return 0


def cmd_stats(_args: argparse.Namespace) -> int:
    items = load_items()
    layers = Counter(i["layer"] for i in items)
    indeg: Counter[str] = Counter()
    for i in items:
        for l in i["links"]:
            indeg[l] += 1
    orphans = [i["name"] for i in items if i["layer"] == "wiki" and indeg.get(i["name"], 0) == 0]
    print(f"Fayllar: {len(items)} | qatlamlar: " + ", ".join(f"{k} {v}" for k, v in sorted(layers.items())))
    print(f"Tugunlar (havolada ishtirok): {len(indeg)} | orphan wiki: {len(orphans)}")
    if orphans:
        print("  orphan: " + ", ".join(sorted(orphans)[:10]))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="brain-search.py", description="LLM'siz bilim qidiruvi")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("search", help="so'rov bo'yicha qaydlar")
    p.add_argument("query")
    p.add_argument("--top", type=int, default=5)
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("show", help="qayd kartochkasi")
    p.add_argument("name")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("links", help="kiruvchi/chiquvchi havolalar")
    p.add_argument("name")
    p.set_defaults(func=cmd_links)

    p = sub.add_parser("hubs", help="eng bog'langan tugunlar")
    p.add_argument("--top", type=int, default=10)
    p.set_defaults(func=cmd_hubs)

    p = sub.add_parser("stats", help="umumiy holat")
    p.set_defaults(func=cmd_stats)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
