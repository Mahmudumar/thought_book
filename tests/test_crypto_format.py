import pytest

from scripts import backup
from scripts.database_manager import DatabaseManager, NewerDatabase


def test_format_is_recorded_and_newer_vaults_are_refused(tmp_path):
    path = str(tmp_path / "notes.db")
    db = DatabaseManager(path)
    assert db.get_config("crypto_format") == "1"
    db.set_config("crypto_format", "2")
    db.conn.close()
    with pytest.raises(NewerDatabase):
        DatabaseManager(path)


def test_newer_backup_file_is_named_as_such(tmp_path):
    path = tmp_path / "later.tbbackup"
    path.write_bytes(b"TBBK2" + bytes(40))
    db = DatabaseManager(str(tmp_path / "notes.db"))
    with pytest.raises(ValueError, match="newer version"):
        backup.restore(db.conn, str(path), "password")
