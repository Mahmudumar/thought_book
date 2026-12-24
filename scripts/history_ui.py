"""Version history window: preview, compare, restore."""
import difflib
from datetime import datetime, timezone

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QMessageBox, QPushButton, QSplitter,
                               QTextEdit, QVBoxLayout)

from scripts import themes


def local_time(stored):
    utc = datetime.fromisoformat(stored).replace(tzinfo=timezone.utc)
    return utc.astimezone().strftime("%d %b %Y, %H:%M")


def changes(old, new):
    """(mark, line) pairs: "-" only in old, "+" only in new, " " in both."""
    a, b = old.split("\n"), new.split("\n")
    out = []
    for tag, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            out += [(" ", line) for line in a[i:j]]
        else:
            out += [("-", line) for line in a[i:j]] + [("+", line) for line in b[k:m]]
    return out


class HistoryDialog(QDialog):
    def __init__(self, app, note_id):
        super().__init__(app)
        self.app, self.note_id = app, note_id
        self.restored = False
        self.current = app.editor.toPlainText()
        self.setWindowTitle("Version history")
        self.resize(820, 520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        heading = QLabel("Version history")
        heading.setObjectName("heading")
        layout.addWidget(heading)
        self.empty = QLabel(
            "No earlier versions yet. One is kept when you start changing a "
            "note, every ten minutes while you work, and before a large deletion.")
        self.empty.setWordWrap(True)
        layout.addWidget(self.empty)

        self.listing = QListWidget()
        self.view = QTextEdit()
        self.view.setReadOnly(True)
        self.splitter = QSplitter()
        self.splitter.addWidget(self.listing)
        self.splitter.addWidget(self.view)
        self.splitter.setSizes([260, 540])
        layout.addWidget(self.splitter, 1)

        self.compare = QCheckBox(
            "Compare with the current note  (− only in this version, + only now)")
        self.compare.toggled.connect(lambda _: self.show_version())
        layout.addWidget(self.compare)

        row = QHBoxLayout()
        self.clear_button = QPushButton("Delete history…")
        self.clear_button.setObjectName("danger")
        self.clear_button.clicked.connect(self.delete_history)
        self.restore_button = QPushButton("Restore this version")
        self.restore_button.setDefault(True)
        self.restore_button.clicked.connect(self.restore)
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        for button in (self.clear_button, close):
            button.setAutoDefault(False)
        row.addWidget(self.clear_button)
        row.addStretch()
        row.addWidget(close)
        row.addWidget(self.restore_button)
        layout.addLayout(row)

        self.listing.currentRowChanged.connect(lambda _: self.show_version())
        self.reload()

    def reload(self):
        self.versions = self.app.service.history(self.note_id)
        self.listing.clear()
        for v in self.versions:
            size = "cannot be read" if v.body is None else f"{len(v.body):,} characters"
            item = QListWidgetItem(f"{local_time(v.created_at)}\n{size}")
            item.setData(Qt.UserRole, v.version_id)
            self.listing.addItem(item)
        have = bool(self.versions)
        self.empty.setVisible(not have)
        for widget in (self.splitter, self.compare, self.clear_button):
            widget.setVisible(have)
        self.listing.setCurrentRow(0 if have else -1)
        self.show_version()

    def chosen(self):
        row = self.listing.currentRow()
        return self.versions[row] if 0 <= row < len(self.versions) else None

    def show_version(self):
        version = self.chosen()
        self.restore_button.setEnabled(version is not None and version.body is not None)
        self.view.clear()
        if version is None:
            return
        if version.body is None:
            self.view.setPlainText("This version cannot be decrypted.")
            return
        colors = themes.LIGHT if self.app.light else themes.DARK
        cursor = self.view.textCursor()

        def write(text, color=None):
            style = QTextCharFormat()
            style.setForeground(QColor(color or colors["text"]))
            cursor.insertText(text + "\n", style)

        write(version.title, colors["muted"])
        if not self.compare.isChecked():
            write(version.body)
        else:
            marks = {"-": ("− ", colors["danger"]), "+": ("+ ", colors["accent"]),
                     " ": ("  ", None)}
            for mark, line in changes(version.body, self.current):
                prefix, color = marks[mark]
                write(prefix + line, color)
        self.view.moveCursor(QTextCursor.Start)

    def restore(self):
        version = self.chosen()
        if version is None:
            return
        try:
            self.app.service.restore_version(self.note_id, version.version_id)
        except Exception as e:
            print(f"restore failed: {type(e).__name__}")
            QMessageBox.critical(self, "Version history",
                                 "That version could not be restored. Nothing changed.")
            return
        self.restored = True
        self.accept()

    def delete_history(self):
        if QMessageBox.question(
                self, "Delete history",
                "Remove every earlier version of this note? The note itself "
                "stays. Existing backups still contain them.") != QMessageBox.Yes:
            return
        self.app.db.delete_versions(self.note_id)
        self.reload()


def show(app):
    app.flush_autosave()
    note_id = app.current_note_id
    if note_id is None:
        app.inform_user("Open a note to see its history.")
        return
    app.preview_action.setChecked(False)
    dialog = HistoryDialog(app, note_id)
    dialog.exec()
    dialog.deleteLater()  # it holds note text
    if dialog.restored:
        app.display_note_content()
        app.refresh_notes_list()
        app.select_note(note_id)
        app.inform_user("Version restored. What it replaced is in the history.")
