"""Global keyboard shortcuts, without extra permissions or packages.

macOS uses Carbon's RegisterEventHotKey (needs the main thread, no Input Monitoring permission),
Windows uses RegisterHotKey in its own thread with a message loop.
"""

from __future__ import annotations

import sys
import threading
from typing import Callable, Optional

MODIFIERS = ("ctrl", "alt", "shift", "cmd")
MAC_KEYS = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9, "b": 11, "q": 12, "w": 13,
    "e": 14, "r": 15, "y": 16, "t": 17, "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "9": 25, "7": 26,
    "8": 28, "0": 29, "o": 31, "u": 32, "i": 34, "p": 35, "l": 37, "j": 38, "k": 40, "n": 45, "m": 46, "tab": 48,
    "space": 49, "`": 50, "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100,
    "f9": 101, "f10": 109, "f11": 103, "f12": 111, "left": 123, "right": 124, "down": 125, "up": 126,
}
WIN_KEYS = {**{c: ord(c.upper()) for c in "abcdefghijklmnopqrstuvwxyz0123456789"},
            **{f"f{i}": 0x6F + i for i in range(1, 13)},
            "tab": 0x09, "space": 0x20, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "`": 0xC0}
KEYS = MAC_KEYS if sys.platform == "darwin" else WIN_KEYS
MAC_SYMBOLS = {"ctrl": "⌃", "alt": "⌥", "shift": "⇧", "cmd": "⌘"}
NAMES = {"space": "Space", "tab": "Tab", "left": "←", "right": "→", "up": "↑", "down": "↓"}


def parse(text: str) -> tuple[list[str], str]:
    """'ctrl+alt+w' -> (['ctrl', 'alt'], 'w'). Raises ValueError when it cannot be a shortcut."""
    parts = [p.strip().lower() for p in text.split("+")]
    mods, key = parts[:-1], parts[-1]
    if key not in KEYS or not mods or any(m not in MODIFIERS for m in mods) or mods == ["shift"]:
        raise ValueError(text)
    return [m for m in MODIFIERS if m in mods], key


def pretty(text: str, mac: Optional[bool] = None) -> str:
    try:
        mods, key = parse(text)
    except ValueError:
        return text
    name = NAMES.get(key, key.upper())
    if sys.platform == "darwin" if mac is None else mac:
        return " ".join([MAC_SYMBOLS[m] for m in mods] + [name])
    return "+".join([{"cmd": "Win"}.get(m, m.title()) for m in mods] + [name])


def blocks_letter(text: str, windows: Optional[bool] = None) -> bool:
    """On Windows the right Alt key is Ctrl+Alt, so some shortcuts would make Polish letters impossible to type."""
    mods, key = parse(text)
    return (sys.platform == "win32" if windows is None else windows) and "ctrl" in mods and "alt" in mods and \
        "cmd" not in mods and key in "acelnosxz"


def key_name(native: int) -> Optional[str]:
    """Key name for the code Qt reports as nativeVirtualKey."""
    return next((name for name, code in KEYS.items() if code == native), None)


class Hotkeys:
    """set({'main': 'ctrl+alt+w', ...}) replaces all shortcuts and returns the ids that could not be registered."""

    def __init__(self, callback: Callable[[str], None]) -> None:
        self.callback = callback   # may be called from another thread
        self._system = _Mac(callback) if sys.platform == "darwin" else _Windows(callback)

    def set(self, wanted: dict[str, str]) -> list[str]:
        good, bad = {}, []
        for name, text in wanted.items():
            try:
                good[name] = parse(text)
            except ValueError:
                bad.append(name)
        return bad + self._system.set(good)

    def stop(self) -> None:
        self._system.set({})


def _fourcc(code: str) -> int:
    return int.from_bytes(code.encode("ascii"), "big")


