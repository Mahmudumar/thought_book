"""New notes from templates. Built-in ones live here; yours are encrypted."""
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QInputDialog, QLabel,
                               QListWidget, QListWidgetItem, QMessageBox,
                               QPlainTextEdit, QPushButton, QSplitter, QVBoxLayout)

BUILT_IN = (
    ("Daily journal", "{date}\n\nWhat happened\n\n\nWhat I learned\n\n\n"
                      "Tomorrow\n☐ \n\n#journal"),
    ("Meeting notes", "Date: {date} {time}\nPeople: \n\nAgenda\n- \n\n"
                      "Decisions\n- \n\nActions\n☐ \n\n#meeting"),
    ("To-do list", "☐ \n☐ \n☐ "),
    ("Project plan", "Goal\n\n\nDone when\n- \n\nSteps\n☐ \n\nRisks\n- \n"),
)


def fill(body, now=None):
    now = now or datetime.now()
    return (body.replace("{date}", now.strftime("%d %B %Y"))
                .replace("{time}", now.strftime("%H:%M")))


class TemplateDialog(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.chosen = None  # (title, body) once "Create note" is pressed
        self.setWindowTitle("New from template")
        self.resize(720, 460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        heading = QLabel("New from template")
        heading.setObjectName("heading")
        layout.addWidget(heading)

        self.listing = QListWidget()
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        splitter = QSplitter()
        splitter.addWidget(self.listing)
        splitter.addWidget(self.preview)
        splitter.setSizes([240, 460])
        layout.addWidget(splitter, 1)
        hint = QLabel("To add your own, open a note and choose "
                      "Tools > Save Note as Template.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        row = QHBoxLayout()
        self.delete_button = QPushButton("Delete template…")
        self.delete_button.setObjectName("danger")
        self.delete_button.clicked.connect(self.delete)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        self.use_button = QPushButton("Create note")
        self.use_button.setDefault(True)
        self.use_button.clicked.connect(self.use)
        for button in (self.delete_button, cancel):
            button.setAutoDefault(False)
        row.addWidget(self.delete_button)
        row.addStretch()
        row.addWidget(cancel)
        row.addWidget(self.use_button)
        layout.addLayout(row)

        self.listing.currentRowChanged.connect(lambda _: self.show_template())
        self.listing.itemActivated.connect(lambda _: self.use())
        self.reload()

    def reload(self):
        # (id or None for built-in, name, body), the user's own first
        self.entries = self.app.service.templates() + [
            (None, name, body) for name, body in BUILT_IN]
        self.listing.clear()
        for template_id, name, _ in self.entries:
            item = QListWidgetItem(name if template_id else f"{name}  (built-in)")
            item.setData(Qt.UserRole, template_id)
            self.listing.addItem(item)
        self.listing.setCurrentRow(0)

    def entry(self):
        row = self.listing.currentRow()
        return self.entries[row] if 0 <= row < len(self.entries) else None

    def show_template(self):
        entry = self.entry()
        self.preview.setPlainText(fill(entry[2]) if entry else "")
        self.delete_button.setEnabled(bool(entry and entry[0]))

    def use(self):
        entry = self.entry()
        if entry:
            template_id, name, body = entry
            title = name if template_id else f"{name} {datetime.now():%d %b %Y}"
            self.chosen = (title, fill(body))
            self.accept()

    def delete(self):
        entry = self.entry()
        if not entry or not entry[0]:
            return
        if QMessageBox.question(self, "Delete template",
                                "Delete this template? Notes made from it stay."
                                ) == QMessageBox.Yes:
            self.app.db.delete_template(entry[0])
            self.reload()


def show(app):
    app.flush_autosave()
    dialog = TemplateDialog(app)
    dialog.exec()
    dialog.deleteLater()  # it holds template text
    if dialog.chosen:
        app.new_note_with(*dialog.chosen)


def save_current(app):
    app.flush_autosave()
    body = app.editor.toPlainText()
    if app.current_note_id is None or not body.strip():
        app.inform_user("Open a note with some text to make a template from it.")
        return
    name, ok = QInputDialog.getText(app, "Save as template", "Template name:",
                                    text=app.title_entry.text())
    if ok and name.strip():
        app.service.create_template(name, body)
        app.inform_user("Template saved (Ctrl+Shift+T to use it).")
