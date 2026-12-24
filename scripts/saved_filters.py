"""Named searches, stored encrypted with the vault's data key."""
import json

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QInputDialog, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout)

KEY = "saved_filters"


def load(app):
    """{name: query}. Raises if a stored list cannot be read, so that saving
    never overwrites it."""
    if app.lock.crypto.dek is None:
        return {}
    stored = app.db.get_config(KEY)
    return json.loads(app.service.decrypt(stored)) if stored else {}


def put(app, name, query):
    """Save query under name, or delete the name when query is None."""
    if app.lock.crypto.dek is None:
        return
    filters = load(app)
    if query is None:
        filters.pop(name, None)
    else:
        filters[name] = query
    app.db.set_config(KEY, app.service.encrypt(json.dumps(filters)))


class Filters(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.setWindowTitle("Saved Filters")
        self.resize(360, 380)
        layout = QVBoxLayout(self)
        self.names = QListWidget()
        layout.addWidget(self.names)
        for label, slot in (("Save Current Search…", self.save),
                            ("Delete Selected", self.delete)):
            button = QPushButton(label)
            button.setAutoDefault(False)  # Enter opens a filter
            button.clicked.connect(lambda *_, s=slot: s())
            layout.addWidget(button)
        self.names.itemActivated.connect(self.open_filter)
        self.fill()

    def fill(self):
        self.names.clear()
        for name, query in sorted(load(self.app).items()):
            item = QListWidgetItem(f"{name}  —  {query}")
            item.setData(Qt.UserRole, (name, query))
            self.names.addItem(item)

    def open_filter(self, item):
        self.app.notes_list_search.setText(item.data(Qt.UserRole)[1])
        self.accept()

    def save(self):
        query = self.app.notes_list_search.text().strip()
        if not query:
            self.app.inform_user("Type a search first, then save it.")
            return
        name, ok = QInputDialog.getText(self, "Save Filter", "Name:")
        if ok and name.strip():
            put(self.app, name.strip(), query)  # same name replaces
            self.fill()

    def delete(self):
        item = self.names.currentItem()
        if item is not None:
            put(self.app, item.data(Qt.UserRole)[0], None)
            self.fill()


def install(app, menu_action):
    def show():
        if app.lock.crypto.dek is None:
            return
        try:
            dialog = Filters(app)
        except Exception:
            app.inform_user("Saved filters could not be read.", "#FF2424")
            return
        dialog.exec()
        dialog.deleteLater()

    menu_action("Saved Filters…", "", lambda *_: show())
