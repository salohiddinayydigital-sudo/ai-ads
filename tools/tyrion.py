#!/usr/bin/env python3
"""Tyrion Master CLI — single control center for the whole system (0 tokens).

Usage:
  python3 tools/tyrion.py status
  python3 tools/tyrion.py route "<task>" [--json]
  python3 tools/tyrion.py execute "<task>" [--json]
  python3 tools/tyrion.py doctor [--quick]
  python3 tools/tyrion.py shield
  python3 tools/tyrion.py audience <subcommand> [args...]
  python3 tools/tyrion.py targeting <subcommand> [args...]
  python3 tools/tyrion.py sync <subcommand> [args...]
  python3 tools/tyrion.py check <eksport.csv ...> [sayt havolasi]
  python3 tools/tyrion.py analyze <eksport.csv> [args...]
  python3 tools/tyrion.py terms <qidiruv-sorovlari.csv>
  python3 tools/tyrion.py landing <havola yoki sahifa.html>
  python3 tools/tyrion.py creative <subcommand> [args...]
  python3 tools/tyrion.py client <subcommand> [args...]
  python3 tools/tyrion.py calc <subcommand> [args...]
  python3 tools/tyrion.py guard <subcommand> [args...]
  python3 tools/tyrion.py search "<keyword>"
  python3 tools/tyrion.py skills <subcommand> [args...]
  python3 tools/tyrion.py instincts <subcommand> [args...]
"""

from __future__ import annotations

import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
VAULT = TOOLS.parent

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # pragma: no cover
            pass

VERSION = (VAULT / "VERSION").read_text(encoding="utf-8").strip() if (VAULT / "VERSION").is_file() else "0.0.0"

ROUTES = {
    "route": ("skill-search.py", ["route"]),
    "execute": ("skill-search.py", ["execute"]),
    "tokens": ("skill-search.py", ["tokens"]),
    "launch-pack": ("meta-audience.py", ["launch-blueprint"]),
    "intel": ("meta-audience.py", ["market-intel"]),
    "doctor": ("doctor.py", []),
    "shield": ("tyrion-shield.py", ["scan"]),
    "eval": ("skill-eval.py", []),
    "audience": ("meta-audience.py", []),
    "targeting": ("meta-targeting-engine.py", []),
    "sync": ("meta-insights-sync.py", []),
    "analyze": ("ad-export-analyzer.py", ["analyze"]),
    "creative": ("creative-matrix.py", []),
    "capi": ("capi-utm-builder.py", []),
    "client": ("client-workspace.py", []),
    "mcp": ("tyrion-mcp-server.py", ["--list-tools"]),
    "export": ("harness-export.py", []),
    "check": ("quick-audit.py", []),
    "terms": ("search-ads.py", ["terms"]),
    "landing": ("landing-audit.py", []),
    "calc": ("calculator.py", []),
    "guard": ("spend-guard.py", []),
    "search": ("brain-search.py", ["search"]),
    "skills": ("skill-search.py", []),
    "instincts": ("instincts.py", []),
    "catalog": ("catalog.py", []),
    "graph": ("brain-graph.py", []),
    "audit": ("vault-audit.py", []),
}


# Fayl yoki havola bayroqsiz berilsa ham tushuniladi: `tyrion.py check eksport.csv`
INPUT_FLAG = {"check": "--files", "analyze": "--file", "terms": "--file", "landing": "--file"}
# Standart ish o'rniga chaqirsa bo'ladigan boshqa ish
OTHER_SUBCOMMANDS = {"analyze": {"breakdown-effect"}}
# Bu buyruqlarga oddiy gap yoziladi: qo'shtirnoq qo'yilmasa ham bitta savol deb olinadi
FREE_TEXT = {"route", "execute", "search"}
# Argumentsiz chaqirilsa inglizcha xato o'rniga namuna ko'rsatiladi
EXAMPLES = {
    "route": 'route "kecha 40 dollar yedi, bitta lid berdi"',
    "execute": 'execute "yangi mijoz uchun kampaniya rejasi"',
    "search": 'search "lid sifati"',
    "check": "check eksport.csv mysite.uz",
    "analyze": "analyze eksport.csv",
    "terms": "terms qidiruv-sorovlari.csv",
    "landing": "landing https://mysite.uz",
    "launch-pack": 'launch-pack --product "Atir" --niche ecom --daily-budget 20',
    "intel": 'intel --product "Atir" --niche ecom',
    "export": "export --target cursor",
}
# Shu buyruqlarning ichida bir nechta ish bor: argumentsiz chaqirilsa ro'yxati chiqadi
SUBCOMMAND_TOOLS = {"audience", "targeting", "sync", "creative", "capi", "client", "calc", "guard", "skills", "instincts", "catalog", "graph"}


