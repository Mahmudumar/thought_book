"""Auto backup, recovery key, quick capture, checklists, Markdown preview."""
import ctypes
import os
import sys
from datetime import date

from PySide6.QtCore import (QAbstractNativeEventFilter, QSettings, Qt, QTimer,
                            QUrl)
from PySide6.QtGui import QKeySequence, QTextCursor
from PySide6.QtGui import QAction, QShortcut
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QLabel, QLineEdit, QMessageBox, QPushButton, QTextBrowser, QTextEdit, QVBoxLayout, QSplitter)

from scripts.store import STORE
from scripts import attachments, backup, backup_history, checklist, compare, properties, recovery, saved_filters, search_history, transfer
from scripts.constants import NOTES_FOLDER

BACKUPS = os.path.join(str(NOTES_FOLDER), "backups")
SECOND_FOLDER = "backup/second_folder"


def auto_backup(app):
    lock = getattr(app, "lock", None)
    if lock is None or lock.crypto.dek is None:
        return
    today = date.today().isoformat()
    every, keep = backup_history.schedule()
    try:
        backup.daily(app.db.conn, BACKUPS, lock.crypto.dek, today, every, keep)
    except Exception as e:
        app.inform_user(f"Automatic backup failed: {e}", "#FF2424")
    second = QSettings(*STORE).value(SECOND_FOLDER, "", type=str)
    if not second:
        return
    try:
        if not os.path.isdir(second):  # never recreate an unplugged drive's path
            raise OSError(f"{second} is not available")
        backup.daily(app.db.conn, os.path.join(second, "Thought Book backups"),
                     lock.crypto.dek, today, every, keep)
    except Exception as e:
        app.inform_user(f"Second backup failed: {e}", "#FF2424", 30)


def stop_second_folder(app):
    QSettings(*STORE).remove(SECOND_FOLDER)
    app.inform_user("Backups are no longer copied to a second folder. "
                    "Copies already there are kept.")


def choose_second_folder(app):
    folder = QFileDialog.getExistingDirectory(app, "Second folder for backups")
    if not folder:
        return
    QSettings(*STORE).setValue(SECOND_FOLDER, folder)
    app.inform_user("Automatic backups will also be copied there.")
    auto_backup(app)  # a failure replaces the message above
    if not app.settings_manager.require_password:
        QMessageBox.warning(
            app, "Backup folder",
            "You have no password, so these automatic copies open only under "
            "this computer account. For a copy that restores anywhere, use "
            "Back Up Notes.")


def make_recovery_key(app):
    if app.lock.crypto.dek is None:
        return
    if app.db.get_config("recovery_DEK") and QMessageBox.question(
            app, "Recovery key",
            "Create a new key? The old one will stop working.") != QMessageBox.Yes:
        return
    key = recovery.create(app.db, app.lock.crypto.dek)
    box = QMessageBox(app)
    box.setWindowTitle("Your recovery key")
    box.setText(f"Write this down and keep it away from this computer. "
                f"It is shown only once.\n\n{key}")
    box.setTextInteractionFlags(Qt.TextSelectableByMouse)
    box.exec()


class RecoveryDialog(QDialog):
    """Recovery key and new password in one window, errors shown inside it."""

    def __init__(self, lock):
        super().__init__(lock)
        self.lock = lock
        self.setWindowTitle("Reset password")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 24)
        heading = QLabel("Reset your password")
        heading.setObjectName("heading")
        layout.addWidget(heading)
        boxes = []
        for label in ("Recovery key", "New password, 8 characters or more",
                      "Type it again"):
            box = QLineEdit()
            box.setAccessibleName(label)
            if boxes:
                box.setEchoMode(QLineEdit.Password)
            layout.addWidget(QLabel(label))
            layout.addWidget(box)
            boxes.append(box)
        self.key, self.new, self.again = boxes
        self.error = QLabel()
        self.error.setObjectName("error")
        layout.addWidget(self.error)
        reset = QPushButton("Reset password")
        reset.setDefault(True)
        reset.clicked.connect(self.reset)
        layout.addWidget(reset)

    def reset(self):
        password = self.new.text()
        if len(password) < 8 or password != self.again.text():
            self.error.setText("Passwords must match and have 8 characters or more.")
            return
        try:
            recovery.reset_password(self.lock.db, self.lock.crypto,
                                    self.key.text(), password)
        except Exception:
            self.error.setText("That recovery key did not work. Nothing changed.")
            return
        self.lock.password = password
        self.accept()


def recover(lock):
    """Called from the password window."""
    if not lock.db.get_config("recovery_DEK"):
        lock.show_error("No recovery key was set up for these notes.")
        return
    if RecoveryDialog(lock).exec() == QDialog.Accepted:
        lock.correct = True
        lock.accept()


def after_unlock(app):
    def run():
        auto_backup(app)
        settings = QSettings(*STORE)
        if (app.settings_manager.require_password and app.lock.crypto.dek
                and not app.db.get_config("recovery_DEK")
                and not settings.value("recovery/asked", False, type=bool)):
            settings.setValue("recovery/asked", True)
            if QMessageBox.question(
                    app, "Recovery key",
                    "Create a recovery key in case you forget your password?"
                    ) == QMessageBox.Yes:
                make_recovery_key(app)
    QTimer.singleShot(0, run)


