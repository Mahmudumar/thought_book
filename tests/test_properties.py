from types import SimpleNamespace

from cryptography.fernet import Fernet

from scripts import properties
from scripts.database_manager import DatabaseManager


def test_properties_are_encrypted_per_note_and_tidied(qt, tmp_path):
    cipher = Fernet(Fernet.generate_key())
    app = SimpleNamespace(
        db=DatabaseManager(str(tmp_path / "notes.db")),
        lock=SimpleNamespace(crypto=SimpleNamespace(dek=b"unlocked")),
        service=SimpleNamespace(
            encrypt=lambda t: cipher.encrypt(t.encode()).decode(),
            decrypt=lambda t: cipher.decrypt(t.encode()).decode()))
    properties.save(app, 1, [("Status", "Draft"), ("status", "Final"), ("", "x")])
    assert properties.load(app, 1) == [["status", "Final"]]
    assert properties.load(app, 2) == []
    assert "Final" not in app.db.get_config("props_1")
    assert properties.Editor(None, properties.load(app, 1)).pairs() == [
        ("status", "Final")]
    properties.save(app, 1, [])
    assert properties.load(app, 1) == []


def test_deleting_forever_removes_properties(tmp_path):
    db = DatabaseManager(str(tmp_path / "notes.db"))
    db.conn.execute("INSERT INTO notes(id, title, content, deleted_at) "
                    "VALUES(1, '', '', '2026-01-01')")
    db.set_config("props_1", "x")
    db.purge_note(1)
    assert db.get_config("props_1") == ""
