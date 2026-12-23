import time

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fakes import LAPTOP, FakeBackend, window
from windowhop import i18n
from windowhop.app import App
from windowhop.config import Config
from windowhop.geometry import Rect
from windowhop.hotkeys import blocks_letter, parse, pretty
from windowhop.model import Store, Workspace
from windowhop.ui import editor as editor_module
from windowhop.ui.editor import Editor, apply
from windowhop.ui.mapview import HEIGHT, WIDTH, direction, next_spot
from windowhop.ui.switcher import search


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def desktop():
    return FakeBackend([window("code", "editor", "main.py", Rect(0, 25, 700, 800)),
                        window("docs", "browser", "Docs", Rect(700, 25, 740, 800)),
                        window("film", "player", "Film", Rect(200, 200, 900, 500))])


@pytest.fixture
def app(qapp, desktop, tmp_path):
    config = Config(tmp_path)
    config.set("reduce_motion", True)
    app = App(config, desktop, shortcuts=False)
    for name, tokens in (("Work", ("code", "docs")), ("Film", ("film",))):
        app.store.add(Workspace.capture(name, [w for w in desktop.windows() if w.token in tokens], [LAPTOP]))
    yield app
    for w in (app.switcher, app.toast, app.settings, app.editor):
        if w is not None:
            w.close()
    app.tray.hide()


def settle(app):
    for _ in range(200):
        QApplication.processEvents()
        if not app.busy:
            break
        time.sleep(.01)
    QApplication.processEvents()


def test_enter_switches_and_the_shortcut_goes_back_and_forth(app, desktop):
    app.open_switcher()
    QTest.keyClick(app.switcher.input, Qt.Key_Return)
    settle(app)
    assert app.engine.current == app.store.items[0].id and desktop._get("film").minimized
    assert not app.switcher.isVisible()
    app.open_switcher()
    assert app.switcher.selected == app.store.items[1].id
    QTest.keyClick(app.switcher.input, Qt.Key_Return)
    settle(app)
    assert app.engine.current == app.store.items[1].id and not desktop._get("film").minimized


def test_typing_finds_a_workspace(app):
    app.open_switcher()
    QTest.keyClicks(app.switcher.input, "fil")
    QTest.keyClick(app.switcher.input, Qt.Key_Return)
    settle(app)
    assert app.engine.current == app.store.items[1].id


def test_escape_clears_then_closes(app):
    app.open_switcher()
    QTest.keyClicks(app.switcher.input, "zzz")
    assert app.switcher.pages.currentIndex() == 2
    QTest.keyClick(app.switcher.input, Qt.Key_Return)
    assert not app.busy
    QTest.keyClick(app.switcher.input, Qt.Key_Escape)
    assert app.switcher.isVisible() and app.switcher.input.text() == ""
    QTest.keyClick(app.switcher.input, Qt.Key_Escape)
    assert not app.switcher.isVisible()


def test_undo_from_the_keyboard(app, desktop):
    app.switch_to(app.store.items[0].id)
    settle(app)
    app.open_switcher()
    QTest.keyClick(app.switcher.input, Qt.Key_Z, Qt.ControlModifier)
    settle(app)
    assert not desktop._get("film").minimized and app.engine.current == ""


def test_tab_changes_the_view_and_remembers_it(app):
    app.open_switcher()
    QTest.keyClick(app.switcher.input, Qt.Key_Tab)
    assert app.config.get("view") == "list" and app.switcher.pages.currentWidget() is app.switcher.list
    QTest.keyClick(app.switcher.input, Qt.Key_Down)
    assert app.switcher.selected == app.store.items[1].id


def test_moved_windows_are_saved_on_leaving(app, desktop, tmp_path):
    app.switch_to(app.store.items[0].id)
    settle(app)
    desktop._get("code").rect = Rect(10, 40, 333, 444)
    app.switch_to(app.store.items[1].id)
    settle(app)
    app.switch_to(app.store.items[0].id)
    settle(app)
    assert desktop._get("code").rect == Rect(10, 40, 333, 444)
    assert Rect(10, 40, 333, 444) in next(iter(Store(tmp_path).items[0].layouts.values())).rects().values()


def test_remembering_can_be_turned_off(app, desktop):
    app.config.set("remember", False)
    app.switch_to(app.store.items[0].id)
    settle(app)
    desktop._get("code").rect = Rect(10, 40, 333, 444)
    app.switch_to(app.store.items[1].id)
    settle(app)
    app.switch_to(app.store.items[0].id)
    settle(app)
    assert desktop._get("code").rect == Rect(0, 25, 700, 800)


def test_saving_a_new_workspace(app):
    app.new_workspace()
    settle(app)
    editor = app.editor
    editor.save.click()
    assert editor.error.text() == i18n.t("editor.err.name")
    editor.name.setText("work")
    editor.save.click()
    assert editor.error.text() == i18n.t("editor.err.taken")
    editor.name.setText("  All   windows ")
    editor.save.click()
    assert app.store.items[-1].name == "All windows" and len(app.store.items[-1].slots) == 3
    assert app.engine.current == app.store.items[-1].id


