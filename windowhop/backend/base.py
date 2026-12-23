"""What WindowHop needs from the operating system."""

from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass
from typing import Any, Optional

from ..geometry import Display, Rect


class WindowError(Exception):
    """A window could not be changed. `reason`: gone, protected, busy, stuck or fullscreen."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass
class Window:
    handle: Any          # what the system uses to talk about the window
    token: str           # recognises this very window for as long as it is open
    pid: int
    app_id: str          # bundle id on macOS, lower-case exe name on Windows
    app_name: str
    app_path: str
    title: str
    rect: Rect           # when minimized: where it will come back
    minimized: bool = False
    hidden: bool = False      # macOS: the whole app is hidden (Cmd+H)
    maximized: bool = False   # Windows only
    fullscreen: bool = False
    z: int = 0                # 0 is the front window
    focused: bool = False


class Backend:
    hides_apps = False   # macOS can hide a whole app at once, without an animation per window

    def session(self):
        """Wraps work done in a background thread."""
        return nullcontext()

    def displays(self) -> list[Display]:
        raise NotImplementedError

    def windows(self) -> list[Window]:
        """Ordinary windows of other apps, front to back."""
        raise NotImplementedError

    def rect(self, window: Window) -> Optional[Rect]:
        raise NotImplementedError

    def move(self, window: Window, rect: Rect, maximized: bool = False) -> None:
        """Also works on a minimized window, which then stays minimized."""
        raise NotImplementedError

    def set_minimized(self, window: Window, minimized: bool) -> None:
        raise NotImplementedError

    def set_app_hidden(self, pid: int, hidden: bool) -> None:
        raise NotImplementedError

    def stack(self, front_to_back: list[Window]) -> None:
        """Brings the windows to the front in this order and gives the first one the keyboard."""
        raise NotImplementedError

    def has_access(self) -> bool:
        return True

    def request_access(self) -> None:
        pass
