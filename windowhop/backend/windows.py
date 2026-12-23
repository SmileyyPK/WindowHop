"""Windows: other apps' windows through plain WinAPI (ctypes, no extra packages).

Rectangles are the ones from GetWindowRect, including the invisible resize border, both when saving and when moving,
so nothing has to be converted. Windows of programs running as administrator can be seen but not moved.
"""

from __future__ import annotations

import ctypes
import os
import threading
from ctypes import POINTER, Structure, byref, c_int, c_long, c_uint, c_void_p, c_wchar, sizeof, wintypes
from typing import Optional

from ..geometry import Display, Rect
from .base import Backend, Window, WindowError

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")
version = ctypes.WinDLL("version")

HWND = wintypes.HWND
ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, HWND, wintypes.LPARAM)
MONITOR_ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, c_void_p, c_void_p, POINTER(wintypes.RECT), wintypes.LPARAM)

GWL_STYLE, GWL_EXSTYLE, GW_OWNER = -16, -20, 4
WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, WS_EX_NOACTIVATE = 0x80, 0x40000, 0x08000000
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE, SWP_NOOWNERZORDER, SWP_ASYNC = 1, 2, 4, 0x10, 0x200, 0x4000
SW_SHOWMAXIMIZED, SW_SHOWNOACTIVATE, SW_SHOWMINNOACTIVE, SW_RESTORE = 3, 4, 7, 9
WPF_RESTORETOMAXIMIZED, WPF_ASYNC = 2, 4
DWMWA_CLOAKED = 14
SHELL = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow"}


class WINDOWPLACEMENT(Structure):
    _fields_ = [("length", c_uint), ("flags", c_uint), ("showCmd", c_uint), ("ptMin", wintypes.POINT),
                ("ptMax", wintypes.POINT), ("normal", wintypes.RECT)]


class MONITORINFOEX(Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", c_wchar * 32)]


class DISPLAY_DEVICE(Structure):
    _fields_ = [("cb", wintypes.DWORD), ("DeviceName", c_wchar * 32), ("DeviceString", c_wchar * 128),
                ("StateFlags", wintypes.DWORD), ("DeviceID", c_wchar * 128), ("DeviceKey", c_wchar * 128)]


def _signatures() -> None:
    windows_only = {
        "IsWindow": [HWND], "IsWindowVisible": [HWND], "IsIconic": [HWND], "IsZoomed": [HWND],
        "IsHungAppWindow": [HWND], "GetWindowTextLengthW": [HWND], "SetForegroundWindow": [HWND],
        "BringWindowToTop": [HWND], "GetWindowRect": [HWND, POINTER(wintypes.RECT)],
        "GetWindowTextW": [HWND, wintypes.LPWSTR, c_int], "GetClassNameW": [HWND, wintypes.LPWSTR, c_int],
        "GetWindowPlacement": [HWND, POINTER(WINDOWPLACEMENT)], "SetWindowPlacement": [HWND, POINTER(WINDOWPLACEMENT)],
        "ShowWindowAsync": [HWND, c_int], "SetWindowPos": [HWND, HWND, c_int, c_int, c_int, c_int, c_uint],
        "EnumWindows": [ENUM, wintypes.LPARAM], "EnumChildWindows": [HWND, ENUM, wintypes.LPARAM],
        "EnumDisplayMonitors": [c_void_p, c_void_p, MONITOR_ENUM, wintypes.LPARAM],
        "GetMonitorInfoW": [c_void_p, POINTER(MONITORINFOEX)],
        "EnumDisplayDevicesW": [wintypes.LPCWSTR, wintypes.DWORD, POINTER(DISPLAY_DEVICE), wintypes.DWORD],
        "AttachThreadInput": [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL],
    }
    for name, arguments in windows_only.items():
        function = getattr(user32, name)
        function.argtypes, function.restype = arguments, wintypes.BOOL
    user32.GetWindow.argtypes, user32.GetWindow.restype = [HWND, c_uint], HWND
    user32.GetForegroundWindow.restype = HWND
    user32.GetWindowLongW.argtypes, user32.GetWindowLongW.restype = [HWND, c_int], c_long
    user32.GetWindowThreadProcessId.argtypes = [HWND, POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.MonitorFromRect.argtypes, user32.MonitorFromRect.restype = [POINTER(wintypes.RECT), wintypes.DWORD], c_void_p
    dwmapi.DwmGetWindowAttribute.argtypes = [HWND, wintypes.DWORD, c_void_p, wintypes.DWORD]
    kernel32.OpenProcess.argtypes, kernel32.OpenProcess.restype = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], c_void_p
    kernel32.CloseHandle.argtypes = [c_void_p]
    kernel32.QueryFullProcessImageNameW.argtypes = [c_void_p, wintypes.DWORD, wintypes.LPWSTR, POINTER(wintypes.DWORD)]
    kernel32.GetProcessTimes.argtypes = [c_void_p] + [POINTER(wintypes.FILETIME)] * 4
    version.GetFileVersionInfoSizeW.argtypes = [wintypes.LPCWSTR, c_void_p]
    version.GetFileVersionInfoW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, c_void_p]
    version.VerQueryValueW.argtypes = [c_void_p, wintypes.LPCWSTR, POINTER(c_void_p), POINTER(c_uint)]


