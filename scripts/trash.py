"""Trash dialog: restore or permanently delete."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout)


def show(app):
    dialog = QDialog(app)
    dialog.setWindowTitle("Trash")
    dialog.resize(360, 400)
    layout = QVBoxLayout(dialog)
    heading = QLabel("Trash")
    heading.setObjectName("heading")
    layout.addWidget(heading)
    empty = QLabel("Nothing here. Deleted notes wait in the Trash until you "
                   "remove them.")
    empty.setWordWrap(True)
    layout.addWidget(empty)
    listing = QListWidget()
    layout.addWidget(listing)
    buttons = []

    def update():
        for button in buttons:
            button.setEnabled(listing.currentItem() is not None)

    def reload():
        listing.clear()
        for row in app.db.get_trash():
            item = QListWidgetItem(app.service.open_title(row["title"]) or "Untitled")
            item.setData(Qt.UserRole, row["id"])
            listing.addItem(item)
        empty.setVisible(listing.count() == 0)
        update()

    def restore():
        if listing.currentItem():
            app.db.restore_note(listing.currentItem().data(Qt.UserRole))
            reload()
            app.refresh_notes_list()

    def purge():
        item = listing.currentItem()
        if item and QMessageBox.question(
                dialog, "Delete forever",
                "This cannot be undone. Continue?") == QMessageBox.Yes:
            app.db.purge_note(item.data(Qt.UserRole))
            reload()

    row = QHBoxLayout()
    for label, slot in (("Restore", restore), ("Delete forever", purge)):
        button = QPushButton(label)
        button.clicked.connect(slot)
        button.setAutoDefault(False)
        if slot is purge:
            button.setObjectName("danger")
        buttons.append(button)
        row.addWidget(button)
    layout.addLayout(row)
    listing.currentItemChanged.connect(lambda *_: update())
    reload()
    dialog.exec()
