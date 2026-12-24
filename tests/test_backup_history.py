from scripts import backup, backup_history, vault
from scripts.database_manager import DatabaseManager

PW = "correct horse battery staple"


def test_history_lists_and_verifies_without_changing_anything(qt, tmp_path):
    db = DatabaseManager(str(tmp_path / "notes.db"))
    vault.set_password(db.conn, b"a" * 43 + b"=", PW)
    path = str(tmp_path / "manual.tbbackup")
    backup.create(db.conn, path, PW)

    dialog = backup_history.History(None, [str(tmp_path), str(tmp_path / "gone")])
    assert dialog.files.count() == 1
    before = db.conn.total_changes
    dialog.ask = lambda automatic: PW
    dialog.verify(path)
    assert dialog.result_label.text().startswith("✓")
    dialog.ask = lambda automatic: "wrong password"
    dialog.verify(path)
    assert dialog.result_label.text().startswith("✗ Wrong password")
    assert db.conn.total_changes == before


def test_weekly_schedule_and_retention(tmp_path):
    db = DatabaseManager(str(tmp_path / "notes.db"))
    key = b"a" * 43 + b"="
    vault.set_password(db.conn, key, PW)
    db.conn.execute("INSERT INTO notes(title, content) VALUES('', '')")
    folder = tmp_path / "b"
    for day in range(1, 30):
        backup.daily(db.conn, str(folder), key, f"2026-11-{day:02}", 7, 3)
    assert sorted(p.name[5:15] for p in folder.iterdir()) == [
        "2026-11-15", "2026-11-22", "2026-11-29"]
