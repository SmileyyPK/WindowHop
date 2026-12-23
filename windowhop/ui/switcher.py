"""The window opened by the shortcut: search, map or list, and what to do with the chosen workspace."""

from __future__ import annotations

import sys
from typing import Optional, Sequence

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QGuiApplication, QKeyEvent
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLineEdit, QMenu, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from .. import system
from ..geometry import Display
from ..i18n import t
from ..model import Workspace
from ..theme import font
from .common import brand_icon, label
from .listview import ListView
from .mapview import MapView

FLY = 240  # ms
COMMAND = "⌘" if sys.platform == "darwin" else "Ctrl+"


def search(items: Sequence[Workspace], query: str) -> list[str]:
    """Ids of matching workspaces, the best first: by name, then by the apps inside."""
    q = query.strip().casefold()
    ranked = []
    for order, item in enumerate(items):
        name = item.name.casefold()
        if name.startswith(q):
            rank = 0
        elif any(word.startswith(q) for word in name.split()):
            rank = 1
        elif q in name:
            rank = 2
        elif any(q in s.app_name.casefold() for s in item.slots):
            rank = 3
        else:
            continue
        ranked.append((rank, order, item.id))
    return [i for _, _, i in sorted(ranked)]


class Switcher(QWidget):
    switch = Signal(str)
    create_new = Signal()
    edit = Signal(str)
    delete = Signal(str)
    update_places = Signal(str)
    undo = Signal()
    settings = Signal()
    access = Signal()
    view_changed = Signal(str)
    map_moved = Signal()

    def __init__(self) -> None:
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("WindowHop")
        self.setWindowIcon(brand_icon())
        self.items: list[Workspace] = []
        self.selected = ""
        self.animate = True
        self._flying = False

        panel = QFrame(objectName="panel")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(panel)
        box = QVBoxLayout(panel)
        box.setContentsMargins(20, 18, 20, 14)
        box.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(10)
        logo = label()
        logo.setPixmap(brand_icon().pixmap(34, 34))
        self.input = QLineEdit()
        self.input.setFont(font(16))
        self.input.setMinimumHeight(42)
        self.input.installEventFilter(self)
        self.input.textChanged.connect(self._filter)
        self.save_button = QPushButton(objectName="primary")
        self.save_button.setMinimumHeight(42)
        self.save_button.clicked.connect(self.create_new)
        top.addWidget(logo)
        top.addWidget(self.input, 1)
        top.addWidget(self.save_button)
        box.addLayout(top)

        self.map, self.list = MapView(), ListView()
        self.map.moved.connect(self.map_moved)
        for view in (self.map, self.list):
            view.chosen.connect(self.pick)
            view.selected_changed.connect(self.select)
            view.menu.connect(self._menu)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.map)
        self.pages.addWidget(self.list)
        self.pages.addWidget(self._message_page())
        box.addWidget(self.pages, 1)

        self.bottom = QHBoxLayout()
        self.bottom.setSpacing(4)
        self.hint = label(size=12, kind="dim")
        self.undo_button, self.edit_button, self.view_button, self.settings_button = (
            QPushButton(objectName="quiet") for _ in range(4))
        self.undo_button.clicked.connect(self.undo)
        self.edit_button.clicked.connect(lambda: self.selected and self.edit.emit(self.selected))
        self.view_button.clicked.connect(self.toggle_view)
        self.settings_button.clicked.connect(self.settings)
        self.bottom.addWidget(self.hint, 1)
        for button in (self.undo_button, self.edit_button, self.view_button, self.settings_button):
            self.bottom.addWidget(button)
        box.addLayout(self.bottom)
        for button in self.findChildren(QPushButton):
            button.setFont(font(13))
            button.setCursor(Qt.PointingHandCursor)
        self.view = "map"
        self.access_needed = self.access_again = False
        self.retranslate()

    def _message_page(self) -> QWidget:
        page = QWidget()
        box = QVBoxLayout(page)
        box.addStretch()
        self.message_title = label(size=22, bold=True)
        self.message_text = label(size=14, kind="muted", wrap=True)
        self.message_note = label(size=12, kind="dim")
        self.message_button = QPushButton(objectName="primary")
        self.message_button.clicked.connect(self.access)
        self.message_text.setFixedWidth(520)
        for item in (self.message_title, self.message_text, self.message_note):
            item.setAlignment(Qt.AlignHCenter)
            box.addWidget(item, 0, Qt.AlignHCenter)
            box.addSpacing(8)
        box.addWidget(self.message_button, 0, Qt.AlignHCenter)
        box.addStretch()
        return page

    def retranslate(self) -> None:
        self.input.setPlaceholderText(t("search"))
        self.save_button.setText(t("save_new"))
        self.save_button.setToolTip(COMMAND + "N")
        self.undo_button.setText(t("undo"))
        self.undo_button.setToolTip(COMMAND + "Z")
        self.edit_button.setText(t("edit"))
        self.edit_button.setToolTip(COMMAND + "E")
        self.view_button.setToolTip("Tab")
        self.settings_button.setText(t("settings"))
        self.settings_button.setToolTip(COMMAND + ",")
        self._show_page()

    # ---------- contents ----------

    def load(self, items: Sequence[Workspace], displays: Sequence[Display], current: str, can_undo: bool,
             view: str) -> None:
        self.items, self.view = list(items), view
        ids = [w.id for w in items]
        if self.selected not in ids:
            self.selected = ""
        for v in (self.map, self.list):
            v.set_items(items, displays, current)
        # Preselect the workspace the user is not in: with two of them the shortcut and Enter go back and forth.
        others = [i for i in ids if i != current]
        self.select(self.selected if self.selected and self.selected != current else (others or ids or [""])[0])
        self.undo_button.setEnabled(can_undo)
        self._filter()

    def set_access(self, needed: bool, again: bool = False) -> None:
        self.access_needed, self.access_again = needed, again
        self._show_page()

    def _show_page(self) -> None:
        query = self.input.text().strip()
        found = not query or bool(search(self.items, query))
        self.view_button.setText(t("view.list" if self.view == "map" else "view.map"))
        usable = not self.access_needed
        self.input.setEnabled(usable and bool(self.items))
        self.save_button.setEnabled(usable)
        self.edit_button.setEnabled(usable and bool(self.items) and found)
        self.view_button.setVisible(bool(self.items))
        self.hint.setText(f"↵ {t('hint.switch')}   ←↑↓→ {t('hint.choose')}   Esc {t('hint.close')}"
                          if usable and self.items else "")
        if usable and self.items and found:
            self.pages.setCurrentWidget(self.map if self.view == "map" else self.list)
            return
        self.message_button.setVisible(not usable)
        if not usable:
            self.message_title.setText(t("access.title"))
            self.message_text.setText(t("access.again" if self.access_again else "access.text"))
            self.message_button.setText(t("access.button"))
            self.message_note.setText(t("access.waiting"))
        elif not self.items:
            self.message_title.setText(t("empty.title"))
            self.message_text.setText(t("empty.text"))
            self.message_note.setText("")
        else:
            self.message_title.setText(t("no_results", query=query))
            self.message_text.setText("")
            self.message_note.setText("")
        self.message_text.setFixedHeight(self.message_text.heightForWidth(520) if self.message_text.text() else 0)
        self.pages.setCurrentIndex(2)

    def _filter(self) -> None:
        query = self.input.text().strip()
        found = search(self.items, query) if query else None
        for view in (self.map, self.list):
            view.set_matching(None if found is None else set(found))
        if found and self.selected not in found[:1]:
            self.select(found[0])
        self._show_page()

    def select(self, workspace_id: str) -> None:
        self.selected = workspace_id
        self.map.select(workspace_id)
        self.list.select(workspace_id)

    # ---------- actions ----------

    def pick(self, workspace_id: str = "") -> None:
        workspace_id = workspace_id or self.selected
        if self._flying or self.access_needed or not any(w.id == workspace_id for w in self.items):
            return
        self.select(workspace_id)
        if self.view == "map" and self.animate and self.pages.currentWidget() is self.map:
            self._flying = True
            self.map.fly_into(workspace_id, FLY, self._landed)
            self.switch.emit(workspace_id)   # windows start moving behind the animation
        else:
            self.hide()
            self.switch.emit(workspace_id)

    def _landed(self) -> None:
        self._flying = False
        self.hide()

    def toggle_view(self) -> None:
        self.view = "list" if self.view == "map" else "map"
        self.view_changed.emit(self.view)
        self._show_page()

    def _menu(self, workspace_id: str, position: QPoint) -> None:
        menu = QMenu(self)
        menu.setFont(font(13))
        menu.addAction(t("switch"), lambda: self.pick(workspace_id))
        menu.addAction(t("edit"), lambda: self.edit.emit(workspace_id))
        menu.addAction(t("update_places"), lambda: self.update_places.emit(workspace_id))
        menu.addSeparator()
        menu.addAction(t("delete"), lambda: self.delete.emit(workspace_id))
        menu.exec(position)

    def eventFilter(self, watched, event) -> bool:
        if watched is self.input and event.type() == QEvent.KeyPress and self._key(event):
            return True
        if watched is self.input and event.type() == QEvent.ShortcutOverride and \
                event.modifiers() & Qt.ControlModifier and event.key() in (Qt.Key_Z, Qt.Key_N, Qt.Key_E):
            event.accept()
            return True
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._key(event):
            super().keyPressEvent(event)

    def _key(self, event: QKeyEvent) -> bool:
        key = event.key()
        if event.modifiers() & Qt.ControlModifier:   # Cmd on macOS
            if Qt.Key_1 <= key <= Qt.Key_9 and key - Qt.Key_1 < len(self.items):
                self.pick(self.items[key - Qt.Key_1].id)
            elif key == Qt.Key_N and self.save_button.isEnabled():
                self.create_new.emit()
            elif key == Qt.Key_Z and self.undo_button.isEnabled():
                self.undo.emit()
            elif key == Qt.Key_E and self.edit_button.isEnabled():
                self.edit.emit(self.selected)
            elif key == Qt.Key_Comma:
                self.settings.emit()
            elif key in (Qt.Key_Backspace, Qt.Key_Delete) and not self.input.text() and self.selected:
                self.delete.emit(self.selected)
            else:
                return False
            return True
        arrows = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}
        if key in arrows:
            view = self.map if self.view == "map" else self.list
            self.select(view.step(*arrows[key]))
        elif key in (Qt.Key_Return, Qt.Key_Enter):
            if not self.items and self.save_button.isEnabled():
                self.create_new.emit()
            elif self.pages.currentIndex() != 2:
                self.pick()
        elif key == Qt.Key_Escape:
            if self.input.text():
                self.input.clear()
            else:
                self.hide()
        elif key in (Qt.Key_Tab, Qt.Key_Backtab) and self.items:
            self.toggle_view()
        else:
            return False
        return True

    def focusNextPrevChild(self, _forward: bool) -> bool:
        return False  # Tab changes between map and list

    # ---------- showing ----------

    def open(self) -> None:
        self._flying = False
        self.input.clear()
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        self.resize(min(980, area.width() - 60), min(660, area.height() - 60))
        self.move(area.center() - self.rect().center())
        self.map.fit()
        system.show_on_active_space(self)
        self.show()
        system.bring_to_front(self)
        self.input.setFocus()

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.ActivationChange and not self.isActiveWindow():
            QTimer.singleShot(150, self._hide_when_left)   # a click outside closes it, like Spotlight
        super().changeEvent(event)

    def _hide_when_left(self) -> None:
        if not self.isActiveWindow() and not self._flying and not self.access_needed and \
                QApplication.activePopupWidget() is None:
            self.hide()


