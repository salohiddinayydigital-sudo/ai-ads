"""Hujjatlardagi havola, fayl nomi va CLI buyruqlar haqiqatan mavjudligini tekshiradi.

Agent bu matnlarni so'zma-so'z bajaradi: yo'q faylga havola yoki yo'q subbuyruq = to'xtab qolgan ish.
"""

from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOP = ("agents", "commands", "contexts", "core", "docs", "evals", "examples", "hooks", "locales", "manifests", "markets", "playbooks",
       "rules", "schemas", "skills", "templates", "tests", "tools", "wiki")
SKIP_FILES = {"CHANGELOG.md", "MIGRATION.md", "LOG.md"}  # tarix: eski nomlar ataylab saqlanadi
LINK = re.compile(r"\[(?:[^\[\]]|\[[^\]]*\])*\]\(([^)\s#]+)(?:#[^)]*)?\)")
PATH = re.compile(r"`((?:%s)/[A-Za-z0-9_./-]+\.(?:md|py|json|cjs|js|yml|yaml|html|csv))(?:#[^`]*)?`" % "|".join(TOP))
CLI = re.compile(r"(?:python3? tools[/\\]([\w-]+)\.py|tyrion_run ([a-z][\w-]+)) +([a-z][\w-]*)\b")
OLD = re.compile(r"\.agents/skills|gy\.cmd|local\\\\|\blocal/(?!raw/)[a-z]|\b(?:wiki|skills|agents)\\[a-z]")


def docs() -> list[Path]:
    out = []
    for top in (*TOP, "."):
        for p in (ROOT.glob("*.md") if top == "." else (ROOT / top).rglob("*.md")):
            rel = p.relative_to(ROOT).as_posix()
            if "legacy" in rel or rel.startswith(("docs/history/", "docs/v8-", "evals/results/")) or rel in SKIP_FILES:
                continue
            out.append(p)
    return sorted(set(out))


def subcommands(tool: str) -> set[str] | None:
    """Asbob kodidagi `add_parser("nom", aliases=[...])` nomlari; subbuyruqsiz asbob uchun None."""
    found: set[str] = set()
    tree = ast.parse((ROOT / "tools" / f"{tool}.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_parser":
            if not (node.args and isinstance(node.args[0], ast.Constant)):
                return None  # nomlar siklda yasaladi: statik o'qib bo'lmaydi
            found.add(node.args[0].value)
            for kw in node.keywords:
                if kw.arg == "aliases" and isinstance(kw.value, (ast.List, ast.Tuple)):
                    found.update(e.value for e in kw.value.elts if isinstance(e, ast.Constant))
    return found or None


class DocReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.texts = {p: p.read_text(encoding="utf-8") for p in docs()}

    def test_relative_links_resolve(self) -> None:
        bad = []
        for p, text in self.texts.items():
            for target in LINK.findall(re.sub(r"```.*?```", "", text, flags=re.S)):
                if re.match(r"[a-z]+:|[<{$]", target) or "<" in target:
                    continue
                if not (p.parent / target).exists() and not (ROOT / target.lstrip("/")).exists():
                    bad.append(f"{p.relative_to(ROOT).as_posix()} -> {target}")
        self.assertEqual(bad, [], "Uzilgan havolalar")

    def test_named_repo_files_exist(self) -> None:
        bad = []
        for p, text in self.texts.items():
            for target in PATH.findall(text):
                if re.search(r"/x\.py$|YYYY|/nom\.md$|/name\.md$", target):
                    continue  # andoza nomi
                if not (ROOT / target).exists() and not (p.parent / target).exists():
                    bad.append(f"{p.relative_to(ROOT).as_posix()} -> {target}")
        self.assertEqual(bad, [], "Yo'q faylga ishora")

    def test_documented_subcommands_exist(self) -> None:
        cache: dict[str, set[str] | None] = {}
        bad = []
        for p, text in self.texts.items():
            for a, b, sub in CLI.findall(text):
                tool = a or b
                if not (ROOT / "tools" / f"{tool}.py").is_file():
                    if tool not in ("x", "tool"):
                        bad.append(f"{p.relative_to(ROOT).as_posix()}: tools/{tool}.py yo'q")
                    continue
                if tool not in cache:
                    cache[tool] = subcommands(tool)
                if cache[tool] is not None and sub not in cache[tool]:
                    bad.append(f"{p.relative_to(ROOT).as_posix()}: {tool} {sub}")
        self.assertEqual(bad, [], "Yo'q subbuyruq")

    def test_no_paths_from_old_layout(self) -> None:
        bad = [f"{p.relative_to(ROOT).as_posix()}: {m.group(0)}" for p, text in self.texts.items() if p.name != "MEMORY.md" for m in OLD.finditer(text)]
        self.assertEqual(bad, [], "Eski papka tuzilmasidagi yo'l")


if __name__ == "__main__":
    unittest.main()