_signatures()


def _to_rect(r: wintypes.RECT) -> Rect:
    return Rect(r.left, r.top, r.right - r.left, r.bottom - r.top)


def _fail() -> WindowError:
    return WindowError({5: "protected", 1400: "gone"}.get(ctypes.get_last_error(), "stuck"))


def _class(hwnd) -> str:
    text = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, text, 256)
    return text.value


def _title(hwnd) -> str:
    text = ctypes.create_unicode_buffer(user32.GetWindowTextLengthW(hwnd) + 1)
    user32.GetWindowTextW(hwnd, text, len(text))
    return text.value


def _pid(hwnd) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, byref(pid))
    return pid.value


def _process(pid: int) -> tuple[str, int]:
    """Path of the program and its start time (a process id alone may be reused)."""
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return "", 0
    try:
        path, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        kernel32.QueryFullProcessImageNameW(handle, 0, path, byref(size))
        times = [wintypes.FILETIME() for _ in range(4)]
        kernel32.GetProcessTimes(handle, *map(byref, times))
        return path.value, (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
    finally:
        kernel32.CloseHandle(handle)


def _description(path: str) -> str:
    """The program's name as shown in Task Manager, e.g. 'Google Chrome' for chrome.exe."""
    fallback = os.path.splitext(os.path.basename(path))[0]
    size = version.GetFileVersionInfoSizeW(path, None)
    data = ctypes.create_string_buffer(size or 1)
    if not size or not version.GetFileVersionInfoW(path, 0, size, data):
        return fallback
    pointer, length = c_void_p(), c_uint()
    if not version.VerQueryValueW(data, "\\VarFileInfo\\Translation", byref(pointer), byref(length)) or length.value < 4:
        return fallback
    language, codepage = ctypes.cast(pointer, POINTER(wintypes.WORD))[0:2]
    key = f"\\StringFileInfo\\{language:04x}{codepage:04x}\\FileDescription"
    if not version.VerQueryValueW(data, key, byref(pointer), byref(length)) or not length.value:
        return fallback
    return ctypes.wstring_at(pointer).strip() or fallback


class WindowsBackend(Backend):
    def __init__(self) -> None:
        try:  # real pixels on every monitor; Qt has usually set this already
            user32.SetProcessDpiAwarenessContext(c_void_p(-4))
        except AttributeError:
            pass
        self._names: dict[str, str] = {}
        self._lock = threading.Lock()

    # ---------- reading ----------

    def displays(self) -> list[Display]:
        found: list[Display] = []

        def add(monitor, _dc, _rect, _data):
            info = MONITORINFOEX(cbSize=sizeof(MONITORINFOEX))
            if user32.GetMonitorInfoW(monitor, byref(info)):
                device = DISPLAY_DEVICE(cb=sizeof(DISPLAY_DEVICE))
                user32.EnumDisplayDevicesW(info.szDevice, 0, byref(device), 1)
                found.append(Display("win-" + (device.DeviceID or info.szDevice), info.szDevice.strip("\\.").title(),
                                     _to_rect(info.rcMonitor), _to_rect(info.rcWork), bool(info.dwFlags & 1)))
            return True

        user32.EnumDisplayMonitors(None, None, MONITOR_ENUM(add), 0)
        return sorted(found, key=lambda d: not d.primary)

    def windows(self) -> list[Window]:
        handles: list[int] = []
        user32.EnumWindows(ENUM(lambda hwnd, _: handles.append(hwnd) or True), 0)  # front to back
        front, found = user32.GetForegroundWindow(), []
        for hwnd in handles:
            window = self._window(hwnd)
            if window:
                window.z, window.focused = len(found), hwnd == front
                found.append(window)
        return found

    def _window(self, hwnd: int) -> Optional[Window]:
        if not user32.IsWindowVisible(hwnd) or not user32.GetWindowTextLengthW(hwnd):
            return None
        extended = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if extended & (WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE) or \
                (user32.GetWindow(hwnd, GW_OWNER) and not extended & WS_EX_APPWINDOW):
            return None
        cloaked = wintypes.DWORD()  # sleeping Store apps and windows on another virtual desktop
        dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, byref(cloaked), sizeof(cloaked))
        kind = _class(hwnd)
        pid = _pid(hwnd)
        if cloaked.value or kind in SHELL or pid == os.getpid():
            return None
        path, started = _process(self._store_app(hwnd) or pid if kind == "ApplicationFrameWindow" else pid)
        rect = self._rect(hwnd)
        if rect is None:
            return None
        placement = self._placement(hwnd)
        minimized = bool(user32.IsIconic(hwnd))
        return Window(
            handle=hwnd, token=f"{hwnd:x}-{pid}-{started:x}", pid=pid,
            app_id=os.path.basename(path).lower() or f"pid-{pid}", app_name=self._name(path) or _title(hwnd),
            app_path=path, title=_title(hwnd), rect=rect, minimized=minimized,
            maximized=bool(placement.flags & WPF_RESTORETOMAXIMIZED) if minimized else bool(user32.IsZoomed(hwnd)))

    def _store_app(self, frame: int) -> int:
        """Store apps live inside a shared frame window; the app itself is a child from another process."""
        owner, found = _pid(frame), []
        user32.EnumChildWindows(frame, ENUM(lambda h, _: (_pid(h) != owner and found.append(_pid(h))) or True), 0)
        return found[0] if found else 0

    def _name(self, path: str) -> str:
        with self._lock:
            if path and path not in self._names:
                self._names[path] = _description(path)
            return self._names.get(path, "")

    def _placement(self, hwnd: int) -> WINDOWPLACEMENT:
        placement = WINDOWPLACEMENT(length=sizeof(WINDOWPLACEMENT))
        user32.GetWindowPlacement(hwnd, byref(placement))
        return placement

    def _workspace_offset(self, rect: wintypes.RECT) -> tuple[int, int]:
        """GetWindowPlacement counts from the work area: it differs when the taskbar is at the top or on the left."""
        info = MONITORINFOEX(cbSize=sizeof(MONITORINFOEX))
        user32.GetMonitorInfoW(user32.MonitorFromRect(byref(rect), 2), byref(info))
        return info.rcWork.left - info.rcMonitor.left, info.rcWork.top - info.rcMonitor.top

    def _rect(self, hwnd: int) -> Optional[Rect]:
        if user32.IsIconic(hwnd):
            normal = self._placement(hwnd).normal
            dx, dy = self._workspace_offset(normal)
            r = _to_rect(normal)
            return Rect(r.x + dx, r.y + dy, r.w, r.h)
        rect = wintypes.RECT()
        return _to_rect(rect) if user32.GetWindowRect(hwnd, byref(rect)) else None

    def rect(self, window: Window) -> Optional[Rect]:
        return self._rect(window.handle)

    # ---------- changing ----------

    def _check(self, hwnd: int) -> None:
        if not user32.IsWindow(hwnd):
            raise WindowError("gone")
        if user32.IsHungAppWindow(hwnd):
            raise WindowError("busy")

    def _place(self, hwnd: int, rect: Rect, show: int, flags: int) -> None:
        native = wintypes.RECT(rect.x, rect.y, rect.right, rect.bottom)
        dx, dy = self._workspace_offset(native)
        placement = self._placement(hwnd)
        placement.flags, placement.showCmd = flags | WPF_ASYNC, show
        placement.normal = wintypes.RECT(rect.x - dx, rect.y - dy, rect.right - dx, rect.bottom - dy)
        if not user32.SetWindowPlacement(hwnd, byref(placement)):
            raise _fail()

    def move(self, window: Window, rect: Rect, maximized: bool = False) -> None:
        hwnd = window.handle
        self._check(hwnd)
        if maximized:
            # The saved rectangle is the whole monitor; a smaller one inside is where "restore" will lead.
            rect = Rect(rect.x + rect.w // 6, rect.y + rect.h // 6, rect.w * 2 // 3, rect.h * 2 // 3)
        if user32.IsIconic(hwnd):
            self._place(hwnd, rect, SW_SHOWMINNOACTIVE, WPF_RESTORETOMAXIMIZED if maximized else 0)
            return
        if maximized:
            now = self._rect(hwnd)
            if user32.IsZoomed(hwnd) and now and now.overlap(rect) == rect.w * rect.h:
                return  # already maximized on that monitor
            self._place(hwnd, rect, SW_SHOWNOACTIVATE, 0)
            self._place(hwnd, rect, SW_SHOWMAXIMIZED, 0)
            return
        if user32.IsZoomed(hwnd):
            self._place(hwnd, rect, SW_SHOWNOACTIVATE, 0)
        if not user32.SetWindowPos(hwnd, None, rect.x, rect.y, rect.w, rect.h,
                                   SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOOWNERZORDER | SWP_ASYNC):
            raise _fail()

    def set_minimized(self, window: Window, minimized: bool) -> None:
        self._check(window.handle)
        maximized = self._placement(window.handle).flags & WPF_RESTORETOMAXIMIZED
        show = SW_SHOWMINNOACTIVE if minimized else SW_RESTORE if maximized else SW_SHOWNOACTIVATE
        ctypes.set_last_error(0)
        if not user32.ShowWindowAsync(window.handle, show) and ctypes.get_last_error():
            raise _fail()

    def stack(self, front_to_back: list[Window]) -> None:
        self._focus(front_to_back[0].handle)
        above = front_to_back[0].handle
        for window in front_to_back[1:]:
            if user32.SetWindowPos(window.handle, above, 0, 0, 0, 0,
                                   SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER | SWP_ASYNC):
                above = window.handle

    def _focus(self, hwnd: int) -> None:
        if user32.SetForegroundWindow(hwnd) and user32.GetForegroundWindow() == hwnd:
            return
        # Windows only lets the program in front pass the focus on; joining its input queue makes us that program.
        me, front = kernel32.GetCurrentThreadId(), user32.GetForegroundWindow()
        other = user32.GetWindowThreadProcessId(front, None) if front else 0
        joined = bool(other and other != me and user32.AttachThreadInput(me, other, True))
        try:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            if joined:
                user32.AttachThreadInput(me, other, False)
