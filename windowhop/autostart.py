"""Start at login.

macOS: a user agent in ~/Library/LaunchAgents (no administrator rights).
Windows: a value in the current user's Run registry key (packaged .exe only).
"""

from __future__ import annotations

import plistlib
import subprocess
import sys
from pathlib import Path

LABEL = "pl.smileyy.windowhop"
MODULE = "windowhop"
RUN_VALUE = "WindowHop"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
ARGS: list[str] = ["--background"]  # only the tray icon


def _frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def available() -> bool:
    """On Windows only the .exe can be registered."""
    if sys.platform == "darwin":
        return True
    return sys.platform == "win32" and _frozen()


def command() -> list[str]:
    if sys.platform == "darwin" and _frozen():
        app = Path(sys.executable).resolve().parents[2]  # WindowHop.app/Contents/MacOS/WindowHop
        return ["/usr/bin/open", "-a", str(app), *(["--args", *ARGS] if ARGS else [])]
    if _frozen():
        return [sys.executable, *ARGS]
    return [sys.executable, "-m", MODULE, *ARGS]


# ---------- macOS ----------

def agent_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def agent_plist() -> bytes:
    plist = {"Label": LABEL, "ProgramArguments": command(), "RunAtLoad": True, "ProcessType": "Interactive"}
    if not _frozen():
        plist["WorkingDirectory"] = str(Path(__file__).resolve().parents[1])
    return plistlib.dumps(plist)


# ---------- Windows ----------

def _read_run() -> str:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return str(winreg.QueryValueEx(key, RUN_VALUE)[0] or "")
    except OSError:
        return ""


def _write_run(value: str) -> None:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if value:
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, value)
        else:
            try:
                winreg.DeleteValue(key, RUN_VALUE)
            except FileNotFoundError:
                pass


# ---------- both ----------

def is_enabled() -> bool:
    if sys.platform == "darwin":
        return agent_path().exists()
    if sys.platform == "win32":
        return bool(_read_run())
    return False


def set_enabled(enabled: bool) -> None:
    """Raises OSError when the system refuses."""
    if sys.platform == "darwin":
        path = agent_path()
        if enabled:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(agent_plist())
        elif path.exists():
            path.unlink()
    elif sys.platform == "win32":
        _write_run(subprocess.list2cmdline(command()) if enabled else "")


def refresh() -> None:
    """Corrects the saved path after the app was moved, e.g. from Downloads to Applications.

    Writes only when something changed: macOS shows a notification for every new agent.
    """
    if not available() or not is_enabled():
        return
    try:
        if sys.platform == "darwin":
            if agent_path().read_bytes() != agent_plist():
                set_enabled(True)
        elif _read_run() != subprocess.list2cmdline(command()):
            set_enabled(True)
    except OSError:
        pass