class QuickCapture(QDialog):
    def __init__(self, app):
        super().__init__(None, Qt.Tool | Qt.WindowStaysOnTopHint)
        self.app = app
        self.setWindowTitle("Quick capture (Ctrl+Enter saves)")
        self.resize(420, 220)
        layout = QVBoxLayout(self)
        self.text = QTextEdit()
        self.text.setAcceptRichText(False)
        layout.addWidget(self.text)
        save = QPushButton("Save")
        save.clicked.connect(self.save)
        layout.addWidget(save)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.save)

    def open(self):
        if self.app.lock.crypto.dek is None:
            return  # never capture while locked
        self.show()
        self.raise_()
        self.activateWindow()
        self.text.setFocus()

    def save(self):
        app, body = self.app, self.text.toPlainText()
        if not body.strip() or app.lock.crypto.dek is None:
            return
        if app.lock_unlimited_notes():
            app.inform_user("Note limit reached. Your text is still in quick capture.")
            return
        app.flush_autosave()
        title = body.strip().splitlines()[0][:40]
        app.service.create(title, body)
        app.refresh_notes_list()
        app.select_note(app.current_note_id)
        self.text.clear()
        app.service.keep_draft("")
        self.hide()


class Hotkey(QAbstractNativeEventFilter):
    """Ctrl+Alt+N from anywhere, on Windows, while the app is running."""
    WM_HOTKEY = 0x0312

    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def nativeEventFilter(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == self.WM_HOTKEY and msg.wParam == 1:
                self.callback()
                return True, 0
        return False, 0


class Preview(QTextBrowser):
    """Loads only this note's encrypted attachments: never local files,
    network shares or web addresses."""

    app = None

    def loadResource(self, kind, name):
        if self.app is None:
            return None
        return attachments.image(self.app, name.toString(QUrl.FullyEncoded))


def install(app, menu):
    app.quick_capture = QuickCapture(app)

    def action(label, shortcut, slot, checkable=False):
        item = QAction(label, app, checkable=checkable)
        item.setShortcut(shortcut)
        (item.toggled if checkable else item.triggered).connect(slot)
        menu.addAction(item)
        return item

    preview = Preview()
    preview.app = app
    preview.setOpenLinks(False)
    preview.hide()
    app.stack.addWidget(preview)

    split = []  # built on first use, after the toolbar has found the editor
    refresh = QTimer(app)
    refresh.setSingleShot(True)
    refresh.setInterval(250)

    def render():
        if app.preview_action.isChecked():
            place = preview.verticalScrollBar().value()
            preview.setMarkdown(checklist.to_markdown(app.editor.toPlainText()))
            preview.verticalScrollBar().setValue(place)

    refresh.timeout.connect(render)
    app.editor.textChanged.connect(
        lambda: refresh.start() if app.preview_action.isChecked() else None)

    def show_preview(on):
        beside = side.isChecked()
        if on and beside and not split:
            splitter = QSplitter()
            app.stack.replaceWidget(app.editor, splitter)
            splitter.addWidget(app.editor)
            splitter.addWidget(preview)
            split.append(splitter)
        if on:
            render()
        else:
            refresh.stop()
            preview.document().clear()  # also drops loaded images
            preview.clear()  # no note text left behind after locking
        app.editor.setVisible(not on or beside)
        preview.setVisible(on)

    side = QAction("Preview Side by Side", app, checkable=True)
    side.setChecked(QSettings(*STORE).value("ui/side_preview", False, type=bool))

    def use_side(on):
        QSettings(*STORE).setValue("ui/side_preview", on)
        if app.preview_action.isChecked():
            show_preview(True)

    side.toggled.connect(use_side)
    menu.addAction(side)

    def toggle_item():
        if app.editor.isHidden() or app.editor.isReadOnly():
            return
        cursor = app.editor.textCursor()
        cursor.select(QTextCursor.LineUnderCursor)
        cursor.insertText(checklist.toggle(cursor.selectedText()))

    action("Quick Capture", "Ctrl+Shift+N", lambda *_: app.quick_capture.open())
    action("Toggle Checklist Item", "Ctrl+Return", lambda *_: toggle_item())
    app.preview_action = action("Markdown Preview", "Ctrl+M", show_preview, True)
    action("Create Recovery Key…", "", lambda *_: make_recovery_key(app))
    def show_history():
        if app.lock.crypto.dek is None:
            return
        folders = [BACKUPS]
        second = QSettings(*STORE).value(SECOND_FOLDER, "", type=str)
        if second:
            folders.append(os.path.join(second, "Thought Book backups"))
        dialog = backup_history.History(app, folders)
        dialog.exec()
        dialog.deleteLater()

    search_history.install(app, action)
    saved_filters.install(app, action)
    properties.install(app, action)
    compare.install(app, action)
    attachments.install(app, action)
    transfer.install(app, action)
    action("Backup History…", "", lambda *_: show_history())
    action("Second Backup Folder…", "", lambda *_: choose_second_folder(app))
    action("Stop Second Backup", "", lambda *_: stop_second_folder(app))

    if sys.platform == "win32":
        app.hotkey = Hotkey(app.quick_capture.open)
        QApplication.instance().installNativeEventFilter(app.hotkey)
        # MOD_CONTROL | MOD_ALT, key "N"
        if not ctypes.windll.user32.RegisterHotKey(None, 1, 0x0002 | 0x0001, ord("N")):
            app.inform_user("Ctrl+Alt+N is already used by another program.")

    app.backup_timer = QTimer(app)  # covers sessions left open overnight
    app.backup_timer.timeout.connect(lambda: auto_backup(app))
    app.backup_timer.start(60 * 60 * 1000)
