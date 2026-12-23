"""Small differences between Windows and macOS that concern WindowHop's own windows."""

from __future__ import annotations

import subprocess
import sys

IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform == "win32"
BUNDLE_ID = "pl.smileyy.windowhop"


def _native() -> bool:
    """False in tests that run without real windows, where window ids mean nothing to the system."""
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.platformName() in ("cocoa", "windows")


def prepare_app() -> None:
    if IS_MAC:  # no Dock icon, dark title bars
        import AppKit
        app = AppKit.NSApplication.sharedApplication()
        app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)
        app.setAppearance_(AppKit.NSAppearance.appearanceNamed_(AppKit.NSAppearanceNameDarkAqua))


def dark_title_bar(widget) -> None:
    if IS_WIN and _native():
        import ctypes
        on = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(widget.winId())), 20, ctypes.byref(on), 4)


def show_on_active_space(widget) -> None:
    """macOS: open on the desktop the user is looking at, also next to a full-screen app."""
    if IS_MAC and _native():
        import objc
        window = objc.objc_object(c_void_p=int(widget.winId())).window()
        if window is not None:
            window.setCollectionBehavior_((1 << 1) | (1 << 8))  # MoveToActiveSpace, FullScreenAuxiliary


def bring_to_front(widget) -> None:
    widget.raise_()
    widget.activateWindow()
    if not _native():
        return
    if IS_MAC:
        import AppKit
        AppKit.NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
    elif IS_WIN:
        import ctypes
        ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(int(widget.winId())))


def reduce_motion() -> bool:
    """Did the user turn animations off for the whole system?"""
    try:
        if IS_MAC:
            import AppKit
            return bool(AppKit.NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion())
        if IS_WIN:
            import ctypes
            on = ctypes.c_int(1)
            ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)  # SPI_GETCLIENTAREAANIMATION
            return not on.value
    except Exception:
        pass
    return False


def forget_old_access() -> None:
    """macOS ties the permission to one exact build. After an update the old entry looks switched on but does nothing,
    so WindowHop removes its own entry and the system can ask again."""
    if IS_MAC and getattr(sys, "frozen", False):
        subprocess.run(["tccutil", "reset", "Accessibility", BUNDLE_ID], capture_output=True, timeout=10)


def open_access_settings() -> None:
    if IS_MAC:
        subprocess.Popen(["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"])
