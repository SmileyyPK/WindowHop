"""Saving a new workspace and changing an existing one."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QHBoxLayout, QLineEdit, QMessageBox, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from .. import system
from ..backend.base import Window
from ..geometry import Display
from ..i18n import t
from ..match import match
from ..model import Slot, Workspace
from ..theme import font
from .common import Switch, app_pixmap, brand_icon, label


@dataclass
class Choice:
    """What the user picked. `slots` holds (existing slot or None, open window or None)."""
    name: str
    slots: list[tuple[Optional[Slot], Optional[Window]]] = field(default_factory=list)
    use_now: bool = False


def apply(choice: Choice, workspace: Optional[Workspace], displays: Sequence[Display]) -> Workspace:
    """Creates or updates the workspace."""
    if workspace is None:
        return Workspace.capture(choice.name, [w for _, w in choice.slots if w], displays)
    workspace.name = choice.name
    kept = {slot.id for slot, _ in choice.slots if slot}
    for slot in list(workspace.slots):
        if slot.id not in kept:
            workspace.remove_slot(slot.id)
    found, added = {}, {}
    for slot, window in choice.slots:
        if window is None:
            continue
        if slot is None:
            slot = Slot.of(window)
            workspace.slots.append(slot)
            added[slot.id] = window
        else:
            slot.remember(window)
        found[slot.id] = window
    if not workspace.active and workspace.slots:
        workspace.active = workspace.slots[0].id
    if choice.use_now or added:
        workspace.update_places(found if choice.use_now else added, displays)
    return workspace


class _Row(QFrame):
    def __init__(self, slot: Optional[Slot], window: Optional[Window], candidates: Sequence[Window], on: bool,
                 unsure: bool) -> None:
        super().__init__(objectName="card")
        self.slot, self.window = slot, window
        self.setFixedHeight(56)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 0, 12, 0)
        row.setSpacing(12)
        source = window or slot
        icon = label()
        icon.setPixmap(app_pixmap(source.app_path, source.app_name, 28))
        row.addWidget(icon)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addStretch()
        title = (window.title if window else slot.title) or t("editor.untitled")
        shown = label(size=14)
        shown.setText(QFontMetrics(shown.font()).elidedText(title, Qt.ElideRight, 210 if len(candidates) > 1 else 380))
        shown.setToolTip(title)
        note = source.app_name
        if window is None:
            note += " · " + t("editor.closed")
        elif window.minimized or window.hidden:
            note += " · " + t("editor.minimized")
        texts.addWidget(shown)
        texts.addWidget(label(note, 12, "error" if unsure else "muted"))
        texts.addStretch()
        row.addLayout(texts, 1)
        self.combo: Optional[QComboBox] = None
        if slot is not None and len(candidates) > 1:   # let the user say which of the app's windows it is
            self.combo = QComboBox()
            self.combo.setFont(font(12))
            self.combo.setFixedWidth(180)
            self.combo.setToolTip(t("editor.which"))
            for candidate in candidates:
                self.combo.addItem(candidate.title or t("editor.untitled"), candidate)
            if window:
                self.combo.setCurrentIndex([c.token for c in candidates].index(window.token))
            else:
                self.combo.setCurrentIndex(-1)
                self.combo.setPlaceholderText(t("editor.which"))
            row.addWidget(self.combo)
        self.switch = Switch(on)
        self.switch.setAccessibleName(title)
        row.addWidget(self.switch)

    def chosen_window(self) -> Optional[Window]:
        if self.combo is not None and self.combo.currentIndex() >= 0:
            return self.combo.currentData()
        return self.window

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.switch.toggle()


class Editor(QDialog):
    saved = Signal(object)      # Choice
    delete = Signal()

    def __init__(self, workspace: Optional[Workspace], windows: Sequence[Window], taken: Sequence[str],
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.workspace, self.taken = workspace, {n.casefold() for n in taken}
        self.setWindowTitle(t("editor.edit" if workspace else "editor.new"))
        self.setWindowIcon(brand_icon())
        self.setMinimumSize(560, 520)
        self.setAttribute(Qt.WA_DeleteOnClose)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 20)
        box.setSpacing(10)
        box.addWidget(label(t("editor.name"), 13, "muted"))
        self.name = QLineEdit(workspace.name if workspace else "")
        self.name.setFont(font(16))
        self.name.setPlaceholderText(t("editor.name_hint"))
        self.name.setMaxLength(40)
        box.addWidget(self.name)
        box.addSpacing(6)
        box.addWidget(label(t("editor.windows"), 13, "muted"))
        self.rows: list[_Row] = []
        self._build_rows(windows)
        if self.rows:
            area, inside = QScrollArea(), QWidget()
            area.setWidgetResizable(True)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            column = QVBoxLayout(inside)
            column.setContentsMargins(0, 0, 6, 0)
            column.setSpacing(8)
            for row in self.rows:
                column.addWidget(row)
            column.addStretch()
            area.setWidget(inside)
            box.addWidget(area, 1)
        else:
            empty = label(t("editor.none"), 14, "muted", wrap=True)
            empty.setAlignment(Qt.AlignCenter)
            box.addWidget(empty, 1)
        self.use_now = Switch(False)
        if workspace:
            line = QHBoxLayout()
            line.addWidget(label(t("editor.use_now"), 13), 1)
            line.addWidget(self.use_now)
            box.addLayout(line)
        self.error = label(size=13, kind="error")
        box.addWidget(self.error)
        buttons = QHBoxLayout()
        if workspace:
            remove = QPushButton(t("delete"))
            remove.clicked.connect(self.delete)
            remove.setAutoDefault(False)
            buttons.addWidget(remove)
        buttons.addStretch()
        cancel, self.save = QPushButton(t("editor.cancel")), QPushButton(t("editor.save"), objectName="primary")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        self.save.setDefault(True)
        self.save.setEnabled(bool(self.rows))
        self.save.clicked.connect(self._save)
        buttons.addWidget(cancel)
        buttons.addWidget(self.save)
        box.addLayout(buttons)
        for button in self.findChildren(QPushButton):
            button.setFont(font(13))
        self.name.setFocus()

    def _build_rows(self, windows: Sequence[Window]) -> None:
        used: set[str] = set()
        if self.workspace:
            found = match(self.workspace.slots, windows)
            for slot in self.workspace.slots:
                window = found.windows.get(slot.id)
                same_app = [w for w in windows if w.app_id == slot.app_id]
                self.rows.append(_Row(slot, window, same_app, True, window is None or slot.id in found.guessed))
                if window:
                    used.add(window.token)
        for window in windows:
            if window.token not in used and not window.fullscreen:
                on = self.workspace is None and not (window.minimized or window.hidden)
                self.rows.append(_Row(None, window, (), on, False))

    def choice(self) -> Choice:
        picked = [(r.slot, r.chosen_window()) for r in self.rows if r.switch.isChecked()]
        return Choice(" ".join(self.name.text().split()), picked, self.use_now.isChecked())

    def _save(self) -> None:
        choice = self.choice()
        tokens = [w.token for _, w in choice.slots if w]
        problem = ("name" if not choice.name else "taken" if choice.name.casefold() in self.taken else
                   "windows" if not choice.slots else "twice" if len(tokens) != len(set(tokens)) else "")
        if problem:
            self.error.setText(t("editor.err." + problem))
            if problem in ("name", "taken"):
                self.name.setFocus()
            return
        self.saved.emit(choice)
        self.accept()

    def open_in_front(self) -> None:
        system.show_on_active_space(self)
        system.dark_title_bar(self)
        self.show()
        system.bring_to_front(self)
        self.name.setFocus()


def confirm_delete(name: str, parent: Optional[QWidget] = None) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle("WindowHop")
    box.setIconPixmap(brand_icon().pixmap(56, 56))
    box.setText(t("delete.ask", name=name))
    box.setInformativeText(t("delete.text"))
    box.setFont(font(13))
    yes = box.addButton(t("delete"), QMessageBox.DestructiveRole)
    no = box.addButton(t("editor.cancel"), QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.setStyleSheet("QMessageBox { background: #101012; }")
    system.show_on_active_space(box)
    system.dark_title_bar(box)
    box.setWindowFlag(Qt.WindowStaysOnTopHint)
    box.show()
    system.bring_to_front(box)
    box.exec()
    return box.clickedButton() is yes
