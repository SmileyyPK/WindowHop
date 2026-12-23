"""Finds the open window that each slot of a workspace means.

While a window stays open it is recognised for certain. After an app restarts, only its name and the window title
are left, and titles change (another file, another tab), so the rest is matched from the most to the least similar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Sequence

from .backend.base import Window
from .model import Slot

SURE = 0.6    # a title at least this similar may be the same window…
AHEAD = 0.1   # …if it is clearly more similar than the titles of the app's other windows


@dataclass
class Match:
    windows: dict[str, Window] = field(default_factory=dict)   # slot id -> window
    guessed: list[str] = field(default_factory=list)           # slots whose window is not certain
    missing: list[str] = field(default_factory=list)


def similarity(a: str, b: str) -> float:
    if a == b:
        return 1.0
    return SequenceMatcher(None, a.casefold(), b.casefold()).ratio() * 0.99


def match(slots: Sequence[Slot], windows: Sequence[Window]) -> Match:
    result, used = Match(), set()
    by_token = {w.token: w for w in windows}
    for slot in slots:
        window = by_token.get(slot.token)
        if window:
            result.windows[slot.id] = window
            used.add(window.token)
    left = [s for s in slots if s.id not in result.windows]
    pairs = [(similarity(s.title, w.title), -i, -w.z, s, w) for i, s in enumerate(left)
             for w in windows if w.app_id == s.app_id and w.token not in used]
    for score, _, _, slot, window in sorted(pairs, key=lambda p: p[:3], reverse=True):
        if slot.id in result.windows or window.token in used:
            continue
        rivals = [p[0] for p in pairs if p[3] is slot and p[4] is not window] + \
            [p[0] for p in pairs if p[4] is window and p[3] is not slot]
        result.windows[slot.id] = window
        used.add(window.token)
        exact = score == 1.0 and slot.title and 1.0 not in rivals
        if not exact and rivals and (score < SURE or score - max(rivals) < AHEAD):
            result.guessed.append(slot.id)
    result.missing = [s.id for s in slots if s.id not in result.windows]
    return result
