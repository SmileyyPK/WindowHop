"""Picks the window backend for this system."""

from __future__ import annotations

import sys

from .base import Backend, Window, WindowError

__all__ = ["Backend", "Window", "WindowError", "create"]


def create() -> Backend:
    if sys.platform == "darwin":
        from .macos import MacBackend
        return MacBackend()
    if sys.platform == "win32":
        from .windows import WindowsBackend
        return WindowsBackend()
    raise RuntimeError("WindowHop works on Windows and macOS")
