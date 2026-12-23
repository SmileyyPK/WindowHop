"""The list: the same workspaces without the map, for people who prefer rows (and for reduced motion)."""

from __future__ import annotations

from typing import Optional, Sequence

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QAbstractItemView, QListWidget, QListWidgetItem, QStyledItemDelegate, QWidget

from ..geometry import Display
from ..i18n import plural, t
from ..model import Workspace
from ..theme import COLORS, font
from .common import paint_app
from .mapview import paint_layout

ROW = 74
ID = Qt.UserRole + 1


class _Row(QStyledItemDelegate):
    def __init__(self, view: "ListView") -> None:
        super().__init__(view)
        self.view = view

    def sizeHint(self, _option, _index) -> QSize:
        return QSize(200, ROW)

    def paint(self, p: QPainter, option, index) -> None:
        item = self.view.by_id.get(index.data(ID))
        if item is None:
            return
        c, chosen = COLORS, item.id == self.view.selected
        p.save()
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        box = QRectF(option.rect).adjusted(2, 4, -6, -4)
        p.setPen(QPen(QColor(c["red" if chosen else "line"]), 1.5 if chosen else 1))
        p.setBrush(QColor(c["panel"]))
        p.drawRoundedRect(box, 14, 14)
        paint_layout(p, QRectF(box.x() + 10, box.y() + 8, 84, box.height() - 16), item, self.view.displays)
        x = box.x() + 108
        icons = {s.app_id: s for s in item.slots}
        shown = list(icons.values())[:6]
        right = box.right() - 52
        for slot in reversed(shown):
            right -= 28
            paint_app(p, QRectF(right, box.center().y() - 11, 22, 22), slot.app_path, slot.app_name)
        width = right - x - 12
        title = font(16, QFont.Weight.Bold)
        p.setFont(title)
        p.setPen(QColor(c["text"]))
        p.drawText(QRectF(x, box.y() + 11, width, 22), Qt.AlignVCenter,
                   QFontMetricsF(title).elidedText(item.name, Qt.ElideRight, width))
        p.setFont(font(13))
        here = item.id == self.view.current
        p.setPen(QColor(c["red_hover" if here else "muted"]))
        p.drawText(QRectF(x, box.y() + 34, width, 20), Qt.AlignVCenter,
                   t("here") if here else plural("windows", len(item.slots)))
        number = self.view.numbers[item.id]
        if number <= 9:
            badge = QRectF(box.right() - 38, box.center().y() - 12, 24, 24)
            p.setPen(QPen(QColor(c["line2"]), 1))
            p.setBrush(QColor(c["panel2"]))
            p.drawRoundedRect(badge, 7, 7)
            p.setPen(QColor(c["muted"]))
            p.setFont(font(12, mono=True))
            p.drawText(badge, Qt.AlignCenter, str(number))
        p.restore()


class ListView(QListWidget):
    chosen = Signal(str)
    selected_changed = Signal(str)
    menu = Signal(str, object)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.items: list[Workspace] = []
        self.by_id: dict[str, Workspace] = {}
        self.numbers: dict[str, int] = {}
        self.displays: list[Display] = []
        self.current = self.selected = ""
        self.matching: Optional[set[str]] = None
        self.setItemDelegate(_Row(self))
        self.setFocusPolicy(Qt.NoFocus)
        self.setSelectionMode(QAbstractItemView.NoSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.itemClicked.connect(lambda i: self.chosen.emit(i.data(ID)))
        self.customContextMenuRequested.connect(self._open_menu)

    def _open_menu(self, position) -> None:
        item = self.itemAt(position)
        if item:
            self.selected_changed.emit(item.data(ID))
            self.menu.emit(item.data(ID), self.viewport().mapToGlobal(position))

    def set_items(self, items: Sequence[Workspace], displays: Sequence[Display], current: str) -> None:
        self.items, self.displays, self.current = list(items), list(displays), current
        self.by_id = {w.id: w for w in items}
        self.numbers = {w.id: n for n, w in enumerate(items, 1)}
        self._fill()

    def set_matching(self, ids: Optional[set[str]]) -> None:
        self.matching = ids
        self._fill()

    def _shown(self) -> list[str]:
        return [w.id for w in self.items if self.matching is None or w.id in self.matching]

    def _fill(self) -> None:
        self.clear()
        for workspace_id in self._shown():
            item = QListWidgetItem()
            item.setData(ID, workspace_id)
            item.setData(Qt.AccessibleTextRole, self.by_id[workspace_id].name)
            self.addItem(item)
        self.select(self.selected)

    def select(self, workspace_id: str) -> None:
        self.selected = workspace_id
        shown = self._shown()
        if workspace_id in shown:
            self.scrollToItem(self.item(shown.index(workspace_id)))
        self.viewport().update()

    def step(self, dx: int, dy: int) -> str:
        shown = self._shown()
        if not shown:
            return ""
        if self.selected not in shown:
            return shown[0]
        return shown[max(0, min(len(shown) - 1, shown.index(self.selected) + (dy or dx)))]
