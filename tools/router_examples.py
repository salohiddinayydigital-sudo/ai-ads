"""router_examples.py: which specialist handled the requests that look most like this one (library, no CLI).

Intent rules answer first. People also type things no rule foresaw ("rasm tayyor, endi qanday yoqaman"); for those the
router compares the request with labelled everyday requests in three languages: a naive Bayes count over character
n-grams, so Uzbek endings and typos still match. Same input, same answer, no network, no LLM.

Bank: manifests/router-examples.json plus every set of evals/router-golden.json that is not `measured_only`.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Iterator

import intent_rules

VAULT = Path(__file__).resolve().parents[1]
EXAMPLES_FILE = VAULT / "manifests" / "router-examples.json"
GOLDEN_FILE = VAULT / "evals" / "router-golden.json"
OTHER = "-"  # marketingga aloqasiz
SMOOTH = 0.1
FAMILIAR = 0.4  # real requests share 0.5+ of their n-grams with the bank, random letters about 0.3
# The skill a specialist opens first when only the closest examples chose them (their charter lists skills alphabetically).
MAIN_SKILL = {
    "account-recovery-specialist": "audit", "ad-spy-analyst": "competitors", "audience-architect": "audience", "budget-analyst": "budget",
    "campaign-launcher": "strategy", "client-comms-lead": "report", "client-onboarder": "client", "compliance-reviewer": "audit",
    "content-planner": "content", "creative-strategist": "creative", "daily-optimizer": "pulse", "data-analyst": "analyze",
    "funnel-cro-doctor": "funnel", "influencer-planner": "influencer", "platform-auditor": "audit", "release-verifier": "system",
    "research-verifier": "competitors", "sales-closer": "sales", "search-query-analyst": "search", "strategist": "strategy",
    "tracking-specialist": "tracking", "video-producer": "video",
}
_hidden: set[str] = set()


def grams(text: str) -> set[str]:
    """Character 3..5-grams of every word; Cyrillic and apostrophe variants are already folded by `normalize`."""
    norm = re.sub(r"\d+", "0", intent_rules.normalize(text))
    words = (f"_{w}_" for w in re.findall(r"[^\W_]+", norm))
    return {w[i:i + n] for w in words for n in (3, 4, 5) for i in range(len(w) - n + 1)}


def load_bank() -> list[tuple[str, tuple[str, ...]]]:
    """(request, right specialists). A missing or damaged file is an empty bank: the router then falls back to word similarity."""
    bank: list[tuple[str, tuple[str, ...]]] = []
    try:
        for agent, questions in json.loads(EXAMPLES_FILE.read_text(encoding="utf-8"))["examples"].items():
            bank += [(q, (agent,)) for q in questions]
    except (OSError, ValueError, KeyError, AttributeError):
        pass
    try:
        golden = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))
        for name in golden["_about"]["tuned"]:
            bank += [(r["q"], tuple(r["agent"])) for r in golden[name]]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return bank


@lru_cache(maxsize=1)
def _model() -> tuple[dict[str, Counter], dict[str, int], int, dict[str, tuple[set[str], tuple[str, ...]]]]:
    counts: dict[str, Counter] = defaultdict(Counter)
    docs: dict[str, tuple[set[str], tuple[str, ...]]] = {}
    for q, agents in load_bank():
        g = grams(q)
        docs[q] = (g, agents)
        for a in agents:
            counts[a].update(g)
    vocab = {k for c in counts.values() for k in c}
    return dict(counts), {a: sum(c.values()) for a, c in counts.items()}, len(vocab), docs


@contextmanager
def hidden(query: str) -> Iterator[None]:
    """Measuring on a question that is itself in the bank: count it out, otherwise the score only proves memory."""
    _hidden.add(query)
    try:
        yield
    finally:
        _hidden.discard(query)


def rank(query: str) -> list[str]:
    """Specialists by fit, best first (`-` = not marketing). Empty when the bank is empty or the request looks like nothing in it."""
    counts, totals, size, docs = _model()
    minus: dict[str, set[str]] = {}
    for q in _hidden & set(docs):
        g, agents = docs[q]
        minus.update({a: g for a in agents})
    asked = grams(query)
    known = [k for k in asked if any(k in c for c in counts.values())]
    if len(known) < FAMILIAR * max(1, len(asked)):
        return []

    def fit(agent: str) -> float:
        out = minus.get(agent, set())
        count, total = counts[agent], totals[agent] - len(out) + SMOOTH * size
        return sum(math.log((count.get(k, 0) - (k in out) + SMOOTH) / total) for k in known)
    return sorted(counts, key=lambda a: (-fit(a), a))


def top(query: str, n: int = 3) -> list[str]:
    """The `n` closest specialists, without the "not marketing" class."""
    return [a for a in rank(query) if a != OTHER][:n]
