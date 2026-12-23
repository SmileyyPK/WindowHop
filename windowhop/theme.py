"""Colours, fonts and Qt styles: the black and red look shared by all Smileyy apps."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

from PySide6.QtGui import QFont, QFontDatabase

FONTS_DIR = Path(__file__).resolve().parent / "assets" / "fonts"

COLORS: Dict[str, str] = dict(
    bg="#070708",
    bg2="#0c0c0e",
    panel="#101012",
    panel2="#151518",
    line="#1c1c1f",
    line2="#2e2e31",
    text="#f5f5f6",
    muted="#a1a1aa",
    dim="#63636c",
    red="#ff2a3d",
    red_hover="#ff4757",
    red2="#d10022",
    red_soft="#26090c",
    red_line="#7a1520",
    error="#fca5ad",
    icon_bg="#1a1a1d",
    on_red="#0a0a0a",
)

SANS = "Space Grotesk"
MONO = "JetBrains Mono"
if sys.platform == "win32":
    SANS_FALLBACK: List[str] = ["Segoe UI"]
    MONO_FALLBACK: List[str] = ["Consolas"]
elif sys.platform == "darwin":
    SANS_FALLBACK = ["Helvetica Neue"]
    MONO_FALLBACK = ["Menlo"]
else:
    SANS_FALLBACK = ["DejaVu Sans"]
    MONO_FALLBACK = ["DejaVu Sans Mono"]

_loaded: Optional[bool] = None
_families: Set[str] = set()


def load_fonts() -> bool:
    """Registers the bundled fonts for this process only (needs a QApplication). False: system fonts are used."""
    global _loaded
    if _loaded is not None:
        return _loaded
    ok = FONTS_DIR.is_dir()
    for path in sorted(FONTS_DIR.glob("*.ttf")) if ok else []:
        font_id = QFontDatabase.addApplicationFont(str(path))
        if font_id < 0:
            ok = False
        else:
            _families.update(QFontDatabase.applicationFontFamilies(font_id))
    _loaded = ok
    return ok


def font(px: int, weight: QFont.Weight = QFont.Weight.Normal, mono: bool = False) -> QFont:
    """Interface font with a size in pixels, the same on both systems."""
    family = MONO if mono else SANS
    families = [family, *(MONO_FALLBACK if mono else SANS_FALLBACK)]
    # The Medium file has its own family name on some systems.
    if weight == QFont.Weight.Medium and f"{family} Medium" in _families:
        families.insert(0, f"{family} Medium")
    f = QFont()
    f.setFamilies(families)
    f.setPixelSize(px)
    f.setWeight(weight)
    return f


def style() -> str:
    c = COLORS
    return f"""
    QWidget {{ color: {c['text']}; }}
    QWidget#window, QDialog {{ background: {c['bg']}; }}
    QFrame#panel {{ background: {c['bg']}; border: 1px solid {c['line2']}; border-radius: 18px; }}
    QFrame#card {{ background: {c['panel']}; border: 1px solid {c['line']}; border-radius: 14px; }}
    QLabel {{ background: transparent; }}
    QLabel#muted {{ color: {c['muted']}; }}
    QLabel#dim {{ color: {c['dim']}; }}
    QLabel#error {{ color: {c['error']}; }}
    QLineEdit {{ background: {c['panel']}; border: 1px solid {c['line2']}; border-radius: 10px; padding: 8px 12px;
                 selection-background-color: {c['red']}; selection-color: {c['on_red']}; }}
    QLineEdit:focus {{ border-color: {c['red']}; }}
    QPushButton {{ background: {c['panel2']}; border: 1px solid {c['line2']}; border-radius: 10px; padding: 8px 14px; }}
    QPushButton:hover {{ border-color: {c['red_line']}; }}
    QPushButton:focus {{ border-color: {c['red']}; }}
    QPushButton:disabled {{ color: {c['dim']}; border-color: {c['line']}; }}
    QPushButton#primary {{ background: {c['red']}; border-color: {c['red']}; color: {c['on_red']}; }}
    QPushButton#primary:hover, QPushButton#primary:focus {{ background: {c['red_hover']}; border-color: {c['red_hover']}; }}
    QPushButton#primary:disabled {{ background: {c['panel2']}; border-color: {c['line']}; color: {c['dim']}; }}
    QPushButton#quiet {{ background: transparent; border-color: transparent; color: {c['muted']}; padding: 6px 10px; }}
    QPushButton#quiet:hover {{ color: {c['text']}; background: {c['panel2']}; }}
    QPushButton#quiet:disabled {{ color: {c['dim']}; }}
    QPushButton#quiet:checked {{ color: {c['text']}; background: {c['red_soft']}; border-color: {c['red_line']}; }}
    QComboBox {{ background: {c['panel2']}; border: 1px solid {c['line2']}; border-radius: 9px; padding: 6px 10px; }}
    QComboBox:focus {{ border-color: {c['red']}; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox::down-arrow {{ image: url("{(FONTS_DIR.parent / 'chevron.png').as_posix()}"); width: 12px; height: 12px; }}
    QComboBox QAbstractItemView {{ background: {c['panel']}; border: 1px solid {c['line2']}; outline: none;
                 selection-background-color: {c['red_soft']}; selection-color: {c['text']}; }}
    QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
    QListWidget {{ background: transparent; border: none; outline: none; }}
    QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {c['line2']}; border-radius: 3px; min-height: 28px; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; height: 0; }}
    QMenu {{ background: {c['panel']}; border: 1px solid {c['line2']}; border-radius: 10px; padding: 6px; }}
    QMenu::item {{ padding: 7px 20px 7px 12px; border-radius: 7px; }}
    QMenu::item:selected {{ background: {c['red_soft']}; }}
    QMenu::item:disabled {{ color: {c['dim']}; }}
    QMenu::separator {{ height: 1px; background: {c['line']}; margin: 5px 8px; }}
    QToolTip {{ background: {c['panel']}; color: {c['text']}; border: 1px solid {c['line2']}; padding: 4px 6px; }}
    """
