"""Every text of the interface, in English (default) and Polish. The app name is never translated."""

from __future__ import annotations

from typing import Any, Dict

DEFAULT_LANGUAGE = "en"
LANGUAGE_NAMES = {"en": "English", "pl": "Polski"}
_current = DEFAULT_LANGUAGE


def set_language(code: Any) -> str:
    global _current
    _current = code if code in STRINGS else DEFAULT_LANGUAGE
    return _current


def get_language() -> str:
    return _current


def t(key: str, /, **values: Any) -> str:
    text = STRINGS[_current].get(key) or STRINGS[DEFAULT_LANGUAGE].get(key, key)
    return text.format(**values) if values else text


def plural(key: str, n: int) -> str:
    if n == 1:
        form = "one"
    elif _current == "pl" and 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        form = "few"
    else:
        form = "many"
    return t(f"{key}.{form}", n=n)


EN: Dict[str, str] = {
    "windows.one": "{n} window",
    "windows.few": "{n} windows",
    "windows.many": "{n} windows",
    # switcher
    "search": "Search workspaces…",
    "save_new": "Save this desktop",
    "view.map": "Map",
    "view.list": "List",
    "undo": "Undo",
    "edit": "Edit",
    "settings": "Settings",
    "delete": "Delete",
    "switch": "Switch",
    "here": "You are here",
    "hint.switch": "switch",
    "hint.choose": "choose",
    "hint.close": "close",
    "empty.title": "Arrange your windows, then save them",
    "empty.text": "Open what you need for one task, put the windows where you like them and choose “Save this desktop”. "
                  "One shortcut brings all of it back.",
    "no_results": "No workspace is called “{query}”",
    "update_places": "Save the current positions",
    # permission (macOS)
    "access.title": "WindowHop needs one permission",
    "access.text": "macOS lets an app move other windows only with the Accessibility permission. WindowHop reads window "
                   "positions and titles, never what is inside them, and nothing leaves this Mac.",
    "access.again": "macOS asks again after every update of WindowHop. Turn the switch next to WindowHop on again. "
                    "Your workspaces are safe.",
    "access.button": "Open System Settings",
    "access.waiting": "This screen closes by itself once the permission is on.",
    # results
    "done": "{name}: {windows}",
    "undone": "Back to the previous layout",
    "undo.empty": "There is nothing to undo",
    "undo.short": "Undo",
    "report.nothing": "None of the windows from “{name}” is open on this desktop",
    "report.missing": "Not open on this desktop: {apps}",
    "report.guessed": "Check these windows, the match is not certain: {apps}",
    "report.adapted": "Fitted to the monitors connected now",
    "reason.protected": "{app} does not allow its window to be moved",
    "reason.busy": "{app} is not responding",
    "reason.gone": "{app} closed its window",
    "reason.stuck": "{app} did not move its window",
    "reason.fullscreen": "{app} is in full screen",
    "error.generic": "Something went wrong: {error}",
    "store.damaged": "The file with workspaces was damaged. The last good copy was loaded.",
    # editor
    "editor.new": "New workspace",
    "editor.edit": "Edit workspace",
    "editor.name": "Name",
    "editor.name_hint": "e.g. Code, Studying, Video",
    "editor.windows": "Windows in this workspace",
    "editor.none": "There are no windows on this desktop. Open some and try again.",
    "editor.untitled": "Untitled window",
    "editor.minimized": "minimized",
    "editor.closed": "not open now",
    "editor.which": "Which window is it?",
    "editor.use_now": "Save the positions the windows have now",
    "editor.save": "Save",
    "editor.cancel": "Cancel",
    "editor.err.name": "Give the workspace a name",
    "editor.err.taken": "There already is a workspace with this name",
    "editor.err.windows": "Choose at least one window",
    "editor.err.twice": "One window is chosen in two places",
    "delete.ask": "Delete “{name}”?",
    "delete.text": "Only the saved layout is deleted. Your windows stay open.",
    # settings
    "set.language": "Language",
    "set.hotkey": "Shortcut that opens WindowHop",
    "set.hotkey.press": "Press the new shortcut…",
    "set.hotkey.bad": "Use Ctrl, Alt or {super} with a letter, digit, arrow or F key",
    "set.hotkey.letter": "{keys} would block typing a Polish letter with the right Alt key",
    "set.hotkey.taken": "Another app already uses {keys}",
    "set.numbers": "Switch directly with {keys}",
    "set.numbers.text": "The first nine workspaces, in the order of the list.",
    "set.clear": "Minimize the other windows",
    "set.clear.text": "When off, windows from outside the workspace stay where they are.",
    "set.clear.mac": "Apps without any window in the workspace are hidden, which is faster. When off, other windows "
                     "stay where they are.",
    "set.remember": "Remember moved windows",
    "set.remember.text": "When you leave a workspace, its windows are saved where you left them.",
    "set.motion": "Turn off animations",
    "set.login": "Start when I log in",
    "set.login.error": "The system did not allow this change",
    "set.access": "Accessibility permission",
    "set.access.on": "On",
    "set.access.off": "Off: windows cannot be moved",
    "set.version": "Version {version}",
    "set.check": "Check for updates",
    "set.checking": "Checking…",
    "set.privacy": "Workspaces are stored only on this computer. The internet is used only to check for updates.",
    # tray
    "tray.open": "Open WindowHop",
    "tray.quit": "Quit WindowHop",
    "tray.hotkey_taken": "The shortcut {keys} is used by another app. Choose a different one in the settings.",
    # updates
    "update.available": "WindowHop {version} is available",
    "update.latest": "You have the latest version",
    "update.err.no_release": "There are no releases on GitHub yet.",
    "update.err.rate_limit": "GitHub is limiting requests for now. Try again later.",
    "update.err.http": "GitHub responded with error {code}.",
    "update.err.offline": "No connection to GitHub. Check your internet connection.",
    "update.err.no_version": "GitHub returned a release without a version number.",
    "update.err.failed": "Could not check for updates ({error}).",
}

