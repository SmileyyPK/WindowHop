"""Settings: config.json next to workspaces.json.

Windows: %APPDATA%\\WindowHop        macOS: ~/Library/Application Support/WindowHop
WINDOWHOP_DATA_DIR points both files somewhere else (used by tests).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

DEFAULTS: Dict[str, Any] = {
    "language": "en",
    "hotkey": "ctrl+alt+d",
    "clear_others": True,       # minimize windows that are not in the workspace
    "remember": True,           # save moved windows when leaving a workspace
    "number_keys": False,       # Ctrl+Alt+1…9 switch directly
    "reduce_motion": False,
    "view": "map",              # or "list"
    "access_version": "",       # last version that had the macOS permission
}


def data_dir() -> Path:
    if os.environ.get("WINDOWHOP_DATA_DIR"):
        return Path(os.environ["WINDOWHOP_DATA_DIR"])
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "WindowHop"
    return Path.home() / "Library" / "Application Support" / "WindowHop"


class Config:
    def __init__(self, folder: Optional[Path] = None) -> None:
        self.folder = Path(folder) if folder else data_dir()
        self.path = self.folder / "config.json"
        self.values = dict(DEFAULTS)
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            self.values.update({k: v for k, v in saved.items() if k in DEFAULTS and type(v) is type(DEFAULTS[k])})
        except (OSError, ValueError, AttributeError):
            pass

    def get(self, key: str) -> Any:
        return self.values[key]

    def set(self, key: str, value: Any) -> None:
        self.values[key] = value
        self.folder.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.values, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, self.path)
