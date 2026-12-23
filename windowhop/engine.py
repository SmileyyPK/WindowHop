"""Switching: puts every window of a workspace in place, clears the rest away, and can undo it.

Nothing is ever closed. A window that cannot be moved is reported and the others still are.
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional, Sequence

from .backend.base import Backend, Window, WindowError
from .geometry import Display, Rect, resolve
from .match import match
from .model import Slot, Workspace

SETTLE = 0.6       # seconds a window gets to reach its place
POSITION, SIZE = 4, 24   # tolerance in px; terminals round their size to whole characters


@dataclass
class Report:
    moved: int = 0
    missing: list[Slot] = field(default_factory=list)
    guessed: list[Slot] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)   # (app name, reason)
    cleared: int = 0            # windows minimized or hidden
    adapted: bool = False       # these monitors have no layout of their own yet
    seconds: float = 0.0

    @property
    def clean(self) -> bool:
        return not (self.missing or self.failed or self.guessed)


@dataclass
class Snapshot:
    """How the desktop looked before a switch."""
    windows: list[Window]
    displays: list[Display]
    workspace: str = ""


class Engine:
    def __init__(self, backend: Backend, only: Optional[Callable[[Window], bool]] = None) -> None:
        self.backend = backend
        self.only = only                 # tests limit the engine to their own windows
        self.history: list[Snapshot] = []
        self.current = ""                # workspace we are in, "" after an undo or before the first switch
        self._lock = threading.Lock()    # one switch at a time

    def windows(self) -> list[Window]:
        found = self.backend.windows()
        return [w for w in found if self.only(w)] if self.only else found

    # ---------- switching ----------

    def switch(self, workspace: Workspace, displays: Sequence[Display], clear_others: bool = True,
               leaving: Optional[Workspace] = None) -> Report:
        """`leaving`: the workspace whose current positions should be remembered first."""
        with self._lock:
            start = time.monotonic()
            before = self.windows()
            if leaving is not None and leaving.id == self.current:
                old = match(leaving.slots, before)
                sure = {k: w for k, w in old.windows.items() if k not in old.guessed}
                if sure:
                    leaving.update_places(sure, displays)
            found = match(workspace.slots, before)
            slots = {s.id: s for s in workspace.slots}
            report = Report(missing=[slots[i] for i in found.missing], guessed=[slots[i] for i in found.guessed],
                            adapted=not workspace.layout_for(displays)[1])
            if not found.windows:   # nothing to show: leave the desktop alone
                report.seconds = time.monotonic() - start
                return report
            self.history.append(Snapshot(before, list(displays), self.current))
            del self.history[:-20]

            targets = []
            for slot in workspace.slots:
                window = found.windows.get(slot.id)
                if window is None:
                    continue
                if window.fullscreen:
                    report.failed.append((window.app_name, "fullscreen"))
                    continue
                placement = workspace.placement(slot, displays)
                targets.append((window, resolve(placement, displays)[0], placement.maximized))
            keep = {w.token for w in found.windows.values()}
            failed = self._place(targets)
            report.failed += failed
            report.moved = len(targets) - len(failed)
            order = [found.windows[s.id] for s in workspace.slots if s.id in found.windows]
            active = found.windows.get(workspace.active) or order[0]
            self._stack(order, active)
            if clear_others:  # last: minimizing keeps an app busy with its animation, and focus must not jump around
                report.cleared = self._clear([w for w in before if w.token not in keep], before, keep)
            for slot in workspace.slots:
                if slot.id in found.windows and slot.id not in found.guessed:
                    slot.remember(found.windows[slot.id])
            self.current = workspace.id
            report.seconds = time.monotonic() - start
            return report

    def undo(self) -> Optional[Report]:
        """Back to how the desktop looked before the last switch. None when there is nothing to undo."""
        with self._lock:
            if not self.history:
                return None
            start, snapshot = time.monotonic(), self.history.pop()
            now = {w.token: w for w in self.windows()}
            old = [w for w in snapshot.windows if w.token in now and not w.fullscreen]
            report = Report()
            visible = [w for w in old if not (w.minimized or w.hidden)]
            report.failed = self._place([(now[w.token], w.rect, w.maximized) for w in visible])
            report.moved = len(visible) - len(report.failed)
            for pid in {w.pid for w in old if w.hidden} - {w.pid for w in visible}:
                self._try(lambda p=pid: self.backend.set_app_hidden(p, True))
            for window in old:
                if window.minimized and not now[window.token].minimized:
                    self._try(lambda w=window: self.backend.set_minimized(w, True))
            if visible:
                self._stack(visible, next((w for w in visible if w.focused), visible[0]))
            self.current = snapshot.workspace
            report.seconds = time.monotonic() - start
            return report

    # ---------- steps ----------

    def _try(self, action: Callable[[], None]) -> bool:
        try:
            action()
            return True
        except WindowError:
            return False

    def _clear(self, others: list[Window], everything: Iterable[Window], keep: set[str]) -> int:
        """Gets the other windows out of the way: whole apps are hidden where possible, single windows minimized."""
        busy = {w.pid for w in everything if w.token in keep}
        count, jobs = 0, []
        visible = [w for w in others if not (w.minimized or w.hidden or w.fullscreen)]
        for pid in dict.fromkeys(w.pid for w in visible):
            mine = [w for w in visible if w.pid == pid]
            if self.backend.hides_apps and pid not in busy:
                jobs.append((len(mine), lambda p=pid: self.backend.set_app_hidden(p, True)))
            else:
                jobs += [(1, lambda w=w: self.backend.set_minimized(w, True)) for w in mine]
        for size, ok in self._each(jobs, lambda job: (job[0], self._try(job[1]))):
            count += size if ok else 0
        return count

    def _each(self, items: list, action: Callable) -> list:
        """Runs in parallel, so one slow app does not hold up the others."""
        if len(items) < 2:
            return [action(i) for i in items]
        with ThreadPoolExecutor(min(8, len(items))) as pool:
            return list(pool.map(self._in_session(action), items))

    def _in_session(self, action: Callable) -> Callable:
        def wrapped(item):
            with self.backend.session():
                return action(item)
        return wrapped

    def _place(self, targets: list[tuple[Window, Rect, bool]]) -> list[tuple[str, str]]:
        by_app: dict[int, list] = {}
        for target in targets:
            by_app.setdefault(target[0].pid, []).append(target)
        failed = []
        for part in self._each(list(by_app.values()), self._place_app):
            failed += part
        return failed

    def _place_app(self, targets: list[tuple[Window, Rect, bool]]) -> list[tuple[str, str]]:
        errors: dict[str, str] = {}
        if targets[0][0].hidden:
            self._try(lambda: self.backend.set_app_hidden(targets[0][0].pid, False))
        for window, rect, maximized in targets:
            if "busy" in errors.values():  # the app does not answer: waiting for each window would take ages
                errors[window.token] = "busy"
                continue
            try:
                self.backend.move(window, rect, maximized)
                if window.minimized:  # moved first, so it comes back straight to its place
                    self.backend.set_minimized(window, False)
            except WindowError as error:
                errors[window.token] = error.reason
        deadline, tried_again = time.monotonic() + SETTLE, 0.0
        waiting = [t for t in targets if t[0].token not in errors and not t[2]]
        while waiting:
            waiting = [t for t in waiting if not self._arrived(t[0], t[1])]
            now = time.monotonic()
            if not waiting or now > deadline:
                break
            if now - tried_again > SETTLE / 4:  # an app that just woke up may have ignored the first request
                tried_again = now
                for window, rect, maximized in waiting:
                    self._try(lambda w=window, r=rect, m=maximized: self.backend.move(w, r, m))
            time.sleep(0.02)
        for window, rect, _ in waiting:
            got = self.backend.rect(window)
            if got is None:
                errors[window.token] = "gone"
            elif abs(got.x - rect.x) > 40 or abs(got.y - rect.y) > 40:
                errors[window.token] = "stuck"
            # right place, other size: the app has its own smallest or largest size, which is fine
        return [(w.app_name, errors[w.token]) for w, _, _ in targets if w.token in errors]

    def _arrived(self, window: Window, rect: Rect) -> bool:
        got = self.backend.rect(window)
        return got is not None and max(abs(got.x - rect.x), abs(got.y - rect.y)) <= POSITION and \
            max(abs(got.w - rect.w), abs(got.h - rect.h)) <= SIZE

    def _stack(self, front_to_back: list[Window], active: Window) -> None:
        order = [active] + [w for w in front_to_back if w.token != active.token]
        self._try(lambda: self.backend.stack(order))
