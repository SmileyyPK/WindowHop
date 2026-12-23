"""A pretend desktop, so switching can be tested without touching real windows."""

from windowhop.backend.base import Backend, Window, WindowError
from windowhop.geometry import Display, Rect

LAPTOP = Display("laptop", "Laptop", Rect(0, 0, 1440, 900), Rect(0, 25, 1440, 800), True)
MONITOR = Display("monitor", "Monitor", Rect(1440, 0, 2560, 1440), Rect(1440, 0, 2560, 1400))


class FakeBackend(Backend):
    def __init__(self, windows=(), displays=(LAPTOP,), hides_apps=False):
        self.items, self.screens, self.hides_apps = list(windows), list(displays), hides_apps
        self.broken = {}      # token -> reason
        self.minimum = {}     # token -> (w, h)
        self.order = [w.token for w in self.items]

    def displays(self):
        return self.screens

    def windows(self):
        found = []
        for z, token in enumerate(self.order):
            w = self._get(token)
            found.append(Window(**{**vars(w), "z": z, "focused": z == 0}))
        return found

    def _get(self, token):
        for w in self.items:
            if w.token == token:
                return w
        raise WindowError("gone")

    def close(self, token):
        self.items = [w for w in self.items if w.token != token]
        self.order.remove(token)

    def open(self, window):
        self.items.append(window)
        self.order.insert(0, window.token)

    def rect(self, window):
        try:
            return self._get(window.token).rect
        except WindowError:
            return None

    def move(self, window, rect, maximized=False):
        if window.token in self.broken:
            raise WindowError(self.broken[window.token])
        w, (mw, mh) = self._get(window.token), self.minimum.get(window.token, (0, 0))
        w.rect, w.maximized = Rect(rect.x, rect.y, max(mw, rect.w), max(mh, rect.h)), maximized

    def set_minimized(self, window, minimized):
        self._get(window.token).minimized = minimized

    def set_app_hidden(self, pid, hidden):
        for w in self.items:
            if w.pid == pid:
                w.hidden = hidden

    def stack(self, front_to_back):
        tokens = [w.token for w in front_to_back]
        self.order = tokens + [t for t in self.order if t not in tokens]


def window(token, app="editor", title="", rect=Rect(100, 100, 600, 400), pid=None, **more):
    return Window(handle=token, token=token, pid=pid or sum(map(ord, app)), app_id=app, app_name=app.title(),
                  app_path="", title=title or token, rect=rect, **more)
