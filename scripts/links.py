"""Daily notes, their calendar, and [[links]] between notes."""
from datetime import date, datetime, time

from PySide6.QtCore import QDate
from PySide6.QtGui import QFont, QTextCharFormat
from PySide6.QtWidgets import (QCalendarWidget, QDialog, QInputDialog,
                               QMessageBox, QPushButton, QVBoxLayout)

from scripts import organize, templates_ui


def open_note(app, note_id):
    """Show this note, leaving any view or search that would hide it."""
    app.view = "archive" if note_id in organize.archived(app.db) else "all"
    app.current_note_id = None  # clearing the search redraws the list
    app.notes_list_search.clear()
    app.preview_action.setChecked(False)
    app.current_note_id = note_id
    app.display_note_content()  # load first, so the editor matches the id
    app.refresh_notes_list()
    app.select_note(note_id)
    app.editor.setFocus()


def daily(app, day=None):
    """Open a day's note, creating it from the journal template if needed."""
    app.flush_autosave()
    day = day or date.today()
    title = day.isoformat()
    app.get_all_notes_with_contents()
    for note in app.notes:
        if note["title"] == title:
            open_note(app, note["id"])
            return
    app.view = "all"
    now = datetime.combine(day, time()) if day != date.today() else None
    template = dict(templates_ui.BUILT_IN)["Daily journal"]
    app.new_note_with(title, templates_ui.fill(template, now))


def note_days(titles):
    """The days that have a daily note."""
    days = set()
    for title in titles:
        try:
            day = date.fromisoformat(title or "")
        except ValueError:
            continue
        if day.isoformat() == title:
            days.add(day)
    return days


class CalendarDialog(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.chosen = None
        self.setWindowTitle("Calendar")
        layout = QVBoxLayout(self)
        self.calendar = QCalendarWidget()
        marked = QTextCharFormat()
        marked.setFontWeight(QFont.Bold)
        marked.setFontUnderline(True)
        for day in note_days(n["title"] for n in app.notes):
            self.calendar.setDateTextFormat(
                QDate(day.year, day.month, day.day), marked)
        self.calendar.activated.connect(lambda _: self.open_day())
        layout.addWidget(self.calendar)
        button = QPushButton("Open day's note")
        button.setObjectName("primary")
        button.clicked.connect(self.open_day)
        layout.addWidget(button)

    def open_day(self):
        picked = self.calendar.selectedDate()
        self.chosen = date(picked.year(), picked.month(), picked.day())
        self.accept()


def calendar(app):
    app.flush_autosave()
    app.get_all_notes_with_contents()
    dialog = CalendarDialog(app)
    if dialog.exec() and dialog.chosen:
        daily(app, dialog.chosen)
    dialog.deleteLater()


def show(app):
    app.flush_autosave()
    if app.current_note_id is None:
        return
    app.get_all_notes_with_contents()
    notes = [(n["id"], n["title"], app.service.readable(n["content"]))
             for n in app.notes]
    rows = organize.connections(app.current_note_id, app.title_entry.text(),
                                app.editor.toPlainText(), notes)
    if not rows:
        QMessageBox.information(
            app, "Linked notes",
            "Write [[Another note's title]] to link two notes.")
        return
    labels = [f"{i}. {row[0]}" for i, row in enumerate(rows, 1)]
    choice, ok = QInputDialog.getItem(app, "Linked notes", "Open:", labels, 0, False)
    if not ok:
        return
    _, note_id, title = rows[labels.index(choice)]
    if note_id is None:
        app.view = "all"
        app.new_note_with(title, "")
    else:
        open_note(app, note_id)


def related(app):
    app.flush_autosave()
    if app.current_note_id is None:
        return
    app.get_all_notes_with_contents()
    notes = [(n["id"], n["title"], app.service.readable(n["content"]))
             for n in app.notes]
    found = organize.related(app.current_note_id, notes)
    if not found:
        QMessageBox.information(
            app, "Related notes",
            "No similar notes yet. Shared #tags and words bring notes together.")
        return
    titles = {i: title for i, title, _ in notes}
    labels = [f"{n}. {titles[i] or 'Untitled'}" for n, i in enumerate(found, 1)]
    choice, ok = QInputDialog.getItem(app, "Related notes", "Open:", labels, 0, False)
    if ok:
        open_note(app, found[labels.index(choice)])
