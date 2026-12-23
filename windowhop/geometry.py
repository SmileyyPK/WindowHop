"""Rectangles, displays and placements that survive a change of monitor."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Optional, Sequence

MIN_VISIBLE = 80  # px of a window that must stay on a screen, so its title bar can be grabbed


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h

    def overlap(self, other: "Rect") -> int:
        w = min(self.right, other.right) - max(self.x, other.x)
        h = min(self.bottom, other.bottom) - max(self.y, other.y)
        return w * h if w > 0 and h > 0 else 0

    def close_to(self, other: "Rect", tolerance: int = 4) -> bool:
        return all(abs(a - b) <= tolerance for a, b in
                   ((self.x, other.x), (self.y, other.y), (self.w, other.w), (self.h, other.h)))


@dataclass(frozen=True)
class Display:
    key: str        # stays the same after unplugging and plugging the monitor back in
    name: str
    frame: Rect     # the whole screen
    work: Rect      # without the menu bar, Dock or taskbar
    primary: bool = False


@dataclass(frozen=True)
class Placement:
    """A window position as fractions of a display's work area."""
    display: str
    x: float
    y: float
    w: float
    h: float
    maximized: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Placement":
        return cls(str(data["display"]), *(float(data[k]) for k in "xywh"), bool(data.get("maximized", False)))


def primary(displays: Sequence[Display]) -> Display:
    return next((d for d in displays if d.primary), displays[0])


def display_for(rect: Rect, displays: Sequence[Display]) -> Display:
    """The display showing most of the window (the primary one when it is off every screen)."""
    best = max(displays, key=lambda d: rect.overlap(d.frame))
    return best if rect.overlap(best.frame) else primary(displays)


def place(rect: Rect, displays: Sequence[Display], maximized: bool = False) -> Placement:
    display = display_for(rect, displays)
    area = display.work
    return Placement(display.key, (rect.x - area.x) / area.w, (rect.y - area.y) / area.h,
                     rect.w / area.w, rect.h / area.h, maximized)


def resolve(placement: Placement, displays: Sequence[Display]) -> tuple[Rect, Display]:
    """Pixels for the displays connected now. A window from a missing display moves to the primary one."""
    known: Optional[Display] = next((d for d in displays if d.key == placement.display), None)
    display = known or primary(displays)
    area = display.work
    rect = Rect(round(area.x + placement.x * area.w), round(area.y + placement.y * area.h),
                max(1, round(placement.w * area.w)), max(1, round(placement.h * area.h)))
    return (rect if known and reachable(rect, displays) else fit(rect, area)), display


def reachable(rect: Rect, displays: Sequence[Display]) -> bool:
    """Is enough of the title bar on some screen to grab the window with the mouse?"""
    bar = Rect(rect.x, rect.y, rect.w, 28)
    need = min(MIN_VISIBLE, rect.w) * 14
    return any(bar.overlap(d.work) >= need for d in displays)


def fit(rect: Rect, area: Rect) -> Rect:
    """Moves (and if needed shrinks) the window so that all of it is inside the area."""
    w, h = min(rect.w, area.w), min(rect.h, area.h)
    return Rect(min(max(rect.x, area.x), area.right - w), min(max(rect.y, area.y), area.bottom - h), w, h)


def setup_key(displays: Sequence[Display]) -> str:
    """Identifies the set of connected monitors; each set can have its own layout."""
    return " + ".join(sorted(d.key for d in displays))
