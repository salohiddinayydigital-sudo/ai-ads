"""Teglar: har qaydda bor, bitta tushuncha bitta yozilishda, eski yozilishi ham qidiruvda topiladi."""

from __future__ import annotations

import importlib
import re
import unittest

from tests._helpers import VAULT

bs = importlib.import_module("brain-search")
FOLDERS = ("wiki", "rules", "playbooks", "contexts", "templates", "markets")


def note_tags() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for folder in FOLDERS:
        for p in sorted((VAULT / folder).rglob("*.md")):
            if p.name == "SKILL.md":  # skill frontmatter'ida teg emas, trigger bor
                continue
            fm = re.match(r"---\n(.*?)\n---", p.read_text(encoding="utf-8"), re.S)
            line = re.search(r"^tags:[ \t]*\[(.*)\][ \t]*$", fm.group(1), re.M) if fm else None
            if fm and "<%" not in fm.group(1):  # Templater andozasi
                out[p.relative_to(VAULT).as_posix()] = [t.strip() for t in line.group(1).split(",") if t.strip()] if line else []
    return out


class NoteTagTests(unittest.TestCase):
    def test_every_note_has_clean_unique_tags(self) -> None:
        notes = note_tags()
        self.assertGreater(len(notes), 120)
        for path, tags in notes.items():
            self.assertTrue(tags, f"teg yo'q: {path}")
            self.assertEqual(len(tags), len(set(tags)), f"takror teg: {path}")
            for t in tags:
                self.assertRegex(t, r"^[a-z0-9]+(-[a-z0-9]+)*$", path)
                self.assertNotIn(t, bs.TAG_ALIASES, f"{path}: `{t}` o'rniga `{bs.TAG_ALIASES.get(t)}`")

    def test_alias_targets_are_used(self) -> None:
        used = {t for tags in note_tags().values() for t in tags}
        self.assertEqual(set(bs.TAG_ALIASES.values()) - used, set())

    def test_old_word_still_finds_the_note(self) -> None:
        item = {"name": "x", "path": "wiki/x.md", "layer": "wiki", "tags": "[voronka]", "description": "", "text": ""}
        self.assertTrue(bs.rank([item], "voronka"))
        self.assertTrue(bs.rank([item], "funnel"))
        self.assertFalse(bs.rank([item], "bloger"))


if __name__ == "__main__":
    unittest.main()
