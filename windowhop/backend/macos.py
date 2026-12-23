"""macOS: other apps' windows through the public Accessibility API (needs the user's permission).

Only windows on the current desktop (Space) are visible to this API; macOS has no public way to reach the others.
Window titles come from Accessibility too, so Screen Recording permission is not needed.
"""

from __future__ import annotations

import os
import threading
import uuid
from typing import Any, Optional

import AppKit
import ApplicationServices as AS
import objc
import Quartz

from ..geometry import Display, Rect
from .base import Backend, Window, WindowError

TIMEOUT = 1.5  # seconds an app gets to answer: longer than its minimize animations, but a frozen app cannot stop us
ATTRIBUTES = ("AXSubrole", "AXTitle", "AXPosition", "AXSize", "AXMinimized", "AXFullScreen")
CANNOT_COMPLETE, INVALID_ELEMENT = -25204, -25202


def _get(element: Any, name: str) -> Any:
    error, value = AS.AXUIElementCopyAttributeValue(element, name, None)
    return value if error == 0 else None


def _set(element: Any, name: str, value: Any) -> None:
    error = AS.AXUIElementSetAttributeValue(element, name, value)
    if error:
        raise WindowError({INVALID_ELEMENT: "gone", CANNOT_COMPLETE: "busy"}.get(error, "protected"))


def _rect(position: Any, size: Any) -> Optional[Rect]:
    if position is None or size is None:
        return None
    try:
        ok1, p = AS.AXValueGetValue(position, AS.kAXValueCGPointType, None)
        ok2, s = AS.AXValueGetValue(size, AS.kAXValueCGSizeType, None)
    except (TypeError, ValueError):
        return None
    return Rect(round(p.x), round(p.y), round(s.width), round(s.height)) if ok1 and ok2 else None


