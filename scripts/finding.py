"""Search highlighting and the list of keyboard shortcuts."""
from PySide6.QtGui import QAction, QColor, QTextCharFormat
from PySide6.QtWidgets import QDialog, QPlainTextEdit, QTextEdit, QVBoxLayout

from scripts import organize, writing

MAX_MARKS = 500


def highlight(app):
    """Mark the searched words in the open note. The text is not changed."""
    words = organize.parse_query(app.notes_list_search.text())[0].split()
    marked = QTextCharFormat()
    marked.setBackground(QColor("#f2c94c"))
    marked.setForeground(QColor("#111111"))
    selections = []
    document = app.editor.document()
    for word in words:
        cursor = document.find(word)  # case-insensitive
        while not cursor.isNull() and len(selections) < MAX_MARKS:
            selection = QTextEdit.ExtraSelection()
            selection.cursor, selection.format = cursor, marked
            selections.append(selection)
            cursor = document.find(word, cursor)
    app.editor.setExtraSelections(selections)


def shortcut_lines(app):
    rows = [(a.shortcut().toString(), name)
            for name, a in writing.commands(app) if not a.shortcut().isEmpty()]
    rows += [("Ctrl+N", "New note"), ("Ctrl+L", "Lock"), ("Ctrl+F", "Search")]
    return [f"{keys:<16}{name}" for keys, name in rows]


def show_shortcuts(app):
    dialog = QDialog(app)
    dialog.setWindowTitle("Keyboard shortcuts")
    dialog.resize(440, 480)
    text = QPlainTextEdit()
    text.setReadOnly(True)
    text.setStyleSheet("font-family: monospace;")
    text.setPlainText(
        "\n".join(shortcut_lines(app))
        + "\n\nSearch filters\n\ntag:work\nis:favourite\nis:pinned\n"
          "after:2026-01-31\nbefore:2026-12-31")
    QVBoxLayout(dialog).addWidget(text)
    dialog.exec()
    dialog.deleteLater()


def install(app, help_menu):
    action = QAction("Keyboard Shortcuts…", app)
    action.triggered.connect(lambda *_: show_shortcuts(app))
    help_menu.addAction(action)
    app.notes_list_search.textChanged.connect(lambda *_: highlight(app))
    app.editor.textChanged.connect(lambda: highlight(app))
    app.notes_list_widget.itemClicked.connect(lambda _: highlight(app))
