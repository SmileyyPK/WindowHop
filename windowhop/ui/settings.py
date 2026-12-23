"""Settings window."""

from __future__ import annotations

import sys
from typing import Callable, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget

from .. import __version__, autostart, system
from ..config import Config
from ..hotkeys import blocks_letter, key_name, parse, pretty
from ..i18n import LANGUAGE_NAMES, t
from ..theme import font
from .common import Switch, brand_icon, label

SUPER = "Cmd" if sys.platform == "darwin" else "Win"


class HotkeyButton(QPushButton):
    """Click it, press the keys. `recorded` gets the new shortcut."""

    recording = Signal(bool)
    recorded = Signal(str)
    refused = Signal(str)   # what to tell the user

    def __init__(self, value: str) -> None:
        super().__init__(pretty(value))
        self.value, self.active = value, False
        self.setFont(font(14))
        self.setMinimumWidth(170)
        self.clicked.connect(self._start)

    def _start(self) -> None:
        self.active = True
        self.setText(t("set.hotkey.press"))
        self.setFont(font(13))
        self.grabKeyboard()
        self.recording.emit(True)

    def show_value(self, value: str) -> None:
        self.value = value
        self._stop()

    def _stop(self) -> None:
        if self.active:
            self.active = False
            self.releaseKeyboard()
            self.recording.emit(False)
        self.setFont(font(14))
        self.setText(pretty(self.value))

    def focusOutEvent(self, event) -> None:
        self._stop()
        super().focusOutEvent(event)

    def keyPressEvent(self, event) -> None:
        if not self.active:
            super().keyPressEvent(event)
            return
        if event.key() in (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta, Qt.Key_AltGr):
            return
        if event.key() == Qt.Key_Escape:
            self._stop()
            return
        mac, mods = sys.platform == "darwin", event.modifiers()
        parts = [name for name, flag in (("ctrl", Qt.MetaModifier if mac else Qt.ControlModifier),
                                         ("alt", Qt.AltModifier), ("shift", Qt.ShiftModifier),
                                         ("cmd", Qt.ControlModifier if mac else Qt.MetaModifier)) if mods & flag]
        text = "+".join(parts + [key_name(event.nativeVirtualKey()) or "?"])
        try:
            parse(text)
        except ValueError:
            self._stop()
            self.refused.emit(t("set.hotkey.bad", super=SUPER))
            return
        self._stop()
        if blocks_letter(text):
            self.refused.emit(t("set.hotkey.letter", keys=pretty(text)))
            return
        self.recorded.emit(text)


