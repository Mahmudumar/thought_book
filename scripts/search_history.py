"""Recent searches, stored encrypted with the vault's data key."""
import json

from PySide6.QtWidgets import QDialog, QListWidget, QPushButton, QVBoxLayout

KEY, LIMIT = "search_history", 20


def load(app):
    stored = app.db.get_config(KEY)
    if not stored or app.lock.crypto.dek is None:
        return []
    try:
        return json.loads(app.service.decrypt(stored))
    except Exception:
        return []


def remember(app):
    """Add what is in the search box, newest first."""
    term = app.notes_list_search.text().strip()
    if not term or app.lock.crypto.dek is None:
        return
    terms = [term] + [t for t in load(app) if t.casefold() != term.casefold()]
    app.db.set_config(KEY, app.service.encrypt(json.dumps(terms[:LIMIT])))


def clear(app):
    with app.db.conn:
        app.db.conn.execute("DELETE FROM config WHERE key=?", (KEY,))
    app.db.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")


class History(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.setWindowTitle("Search History")
        self.resize(360, 380)
        layout = QVBoxLayout(self)
        self.terms = QListWidget()
        self.terms.addItems(load(app))
        wipe = QPushButton("Clear History")
        layout.addWidget(self.terms)
        layout.addWidget(wipe)

        def pick(item):
            app.notes_list_search.setText(item.text())
            self.accept()

        def forget():
            clear(app)
            self.terms.clear()

        self.terms.itemActivated.connect(pick)
        wipe.clicked.connect(lambda *_: forget())


def install(app, menu_action):
    app.notes_list_search.returnPressed.connect(lambda: remember(app))
    app.notes_list_widget.itemClicked.connect(lambda *_: remember(app))

    def show():
        if app.lock.crypto.dek is None:
            return
        dialog = History(app)
        dialog.exec()
        dialog.deleteLater()

    menu_action("Search History…", "", lambda *_: show())
