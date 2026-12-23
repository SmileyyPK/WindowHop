import json

import pytest

from fakes import LAPTOP, MONITOR, FakeBackend, window
from windowhop.engine import Engine
from windowhop.geometry import Rect, fit, place, resolve, setup_key
from windowhop.match import match
from windowhop.model import Slot, Store, Workspace

CODE, DOCS, FILM, CHAT = "code", "docs", "film", "chat"


def desktop(**more):
    return FakeBackend([window(CODE, "editor", "main.py", Rect(0, 25, 700, 800)),
                        window(DOCS, "browser", "Docs", Rect(700, 25, 740, 800)),
                        window(FILM, "player", "Film", Rect(200, 200, 900, 500)),
                        window(CHAT, "browser", "Chat", Rect(300, 300, 500, 400))], **more)


def capture(backend, name, *tokens):
    return Workspace.capture(name, [w for w in backend.windows() if w.token in tokens], backend.displays())


def state(backend):
    return {w.token: (w.rect, w.minimized, w.hidden) for w in backend.windows()}


def test_switch_places_windows_and_minimizes_the_rest():
    b = desktop()
    space, engine = capture(b, "Work", CODE, DOCS), Engine(b)
    for w in b.windows():
        b.move(w, Rect(5, 30, 300, 300))
    report = engine.switch(space, b.displays())
    now = {w.token: w for w in b.windows()}
    assert report.clean and report.moved == 2 and report.cleared == 2
    assert now[CODE].rect == Rect(0, 25, 700, 800) and now[DOCS].rect == Rect(700, 25, 740, 800)
    assert now[FILM].minimized and now[CHAT].minimized
    assert now[CODE].focused and engine.current == space.id


def test_other_windows_can_stay():
    b = desktop()
    report = Engine(b).switch(capture(b, "Work", CODE), b.displays(), clear_others=False)
    assert report.cleared == 0 and not any(w.minimized for w in b.windows())


def test_macos_hides_whole_apps_but_only_minimizes_windows_of_a_used_app():
    b = desktop(hides_apps=True)
    Engine(b).switch(capture(b, "Work", CODE, DOCS), b.displays())
    now = {w.token: w for w in b.windows()}
    assert now[FILM].hidden and not now[FILM].minimized
    assert now[CHAT].minimized and not now[CHAT].hidden


def test_undo_restores_everything():
    b = desktop(hides_apps=True)
    engine, film = Engine(b), capture(b, "Film", FILM)
    before, order = state(b), list(b.order)
    engine.switch(film, b.displays())
    assert state(b) != before
    engine.undo()
    assert state(b) == before and b.order == order and engine.current == ""
    assert engine.undo() is None


def test_nothing_happens_when_no_window_is_open():
    b = desktop()
    space = capture(b, "Film", FILM)
    b.close(FILM)
    before, engine = state(b), Engine(b)
    report = engine.switch(space, b.displays())
    assert [s.title for s in report.missing] == ["Film"] and state(b) == before
    assert engine.undo() is None


def test_one_window_that_refuses_does_not_stop_the_others():
    b = desktop()
    space = capture(b, "Work", CODE, DOCS)
    b.broken[DOCS] = "protected"
    report = Engine(b).switch(space, b.displays())
    assert report.failed == [("Browser", "protected")] and report.moved == 1


def test_an_app_with_a_minimum_size_is_not_an_error():
    b = desktop()
    space = capture(b, "Work", CODE)
    b.minimum[CODE] = (900, 100)
    assert Engine(b).switch(space, b.displays()).clean


def test_leaving_a_workspace_remembers_moved_windows():
    b = desktop()
    engine, work, film = Engine(b), capture(b, "Work", CODE, DOCS), capture(b, "Film", FILM)
    engine.switch(work, b.displays())
    b.move(b._get(CODE), Rect(50, 60, 500, 500))
    engine.switch(film, b.displays(), leaving=work)
    engine.switch(work, b.displays(), leaving=film)
    assert b._get(CODE).rect == Rect(50, 60, 500, 500)


def test_minimizing_a_window_before_leaving_does_not_change_the_layout():
    b = desktop()
    engine, work, film = Engine(b), capture(b, "Work", CODE, DOCS), capture(b, "Film", FILM)
    engine.switch(work, b.displays())
    old = work.layouts[setup_key(b.displays())].rects()
    b._get(CODE).minimized = True
    engine.switch(film, b.displays(), leaving=work)
    assert work.layouts[setup_key(b.displays())].rects() == old


def test_a_window_can_belong_to_two_workspaces():
    b = desktop()
    engine, one = Engine(b), capture(b, "One", CODE, DOCS)
    b.move(b._get(DOCS), Rect(10, 40, 400, 400))
    two = capture(b, "Two", FILM, DOCS)
    engine.switch(one, b.displays())
    assert b._get(DOCS).rect == Rect(700, 25, 740, 800)
    engine.switch(two, b.displays())
    assert b._get(DOCS).rect == Rect(10, 40, 400, 400)