FILE_SUFFIXES = {".csv", ".tsv", ".json", ".xlsx", ".xls", ".txt", ".html", ".htm"}


def _is_url(value: str) -> bool:
    if re.match(r"(?i)https?://|www\.", value):
        return True
    return bool(re.fullmatch(r"(?i)[\w-]+(\.[\w-]+)+(/\S*)?", value)) and Path(value).suffix.lower() not in FILE_SUFFIXES and not Path(value).exists()


def _with_input_flag(cmd: str, rest: list[str]) -> list[str]:
    n = next((i for i, x in enumerate(rest) if x.startswith("-")), len(rest))
    given = rest[:n]
    if cmd not in INPUT_FLAG or not given:
        return rest
    urls = [x for x in given if cmd in ("check", "landing") and _is_url(x)]
    files = [x for x in given if x not in urls]
    return [*([INPUT_FLAG[cmd], *files] if files else []), *(["--url", *urls] if urls else []), *rest[n:]]


MENU = (
    ("demo", "reklama hisobisiz sinab ko'rish: namunaviy brend, ogohlantirishlar, HTML hisobot"),
    ("check", "eksport fayllar va sayt havolasidan pul bo'yicha tartiblangan ishlar ro'yxati (HTML/PDF)"),
    ("analyze", "bitta eksport: nimani o'chirish, kutish yoki ko'paytirish"),
    ("terms", "Google/Yandex qidiruv so'rovlari: behuda ketgan pul va minus so'zlar"),
    ("landing", "sayt sahifasini tekshirish: nega ariza qoldirmayapti"),
    ("calc", "zararsiz CPA/ROAS, MER, bloger narxi, byudjet zinapoyasi"),
    ("creative", "burchak va formatlar jadvali, hook, video ssenariy, charchoq"),
    ("audience", "Meta auditoriya qatlamlari, ustma-ust tushish, to'yinish"),
    ("client", "yangi mijoz papkasi, mijozlar ro'yxati, sozlama va qarorlar"),
    ("route", "topshiriq qaysi mutaxassisga tushishini ko'rish"),
    ("doctor", "tizim sog'lig'ini tekshirish"),
)


def show_status() -> int:
    cat_file = VAULT / "manifests" / "catalog.json"
    counts = {}
    if cat_file.is_file():
        counts = json.loads(cat_file.read_text(encoding="utf-8")).get("counts", {})
    if "skills_platform" not in counts:  # eski katalog: jonli skaner
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import catalog as _cat
        counts = _cat.scan()["counts"]
    n = counts.get
    print(f"TYRION {VERSION} — pullik reklama uchun yordamchi jamoa")
    print(f"{n('agents', 0)} mutaxassis · {n('skills', 0)} skill · {n('commands', 0)} buyruq · {n('tools', 0)} asbob · {n('wiki', 0)} bilim qaydi\n")
    print("Ko'p ishlatiladiganlar (python3 tools/tyrion.py <buyruq>):")
    for cmd, what in MENU:
        print(f"  {cmd:12}{what}")
    print("\nQolganlari: " + ", ".join(c for c in ROUTES if c not in dict(MENU)))
    print("Har birida --help bor. Claude Code ichida buyruq shart emas: nima kerakligini oddiy tilda yozing.")
    return 0


