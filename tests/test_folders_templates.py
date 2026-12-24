"""Folders, templates, upgrading a version 1 vault and locking with windows open."""
import os
import sqlite3

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QInputDialog

from scripts import (backup, database_manager as dm, folder_ui, folders, history_ui,
                     navigation, templates_ui, trash)
from test_vault_safety import PW, app, make  # noqa: F401


def start(app):
    make()
    window, prompts = app()
    return window, window.service


def shown(window):
    items = window.notes_list_widget
    return {items.item(i).data(Qt.UserRole) for i in range(items.count())}


def names(service):
    return [(depth, name) for _, depth, name in folders.tree(service.folders())]


def test_nested_folders_filter_and_stay_encrypted(app):
    window, s = start(app)
    work = s.create_folder("Secret Work")
    sub = s.create_folder("Clients", work)
    a = s.create("a", "x", work).note_id
    b = s.create("b", "x", sub).note_id
    c = s.create("c", "x").note_id
    window.view = folder_ui.view_of(work)
    window.refresh_notes_list()
    assert shown(window) == {a, b}
    navigation.choose(window, folder_ui.view_of(sub))
    assert shown(window) == {b}
    assert names(s) == [(0, "Secret Work"), (1, "Clients")]
    raw = str([tuple(r) for r in window.db.get_folders()])
    assert "Secret" not in raw and "Clients" not in raw
    assert c not in shown(window)


def test_deleting_a_folder_deletes_no_note(app):
    window, s = start(app)
    top = s.create_folder("top")
    mid = s.create_folder("mid", top)
    leaf = s.create_folder("leaf", mid)
    note = s.create("a", "x", mid).note_id
    trashed = s.create("t", "x", mid).note_id
    window.db.delete_note(trashed)
    window.db.delete_folder(mid)
    assert names(s) == [(0, "top"), (1, "leaf")]
    assert window.db.note_folder(note) == top
    assert window.db.note_folder(trashed) == top
    assert leaf and len(window.db.get_all_notes()) == 1


def test_a_folder_cannot_move_into_itself(app):
    _, s = start(app)
    a = s.create_folder("a")
    b = s.create_folder("b", a)
    for target in (a, b):
        with pytest.raises(ValueError):
            s.move_folder(a, target)
    s.move_folder(b, None)
    assert names(s) == [(0, "a"), (0, "b")]


def test_broken_parents_stay_visible():
    assert {i for i, _, _ in folders.tree([(1, 2, "a"), (2, 1, "b"), (3, 99, "c")])} == {1, 2, 3}


def test_new_note_goes_into_the_viewed_folder(app):
    window, s = start(app)
    folder = s.create_folder("f")
    window.view = folder_ui.view_of(folder)
    window.refresh_notes_list()
    window.create_new_note()
    assert window.db.note_folder(window.current_note_id) == folder
    assert window.view == folder_ui.view_of(folder)


def test_conflicted_copy_stays_in_the_folder(app):
    window, s = start(app)
    folder = s.create_folder("f")
    saved = s.create("a", "x", folder)
    window.db.save_note_content(saved.note_id, "other", "")
    copy = s.save(saved.note_id, "a", "mine", expected=saved.stored)
    assert copy.conflicted and window.db.note_folder(copy.note_id) == folder


def test_templates(app, monkeypatch):
    window, s = start(app)
    window.current_note_id = s.create("Weekly", "Week of {date}\nsecret plan").note_id
    window.display_note_content()
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Weekly review", True))
    templates_ui.save_current(window)
    raw = str([tuple(r) for r in window.db.get_templates()])
    assert "secret" not in raw and "Weekly" not in raw
    dialog = templates_ui.TemplateDialog(window)
    assert dialog.entries[0][1] == "Weekly review" and dialog.delete_button.isEnabled()
    assert "{date}" not in dialog.preview.toPlainText()
    dialog.use()
    window.new_note_with(*dialog.chosen)
    assert window.title_entry.text() == "Weekly review"
    assert "secret plan" in window.editor.toPlainText()
    assert len(window.db.get_all_notes()) == 2
    dialog.listing.setCurrentRow(1)  # a built-in one cannot be deleted
    assert not dialog.delete_button.isEnabled()


def test_template_respects_the_free_limit(app, monkeypatch):
    window, _ = start(app)
    monkeypatch.setattr(window, "lock_unlimited_notes", lambda: True)
    window.new_note_with("t", "body")
    assert window.db.get_all_notes() == []


def test_folders_and_templates_survive_backup(app, tmp_path):
    window, s = start(app)
    folder = s.create_folder("kept")
    s.create("a", "x", folder)
    s.create_template("tpl", "body")
    path = str(tmp_path / "b.tbbackup")
    backup.create(window.db.conn, path, PW)
    window.db.delete_folder(folder)
    backup.restore(window.db.conn, path, PW)
    assert names(s) == [(0, "kept")] and [t[1:] for t in s.templates()] == [("tpl", "body")]


def version_one(path):
    """A vault as stage 6d left it."""
    conn = sqlite3.connect(path)
    dm._baseline(conn)
    conn.execute("INSERT INTO notes(title, content) VALUES('old', 'x')")
    conn.execute("PRAGMA user_version = 1")
    conn.commit()
    conn.close()


def test_version_one_is_upgraded_with_a_snapshot(tmp_path):
    path = str(tmp_path / "a.db")
    version_one(path)
    db = dm.DatabaseManager(path)
    assert dm.version(db.conn) == 4
    assert [tuple(r)[1:3] for r in db.get_all_notes_with_content()] == [("old", "x")]
    copy, = os.listdir(tmp_path / "backups")
    assert dm.version(sqlite3.connect(tmp_path / "backups" / copy)) == 1


def test_a_version_one_backup_restores_into_the_new_schema(tmp_path):
    version_one(str(tmp_path / "old.db"))
    old = sqlite3.connect(tmp_path / "old.db")
    old.execute("INSERT INTO config VALUES('encDEK', 'k')")
    old.commit()
    backup.create(old, str(tmp_path / "old.tbbackup"), PW)
    db = dm.DatabaseManager(str(tmp_path / "new.db"))
    backup.restore(db.conn, str(tmp_path / "old.tbbackup"), PW)
    assert dm.version(db.conn) == 4 and db.get_folders() == []


@pytest.mark.parametrize("opener", [
    lambda w: trash.show(w), lambda w: history_ui.show(w),
    lambda w: templates_ui.show(w), lambda w: folder_ui.move_note(w),
    lambda w: w.open_settings_dialog()])
def test_locking_closes_open_windows(app, opener):
    window, s = start(app)
    window.current_note_id = s.create("private", "private text").note_id
    window.display_note_content()
    seen = []

    def lock():
        dialog = QApplication.activeModalWidget()
        seen.append(dialog)
        window.lock_app()  # the unlock prompt is answered by the fixture
        seen.append(dialog is not None and dialog.isVisible())

    def give_up():
        if QApplication.activeModalWidget():
            QApplication.activeModalWidget().reject()
    timers = []
    for delay, slot in ((50, lock), (3000, give_up)):
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(slot)
        timer.start(delay)
        timers.append(timer)
    opener(window)
    for timer in timers:  # must not fire inside a later test
        timer.stop()
    assert seen[0] is not None and seen[1] is False
