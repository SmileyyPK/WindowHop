"""WindowHop itself: tray icon, shortcuts, and the thread that moves windows."""

from __future__ import annotations

import sys
import threading
import webbrowser
from typing import Callable, List, Optional

from PySide6.QtCore import QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import APP_NAME, REPO, __version__, autostart, i18n, selfupdate, system, updates
from .backend import Backend, WindowError, create
from .config import Config
from .engine import Engine, Report
from .hotkeys import Hotkeys, pretty
from .hub import HubArgs
from .hub import parse as parse_hub_args
from .i18n import plural, t
from .model import Store, Workspace
from .theme import font, load_fonts, style
from .ui.common import brand_icon
from .ui.editor import Choice, Editor, apply, confirm_delete
from .ui.settings import Settings
from .ui.switcher import Switcher, Toast

SERVER = "WindowHop-single-instance"
NUMBER_KEYS = "ctrl+alt+{}"


def report_lines(report: Report) -> List[str]:
    """The details of a switch that did not go perfectly."""
    lines = [t("reason." + reason, app=app) for app, reason in dict.fromkeys(report.failed)]
    for key, slots in (("report.missing", report.missing), ("report.guessed", report.guessed)):
        if slots:
            lines.append(t(key, apps=", ".join(dict.fromkeys(s.app_name for s in slots))))
    return lines


