"""Line-by-line differences between two notes. Nothing is changed or saved."""
import difflib

from PySide6.QtWidgets import QDialog, QInputDialog, QPlainTextEdit, QVBoxLayout


def difference(first, second, first_name, second_name):
    return "\n".join(difflib.unified_diff(
        first.splitlines(), second.splitlines(),
        first_name, second_name, lineterm="", n=3))


def show(app):
    if app.current_note_id is None or app.lock.crypto.dek is None:
        return
    app.flush_autosave()  # compare what is on screen
    notes = app.service.list()
    current = next((n for n in notes if n["id"] == app.current_note_id), None)
    others = [n for n in notes if n is not current]
    if current is None or not others:
        app.inform_user("There is no other note to compare with.")
        return
    # numbered, so that notes with the same title can be told apart
    labels = [f"{i}. {n['title'] or 'Untitled'}" for i, n in enumerate(others, 1)]
    label, ok = QInputDialog.getItem(
        app, "Compare Notes", "Compare this note with:", labels, 0, False)
    if not ok or app.lock.crypto.dek is None:
        return
    other = others[labels.index(label)]
    first = app.service._body(current["content"])
    second = app.service._body(other["content"])
    if first is None or second is None:
        app.inform_user("One of these notes cannot be read.", "#FF2424")
        return
    names = [n["title"] or "Untitled" for n in (current, other)]
    dialog = QDialog(app)
    dialog.setWindowTitle("Compare Notes")
    dialog.resize(640, 480)
    view = QPlainTextEdit()
    view.setReadOnly(True)
    view.setPlainText(
        "Lines starting with - are only in the first note, + only in the "
        "second.\n\n" + difference(first, second, *names)
        if first.splitlines() != second.splitlines()
        else "The text of these notes is the same.")
    QVBoxLayout(dialog).addWidget(view)
    dialog.exec()
    view.clear()  # no note text left in a closed window
    dialog.deleteLater()


def install(app, menu_action):
    menu_action("Compare With Another Note…", "", lambda *_: show(app))
