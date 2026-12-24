"""Creating, renaming, moving and deleting folders."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QInputDialog, QLabel,
                               QListWidget, QListWidgetItem, QMenu, QMessageBox,
                               QVBoxLayout)

from scripts import folders


def view_of(folder_id):
    return f"folder:{folder_id}"


def folder_of(view):
    return int(view[7:]) if view.startswith("folder:") else None


def pick(app, title, top_label, exclude=()):
    """Ask for a folder. Returns (chosen, folder_id); None is the top level."""
    dialog = QDialog(app)
    dialog.setWindowTitle(title)
    dialog.resize(340, 380)
    layout = QVBoxLayout(dialog)
    heading = QLabel(title)
    heading.setObjectName("heading")
    layout.addWidget(heading)
    listing = QListWidget()
    layout.addWidget(listing)
    rows = [(None, 0, top_label)] + [
        (i, depth + 1, name) for i, depth, name in folders.tree(app.service.folders())
        if i not in exclude]
    for folder_id, depth, name in rows:
        item = QListWidgetItem("    " * depth + name)
        item.setData(Qt.UserRole, folder_id)
        listing.addItem(item)
    listing.setCurrentRow(0)
    listing.itemActivated.connect(lambda _: dialog.accept())
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    ok = dialog.exec() == QDialog.Accepted and listing.currentItem() is not None
    chosen = listing.currentItem().data(Qt.UserRole) if ok else None
    dialog.deleteLater()  # folder names are private
    return ok, chosen


def _ask_name(app, title, text=""):
    name, ok = QInputDialog.getText(app, title, "Folder name:", text=text)
    return name.strip() if ok else ""


def _redraw(app):
    app.refresh_notes_list()
    app.select_note(app.current_note_id)


def new(app, parent_id=None):
    app.flush_autosave()
    name = _ask_name(app, "New folder")
    if not name:
        return
    app.view = view_of(app.service.create_folder(name, parent_id))
    _redraw(app)


def rename(app, folder_id):
    old = next((n for i, _, n in app.service.folders() if i == folder_id), "")
    name = _ask_name(app, "Rename folder", old)
    if name:
        app.service.rename_folder(folder_id, name)
        _redraw(app)


def move(app, folder_id):
    inside = folders.subtree(app.service.folders(), folder_id)
    ok, parent = pick(app, "Move folder to", "Top level", exclude=inside)
    if ok:
        app.service.move_folder(folder_id, parent)
        _redraw(app)


def delete(app, folder_id):
    if QMessageBox.question(
            app, "Delete folder",
            "Delete this folder? No note is deleted: its notes and subfolders "
            "move up one level.") != QMessageBox.Yes:
        return
    app.flush_autosave()
    app.db.delete_folder(folder_id)
    if app.view == view_of(folder_id):
        app.view = "all"
    _redraw(app)


def move_note(app):
    app.flush_autosave()
    note_id = app.current_note_id
    if note_id is None:
        app.inform_user("Open a note to move it.")
        return
    ok, folder_id = pick(app, "Move note to", "No folder")
    if ok:
        app.db.set_note_folder(note_id, folder_id)
        _redraw(app)


def nav_menu(app, position):
    """Right-click on the navigation pane."""
    item = app.nav.itemAt(position)
    folder_id = folder_of(item.data(Qt.UserRole)) if item else None
    menu = QMenu(app)
    if folder_id is None:
        menu.addAction("New folder…", lambda: new(app))
    else:
        menu.addAction("New subfolder…", lambda: new(app, folder_id))
        menu.addAction("Rename…", lambda: rename(app, folder_id))
        menu.addAction("Move to…", lambda: move(app, folder_id))
        menu.addAction("Delete folder…", lambda: delete(app, folder_id))
    menu.exec(app.nav.viewport().mapToGlobal(position))
    menu.deleteLater()
