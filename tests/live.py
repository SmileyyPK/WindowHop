"""Real windows, real system: 20 switches between two workspaces of test windows opened by this script.

    python tests/live.py            (on macOS the terminal needs the Accessibility permission)

Touches only its own windows. Exit code 0 when at least 19 of 20 switches are exact and none takes over 2 seconds.
"""
import random
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from windowhop.backend import create  # noqa: E402
from windowhop.engine import Engine  # noqa: E402
from windowhop.geometry import Rect, setup_key  # noqa: E402
from windowhop.model import Workspace  # noqa: E402

APP = """
import sys
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel
app, name, windows = QApplication([]), sys.argv[1], []
for i in range(int(sys.argv[2])):
    w = QLabel(f"{name} {i + 1}"); w.setAlignment(Qt.AlignCenter); w.setWindowTitle(f"{name} document {i + 1}")
    w.setGeometry(60 + 40 * i, 70 + 30 * i, 300, 200); w.setMinimumSize(120, 90); w.show(); windows.append(w)
print("ready", flush=True); app.exec()
"""


def start(name: str, count: int) -> subprocess.Popen:
    process = subprocess.Popen([sys.executable, "-c", APP, name, str(count)], stdout=subprocess.PIPE, text=True)
    process.stdout.readline()
    return process


def main() -> int:
    backend = create()
    if not backend.has_access():
        print("no permission to control windows: skipped")
        return 0
    apps = {name: start(name, count) for name, count in (("Editor", 4), ("Browser", 5), ("Terminal", 3))}
    try:
        time.sleep(2)
        pids = {p.pid for p in apps.values()}
        if sys.platform == "win32":  # a venv's python.exe starts the real one as its child
            mine = [w for w in backend.windows() if " document " in w.title]
            pids = {w.pid for w in mine}
        engine, displays = Engine(backend, only=lambda w: w.pid in pids), backend.displays()
        windows = sorted(engine.windows(), key=lambda w: w.title)
        print("displays:", displays)
        assert len(windows) == 12, [w.title for w in windows]
        random.seed(4)
        groups, area = (windows[::2], windows[1::2]), displays[0].work
        step_x, step_y = area.w // 3, area.h // 2
        for group in groups:
            for i, w in enumerate(group):
                backend.move(w, Rect(area.x + (i % 3) * step_x + random.randint(0, 9),
                                     area.y + (i // 3) * step_y + random.randint(0, 9),
                                     step_x - random.randint(20, 60), step_y - random.randint(20, 60)))
        time.sleep(1)
        now = {w.token: w for w in engine.windows()}
        spaces = [Workspace.capture(name, [now[w.token] for w in group], displays)
                  for name, group in zip(("Code", "Video"), groups)]
        good, times, key = 0, [], setup_key(displays)
        for i in range(20):
            space = spaces[i % 2]
            report = engine.switch(space, displays)
            times.append(report.seconds)
            time.sleep(0.4)
            live, places = {w.token: w for w in engine.windows()}, space.layouts[key].rects()
            mine = {s.token: s.id for s in space.slots}
            problems = [f"{live[t].title}: {live[t].rect} instead of {places[i]}" for t, i in mine.items()
                        if not live[t].rect.close_to(places[i]) or live[t].minimized or live[t].hidden]
            problems += [f"{w.title} still visible" for t, w in live.items()
                         if t not in mine and not (w.minimized or w.hidden)]
            active = next(s.token for s in space.slots if s.id == space.active)
            if not live[active].focused:
                problems.append("keyboard is in another window")
            if len(live) != 12 or not report.clean:
                problems.append(f"{len(live)} windows, {report}")
            good += not problems
            for problem in problems:
                print(f"switch {i + 1}: {problem}")
        print(f"{good}/20 exact, slowest {max(times):.2f} s, average {sum(times) / 20:.2f} s")

        def state():
            return {w.token: (w.rect, w.minimized, w.hidden, w.maximized) for w in engine.windows()}
        before = state()
        engine.switch(spaces[0], displays)
        time.sleep(1)
        engine.undo()
        time.sleep(1)
        undone = state() == before
        print("undo exact:", undone)

        maximized = True
        if sys.platform == "win32":
            import ctypes
            hwnd = next(w.handle for w in engine.windows() if w.token == spaces[0].slots[0].token)
            engine.switch(spaces[0], displays)
            time.sleep(1)
            ctypes.windll.user32.ShowWindow(ctypes.c_void_p(hwnd), 3)
            time.sleep(1)
            spaces[0].update_places({s.id: w for s in spaces[0].slots for w in engine.windows() if w.token == s.token},
                                    displays)
            engine.switch(spaces[1], displays)
            time.sleep(1)
            engine.switch(spaces[0], displays)
            time.sleep(1)
            maximized = [w.maximized and not w.minimized for w in engine.windows() if w.handle == hwnd] == [True]
            print("maximized window comes back maximized:", maximized)
        return 0 if good >= 19 and max(times) <= 2 and undone and maximized else 1
    finally:
        for process in apps.values():
            process.terminate()


if __name__ == "__main__":
    sys.exit(main())
