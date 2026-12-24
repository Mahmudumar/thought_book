"""Name and value pairs on a note, stored encrypted with the vault's data key."""
import json

from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHeaderView,
                               QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)


def _key(note_id):
    return f"props_{note_id}"  # note ids are never reused


def load(app, note_id):
    """[[name, value]]. Raises if stored ones cannot be read, so that saving
    never overwrites them."""
    stored = app.db.get_config(_key(note_id))
    return json.loads(app.service.decrypt(stored)) if stored else []


def save(app, note_id, pairs):
    """One value per name (the last wins). Rows without a name are dropped."""
    if app.lock.crypto.dek is None:
        return
    named = {}
    for name, value in pairs:
        if name.strip():
            named[name.strip().casefold()] = [name.strip(), value.strip()]
    text = app.service.encrypt(json.dumps(list(named.values()))) if named else ""
    app.db.set_config(_key(note_id), text)


class Editor(QDialog):
    def __init__(self, parent, pairs):
        super().__init__(parent)
        self.setWindowTitle("Properties")
        self.resize(420, 360)
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Name", "Value"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for name, value in pairs:
            self.add(name, value)
        add = QPushButton("Add Property")
        add.clicked.connect(lambda *_: self.add())
        remove = QPushButton("Remove Selected")
        remove.clicked.connect(
            lambda *_: self.table.removeRow(self.table.currentRow()))
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        for widget in (self.table, add, remove, buttons):
            layout.addWidget(widget)

    def add(self, name="", value=""):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(name))
        self.table.setItem(row, 1, QTableWidgetItem(value))
        self.table.setCurrentCell(row, 0)

    def pairs(self):
        return [(self.table.item(r, 0).text(), self.table.item(r, 1).text())
                for r in range(self.table.rowCount())]


def show(app):
    note_id = app.current_note_id
    if note_id is None or app.lock.crypto.dek is None:
        return
    try:
        pairs = load(app, note_id)
    except Exception:
        app.inform_user("This note's properties could not be read.", "#FF2424")
        return
    dialog = Editor(app, pairs)
    if dialog.exec() == QDialog.Accepted:
        save(app, note_id, dialog.pairs())
    dialog.deleteLater()


def install(app, menu_action):
    menu_action("Note Properties…", "", lambda *_: show(app))
