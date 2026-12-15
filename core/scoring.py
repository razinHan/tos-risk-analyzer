"""Overall document grade (A-E) from the findings. Deliberately simple and visible to the user.

Counting is per category, at its highest level: a contract with 20 liability sentences has
one liability problem, not twenty, so long documents are not punished for being long.

  A  no High, at most 1 Medium              terms treat you fairly
  B  no High, 2-3 Medium                    fair, some points to know
  C  1 High, or 4 or more Medium            some issues need your attention
  D  2-3 High                               uneven: important issues
  E  4 or more High                         very serious concerns

The letters mirror ToS;DR's A-E scale so the two can be compared. The
thresholds are fixed in advance and NOT tuned to ToS;DR grades:
tuning them to ToS;DR and then reporting agreement with ToS;DR would be circular.
"""
from __future__ import annotations

from .taxonomy import BY_ID

ORDER = {"High": 3, "Medium": 2, "Low": 1}
MEANING = {
    "A": "The terms treat you fairly.",
    "B": "The terms are fair, with a few points worth knowing.",
    "C": "Some issues need your attention.",
    "D": "The terms are uneven, with important issues.",
    "E": "The terms raise very serious concerns.",
}


def category_levels(findings) -> dict[str, str]:
    """Highest assessed level per category."""
    levels: dict[str, str] = {}
    for f in findings:
        if f.risk_level in ORDER and ORDER[f.risk_level] > ORDER.get(levels.get(f.category, ""), 0):
            levels[f.category] = f.risk_level
    return levels


def grade(levels: dict[str, str]) -> tuple[str, str]:
    high = sorted(BY_ID[c].name for c, lvl in levels.items() if lvl == "High")
    medium = sorted(BY_ID[c].name for c, lvl in levels.items() if lvl == "Medium")
    h, m = len(high), len(medium)
    letter = "E" if h >= 4 else "D" if h >= 2 else "C" if h == 1 or m >= 4 else "B" if m >= 2 else "A"
    parts = []
    if high:
        parts.append(f"{h} high-risk area{'s' * (h != 1)} ({', '.join(high)})")
    if medium:
        parts.append(f"{m} medium-risk area{'s' * (m != 1)} ({', '.join(medium)})")
    reason = " and ".join(parts) if parts else "no high- or medium-risk clauses found in the checked categories"
    return letter, f"{MEANING[letter]} Based on {reason}."


def points(levels: dict[str, str]) -> int:
    """High 3, Medium 2, Low 1 per category: a finer-grained number for comparisons."""
    return sum(ORDER[lvl] for lvl in levels.values())
