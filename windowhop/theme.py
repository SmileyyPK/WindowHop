"""Wygląd WindowHop: kolory i czcionki – czarno-czerwony motyw jak na stronie smileyy.

Jest tylko jeden, ciemny motyw. Czcionki (Space Grotesk, JetBrains Mono, licencja OFL)
leżą w `windowhop/assets/fonts/` i są rejestrowane tylko dla bieżącego procesu –
nic nie instalujemy w systemie. Gdy się nie wczytają, Qt użyje czcionek systemowych.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

from PySide6.QtGui import QFont, QFontDatabase

# Ścieżka liczona od modułu, więc działa też w spakowanej aplikacji (PyInstaller).
FONTS_DIR = Path(__file__).resolve().parent / "assets" / "fonts"

# Kolory – dokładnie te same co na stronie portfolio.
COLORS: Dict[str, str] = dict(
    bg="#070708",        # tło okna
    bg2="#0c0c0e",       # paski, stopka
    panel="#101012",     # karty, listy, panel paska
    panel2="#151518",    # hover, pola, klawisze
    line="#1c1c1f",      # cienkie linie (1 px)
    line2="#2e2e31",     # mocniejsze obramowania
    text="#f5f5f6",
    muted="#a1a1aa",
    dim="#63636c",
    red="#ff2a3d",       # akcent: zaznaczenie, lupa, przyciski
    red_hover="#ff4757",
    red2="#d10022",      # koniec gradientu zaznaczenia
    red_soft="#26090c",
    red_line="#7a1520",
    error="#fca5ad",     # treść błędu na ciemnym tle
    icon_bg="#1a1a1d",   # kwadrat pod emoji na liście
    on_red="#0a0a0a",    # tekst na czerwonym przycisku
)

SANS = "Space Grotesk"
MONO = "JetBrains Mono"
# Zapasowe czcionki systemowe, gdyby dołączone się nie wczytały (tylko istniejące
# w danym systemie – brakująca nazwa spowalnia Qt i wypisuje ostrzeżenie).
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
_families: Set[str] = set()  # nazwy rodzin, pod którymi Qt zarejestrował dołączone pliki


def load_fonts() -> bool:
    """Rejestruje dołączone czcionki (wywołać po utworzeniu QApplication).

    Zwraca False, gdy któraś się nie wczytała – wtedy działa zapas systemowy.
    """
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
    """Czcionka interfejsu o rozmiarze w pikselach (tak samo na Windows i macOS)."""
    family = MONO if mono else SANS
    families = [family, *(MONO_FALLBACK if mono else SANS_FALLBACK)]
    # Plik „Medium” ma starą nazwę rodziny „… Medium”; jeśli Qt go tak zarejestrował
    # (np. Windows), prosimy o nią wprost – inaczej dostalibyśmy zwykłą grubość.
    if weight == QFont.Weight.Medium and f"{family} Medium" in _families:
        families.insert(0, f"{family} Medium")
    f = QFont()
    f.setFamilies(families)
    f.setPixelSize(px)
    f.setWeight(weight)
    return f