def test_editing_removes_and_adds_windows(app, desktop, qapp):
    work = app.store.items[0]
    editor = Editor(work, desktop.windows(), [])
    rows = {(r.window or r.slot).title: r for r in editor.rows}
    rows["Docs"].switch.setChecked(False)
    rows["Film"].switch.setChecked(True)
    keep = rows["main.py"].slot.id
    apply(editor.choice(), work, [LAPTOP])
    assert {s.title for s in work.slots} == {"main.py", "Film"} and work.slots[0].id == keep
    rects = next(iter(work.layouts.values())).rects()
    assert set(rects) == {s.id for s in work.slots} and Rect(200, 200, 900, 500) in rects.values()
    editor.close()


def test_the_user_can_say_which_window_it_is(app, desktop):
    desktop.open(window("docs2", "browser", "Shop"))
    work = app.store.items[0]
    editor = Editor(work, desktop.windows(), [])
    row = next(r for r in editor.rows if r.slot and r.slot.app_id == "browser")
    row.combo.setCurrentIndex(row.combo.findText("Shop"))
    apply(editor.choice(), work, [LAPTOP])
    assert next(s for s in work.slots if s.app_id == "browser").token == "docs2"
    editor.close()


def test_delete_asks_first(app, monkeypatch):
    first = app.store.items[0].id
    monkeypatch.setattr("windowhop.app.confirm_delete", lambda *_: False)
    app.delete_workspace(first)
    assert len(app.store.items) == 2
    monkeypatch.setattr("windowhop.app.confirm_delete", lambda *_: True)
    app.delete_workspace(first)
    assert [w.name for w in app.store.items] == ["Film"]
    assert editor_module.confirm_delete is not None


def test_without_permission_nothing_is_moved(app, desktop, monkeypatch):
    monkeypatch.setattr(desktop, "has_access", lambda: False)
    app.switch_to(app.store.items[0].id)
    assert not app.busy and app.switcher.access_needed and app.switcher.message_title.text() == i18n.t("access.title")
    monkeypatch.setattr(desktop, "has_access", lambda: True)
    app._access_poll()
    assert not app.switcher.access_needed


def test_after_an_update_the_permission_text_changes(qapp, desktop, tmp_path, monkeypatch):
    config = Config(tmp_path)
    config.set("access_version", "0.0.1")
    monkeypatch.setattr(desktop, "has_access", lambda: False)
    app = App(config, desktop, shortcuts=False)
    assert app.lost_access
    app.tray.hide()


def test_an_error_does_not_leave_the_app_busy(app, desktop, monkeypatch):
    monkeypatch.setattr(desktop, "windows", lambda: 1 / 0)
    app.switch_to(app.store.items[0].id)
    settle(app)
    assert not app.busy and "ZeroDivisionError" in app.toast.details.text()


def test_language_changes_everywhere(app):
    app.settings.open()
    app.settings._set_language("pl")
    QApplication.processEvents()
    assert app.switcher.save_button.text() == "Zapisz ten pulpit" and "Ustawienia" in app.settings.windowTitle()


def test_messages_from_a_second_start(app):
    app.on_message("settings language=pl")
    assert app.settings.isVisible() and i18n.get_language() == "pl"


def test_map_arrows_and_free_places():
    points = {"right": QPointF(300, 0), "far": QPointF(900, 0), "below": QPointF(0, 300)}
    assert direction(QPointF(0, 0), points, 1, 0) == "right"
    assert direction(QPointF(0, 0), points, 0, 1) == "below"
    assert direction(QPointF(0, 0), points, -1, 0) is None
    items = []
    for i in range(7):
        w = Workspace(str(i))
        w.map_x, w.map_y = next_spot(items)
        assert all(abs(w.map_x - o.map_x) >= WIDTH or abs(w.map_y - o.map_y) >= HEIGHT for o in items)
        items.append(w)


def test_search_order(desktop):
    items = [Workspace("My code"), Workspace("Code"), Workspace("Barcode"),
             Workspace.capture("Film", [w for w in desktop.windows() if w.token == "code"], [LAPTOP])]
    assert [next(w.name for w in items if w.id == i) for i in search(items, "code")] == ["Code", "My code", "Barcode"]
    assert search(items, "editor") == [items[3].id]


def test_shortcut_text():
    assert parse("Alt+Ctrl+W") == (["ctrl", "alt"], "w")
    for bad in ("w", "shift+w", "ctrl+", "ctrl+nope", ""):
        with pytest.raises(ValueError):
            parse(bad)
    assert pretty("ctrl+alt+w", mac=False) == "Ctrl+Alt+W" and pretty("ctrl+alt+w", mac=True) == "⌃ ⌥ W"


def test_shortcuts_that_would_block_polish_letters():
    assert blocks_letter("ctrl+alt+n", windows=True) and not blocks_letter("ctrl+alt+n", windows=False)
    assert not blocks_letter("ctrl+alt+d", windows=True)