class Toast(QWidget):
    """A short note in the corner that never takes the keyboard away."""

    undo = Signal()

    def __init__(self) -> None:
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)
        panel = QFrame(objectName="panel")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(panel)
        row = QHBoxLayout(panel)
        row.setContentsMargins(16, 12, 12, 12)
        row.setSpacing(14)
        texts = QVBoxLayout()
        texts.setSpacing(4)
        self.title, self.details = label(size=14, bold=True), label(size=12, kind="muted", wrap=True)
        texts.addWidget(self.title)
        texts.addWidget(self.details)
        row.addLayout(texts, 1)
        self.button = QPushButton()
        self.button.setFont(font(12))
        self.button.clicked.connect(self._undo)
        row.addWidget(self.button, 0, Qt.AlignVCenter)
        self._timer = QTimer(self, singleShot=True, timeout=self.hide)

    def _undo(self) -> None:
        self.hide()
        self.undo.emit()

    def show_message(self, title: str, details: Sequence[str] = (), can_undo: bool = False,
                     seconds: Optional[float] = None) -> None:
        self.title.setText(title)
        self.details.setText("\n".join(details))
        self.details.setVisible(bool(details))
        self.details.setFixedWidth(320)
        self.button.setText(t("undo.short"))
        self.button.setVisible(can_undo)
        self.layout().activate()
        self.adjustSize()
        area = (QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()).availableGeometry()
        self.move(area.right() - self.width() - 20, area.bottom() - self.height() - 20)
        system.show_on_active_space(self)
        self.show()
        self.raise_()
        self._timer.start(int(1000 * (seconds or (8 if details else 2.5))))
