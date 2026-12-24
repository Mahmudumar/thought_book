"""Duplicate a note, or import a text file as a note."""
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox

MAX_IMPORT = 1_000_000  # bytes


def duplicate(app):
    app.flush_autosave()
    if app.current_note_id is None or app.current_note_id == app.unreadable_id:
        return
    title = app.title_entry.text() or "Untitled"
    app.new_note_with(f"{title} (copy)", app.editor.toPlainText())


def read_text(path):
    """The file's text. ValueError if it is too large or not UTF-8 text."""
    with open(path, "rb") as f:
        data = f.read(MAX_IMPORT + 1)
    if len(data) > MAX_IMPORT or b"\0" in data:
        raise ValueError("not an importable text file")
    return data.decode("utf-8-sig").replace("\r\n", "\n")


def import_file(app):
    app.flush_autosave()
    path, _ = QFileDialog.getOpenFileName(
        app, "Import note", "", "Text and Markdown (*.md *.txt)")
    if not path:
        return
    try:
        text = read_text(path)
    except (OSError, ValueError):
        QMessageBox.warning(app, "Import",
                            "Choose a UTF-8 text file smaller than 1 MB.")
        return
    app.new_note_with(Path(path).stem, text)