class _Mac:
    BITS = {"cmd": 1 << 8, "shift": 1 << 9, "alt": 1 << 11, "ctrl": 1 << 12}

    def __init__(self, callback: Callable[[str], None]) -> None:
        import ctypes
        from ctypes import POINTER, Structure, byref, c_int32, c_uint32, c_ulong, c_void_p, sizeof

        class EventType(Structure):
            _fields_ = [("kind", c_uint32), ("event", c_uint32)]

        class HotKeyID(Structure):
            _fields_ = [("signature", c_uint32), ("id", c_uint32)]

        self._ref, self._id, self._byref = c_void_p, HotKeyID, byref
        carbon = self._carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
        handler = ctypes.CFUNCTYPE(c_int32, c_void_p, c_void_p, c_void_p)
        carbon.GetApplicationEventTarget.restype = c_void_p
        carbon.InstallEventHandler.argtypes = [c_void_p, handler, c_ulong, POINTER(EventType), c_void_p, c_void_p]
        carbon.RegisterEventHotKey.argtypes = [c_uint32, c_uint32, HotKeyID, c_void_p, c_uint32, POINTER(c_void_p)]
        carbon.UnregisterEventHotKey.argtypes = [c_void_p]
        carbon.GetEventParameter.argtypes = [c_void_p, c_uint32, c_uint32, c_void_p, c_ulong, c_void_p, c_void_p]
        self._names: list[str] = []
        self._active: list = []

        def pressed(_next, event, _data):
            which = HotKeyID()
            carbon.GetEventParameter(event, _fourcc("----"), _fourcc("hkid"), None, sizeof(which), None, byref(which))
            if 0 < which.id <= len(self._names):
                callback(self._names[which.id - 1])
            return 0

        self._handler = handler(pressed)  # must stay referenced
        self._types = EventType(_fourcc("keyb"), 5)
        self._target = carbon.GetApplicationEventTarget()
        carbon.InstallEventHandler(self._target, self._handler, 1, byref(self._types), None, None)

    def set(self, wanted: dict) -> list[str]:
        for ref in self._active:
            self._carbon.UnregisterEventHotKey(ref)
        self._active, self._names, bad = [], [], []
        for name, (mods, key) in wanted.items():
            self._names.append(name)
            ref = self._ref()
            bits = sum(self.BITS[m] for m in mods)
            if self._carbon.RegisterEventHotKey(MAC_KEYS[key], bits, self._id(_fourcc("WHop"), len(self._names)),
                                                self._target, 0, self._byref(ref)):
                bad.append(name)
            else:
                self._active.append(ref)
        return bad


class _Windows:
    BITS = {"alt": 1, "ctrl": 2, "shift": 4, "cmd": 8}

    def __init__(self, callback: Callable[[str], None]) -> None:
        import ctypes
        self.callback = callback
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._kernel32 = ctypes.WinDLL("kernel32")
        self._thread: Optional[threading.Thread] = None
        self._thread_id = 0

    def set(self, wanted: dict) -> list[str]:
        if self._thread:
            self._user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)  # WM_QUIT
            self._thread.join(2)
            self._thread = None
        if not wanted:
            return []
        ready, bad = threading.Event(), []
        self._thread = threading.Thread(target=self._loop, args=(wanted, ready, bad), name="hotkeys", daemon=True)
        self._thread.start()
        ready.wait(3)
        return bad

    def _loop(self, wanted: dict, ready: threading.Event, bad: list) -> None:
        import ctypes
        from ctypes import wintypes
        user32, names, active = self._user32, list(wanted), []
        self._thread_id = self._kernel32.GetCurrentThreadId()
        message = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)  # creates the queue PostThreadMessage needs
        for number, name in enumerate(names, 1):
            mods, key = wanted[name]
            if user32.RegisterHotKey(None, number, sum(self.BITS[m] for m in mods) | 0x4000, WIN_KEYS[key]):
                active.append(number)
            else:
                bad.append(name)
        ready.set()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == 0x0312 and 0 < message.wParam <= len(names):  # WM_HOTKEY
                self.callback(names[message.wParam - 1])
        for number in active:
            user32.UnregisterHotKey(None, number)
