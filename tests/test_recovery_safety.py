"""DB-10, DB-11, DB-13: damaged data must not block or destroy good data."""
import os

import pytest
from cryptography.fernet import Fernet

from scripts import backup, rescue
from scripts.constants import LICENSE_FILE, NOTES_DB
from test_vault_safety import PW, add_note, app, make, read_note  # noqa: F401


@pytest.mark.parametrize("junk", ["not json", "[1]", "{}",
                                  '{"license_data": 1, "license_key": 2}'])
def test_bad_license_does_not_block_startup(app, junk):
    make()
    LICENSE_FILE.write_text(junk)
    window, _ = app()
    assert not window.is_premium_user()
    assert open(f"{LICENSE_FILE}.rejected").read() == junk


@pytest.mark.parametrize("break_title", [False, True])
def test_unreadable_note_is_never_overwritten(app, break_title):
    db, d = make()
    good = Fernet(d.crypto.dek).encrypt(b"body").decode()
    title, content = ("enc1:junk", good) if break_title else ("t", "junk")
    note = db.create_note(title, content)
    window, _ = app()
    before = db.get_note_content(note)  # startup encrypts plain titles
    window.handle_note_selection(window.notes_list_widget.item(0))
    assert window.editor.isReadOnly() and window.editor.toPlainText() == ""
    window.editor.setPlainText("typed over")  # even if something sets text
    window.auto_save_note()
    assert db.get_note_content(note) == before
    window.create_new_note()
    assert not window.editor.isReadOnly()


def test_one_bad_note_does_not_break_search(app):
    db, d = make()
    add_note(db, d.crypto.dek, "findme")
    db.create_note("t", "junk")
    window, _ = app()
    window.notes_list_search.setText("findme")
    assert window.notes_list_widget.count() == 1


def test_damaged_database_is_kept_and_restored(tmp_path):
    db, d = make()
    add_note(db, d.crypto.dek)
    good = str(tmp_path / "good.tbbackup")
    backup.create(db.conn, good, PW)
    db.close()
    NOTES_DB.write_bytes(b"garbage" * 500)
    assert rescue.damaged(str(NOTES_DB))
    with pytest.raises(Exception):
        rescue.recover(good, "wrong password")
    assert NOTES_DB.read_bytes() == b"garbage" * 500
    rescue.recover(good, PW)
    assert not rescue.damaged(str(NOTES_DB))
    kept = list(NOTES_DB.parent.glob(NOTES_DB.name + ".damaged-*"))
    assert kept[-1].read_bytes() == b"garbage" * 500
    from scripts.database_manager import DatabaseManager
    assert read_note(DatabaseManager(), d.crypto.dek) == "secret body"
    for f in kept:
        f.unlink()


def test_failed_backup_keeps_the_old_file(tmp_path, monkeypatch):
    db, d = make()
    add_note(db, d.crypto.dek)
    path = tmp_path / "b.tbbackup"
    path.write_bytes(b"old good copy")

    def fail(_):
        raise ValueError("bad copy")
    monkeypatch.setattr(backup, "_load", fail)
    with pytest.raises(ValueError):
        backup.create(db.conn, str(path), PW)
    assert path.read_bytes() == b"old good copy"
    assert os.listdir(tmp_path) == ["b.tbbackup"]


def test_empty_vault_does_not_rotate_backups(tmp_path):
    db, d = make()
    old = [f"auto-2026-01-0{i}.tbbackup" for i in range(1, 8)]
    for name in old:
        (tmp_path / name).write_bytes(b"x")
    backup.daily(db.conn, str(tmp_path), d.crypto.dek, "2026-02-01")
    assert sorted(os.listdir(tmp_path)) == old


def test_snapshots_never_overwrite_and_work_without_a_key(tmp_path):
    db, d = make()
    add_note(db, d.crypto.dek)
    backup.snapshot(db.conn, str(tmp_path), d.crypto.dek)
    backup.snapshot(db.conn, str(tmp_path), d.crypto.dek)
    backup.snapshot(db.conn, str(tmp_path), None)
    assert len(os.listdir(tmp_path)) == 3
