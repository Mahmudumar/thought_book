"""DB-17 and DB-18."""
import os
import sqlite3

import pytest
from PySide6.QtWidgets import QInputDialog, QMessageBox

from scripts import backup, database_manager as dm, extras
from scripts.settings_manager import SettingsDialog
from scripts.password_manager import PasswordManager
from test_vault_safety import PW, add_note, app, make, read_note  # noqa: F401


def old_database(path):
    conn = sqlite3.connect(path)
    conn.executescript(
        "CREATE TABLE notes (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,"
        " content TEXT DEFAULT '', is_markdown INTEGER DEFAULT 1);"
        "INSERT INTO notes(title, content) VALUES('old', 'x');")
    conn.close()


def test_old_database_is_upgraded_in_place(tmp_path):
    old_database(tmp_path / "a.db")
    db = dm.DatabaseManager(str(tmp_path / "a.db"))
    assert dm.version(db.conn) == len(dm.MIGRATIONS)
    assert [r["title"] for r in db.get_all_notes()] == ["old"]
    assert db.conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_failed_migration_changes_nothing_and_is_snapshotted(tmp_path, monkeypatch):
    path = str(tmp_path / "a.db")
    dm.DatabaseManager(path).close()

    def broken(conn):
        conn.execute("CREATE TABLE half (x)")
        raise RuntimeError("stop")
    monkeypatch.setattr(dm, "MIGRATIONS", dm.MIGRATIONS + [broken])
    with pytest.raises(RuntimeError):
        dm.DatabaseManager(path)
    conn = sqlite3.connect(path)
    assert dm.version(conn) == len(dm.MIGRATIONS) - 1
    assert not conn.execute("SELECT 1 FROM sqlite_master WHERE name='half'").fetchone()
    assert len(os.listdir(tmp_path / "backups")) == 1


def test_newer_database_is_refused(tmp_path):
    path = str(tmp_path / "a.db")
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA user_version = 99")
    conn.close()
    with pytest.raises(dm.NewerDatabase):
        dm.DatabaseManager(path)


def test_backup_keeps_the_schema_version(tmp_path):
    db, d = make()
    add_note(db, d.crypto.dek)
    path = str(tmp_path / "b.tbbackup")
    backup.create(db.conn, path, PW)
    db.conn.execute("PRAGMA user_version = 0")
    backup.restore(db.conn, path, PW)
    assert dm.version(db.conn) == len(dm.MIGRATIONS) and read_note(db, d.crypto.dek) == "secret body"


@pytest.mark.parametrize("typed, cleared", [("wrong password", False), (PW, True)])
def test_clear_all_needs_the_password(app, monkeypatch, typed, cleared):
    db, d = make()
    add_note(db, d.crypto.dek)
    window, _ = app()
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a: QMessageBox.Yes))
    monkeypatch.setattr(QInputDialog, "getText", lambda *a: (typed, True))
    before = set(os.listdir(extras.BACKUPS)) if os.path.isdir(extras.BACKUPS) else set()
    SettingsDialog(window.db, PasswordManager, parent=window).clear_all_notes()
    assert len(db.get_all_notes()) == (0 if cleared else 1)
    assert len(db.get_trash()) == (1 if cleared else 0)
    new = set(os.listdir(extras.BACKUPS)) - before
    assert any(n.startswith("before-restore") for n in new) == cleared
