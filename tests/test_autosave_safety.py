"""DB-14, DB-15, DB-16: the last edit survives, and nothing is overwritten."""
from PySide6.QtCore import QCoreApplication
from PySide6.QtTest import QTest

import note_app
from test_vault_safety import PW, add_note, app, make  # noqa: F401


def open_note(app):
    db, d = make()
    add_note(db, d.crypto.dek, "start")
    window, _ = app()
    window.handle_note_selection(window.notes_list_widget.item(0))
    return db, window


def body(window, db, note_id):
    return window.service.readable(db.get_note_content(note_id)[1])


def test_delete_keeps_the_pending_edit(app):
    db, window = open_note(app)
    note = window.current_note_id
    window.editor.setPlainText("last words")
    window.delete_current_note()
    assert body(window, db, note) == "last words"
    assert [r["id"] for r in db.get_trash()] == [note]


def test_continuous_typing_is_saved(app):
    db, window = open_note(app)
    window.max_wait_timer.setInterval(1500)
    for i in range(6):  # a change every 0.4 s never lets the 1 s timer finish
        window.editor.setPlainText(f"typing {i}")
        QTest.qWait(400)
    assert body(window, db, window.current_note_id).startswith("typing")


def test_outside_change_is_not_overwritten(app):
    db, window = open_note(app)
    note = window.current_note_id
    theirs = window.service.encrypt("theirs")
    db.save_note_content(note, "other", theirs)
    window.editor.setPlainText("mine")
    window.auto_save_note()
    assert db.get_note_content(note) == ("other", theirs)
    copy = window.current_note_id
    assert copy != note and body(window, db, copy) == "mine"
    window.editor.setPlainText("mine again")
    window.auto_save_note()  # later saves update the copy, no more copies
    assert window.current_note_id == copy and len(db.get_all_notes()) == 2


def test_only_one_instance():
    first = note_app.single_instance()
    assert first is not None and note_app.single_instance() is None
    first.unlock()
    assert note_app.single_instance() is not None
