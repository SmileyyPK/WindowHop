"""Workspaces: which windows belong together and where each of them goes."""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional, Sequence

from .backend.base import Window
from .geometry import Display, Placement, Rect, place, primary, setup_key

FORMAT = 1


@dataclass
class Slot:
    """One window of a workspace."""
    app_id: str
    app_name: str
    app_path: str = ""
    title: str = ""
    token: str = ""     # the window it was saved from; only valid until that window closes
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    @classmethod
    def of(cls, window: Window) -> "Slot":
        return cls(window.app_id, window.app_name, window.app_path, window.title, window.token)

    def remember(self, window: Window) -> None:
        self.token, self.title = window.token, window.title or self.title
        self.app_name, self.app_path = window.app_name, window.app_path


@dataclass
class Layout:
    """Positions for one set of monitors."""
    screens: list[dict]                       # for the map: key, name, x, y, w, h, primary
    places: dict[str, Placement] = field(default_factory=dict)

    @classmethod
    def for_displays(cls, displays: Sequence[Display]) -> "Layout":
        return cls([{"key": d.key, "name": d.name, "x": d.work.x, "y": d.work.y, "w": d.work.w, "h": d.work.h,
                     "primary": d.primary} for d in displays])

    def rects(self) -> dict[str, Rect]:
        """Window rectangles in the pixels of the saved screens (used to draw the map)."""
        by_key = {s["key"]: s for s in self.screens}
        out = {}
        for slot, p in self.places.items():
            s = by_key.get(p.display) or self.screens[0]
            out[slot] = Rect(round(s["x"] + p.x * s["w"]), round(s["y"] + p.y * s["h"]),
                             round(p.w * s["w"]), round(p.h * s["h"]))
        return out


@dataclass
class Workspace:
    name: str
    slots: list[Slot] = field(default_factory=list)   # front to back
    layouts: dict[str, Layout] = field(default_factory=dict)
    active: str = ""            # slot that gets the keyboard
    map_x: Optional[float] = None
    map_y: Optional[float] = None
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    @classmethod
    def capture(cls, name: str, windows: Iterable[Window], displays: Sequence[Display]) -> "Workspace":
        workspace = cls(name)
        workspace.set_windows(windows, displays)
        return workspace

    def set_windows(self, windows: Iterable[Window], displays: Sequence[Display],
                    keep: Optional[dict[str, Slot]] = None) -> None:
        """Replaces the contents. `keep` maps window tokens to existing slots, so other layouts stay valid."""
        chosen = sorted(windows, key=lambda w: w.z)
        layout, slots, active = Layout.for_displays(displays), [], ""
        for window in chosen:
            slot = (keep or {}).get(window.token) or Slot.of(window)
            slot.remember(window)
            slots.append(slot)
            layout.places[slot.id] = place(window.rect, displays, window.maximized)
            if window.focused:
                active = slot.id
        self.slots, self.active = slots, active or (slots[0].id if slots else "")
        self.layouts[setup_key(displays)] = layout
        self._drop_unused()

    def remove_slot(self, slot_id: str) -> None:
        self.slots = [s for s in self.slots if s.id != slot_id]
        if self.active == slot_id:
            self.active = self.slots[0].id if self.slots else ""
        self._drop_unused()

    def _drop_unused(self) -> None:
        ids = {s.id for s in self.slots}
        for layout in self.layouts.values():
            layout.places = {k: v for k, v in layout.places.items() if k in ids}

    def layout_for(self, displays: Sequence[Display]) -> tuple[Layout, bool]:
        """The layout saved for these monitors, or the closest one (then the second value is False)."""
        key = setup_key(displays)
        if key in self.layouts:
            return self.layouts[key], True
        if not self.layouts:
            return Layout.for_displays(displays), False
        here = {d.key for d in displays}
        best = max(self.layouts.values(), key=lambda l: len(here & {s["key"] for s in l.screens}))
        return best, False

    def placement(self, slot: Slot, displays: Sequence[Display]) -> Placement:
        layout, _ = self.layout_for(displays)
        found = layout.places.get(slot.id)
        if found is None:  # added while other monitors were connected
            found = next((l.places[slot.id] for l in self.layouts.values() if slot.id in l.places), None)
        return found or Placement(primary(displays).key, .1, .1, .8, .8)

    def update_places(self, found: dict[str, Window], displays: Sequence[Display]) -> bool:
        """Remembers where the windows are now (called when leaving the workspace)."""
        key = setup_key(displays)
        old, exact = self.layout_for(displays)
        layout = Layout.for_displays(displays)
        for slot in self.slots:
            window = found.get(slot.id)
            if window and not (window.minimized or window.hidden or window.fullscreen):
                layout.places[slot.id] = place(window.rect, displays, window.maximized)
            else:
                layout.places[slot.id] = self.placement(slot, displays)
        changed = not exact or layout != old
        self.layouts[key] = layout
        for slot in self.slots:
            if slot.id in found and found[slot.id].focused:
                self.active = slot.id
        return changed

    # ---------- saving ----------

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "active": self.active, "map_x": self.map_x, "map_y": self.map_y,
                "slots": [vars(s) for s in self.slots],
                "layouts": {k: {"screens": l.screens, "places": {i: p.to_dict() for i, p in l.places.items()}}
                            for k, l in self.layouts.items()}}

    @classmethod
    def from_dict(cls, data: dict) -> "Workspace":
        fields = Slot.__dataclass_fields__
        slots = [Slot(**{k: v for k, v in s.items() if k in fields}) for s in data.get("slots", [])]
        layouts = {k: Layout(l["screens"], {i: Placement.from_dict(p) for i, p in l["places"].items()})
                   for k, l in data.get("layouts", {}).items() if l.get("screens")}
        return cls(str(data["name"]), slots, layouts, str(data.get("active", "")),
                   data.get("map_x"), data.get("map_y"), str(data["id"]))


class Store:
    """workspaces.json. Written through a temporary file, with the previous version kept as .bak."""

    def __init__(self, folder: Path) -> None:
        self.path = Path(folder) / "workspaces.json"
        self.items: list[Workspace] = []
        self.damaged = False
        self.load()

    def load(self) -> None:
        for path in (self.path, self.path.with_suffix(".bak")):
            if not path.exists():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                self.items = [Workspace.from_dict(w) for w in data["workspaces"]]
                return
            except (OSError, ValueError, KeyError, TypeError):
                self.damaged = True

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps({"format": FORMAT, "workspaces": [w.to_dict() for w in self.items]},
                          ensure_ascii=False, indent=1)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(text, encoding="utf-8")
        if self.path.exists() and not self.damaged:
            os.replace(self.path, self.path.with_suffix(".bak"))
        self.damaged = False
        os.replace(temporary, self.path)

    def get(self, workspace_id: str) -> Optional[Workspace]:
        return next((w for w in self.items if w.id == workspace_id), None)

    def add(self, workspace: Workspace) -> None:
        self.items.append(workspace)
        self.save()

    def remove(self, workspace_id: str) -> None:
        self.items = [w for w in self.items if w.id != workspace_id]
        self.save()
