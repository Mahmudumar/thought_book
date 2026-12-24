"""Formatting toolbar, command palette, note sorting and editor font."""
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import (QAction, QActionGroup, QFont, QGuiApplication,
                           QTextCursor)
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout, QWidget)

from scripts import organize
from scripts.store import STORE

WRAPS = (("B", "Bold", "**", "**"), ("I", "Italic", "*", "*"),
         ("U", "Underline", "_", "_"),
         ("S", "Strikethrough", "~~", "~~"), ("Code", "Code block", "```\n", "\n```"),
         ("Link", "Link", "[", "](https://)"))
PREFIXES = (("H", "Heading", "## "), ("•", "Bullet list", "- "),
            ("1.", "Numbered list", "1. "), ("☐", "Checklist", "☐ "),
            ("❝", "Quote", "> "))
TABLE = "\n| Column | Column |\n| --- | --- |\n|  |  |\n"


def can_edit(app):
    return (app.lock.crypto.dek is not None and not app.editor.isReadOnly()
            and not app.editor.isHidden())


def wrap(app, before, after):
    if not can_edit(app):
        return
    cursor = app.editor.textCursor()
    text = cursor.selectedText().replace("\u2029", "\n")
    cursor.insertText(before + text + after)
    if not text:  # leave the cursor between the marks
        cursor.movePosition(QTextCursor.Left, QTextCursor.MoveAnchor, len(after))
    app.editor.setTextCursor(cursor)
    app.editor.setFocus()


def prefix(app, mark):
    if not can_edit(app):
        return
    cursor = app.editor.textCursor()
    start, end = cursor.selectionStart(), cursor.selectionEnd()
    cursor.setPosition(start)
    cursor.movePosition(QTextCursor.StartOfBlock)
    cursor.setPosition(end, QTextCursor.KeepAnchor)
    cursor.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
    text = cursor.selectedText().replace("\u2029", "\n")
    cursor.insertText(organize.prefix_lines(text, mark))
    app.editor.setTextCursor(cursor)
    app.editor.setFocus()


def toolbar(app):
    bar = QWidget()
    row = QHBoxLayout(bar)
    row.setContentsMargins(0, 0, 0, 0)

    def add(label, tip, slot):
        button = QPushButton(label)
        button.setToolTip(tip)
        button.setFocusPolicy(Qt.NoFocus)
        button.clicked.connect(lambda *_: slot())
        row.addWidget(button)

    for label, tip, before, after in WRAPS:
        add(label, tip, lambda b=before, a=after: wrap(app, b, a))
    for label, tip, mark in PREFIXES:
        add(label, tip, lambda m=mark: prefix(app, m))
    add("Table", "Table", lambda: wrap(app, TABLE, ""))
    row.addStretch()
    return bar


def commands(app):
    """(name, action) for everything reachable from the menu bar."""
    found = []

    def walk(actions):
        for action in actions:
            if action.menu() is not None:
                walk(action.menu().actions())
            elif action.text() and action.isEnabled() and action.isVisible():
                found.append((action.text().replace("&", ""), action))
    walk(app.menuArea.actions())
    return found


class Palette(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.chosen = None
        self.setWindowTitle("Commands")
        self.resize(460, 400)
        layout = QVBoxLayout(self)
        self.box = QLineEdit()
        self.box.setPlaceholderText("Type a command…")
        self.listing = QListWidget()
        layout.addWidget(self.box)
        layout.addWidget(self.listing)
        for name, action in commands(app):
            item = QListWidgetItem(name)
            item.setData(Qt.UserRole, action)
            self.listing.addItem(item)
        self.listing.setCurrentRow(0)
        self.box.textChanged.connect(self.narrow)
        self.box.returnPressed.connect(lambda: self.pick(self.listing.currentItem()))
        self.listing.itemActivated.connect(self.pick)

    def narrow(self, text):
        words = text.casefold().split()
        first = None
        for row in range(self.listing.count()):
            item = self.listing.item(row)
            item.setHidden(not all(w in item.text().casefold() for w in words))
            if first is None and not item.isHidden():
                first = item
        self.listing.setCurrentItem(first)

    def pick(self, item):
        if item is not None:
            self.chosen = item.data(Qt.UserRole)
            self.accept()


def palette(app):
    if app.lock.crypto.dek is None:
        return
    dialog = Palette(app)
    accepted = dialog.exec()
    dialog.deleteLater()
    if accepted and dialog.chosen is not None:
        dialog.chosen.trigger()


def sort_mode():
    return QSettings(*STORE).value("ui/sort", "newest", type=str)


def install(app, menu, view_menu):
    app.stack.insertWidget(app.stack.indexOf(app.editor), toolbar(app))

    command = QAction("Command Palette…", app)
    command.setShortcut("Ctrl+K")
    command.triggered.connect(lambda *_: palette(app))
    view_menu.addAction(command)

    def archive():
        app.flush_autosave()
        if app.current_note_id is None:
            return
        organize.toggle_archive(app.db, app.current_note_id)
        app.refresh_notes_list()
        app.select_note(app.current_note_id)

    app.archive_action = QAction("Archive / Unarchive Note", app)
    app.archive_action.triggered.connect(lambda *_: archive())
    menu.addAction(app.archive_action)

    sort_menu = view_menu.addMenu("Sort Notes")
    group = QActionGroup(app)

    def choose(mode):
        QSettings(*STORE).setValue("ui/sort", mode)
        app.flush_autosave()
        app.refresh_notes_list()
        app.select_note(app.current_note_id)

    for mode, label in organize.SORTS:
        action = QAction(label, app, checkable=True)
        action.setChecked(mode == sort_mode())
        action.triggered.connect(lambda *_, m=mode: choose(m))
        group.addAction(action)
        sort_menu.addAction(action)

    serif = QAction("Serif Editor Font", app, checkable=True)

    def use_serif(on):
        app.editor_font.setFamily("Georgia" if on else "sans-serif")
        app.editor_font.setStyleHint(QFont.Serif if on else QFont.SansSerif)
        app.editor.setFont(app.editor_font)
        QSettings(*STORE).setValue("editor/serif", on)

    serif.toggled.connect(use_serif)
    serif.setChecked(QSettings(*STORE).value("editor/serif", False, type=bool))
    view_menu.addAction(serif)

    compact = QAction("Compact Note List", app, checkable=True)
    compact.setChecked(QSettings(*STORE).value("ui/compact", False, type=bool))

    def use_compact(on):
        QSettings(*STORE).setValue("ui/compact", on)
        app.flush_autosave()
        app.refresh_notes_list()
        app.select_note(app.current_note_id)

    compact.toggled.connect(use_compact)
    view_menu.addAction(compact)

    clip = QAction("Clear Copied Text on Lock", app, checkable=True)
    clip.setChecked(QSettings(*STORE).value("privacy/clear_clipboard", True, type=bool))
    clip.toggled.connect(
        lambda on: QSettings(*STORE).setValue("privacy/clear_clipboard", on))
    view_menu.addAction(clip)


def clear_clipboard():
    """Empty the clipboard if the text on it was copied from this app.
    Windows clipboard history, when switched on, keeps its own copy."""
    if not QSettings(*STORE).value("privacy/clear_clipboard", True, type=bool):
        return
    board = QGuiApplication.clipboard()
    if board.ownsClipboard():
        board.clear()
