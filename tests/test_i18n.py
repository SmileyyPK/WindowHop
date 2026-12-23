import re
import string
from pathlib import Path

from windowhop import i18n
from windowhop.i18n import EN, PL, plural, set_language, t


def fields(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_both_languages_have_the_same_texts_and_placeholders():
    assert set(EN) == set(PL)
    for key in EN:
        assert EN[key] and PL[key] and fields(EN[key]) == fields(PL[key]), key


def test_every_key_used_in_the_code_exists():
    code = "\n".join(p.read_text("utf-8") for p in (Path(i18n.__file__).parent).rglob("*.py")
                     if p.name != "selfupdate.py")  # has its own texts
    used = set(re.findall(r'(?<![\w.])t\("([a-z_.]+)"[,)]', code))
    assert used and not used - set(EN)


def test_plural_and_fallback():
    set_language("pl")
    assert [plural("windows", n) for n in (1, 3, 5, 12, 22)] == ["1 okno", "3 okna", "5 okien", "12 okien", "22 okna"]
    set_language("de")
    assert t("settings") == "Settings"


def test_the_app_name_stays_the_same():
    assert "WindowHop" in PL["tray.open"] and "WindowHop" in PL["access.title"]