class MacBackend(Backend):
    hides_apps = True

    def __init__(self) -> None:
        self._run = uuid.uuid4().hex[:8]
        self._tokens: dict[Any, str] = {}  # AXUIElement compares by window, so it works as a key
        self._lock = threading.Lock()
        self._next = 0

    def session(self):
        return objc.autorelease_pool()

    # ---------- access ----------

    def has_access(self) -> bool:
        return bool(AS.AXIsProcessTrusted())

    def request_access(self) -> None:
        AS.AXIsProcessTrustedWithOptions({AS.kAXTrustedCheckOptionPrompt: True})

    # ---------- reading ----------

    def displays(self) -> list[Display]:
        screens = list(AppKit.NSScreen.screens())
        if not screens:
            return []
        flip = screens[0].frame().size.height  # Cocoa counts from the bottom, Accessibility from the top
        found, used = [], set()
        for index, screen in enumerate(screens):
            number = int(screen.deviceDescription()["NSScreenNumber"])
            key = "mac-%x-%x-%x" % (Quartz.CGDisplayVendorNumber(number), Quartz.CGDisplayModelNumber(number),
                                    Quartz.CGDisplaySerialNumber(number))
            while key in used:  # two identical monitors without serial numbers
                key += "+"
            used.add(key)
            frame, work = (Rect(round(r.origin.x), round(flip - r.origin.y - r.size.height),
                                round(r.size.width), round(r.size.height))
                           for r in (screen.frame(), screen.visibleFrame()))
            found.append(Display(key, str(screen.localizedName()), frame, work, index == 0))
        return found

    def _app(self, pid: int) -> Any:
        element = AS.AXUIElementCreateApplication(pid)
        AS.AXUIElementSetMessagingTimeout(element, TIMEOUT)
        return element

    def _token(self, element: Any) -> str:
        with self._lock:
            if element not in self._tokens:
                self._next += 1
                self._tokens[element] = f"{self._run}-{self._next}"
            return self._tokens[element]

    def windows(self) -> list[Window]:
        if not self.has_access():
            raise WindowError("protected")
        info = Quartz.CGWindowListCopyWindowInfo(
            Quartz.kCGWindowListOptionAll | Quartz.kCGWindowListExcludeDesktopElements, 0) or []
        pids: list[int] = []
        on_screen: list[tuple[int, Rect]] = []  # front to back
        for item in info:
            if item.get("kCGWindowLayer", 0) != 0:
                continue
            pid = int(item["kCGWindowOwnerPID"])
            if pid not in pids and pid != os.getpid():
                pids.append(pid)
            if item.get("kCGWindowIsOnscreen"):
                b = item["kCGWindowBounds"]
                on_screen.append((pid, Rect(round(b["X"]), round(b["Y"]), round(b["Width"]), round(b["Height"]))))
        front = _get(AS.AXUIElementCreateSystemWide(), "AXFocusedApplication")
        front_pid = AS.AXUIElementGetPid(front, None)[1] if front is not None else on_screen[0][0] if on_screen else 0
        found: list[Window] = []
        for pid in pids:
            app = AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
            if app is None or app.activationPolicy() != AppKit.NSApplicationActivationPolicyRegular:
                continue
            found += self._app_windows(pid, app, pid == front_pid)
        order = {}
        for z, (pid, rect) in enumerate(on_screen):
            order.setdefault((pid, rect), z)
        for i, window in enumerate(found):
            window.z = order.get((window.pid, window.rect), len(on_screen) + i)
        found.sort(key=lambda w: w.z)
        for z, window in enumerate(found):
            window.z = z
        return found

    def _app_windows(self, pid: int, app: Any, front: bool) -> list[Window]:
        element = self._app(pid)
        focused = (_get(element, "AXFocusedWindow") or _get(element, "AXMainWindow")) if front else None
        app_hidden = bool(app.isHidden())
        path = app.bundleURL() or app.executableURL()
        result = []
        for item in _get(element, "AXWindows") or []:
            AS.AXUIElementSetMessagingTimeout(item, TIMEOUT)
            error, values = AS.AXUIElementCopyMultipleAttributeValues(item, ATTRIBUTES, 0, None)
            if error or values is None:
                continue
            subrole, title, position, size, minimized, fullscreen = values
            rect = _rect(position, size)
            minimized = minimized is True or minimized == 1
            # macOS calls minimized and hidden windows dialogs; a real dialog has no minimize button.
            if rect is None or not (subrole == "AXStandardWindow" or (
                    (minimized or app_hidden) and _get(item, "AXMinimizeButton") is not None)):
                continue
            result.append(Window(
                handle=item, token=self._token(item), pid=pid,
                app_id=str(app.bundleIdentifier() or app.localizedName() or pid), app_name=str(app.localizedName()),
                app_path=str(path.path()) if path else "", title=title if isinstance(title, str) else "",
                rect=rect, minimized=minimized, hidden=app_hidden,
                fullscreen=fullscreen is True or fullscreen == 1, focused=focused is not None and focused == item))
        return result

    def rect(self, window: Window) -> Optional[Rect]:
        return _rect(_get(window.handle, "AXPosition"), _get(window.handle, "AXSize"))

    # ---------- changing ----------

    def move(self, window: Window, rect: Rect, maximized: bool = False) -> None:
        app = self._app(window.pid)
        # Chrome and Electron apps animate every step while this is on, and end up in the wrong place.
        enhanced = _get(app, "AXEnhancedUserInterface")
        if enhanced:
            AS.AXUIElementSetAttributeValue(app, "AXEnhancedUserInterface", False)
        try:
            size = AS.AXValueCreate(AS.kAXValueCGSizeType, AppKit.NSMakeSize(rect.w, rect.h))
            position = AS.AXValueCreate(AS.kAXValueCGPointType, AppKit.NSMakePoint(rect.x, rect.y))
            # Size first, so it fits when it gets there; again after, because the old screen may have limited it.
            AS.AXUIElementSetAttributeValue(window.handle, "AXSize", size)
            _set(window.handle, "AXPosition", position)
            AS.AXUIElementSetAttributeValue(window.handle, "AXSize", size)
        finally:
            if enhanced:
                AS.AXUIElementSetAttributeValue(app, "AXEnhancedUserInterface", True)

    def set_minimized(self, window: Window, minimized: bool) -> None:
        _set(window.handle, "AXMinimized", minimized)

    def set_app_hidden(self, pid: int, hidden: bool) -> None:
        _set(self._app(pid), "AXHidden", hidden)

    def stack(self, front_to_back: list[Window]) -> None:
        for window in reversed(front_to_back):
            AS.AXUIElementPerformAction(window.handle, "AXRaise")
        first = front_to_back[0]
        AS.AXUIElementSetAttributeValue(first.handle, "AXMain", True)
        _set(self._app(first.pid), "AXFrontmost", True)
