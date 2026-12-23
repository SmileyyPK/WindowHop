"""`WindowHop --selftest`: does the (packaged) app have everything it needs? Opens no window and moves nothing."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path


def selftest() -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import certifi
    from PySide6.QtWidgets import QApplication

    from . import __version__, i18n, theme
    from .app import App
    from .backend import create
    from .config import Config

    qapp = QApplication.instance() or QApplication([])
    backend = create()
    displays = backend.displays()
    app = App(Config(Path(tempfile.mkdtemp(prefix="windowhop-selftest-"))), backend, shortcuts=False)
    app.switcher.load([], displays, "", False, "map")
    checks = {
        "displays": bool(displays) or bool(os.environ.get("CI")),
        "window list": not backend.has_access() or isinstance(backend.windows(), list),
        "fonts": theme.load_fonts(),
        "icon": not app.tray.icon().isNull(),
        "both languages": set(i18n.EN) == set(i18n.PL),
        "update certificates": Path(certifi.where()).is_file(),
    }
    for name, ok in checks.items():
        print(("OK    " if ok else "ERROR ") + name)
    print("WindowHop", __version__)
    qapp.processEvents()
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(selftest())
