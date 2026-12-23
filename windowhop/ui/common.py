"""Icons and small widgets used by several windows."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QFileInfo, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QAbstractButton, QFileIconProvider, QLabel, QWidget

from ..theme import COLORS, font

ASSETS = Path(__file__).resolve().parents[1] / "assets"


@lru_cache(maxsize=None)
def brand_icon() -> QIcon:
    return QIcon(str(ASSETS / "icon.png"))


@lru_cache(maxsize=256)
def app_icon(path: str) -> QIcon:
    """The icon of the program itself, straight from the system."""
    return QFileIconProvider().icon(QFileInfo(path)) if path and Path(path).exists() else QIcon()


def paint_app(painter: QPainter, rect: QRectF, path: str, name: str) -> None:
    icon = app_icon(path)
    if not icon.isNull():
        icon.paint(painter, rect.toRect())
        return
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(COLORS["icon_bg"]))
    painter.drawRoundedRect(rect, rect.width() * .24, rect.width() * .24)
    painter.setPen(QColor(COLORS["muted"]))
    painter.setFont(font(max(7, round(rect.height() * .5))))
    painter.drawText(rect, Qt.AlignCenter, (name or "?")[:1].upper())


def app_pixmap(path: str, name: str, size: int, ratio: float = 2.0) -> QPixmap:
    pixmap = QPixmap(QSize(round(size * ratio), round(size * ratio)))
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    paint_app(painter, QRectF(0, 0, size, size), path, name)
    painter.end()
    return pixmap


def label(text: str = "", size: int = 13, kind: str = "", bold: bool = False, wrap: bool = False) -> QLabel:
    from PySide6.QtGui import QFont
    item = QLabel(text)
    item.setTextFormat(Qt.PlainText)
    item.setFont(font(size, QFont.Weight.Bold if bold else QFont.Weight.Normal))
    item.setObjectName(kind)
    item.setWordWrap(wrap)
    return item


class Switch(QAbstractButton):
    """An on/off switch."""

    def __init__(self, on: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(on)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(42, 24)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(1 if self.isEnabled() else .4)
        on = self.isChecked()
        p.setPen(QColor(COLORS["red_hover" if self.hasFocus() else "red" if on else "line2"]))
        p.setBrush(QColor(COLORS["red" if on else "panel2"]))
        p.drawRoundedRect(QRectF(.5, .5, 41, 23), 11.5, 11.5)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(COLORS["on_red" if on else "muted"]))
        p.drawEllipse(QRectF(21 if on else 4, 4, 16, 16))