class App(QObject):
    finished = Signal(object, object, object)   # callback, result, error
    hotkey = Signal(str)
    update_checked = Signal(object, object, bool)
    self_update = Signal(str, str)

    def __init__(self, config: Config, backend: Optional[Backend] = None, shortcuts: bool = True) -> None:
        super().__init__()
        self.config = config
        self.backend = backend or create()
        self.engine, self.store = Engine(self.backend), Store(config.folder)
        self.busy = False
        self.editor: Optional[Editor] = None
        self.release: Optional[updates.Release] = None

        self.finished.connect(self._finish, Qt.QueuedConnection)
        self.hotkey.connect(self.on_hotkey, Qt.QueuedConnection)
        self.update_checked.connect(self._on_update, Qt.QueuedConnection)
        self.self_update.connect(self._on_self_update, Qt.QueuedConnection)
        selfupdate.language = i18n.get_language

        self.switcher, self.toast = Switcher(), Toast()
        for signal, slot in ((self.switcher.switch, self.switch_to), (self.switcher.create_new, self.new_workspace),
                             (self.switcher.edit, self.edit_workspace), (self.switcher.delete, self.delete_workspace),
                             (self.switcher.update_places, self.save_places), (self.switcher.undo, self.undo),
                             (self.switcher.settings, self.open_settings), (self.switcher.access, self.ask_access),
                             (self.switcher.map_moved, self.store.save), (self.toast.undo, self.undo),
                             (self.switcher.view_changed, lambda view: config.set("view", view))):
            signal.connect(slot)
        self.settings = Settings(config, self.set_hotkey, self.backend.has_access)
        self.settings.changed.connect(self.on_setting)
        self.settings.hotkey_recording.connect(self._pause_hotkeys)
        self.settings.access.connect(self.ask_access)
        self.settings.check_updates.connect(lambda: self.check_updates(manual=True))
        self.settings.install_update.connect(self.install_update)

        self.tray = QSystemTrayIcon(brand_icon(), self)
        self.tray.setToolTip(APP_NAME)
        self.menu = QMenu()
        self.menu.setFont(font(13))
        self.menu.aboutToShow.connect(self.build_menu)
        self.build_menu()
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._tray_clicked)
        self.tray.show()

        self._access_timer = QTimer(self, interval=1000, timeout=self._access_poll)
        self.lost_access = False
        self._check_access_after_update()
        self.hotkeys = Hotkeys(self.hotkey.emit) if shortcuts else None
        if self.apply_hotkeys():
            QTimer.singleShot(1500, lambda: self.toast.show_message(
                APP_NAME, [t("tray.hotkey_taken", keys=pretty(config.get("hotkey")))]))
        if self.store.damaged:
            QTimer.singleShot(1500, lambda: self.toast.show_message(APP_NAME, [t("store.damaged")]))
        if updates.auto_check_allowed():
            self.check_updates()

    # ---------- background work ----------

    def run(self, job: Callable, done: Callable) -> bool:
        """Runs `job` outside the interface thread; one at a time."""
        if self.busy:
            return False
        self.busy = True

        def work() -> None:
            result = error = None
            try:
                with self.backend.session():
                    result = job()
            except Exception as exc:
                error = exc
            self.finished.emit(done, result, error)

        threading.Thread(target=work, name="windows", daemon=True).start()
        return True

    def _finish(self, done: Callable, result, error) -> None:
        self.busy = False
        if error is None:
            done(result)
        elif isinstance(error, WindowError) and not self.backend.has_access():
            self.open_switcher()
        else:
            name = error.__class__.__name__ + (f": {error}" if str(error) else "")
            self.toast.show_message(APP_NAME, [t("error.generic", error=name)])

    # ---------- workspaces ----------

    def switch_to(self, workspace_id: str) -> None:
        workspace = self.store.get(workspace_id)
        if workspace is None:
            return
        if not self.backend.has_access():
            self.open_switcher()
            return
        displays = self.backend.displays()
        leaving = self.store.get(self.engine.current) if self.config.get("remember") else None
        if leaving is workspace:   # choosing the workspace you are in tidies it up
            leaving = None
        self.run(lambda: self.engine.switch(workspace, displays, self.config.get("clear_others"), leaving),
                 lambda report: self._switched(workspace, report))

    def _switched(self, workspace: Workspace, report: Report) -> None:
        self.store.save()
        if len(report.missing) == len(workspace.slots):
            self.toast.show_message(t("report.nothing", name=workspace.name), seconds=5)
            return
        lines = report_lines(report)
        if report.adapted:
            lines.append(t("report.adapted"))
        self.toast.show_message(t("done", name=workspace.name, windows=plural("windows", report.moved)), lines, True)

    def undo(self) -> None:
        self.switcher.hide()

        def done(report: Optional[Report]) -> None:
            if report is None:
                self.toast.show_message(t("undo.empty"))
            else:
                self.toast.show_message(t("undone"), report_lines(report))
        self.run(self.engine.undo, done)

    def new_workspace(self) -> None:
        self._open_editor(None)

    def edit_workspace(self, workspace_id: str) -> None:
        workspace = self.store.get(workspace_id)
        if workspace:
            self._open_editor(workspace)

    def _open_editor(self, workspace: Optional[Workspace]) -> None:
        if not self.backend.has_access():
            self.open_switcher()
            return
        displays = self.backend.displays()

        def show(windows) -> None:
            if self.editor is not None:
                self.editor.close()
            taken = [w.name for w in self.store.items if w is not workspace]
            editor = self.editor = Editor(workspace, windows, taken)
            editor.saved.connect(lambda choice: self._save(choice, workspace, displays))
            editor.delete.connect(lambda: self.delete_workspace(workspace.id))
            editor.destroyed.connect(lambda: setattr(self, "editor", None) if self.editor is editor else None)
            editor.open_in_front()

        self.switcher.hide()
        self.run(self.engine.windows, show)

    def _save(self, choice: Choice, workspace: Optional[Workspace], displays) -> None:
        saved = apply(choice, workspace, displays)
        if workspace is None:
            from .ui.mapview import next_spot
            saved.map_x, saved.map_y = next_spot(self.store.items)
            self.store.add(saved)
            self.engine.current = saved.id   # the desktop looks like this right now
        else:
            self.store.save()
        self.apply_hotkeys()
        self.toast.show_message(t("done", name=saved.name, windows=plural("windows", len(saved.slots))))

    def save_places(self, workspace_id: str) -> None:
        workspace, displays = self.store.get(workspace_id), self.backend.displays()
        if workspace is None:
            return
        from .match import match

        def done(windows) -> None:
            found = match(workspace.slots, windows)
            workspace.update_places({k: w for k, w in found.windows.items() if k not in found.guessed}, displays)
            self.store.save()
            self.toast.show_message(t("done", name=workspace.name, windows=plural("windows", len(found.windows))))
        self.switcher.hide()
        self.run(self.engine.windows, done)

    def delete_workspace(self, workspace_id: str) -> None:
        workspace = self.store.get(workspace_id)
        self.switcher.hide()
        if workspace and confirm_delete(workspace.name, self.editor):
            self.store.remove(workspace_id)
            if self.engine.current == workspace_id:
                self.engine.current = ""
            if self.editor is not None:
                self.editor.close()
            self.apply_hotkeys()

    # ---------- windows of the app ----------

    def open_switcher(self) -> None:
        access = self.backend.has_access()
        self.switcher.animate = not (self.config.get("reduce_motion") or system.reduce_motion())
        self.switcher.set_access(not access, self.lost_access)
        self.switcher.load(self.store.items, self.backend.displays(), self.engine.current, bool(self.engine.history),
                           self.config.get("view"))
        self.switcher.open()
        if not access:
            self._access_timer.start()

    def toggle_switcher(self) -> None:
        if self.switcher.isVisible() and self.switcher.isActiveWindow():
            self.switcher.hide()
        else:
            self.open_switcher()

    def open_settings(self) -> None:
        self.switcher.hide()
        self.settings.open()

    def on_setting(self, key: str) -> None:
        if key == "language":
            i18n.set_language(self.config.get("language"))
            self.switcher.retranslate()
            QTimer.singleShot(0, self.settings.build)   # not while its own language list is still open
        elif key == "number_keys":
            self.apply_hotkeys()

    # ---------- shortcuts ----------

    def apply_hotkeys(self) -> List[str]:
        """Registers the shortcuts; returns the ones already taken."""
        if self.hotkeys is None:
            return []
        wanted = {"open": self.config.get("hotkey")}
        if self.config.get("number_keys"):
            wanted.update({str(n): NUMBER_KEYS.format(n) for n in range(1, min(9, len(self.store.items)) + 1)})
        return [name for name in self.hotkeys.set(wanted) if name == "open"]

    def _pause_hotkeys(self, recording: bool) -> None:
        if self.hotkeys is not None:
            self.hotkeys.stop() if recording else self.apply_hotkeys()

    def set_hotkey(self, text: str) -> bool:
        old = self.config.get("hotkey")
        self.config.set("hotkey", text)
        if self.apply_hotkeys():
            self.config.set("hotkey", old)
            self.apply_hotkeys()
            return False
        return True

    def on_hotkey(self, name: str) -> None:
        if name == "open":
            self.toggle_switcher()
        elif name.isdigit() and int(name) <= len(self.store.items):
            self.switcher.hide()
            self.switch_to(self.store.items[int(name) - 1].id)

    # ---------- permission (macOS) ----------

    def _check_access_after_update(self) -> None:
        if self.backend.has_access():
            if self.config.get("access_version") != __version__:
                self.config.set("access_version", __version__)
        elif self.config.get("access_version") not in ("", __version__):
            self.lost_access = True
            system.forget_old_access()

    def ask_access(self) -> None:
        self.backend.request_access()
        system.open_access_settings()
        self._access_timer.start()

    def _access_poll(self) -> None:
        if self.backend.has_access():
            self._access_timer.stop()
            self.lost_access = False
            self.config.set("access_version", __version__)
            if self.settings.isVisible():
                self.settings.build()
            self.open_switcher()
        elif not self.switcher.isVisible() and not self.settings.isVisible():
            self._access_timer.stop()

    # ---------- tray ----------

    def build_menu(self) -> None:
        self.menu.clear()
        self.menu.addAction(f"{t('tray.open')}   {pretty(self.config.get('hotkey'))}", self.open_switcher)
        self.menu.addSeparator()
        for item in self.store.items[:12]:
            action = self.menu.addAction(item.name, lambda i=item.id: self.switch_to(i))
            action.setCheckable(True)
            action.setChecked(item.id == self.engine.current)
        if self.store.items:
            self.menu.addSeparator()
        self.menu.addAction(t("save_new") + "…", self.new_workspace)
        self.menu.addAction(t("undo"), self.undo).setEnabled(bool(self.engine.history))
        self.menu.addSeparator()
        if self.release:
            self.menu.addAction(selfupdate.t("install_version", version=self.release.version), self.install_update)
        self.menu.addAction(t("settings") + "…", self.open_settings)
        self.menu.addAction(t("tray.quit"), self.quit)

    def _tray_clicked(self, reason) -> None:
        if reason == QSystemTrayIcon.Trigger and not system.IS_MAC:   # on macOS a click opens the menu
            self.open_switcher()

    # ---------- updates ----------

    def check_updates(self, manual: bool = False) -> None:
        if manual:
            self.settings.show_update(t("set.checking"), busy=True)
        updates.check_in_background(REPO, APP_NAME, __version__,
                                    lambda found, error: self.update_checked.emit(found, error, manual),
                                    delay=0 if manual else 4)

    def _on_update(self, found: Optional[updates.Release], error: Optional[str], manual: bool) -> None:
        self.release = found
        if found:
            self.settings.show_update(t("update.available", version=found.version), True, selfupdate.t("install"))
        elif manual:
            self.settings.show_update(error or t("update.latest"))

    def install_update(self) -> None:
        if not self.release:
            return
        emit = self.self_update.emit
        selfupdate.update_or_open(self.release, webbrowser.open, lambda text: emit("status", text),
                                  lambda: emit("quit", ""), on_failed=lambda text: emit("failed", text))

    def _on_self_update(self, kind: str, text: str) -> None:
        if kind == "quit":
            self.quit()
        elif kind == "failed":
            self.settings.show_update(text, True, selfupdate.t("install"))
            self.toast.show_message(APP_NAME, [text])
        else:
            self.settings.show_update(text, busy=True)
            self.toast.show_message(text)

    def quit(self) -> None:
        if self.hotkeys is not None:
            self.hotkeys.stop()
        self.tray.hide()
        QApplication.quit()

    # ---------- a second start ----------

    def on_message(self, text: str) -> None:
        for word in text.split():
            if word.startswith("language="):
                self.config.set("language", word.split("=", 1)[1])
                self.on_setting("language")
        self.open_settings() if "settings" in text.split() else self.open_switcher()


