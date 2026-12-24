"""Files attached to a note, stored encrypted in the database (so backups
include them)."""
import base64
import os
import uuid
from urllib.parse import quote, unquote

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (QDialog, QFileDialog, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout)

from scripts import writing

LIMIT = 10 * 1024 * 1024


def add(app, note_id, path):
    if os.path.getsize(path) > LIMIT:
        raise ValueError("Attachments are limited to 10 MB")
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode()
    ref = f"{note_id}_{uuid.uuid4().hex}"
    taken = {n for _, n in names(app, note_id)}
    stem, ext = os.path.splitext(os.path.basename(path))
    name, number = stem + ext, 2
    while name in taken:  # the note refers to attachments by name
        name, number = f"{stem} ({number}){ext}", number + 1
    app.db.set_config("att_" + ref, app.service.encrypt(data))
    app.db.set_config("attname_" + ref, app.service.encrypt(name))


def names(app, note_id):
    """[(ref, file name)]."""
    rows = app.db.conn.execute(
        "SELECT key, value FROM config WHERE key GLOB ?",
        (f"attname_{note_id}_*",)).fetchall()
    return [(r[0][len("attname_"):], app.service.decrypt(r[1])) for r in rows]


def markdown(name):
    label = name.replace("[", "(").replace("]", ")")
    return f"![{label}](attachment:{quote(name, safe='')})"


def image(app, url):
    """The current note's attached image for "attachment:name", or None."""
    if (not url.startswith("attachment:") or app.current_note_id is None
            or app.lock.crypto.dek is None):
        return None
    wanted = unquote(url[len("attachment:"):])
    try:
        for ref, name in names(app, app.current_note_id):
            if name == wanted:
                data = app.service.decrypt(app.db.get_config("att_" + ref))
                picture = QImage.fromData(base64.b64decode(data))
                if picture.isNull():
                    return None
                return (picture.scaledToWidth(600, Qt.SmoothTransformation)
                        if picture.width() > 600 else picture)
    except Exception:
        return None
    return None


def save_copy(app, ref, path):
    data = app.service.decrypt(app.db.get_config("att_" + ref))
    with open(path, "wb") as f:
        f.write(base64.b64decode(data))


def remove(app, ref):
    with app.db.conn:
        app.db.conn.execute("DELETE FROM config WHERE key IN (?, ?)",
                            ("att_" + ref, "attname_" + ref))


def show(app):
    note_id = app.current_note_id
    if note_id is None or app.lock.crypto.dek is None:
        return
    dialog = QDialog(app)
    dialog.setWindowTitle("Attachments")
    dialog.resize(420, 360)
    layout = QVBoxLayout(dialog)
    listing = QListWidget()
    layout.addWidget(listing)

    def fill():
        listing.clear()
        for ref, name in names(app, note_id):
            item = QListWidgetItem(name)
            item.setData(Qt.UserRole, ref)
            listing.addItem(item)

    def attach():
        path, _ = QFileDialog.getOpenFileName(dialog, "Attach a file")
        if path and app.lock.crypto.dek is not None:
            add(app, note_id, path)

    def save():
        item = listing.currentItem()
        if item is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            dialog, "Save unencrypted copy", item.text())
        if path and app.lock.crypto.dek is not None:
            save_copy(app, item.data(Qt.UserRole), path)

    def insert():
        item = listing.currentItem()
        if item is not None and writing.can_edit(app):
            app.editor.textCursor().insertText(markdown(item.text()))
            dialog.accept()

    def delete():
        item = listing.currentItem()
        if item is not None:
            remove(app, item.data(Qt.UserRole))

    def run(action):
        try:
            action()
            if app.lock.crypto.dek is not None:
                fill()
        except Exception as e:
            app.inform_user(f"Attachment problem: {e}", "#FF2424")

    for label, action in (("Attach File…", attach),
                          ("Insert Image Into Note", insert),
                          ("Save Unencrypted Copy…", save),
                          ("Remove Attachment", delete)):
        button = QPushButton(label)
        button.clicked.connect(lambda *_, a=action: run(a))
        layout.addWidget(button)
    run(lambda: None)
    dialog.exec()
    listing.clear()
    dialog.deleteLater()


def install(app, menu_action):
    menu_action("Attachments…", "", lambda *_: show(app))
