"""Every test starts in English (the default language); tests about Polish switch it themselves."""
import pytest

from windowhop import i18n


@pytest.fixture(autouse=True)
def english_by_default():
    i18n.set_language("en")
    yield
    i18n.set_language("en")