class Settings(QWidget):
    changed = Signal(str)               # name of the setting
    hotkey_recording = Signal(bool)
    access = Signal()
    check_updates = Signal()
    install_update = Signal()

    def __init__(self, config: Config, set_hotkey: Callable[[str], bool], has_access: Callable[[], bool]) -> None:
        super().__init__(None, Qt.Window)
        self.config, self.set_hotkey, self.has_access = config, set_hotkey, has_access
        self.setObjectName("window")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setWindowIcon(brand_icon())
        self.resize(600, 700)
        self.setMinimumWidth(520)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(self.area)
        self.update_text, self.update_ready = "", False
        self.build()

    # ---------- layout ----------

    def _row(self, title: str, control: QWidget, text: str = "") -> QFrame:
        frame = QFrame(objectName="card")
        row = QHBoxLayout(frame)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(16)
        texts = QVBoxLayout()
        texts.setSpacing(3)
        texts.addWidget(label(title, 14, wrap=True))
        if text:
            texts.addWidget(label(text, 12, "muted", wrap=True))
        row.addLayout(texts, 1)
        row.addWidget(control, 0, Qt.AlignVCenter)
        control.setAccessibleName(title)
        self.column.addWidget(frame)
        return frame

    def _switch(self, key: str, title: str, text: str = "") -> Switch:
        control = Switch(bool(self.config.get(key)))
        control.toggled.connect(lambda on: (self.config.set(key, on), self.changed.emit(key)))
        self._row(title, control, text)
        return control

    def build(self) -> None:
        self.setWindowTitle("WindowHop · " + t("settings"))
        inside = QWidget()
        self.column = QVBoxLayout(inside)
        self.column.setContentsMargins(24, 22, 24, 22)
        self.column.setSpacing(10)
        self.column.addWidget(label(t("settings"), 22, bold=True))
        self.column.addSpacing(4)

        language = QComboBox()
        language.setFont(font(13))
        for code, name in LANGUAGE_NAMES.items():
            language.addItem(name, code)
        language.setCurrentIndex(language.findData(self.config.get("language")))
        language.activated.connect(lambda _: self._set_language(language.currentData()))
        self._row(t("set.language"), language)

        self.hotkey = HotkeyButton(self.config.get("hotkey"))
        self.hotkey.recording.connect(self.hotkey_recording)
        self.hotkey.recorded.connect(self._new_hotkey)
        self.hotkey.refused.connect(self._hotkey_problem)
        self._row(t("set.hotkey"), self.hotkey)
        self.hotkey_error = label(size=12, kind="error", wrap=True)
        self.hotkey_error.hide()
        self.column.addWidget(self.hotkey_error)

        self._switch("number_keys", t("set.numbers", keys=pretty("ctrl+alt+1") + "…9"), t("set.numbers.text"))
        self._switch("clear_others", t("set.clear"), t("set.clear.mac" if system.IS_MAC else "set.clear.text"))
        self._switch("remember", t("set.remember"), t("set.remember.text"))
        self._switch("reduce_motion", t("set.motion"))
        if autostart.available():
            self.login = Switch(autostart.is_enabled())
            self.login.toggled.connect(self._set_login)
            self._row(t("set.login"), self.login)
        if system.IS_MAC:
            on = self.has_access()
            button = QPushButton(t("set.access.on") if on else t("access.button"))
            button.setFont(font(13))
            button.setEnabled(not on)
            button.clicked.connect(self.access)
            self._row(t("set.access"), button, "" if on else t("set.access.off"))

        self.update_button = QPushButton()
        self.update_button.setFont(font(13))
        self.update_button.clicked.connect(lambda: (self.install_update if self.update_ready else self.check_updates).emit())
        frame = self._row(t("set.version", version=__version__), self.update_button, " ")
        self.update_label = frame.findChildren(type(self.hotkey_error))[1]
        self.show_update(self.update_text, self.update_ready)
        self.column.addWidget(label(t("set.privacy"), 12, "dim", wrap=True))
        self.column.addStretch()
        self.area.setWidget(inside)

    # ---------- actions ----------

    def _set_language(self, code: str) -> None:
        self.config.set("language", code)
        self.changed.emit("language")

    def _new_hotkey(self, text: str) -> None:
        ok = self.set_hotkey(text)
        self.hotkey.show_value(self.config.get("hotkey"))
        self._hotkey_problem("" if ok else t("set.hotkey.taken", keys=pretty(text)))

    def _hotkey_problem(self, text: str) -> None:
        self.hotkey_error.setText(text)
        self.hotkey_error.setVisible(bool(text))

    def _set_login(self, on: bool) -> None:
        try:
            autostart.set_enabled(on)
        except OSError:
            self.login.blockSignals(True)
            self.login.setChecked(not on)
            self.login.blockSignals(False)
            self.login.setToolTip(t("set.login.error"))

    def show_update(self, text: str, ready: bool = False, button: Optional[str] = None, busy: bool = False) -> None:
        self.update_text, self.update_ready = text, ready
        self.update_label.setText(text)
        self.update_label.setVisible(bool(text))
        self.update_button.setObjectName("primary" if ready else "")
        self.update_button.setText(button or t("set.check"))
        self.update_button.setEnabled(not busy)
        self.update_button.style().unpolish(self.update_button)
        self.update_button.style().polish(self.update_button)

    def open(self) -> None:
        self.build()
        system.show_on_active_space(self)
        system.dark_title_bar(self)
        self.show()
        system.bring_to_front(self)