# ---------- monitors ----------

def test_unplugging_the_monitor_brings_windows_onto_the_laptop():
    b = desktop(displays=(LAPTOP, MONITOR))
    b.move(b._get(CODE), Rect(2000, 100, 1900, 1200))
    space = capture(b, "Work", CODE)
    b.screens = [LAPTOP]
    report = Engine(b).switch(space, b.displays())
    r = b._get(CODE).rect
    assert report.adapted and r.x >= 0 and r.right <= 1440 and r.y >= 25 and r.bottom <= 825


def test_each_set_of_monitors_keeps_its_own_layout():
    b = desktop(displays=(LAPTOP, MONITOR))
    b.move(b._get(CODE), Rect(2000, 100, 1200, 900))
    space, engine = capture(b, "Work", CODE), Engine(b)
    film = capture(b, "Film", FILM)
    b.screens = [LAPTOP]
    engine.switch(space, b.displays())
    b.move(b._get(CODE), Rect(0, 25, 720, 800))
    engine.switch(film, b.displays(), leaving=space)
    b.screens = [LAPTOP, MONITOR]
    engine.switch(space, b.displays())
    assert b._get(CODE).rect == Rect(2000, 100, 1200, 900)
    b.screens = [LAPTOP]
    engine.switch(space, b.displays())
    assert b._get(CODE).rect == Rect(0, 25, 720, 800)
    assert len(space.layouts) == 2


def test_place_and_resolve_round_trip():
    for rect in (Rect(3, 28, 701, 333), Rect(-7, 25, 734, 807), Rect(1501, 17, 1999, 1013)):
        assert resolve(place(rect, [LAPTOP, MONITOR]), [LAPTOP, MONITOR])[0] == rect


def test_a_window_saved_off_screen_is_brought_back():
    lost = place(Rect(-5000, -5000, 400, 300), [LAPTOP])
    r = resolve(lost, [LAPTOP])[0]
    assert r.x >= 0 and r.y >= 25 and r.right <= 1440


def test_fit_shrinks_only_when_needed():
    assert fit(Rect(-50, 0, 3000, 200), LAPTOP.work) == Rect(0, 25, 1440, 200)


# ---------- matching ----------

def slots(*pairs):
    return [Slot(app, app.title(), title=title) for app, title in pairs]


def test_after_a_restart_titles_decide():
    s = slots(("browser", "Docs - Python"), ("browser", "Mail"))
    m = match(s, [window("1", "browser", "Mail"), window("2", "browser", "Docs - Python")])
    assert [m.windows[x.id].token for x in s] == ["2", "1"] and not m.guessed


def test_the_only_window_of_an_app_matches_whatever_its_title():
    s = slots(("editor", "main.py"))
    m = match(s, [window("1", "editor", "Welcome"), window("2", "browser", "main.py")])
    assert m.windows[s[0].id].token == "1" and not m.guessed


def test_unclear_matches_are_reported():
    s = slots(("browser", "News"), ("browser", "Shop"))
    m = match(s, [window("1", "browser", "New Tab"), window("2", "browser", "New Tab")])
    assert len(m.windows) == 2 and m.guessed


def test_nearly_equal_titles_are_unclear():
    s = slots(("browser", "Document 1"))
    m = match(s, [window("2", "browser", "Document 2"), window("3", "browser", "Document 3")])
    assert m.guessed == [s[0].id]


def test_one_window_is_never_used_twice():
    s = slots(("browser", "A"), ("browser", "A"))
    m = match(s, [window("1", "browser", "A")])
    assert len(m.windows) == 1 and len(m.missing) == 1


# ---------- saving ----------

def test_store_round_trip_and_backup(tmp_path):
    b, store = desktop(displays=(LAPTOP, MONITOR)), Store(tmp_path)
    space = capture(b, "Zażółć", CODE, DOCS)
    store.add(space)
    assert Store(tmp_path).items == [space]
    store.save()
    store.path.write_text("{broken", encoding="utf-8")
    again = Store(tmp_path)
    assert again.items == [space] and again.damaged
    again.save()
    assert json.loads(store.path.read_text(encoding="utf-8"))["format"] == 1


def test_removing_a_slot_cleans_the_layouts():
    b = desktop()
    space = capture(b, "Work", CODE, DOCS)
    first = space.slots[0].id
    space.remove_slot(first)
    assert space.active == space.slots[0].id
    assert all(first not in l.places for l in space.layouts.values())


@pytest.mark.parametrize("reason", ["busy", "gone", "stuck"])
def test_reasons_are_passed_on(reason):
    b = desktop()
    space = capture(b, "Work", CODE)
    b.broken[CODE] = reason
    assert Engine(b).switch(space, b.displays()).failed == [("Editor", reason)]
