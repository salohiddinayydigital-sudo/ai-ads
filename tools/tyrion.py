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
  python3 tools/tyrion.py analyze <subcommand> [args...]
  python3 tools/tyrion.py creative <subcommand> [args...]
  python3 tools/tyrion.py client <subcommand> [args...]
  python3 tools/tyrion.py calc <subcommand> [args...]
  python3 tools/tyrion.py guard <subcommand> [args...]
  python3 tools/tyrion.py search "<keyword>"
  python3 tools/tyrion.py skills <subcommand> [args...]
  python3 tools/tyrion.py instincts <subcommand> [args...]
"""

from __future__ import annotations

import json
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
    "analyze": ("ad-export-analyzer.py", []),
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


MENU = (
    ("demo", "reklama hisobisiz sinab ko'rish: namunaviy brend, ogohlantirishlar, HTML hisobot"),
    ("check", "eksport fayllar va sayt havolasidan pul bo'yicha tartiblangan ishlar ro'yxati (HTML/PDF)"),
    ("analyze", "bitta eksport: nimani o'chirish, kutish yoki ko'paytirish"),
    ("terms", "Google/Yandex qidiruv so'rovlari: behuda ketgan pul va minus so'zlar"),
    ("landing", "sayt sahifasini tekshirish: nega ariza qoldirmayapti"),
    ("calc", "zararsiz CPA/ROAS, MER, bloger narxi, byudjet zinapoyasi"),
    ("creative", "burchak va formatlar jadvali, hook, video ssenariy, charchoq"),
    ("audience", "Meta auditoriya qatlamlari, ustma-ust tushish, to'yinish"),
    ("client", "yangi mijoz papkasi va holati"),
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
        print(f"✗ Noma'lum buyruq: {cmd}. Mavjud: status, {', '.join(ROUTES)}", file=sys.stderr)
        return 2
    script, default_sub = ROUTES[cmd]
    if not rest:
        final_args = default_sub
    elif default_sub and rest[0] != default_sub[0]:
        final_args = [*default_sub, *rest]
    else:
        final_args = rest
    proc = subprocess.run([sys.executable, str(TOOLS / script), *final_args], cwd=str(VAULT))
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
