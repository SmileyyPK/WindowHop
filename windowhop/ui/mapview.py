"""The map: every workspace is an island showing its monitors and windows. Islands stay where the user puts them."""

from __future__ import annotations

import math
from typing import Callable, Optional, Sequence

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from ..geometry import Display
from ..i18n import plural, t
from ..model import Workspace
from ..theme import COLORS, font
from .common import paint_app

WIDTH, HEIGHT = 300, 236          # an island, in map units
CELL_X, CELL_Y, COLUMNS = 344, 282, 3
MINI = QRectF(14, 14, WIDTH - 28, 158)


def next_spot(items: Sequence[Workspace]) -> tuple[float, float]:
    """The first free place, row by row."""
    taken = [(w.map_x, w.map_y) for w in items if w.map_x is not None and w.map_y is not None]
    n = 0
    while True:
        x, y = (n % COLUMNS) * CELL_X, (n // COLUMNS) * CELL_Y
        if all(abs(x - a) >= WIDTH or abs(y - b) >= HEIGHT for a, b in taken):
            return float(x), float(y)
        n += 1


def direction(origin: QPointF, points: dict[str, QPointF], dx: int, dy: int) -> Optional[str]:
    """The closest island towards an arrow key; islands off to the side count as farther."""
    best, best_cost = None, math.inf
    for name, point in points.items():
        vx, vy = point.x() - origin.x(), point.y() - origin.y()
        ahead, aside = vx * dx + vy * dy, abs(vx * dy) + abs(vy * dx)
        if ahead > 1 and ahead + 2.5 * aside < best_cost:
            best, best_cost = name, ahead + 2.5 * aside
    return best


class MapView(QWidget):
    chosen = Signal(str)        # switch to this workspace
    selected_changed = Signal(str)
    menu = Signal(str, object)  # workspace id, global position
    moved = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.items: list[Workspace] = []
        self.displays: list[Display] = []
        self.current = self.selected = ""
        self.matching: Optional[set[str]] = None    # None: no search
        self.setMouseTracking(True)
        self.setMinimumSize(300, 200)
        self._center, self._scale = QPointF(), 1.0
        self._press: Optional[tuple[str, QPointF, QPointF]] = None
        self._dragging = False
        self._animation = QVariantAnimation(self)
        self._animation.setEasingCurve(QEasingCurve.InOutCubic)

    # ---------- contents ----------

    def set_items(self, items: Sequence[Workspace], displays: Sequence[Display], current: str) -> None:
        self.items, self.displays, self.current = list(items), list(displays), current
        for item in self.items:
            if item.map_x is None or item.map_y is None:
                item.map_x, item.map_y = next_spot(self.items)
        self._animation.stop()
        self.fit()
        self.update()

    def select(self, workspace_id: str) -> None:
        self.selected = workspace_id
        self.update()

    def set_matching(self, ids: Optional[set[str]]) -> None:
        self.matching = ids
        self.update()

    def _visible(self, item: Workspace) -> bool:
        return self.matching is None or item.id in self.matching

    def step(self, dx: int, dy: int) -> str:
        points = {w.id: QPointF(w.map_x, w.map_y) for w in self.items if self._visible(w)}
        origin = points.pop(self.selected, None)
        if origin is None:
            return next(iter(points), "")
        return direction(origin, points, dx, dy) or self.selected

    # ---------- camera ----------

    def _bounds(self) -> QRectF:
        area = QRectF()
        for w in self.items:
            area = area.united(QRectF(w.map_x, w.map_y, WIDTH, HEIGHT))
        return area.adjusted(-26, -26, 26, 26)

    def _fitted(self) -> tuple[QPointF, float]:
        area = self._bounds()
        if not self.items or not area.width():
            return QPointF(), 1.0
        return area.center(), min(self.width() / area.width(), self.height() / area.height(), 1.2)

    def fit(self) -> None:
        self._center, self._scale = self._fitted()

    def resizeEvent(self, event) -> None:
        self.fit()
        super().resizeEvent(event)

    def fly_into(self, workspace_id: str, milliseconds: int, done: Callable[[], None]) -> None:
        """Zooms until the island's screen fills the view, then calls done()."""
        item = next((w for w in self.items if w.id == workspace_id), None)
        if item is None or milliseconds <= 0:
            done()
            return
        start, start_scale = self._center, self._scale
        end = QPointF(item.map_x, item.map_y) + MINI.center()
        end_scale = min(self.width() / MINI.width(), self.height() / MINI.height())
        self._animation = QVariantAnimation(self)
        self._animation.setEasingCurve(QEasingCurve.InOutCubic)
        self._animation.setDuration(milliseconds)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)

        def frame(k: float) -> None:
            self._center = start + (end - start) * k
            self._scale = start_scale * (end_scale / start_scale) ** k
            self.update()

        self._animation.valueChanged.connect(frame)
        self._animation.finished.connect(done)
        self._animation.start()

    def to_map(self, point: QPointF) -> QPointF:
        return (point - QPointF(self.width() / 2, self.height() / 2)) / self._scale + self._center

    def at(self, point: QPointF) -> str:
        p = self.to_map(point)
        return next((w.id for w in reversed(self.items)
                     if self._visible(w) and QRectF(w.map_x, w.map_y, WIDTH, HEIGHT).contains(p)), "")

    # ---------- mouse ----------

    def mousePressEvent(self, event) -> None:
        hit = self.at(event.position())
        if event.button() == Qt.LeftButton and hit:
            item = next(w for w in self.items if w.id == hit)
            self._press, self._dragging = (hit, event.position(), QPointF(item.map_x, item.map_y)), False
            self.selected_changed.emit(hit)

    def mouseMoveEvent(self, event) -> None:
        self.setCursor(Qt.PointingHandCursor if self.at(event.position()) else Qt.ArrowCursor)
        if self._press and event.buttons() & Qt.LeftButton:
            hit, start, origin = self._press
            delta = event.position() - start
            if self._dragging or delta.manhattanLength() > 8:
                self._dragging = True
                item = next(w for w in self.items if w.id == hit)
                item.map_x, item.map_y = origin.x() + delta.x() / self._scale, origin.y() + delta.y() / self._scale
                self.update()

    def mouseReleaseEvent(self, event) -> None:
        if not self._press:
            return
        hit, _, origin = self._press
        self._press = None
        if not self._dragging:
            self.chosen.emit(hit)
            return
        item = next(w for w in self.items if w.id == hit)
        item.map_x, item.map_y = round(item.map_x / 20) * 20.0, round(item.map_y / 20) * 20.0
        mine = QRectF(item.map_x, item.map_y, WIDTH, HEIGHT)
        if any(mine.intersects(QRectF(w.map_x, w.map_y, WIDTH, HEIGHT)) for w in self.items if w.id != hit):
            item.map_x, item.map_y = origin.x(), origin.y()  # islands never cover each other
        self.fit()
        self.update()
        self.moved.emit(hit)

    def contextMenuEvent(self, event) -> None:
        hit = self.at(QPointF(event.pos()))
        if hit:
            self.selected_changed.emit(hit)
            self.menu.emit(hit, event.globalPos())

    # ---------- drawing ----------

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(self._scale, self._scale)
        p.translate(-self._center)
        for number, item in enumerate(self.items, 1):
            p.save()
            p.translate(item.map_x, item.map_y)
            p.setOpacity(1 if self._visible(item) else .16)
            self._island(p, item, number)
            p.restore()

    def _island(self, p: QPainter, item: Workspace, number: int) -> None:
        c, chosen = COLORS, item.id == self.selected and self._visible(item)
        box = QRectF(0, 0, WIDTH, HEIGHT)
        if chosen:
            glow = QRadialGradient(box.center(), WIDTH * .72)
            glow.setColorAt(0, QColor(255, 42, 61, 70))
            glow.setColorAt(1, QColor(255, 42, 61, 0))
            p.fillRect(box.adjusted(-40, -40, 40, 40), glow)
        p.setPen(QPen(QColor(c["red" if chosen else "line2"]), 2 if chosen else 1))
        p.setBrush(QColor(c["panel"]))
        p.drawRoundedRect(box, 18, 18)
        paint_layout(p, MINI, item, self.displays)

        p.setPen(QColor(c["text"]))
        title = font(17, QFont.Weight.Bold)
        p.setFont(title)
        p.drawText(QRectF(16, 180, WIDTH - 62, 24), Qt.AlignVCenter | Qt.AlignLeft,
                   QFontMetricsF(title).elidedText(item.name, Qt.ElideRight, WIDTH - 62))
        p.setFont(font(13))
        here = item.id == self.current
        p.setPen(QColor(c["red_hover" if here else "muted"]))
        p.drawText(QRectF(16, 204, WIDTH - 32, 20), Qt.AlignVCenter | Qt.AlignLeft,
                   t("here") if here else plural("windows", len(item.slots)))
        if number <= 9:
            badge = QRectF(WIDTH - 40, 181, 24, 24)
            p.setPen(QPen(QColor(c["line2"]), 1))
            p.setBrush(QColor(c["panel2"]))
            p.drawRoundedRect(badge, 7, 7)
            p.setPen(QColor(c["muted"]))
            p.setFont(font(12, mono=True))
            p.drawText(badge, Qt.AlignCenter, str(number))