def apply_hub_args(args: List[str], config: Config) -> HubArgs:
    """SmileyyHub starts modules with --language en|pl (saved like a choice in the settings) and --settings."""
    hub = parse_hub_args(args)
    if hub.language and config.get("language") != hub.language:
        config.set("language", hub.language)
    return hub


def _tell_running(message: str) -> bool:
    """Is WindowHop running already? Then it gets the message and this copy can end."""
    socket = QLocalSocket()
    socket.connectToServer(SERVER)
    if not socket.waitForConnected(300):
        return False
    socket.write(message.encode())
    socket.waitForBytesWritten(500)
    socket.disconnectFromServer()
    return True


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    if "--selftest" in argv:
        from .selftest import selftest
        return selftest()
    qapp = QApplication(argv[:1])
    qapp.setApplicationName(APP_NAME)
    qapp.setApplicationVersion(__version__)
    qapp.setWindowIcon(QIcon(brand_icon()))
    qapp.setQuitOnLastWindowClosed(False)
    config = Config()
    hub = apply_hub_args(argv[1:], config)
    i18n.set_language(config.get("language"))
    if _tell_running(" ".join(["settings" if hub.settings else "show"] +
                              ([f"language={hub.language}"] if hub.language else []))):
        return 0
    load_fonts()
    qapp.setFont(font(13))
    qapp.setStyleSheet(style())
    system.prepare_app()
    autostart.refresh()
    app = App(config)

    server = QLocalServer()
    QLocalServer.removeServer(SERVER)
    server.listen(SERVER)

    def connected() -> None:
        socket = server.nextPendingConnection()
        socket.waitForReadyRead(500)
        app.on_message(bytes(socket.readAll()).decode("utf-8", "replace"))
        socket.deleteLater()
    server.newConnection.connect(connected)

    if hub.settings:
        QTimer.singleShot(300, app.open_settings)
    elif "--background" not in argv:
        QTimer.singleShot(300, app.open_switcher)
    return qapp.exec()