def run_demo(argv: list[str]) -> int:
    """`/start demo`: sintetik demo-brand → state → baseline → pulse → HTML hisobot (jonli hisobsiz, tarmoqsiz)."""
    import argparse
    ap = argparse.ArgumentParser(prog="tyrion.py demo", description="Sintetik demo: init → baseline → pulse → HTML hisobot")
    sys.path.insert(0, str(TOOLS))
    import tyrion_core as tcore  # demo output goes to the operator's project, never into the plugin folder
    ap.add_argument("--out", default=str(tcore.workspace_root() / "output" / "demo"), help="chiqish papkasi (clients/ va hisobot shu yerda)")
    ap.add_argument("--lang", default="uz", choices=["uz", "ru", "en"])
    a = ap.parse_args(argv)
    out = Path(a.out)
    clients = out / "clients"
    metrics = clients / "demo-brand" / "data" / "metrics.v1.json"
    steps = [
        ("sintetik metrics.v1", [sys.executable, str(VAULT / "examples" / "demo-brand" / "generate_demo_metrics.py"), str(metrics)]),
        ("client init", [sys.executable, str(TOOLS / "client-workspace.py"), "init", "--client", "demo-brand", "--synthetic", "--force", "--market", "uz",
                         "--lang", a.lang, "--budget", "100", "--target-cpa", "8", "--aov", "60", "--margin-pct", "40", "--event", "Lead",
                         "--currency", "USD", "--root", str(clients)]),
        ("baseline", [sys.executable, str(TOOLS / "client-workspace.py"), "baseline", "--client", "demo-brand", "--metrics", str(metrics), "--event", "Lead",
                      "--level", "ad", "--root", str(clients)]),
        ("pulse", [sys.executable, str(TOOLS / "pulse.py"), "run", "--client", "demo-brand", "--clients-dir", str(clients), "--format", "both", "--write"]),
        ("HTML hisobot", [sys.executable, str(TOOLS / "report-html.py"), "--client", "demo-brand", "--root", str(clients), "--lang", a.lang,
                          "--out", str(out / "demo-brand-report.html"), "--md", str(out / "demo-brand-report.md")]),
    ]
    for i, (title, cmd) in enumerate(steps, 1):
        proc = subprocess.run(cmd, cwd=str(VAULT), capture_output=True, text=True)
        ok = proc.returncode in (0,)
        print(f"{'✓' if ok else '✗'} {i}/{len(steps)} {title}")
        if not ok:
            print((proc.stderr or proc.stdout)[-600:], file=sys.stderr)
            return 2
    print(f"\nHisobot: {out / 'demo-brand-report.html'}\nMarkdown: {out / 'demo-brand-report.md'}\n(Hammasi SINTETIK; jonli hisobga tegilmadi.)")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "demo":
        return run_demo(args[1:])
    if not args or args[0] in ("status", "--help", "-h"):
        return show_status()
    cmd, rest = args[0], args[1:]
    if cmd not in ROUTES:
        near = difflib.get_close_matches(cmd, [*ROUTES, "demo", "status"], n=1)
        print(f"✗ Noma'lum buyruq: {cmd}." + (f" Balki `{near[0]}`?" if near else "") + f" Mavjud: status, demo, {', '.join(ROUTES)}", file=sys.stderr)
        return 2
    script, default_sub = ROUTES[cmd]
    if not rest and cmd in EXAMPLES:
        print(f"Nima bilan ishlash kerakligini yozing. Masalan:\n  python3 tools/tyrion.py {EXAMPLES[cmd]}", file=sys.stderr)
        return 2
    if cmd in FREE_TEXT and rest[0] != default_sub[0]:
        n = next((i for i, x in enumerate(rest) if x.startswith("-")), len(rest))
        rest = [*([" ".join(rest[:n])] if n else []), *rest[n:]]
    if not rest:
        final_args = ["--help"] if cmd in SUBCOMMAND_TOOLS else default_sub
    elif default_sub and rest[0] not in (default_sub[0], *OTHER_SUBCOMMANDS.get(cmd, ())):
        final_args = [*default_sub, *_with_input_flag(cmd, rest)]
    elif default_sub and rest[0] == default_sub[0]:
        final_args = [rest[0], *_with_input_flag(cmd, rest[1:])]
    else:
        final_args = _with_input_flag(cmd, rest)
    # Foydalanuvchi turgan papkada ishga tushadi: `eksport.csv` kabi nisbiy yo'llar uning papkasidan qidiriladi
    proc = subprocess.run([sys.executable, str(TOOLS / script), *final_args])
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