def paint_layout(p: QPainter, area: QRectF, item: Workspace, displays: Sequence[Display]) -> None:
    """Monitors and windows of a workspace, scaled into `area`."""
    layout = item.layout_for(displays)[0] if displays else next(iter(item.layouts.values()), None)
    if layout is None or not layout.screens:
        return
    c, whole = COLORS, QRectF()
    for s in layout.screens:
        whole = whole.united(QRectF(s["x"], s["y"], s["w"], s["h"]))
    k = min(area.width() / whole.width(), area.height() / whole.height())
    left = area.center().x() - whole.width() * k / 2 - whole.x() * k
    top = area.center().y() - whole.height() * k / 2 - whole.y() * k

    def scaled(x, y, w, h) -> QRectF:
        return QRectF(left + x * k, top + y * k, w * k, h * k)

    screens = [scaled(s["x"], s["y"], s["w"], s["h"]).adjusted(1.5, 1.5, -1.5, -1.5) for s in layout.screens]
    p.setBrush(QColor(c["bg"]))
    p.setPen(QPen(QColor(c["line2"]), 1.2))
    for screen in screens:
        p.drawRoundedRect(screen, 7, 7)
    rects = layout.rects()
    p.save()
    p.setClipRect(area)
    for slot in reversed(item.slots):
        r = rects.get(slot.id)
        if r is None:
            continue
        box = scaled(r.x, r.y, r.w, r.h)
        home = max(screens, key=lambda s: (lambda i: i.width() * i.height())(s.intersected(box)))
        box = box.intersected(home).adjusted(1.5, 1.5, -1.5, -1.5)
        if box.width() < 4 or box.height() < 4:
            continue
        p.setPen(QPen(QColor(c["red_line"] if slot.id == item.active else "#3a3a40"), 1))
        p.setBrush(QColor(c["red_soft"] if slot.id == item.active else "#1b1b1f"))
        p.drawRoundedRect(box, 4, 4)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["red"] if slot.id == item.active else "#4a4a52"))
        for i in range(3):
            if box.width() > 22:
                p.drawEllipse(QPointF(box.x() + 6 + 5 * i, box.y() + 6), 1.4, 1.4)
        size = min(30.0, box.width() * .55, box.height() * .55)
        if size >= 7:
            paint_app(p, QRectF(box.center().x() - size / 2, box.center().y() - size / 2 + 2, size, size),
                      slot.app_path, slot.app_name)
    p.restore()