PL: Dict[str, str] = {
    "windows.one": "{n} okno",
    "windows.few": "{n} okna",
    "windows.many": "{n} okien",
    "search": "Szukaj stanowiska…",
    "save_new": "Zapisz ten pulpit",
    "view.map": "Mapa",
    "view.list": "Lista",
    "undo": "Cofnij",
    "edit": "Edytuj",
    "settings": "Ustawienia",
    "delete": "Usuń",
    "switch": "Przełącz",
    "here": "Tu jesteś",
    "hint.switch": "przełącz",
    "hint.choose": "wybierz",
    "hint.close": "zamknij",
    "empty.title": "Ustaw okna, a potem je zapisz",
    "empty.text": "Otwórz to, czego potrzebujesz do jednego zadania, rozłóż okna po swojemu i wybierz „Zapisz ten "
                  "pulpit”. Jeden skrót przywróci całość.",
    "no_results": "Żadne stanowisko nie nazywa się „{query}”",
    "update_places": "Zapisz obecne pozycje",
    "access.title": "WindowHop potrzebuje jednej zgody",
    "access.text": "macOS pozwala przesuwać okna innych aplikacji tylko ze zgodą w Dostępności. WindowHop czyta pozycje "
                   "i tytuły okien, nigdy ich zawartość, i nic nie opuszcza tego Maca.",
    "access.again": "Po każdej aktualizacji WindowHop macOS pyta o zgodę ponownie. Włącz jeszcze raz przełącznik obok "
                    "WindowHop. Twoje stanowiska są bezpieczne.",
    "access.button": "Otwórz Ustawienia systemowe",
    "access.waiting": "Ten ekran zniknie sam, gdy włączysz zgodę.",
    "done": "{name}: {windows}",
    "undone": "Przywrócono poprzedni układ",
    "undo.empty": "Nie ma czego cofnąć",
    "undo.short": "Cofnij",
    "report.nothing": "Żadne okno z „{name}” nie jest otwarte na tym pulpicie",
    "report.missing": "Nie ma na tym pulpicie: {apps}",
    "report.guessed": "Sprawdź te okna, dopasowanie nie jest pewne: {apps}",
    "report.adapted": "Dopasowano do podłączonych teraz monitorów",
    "reason.protected": "{app} nie pozwala przesunąć swojego okna",
    "reason.busy": "{app} nie odpowiada",
    "reason.gone": "{app}: okno zostało zamknięte",
    "reason.stuck": "{app}: okno się nie przesunęło",
    "reason.fullscreen": "{app} działa na pełnym ekranie",
    "error.generic": "Coś poszło nie tak: {error}",
    "store.damaged": "Plik ze stanowiskami był uszkodzony. Wczytano ostatnią dobrą kopię.",
    "editor.new": "Nowe stanowisko",
    "editor.edit": "Edycja stanowiska",
    "editor.name": "Nazwa",
    "editor.name_hint": "np. Kod, Nauka, Montaż",
    "editor.windows": "Okna w tym stanowisku",
    "editor.none": "Na tym pulpicie nie ma okien. Otwórz jakieś i spróbuj ponownie.",
    "editor.untitled": "Okno bez tytułu",
    "editor.minimized": "zminimalizowane",
    "editor.closed": "teraz zamknięte",
    "editor.which": "Które to okno?",
    "editor.use_now": "Zapisz pozycje, które okna mają teraz",
    "editor.save": "Zapisz",
    "editor.cancel": "Anuluj",
    "editor.err.name": "Nazwij stanowisko",
    "editor.err.taken": "Stanowisko o tej nazwie już istnieje",
    "editor.err.windows": "Wybierz przynajmniej jedno okno",
    "editor.err.twice": "Jedno okno jest wybrane w dwóch miejscach",
    "delete.ask": "Usunąć „{name}”?",
    "delete.text": "Usuniesz tylko zapisany układ. Okna zostaną otwarte.",
    "set.language": "Język",
    "set.hotkey": "Skrót otwierający WindowHop",
    "set.hotkey.press": "Naciśnij nowy skrót…",
    "set.hotkey.bad": "Użyj Ctrl, Alt lub {super} z literą, cyfrą, strzałką albo klawiszem F",
    "set.hotkey.letter": "{keys} zablokowałby pisanie polskiej litery z prawym Altem",
    "set.hotkey.taken": "Skrótu {keys} używa już inna aplikacja",
    "set.numbers": "Przełączaj od razu przez {keys}",
    "set.numbers.text": "Dziewięć pierwszych stanowisk, w kolejności z listy.",
    "set.clear": "Minimalizuj pozostałe okna",
    "set.clear.text": "Po wyłączeniu okna spoza stanowiska zostają na swoich miejscach.",
    "set.clear.mac": "Aplikacje bez okien w stanowisku są ukrywane, bo to szybsze. Po wyłączeniu pozostałe okna zostają "
                     "na swoich miejscach.",
    "set.remember": "Pamiętaj przesunięte okna",
    "set.remember.text": "Gdy opuszczasz stanowisko, zapisuje okna tam, gdzie je zostawisz.",
    "set.motion": "Wyłącz animacje",
    "set.login": "Uruchamiaj przy logowaniu",
    "set.login.error": "System nie pozwolił na tę zmianę",
    "set.access": "Zgoda w Dostępności",
    "set.access.on": "Włączona",
    "set.access.off": "Wyłączona: nie da się przesuwać okien",
    "set.version": "Wersja {version}",
    "set.check": "Sprawdź aktualizacje",
    "set.checking": "Sprawdzam…",
    "set.privacy": "Stanowiska są zapisane tylko na tym komputerze. Internet służy wyłącznie do sprawdzania aktualizacji.",
    "tray.open": "Otwórz WindowHop",
    "tray.quit": "Zakończ WindowHop",
    "tray.hotkey_taken": "Skrótu {keys} używa inna aplikacja. Wybierz inny w ustawieniach.",
    "update.available": "Jest WindowHop {version}",
    "update.latest": "Masz najnowszą wersję",
    "update.err.no_release": "Na GitHubie nie ma jeszcze żadnego wydania.",
    "update.err.rate_limit": "GitHub chwilowo ograniczył liczbę zapytań. Spróbuj później.",
    "update.err.http": "GitHub odpowiedział błędem {code}.",
    "update.err.offline": "Brak połączenia z GitHubem. Sprawdź internet.",
    "update.err.no_version": "GitHub zwrócił wydanie bez numeru wersji.",
    "update.err.failed": "Nie udało się sprawdzić aktualizacji ({error}).",
}

STRINGS = {"en": EN, "pl": PL}
