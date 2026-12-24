"""Password and restore logic, without dialogs."""
import pytest

from scripts import access, backup
from scripts.crypto import Cryptography
from scripts.database_manager import DatabaseManager

PW = "correct horse battery"


def test_create_unlock_change(tmp_path):
    db, crypto = DatabaseManager(str(tmp_path / "a.db")), Cryptography()
    access.create(db, crypto, PW)
    key = crypto.dek
    with pytest.raises(access.VaultExists):
        access.create(db, crypto, PW)
    assert access.unlock(db, Cryptography(), "wrong password") is None
    assert access.unlock(db, Cryptography(), PW + " ") == PW
    access.change(db, crypto, PW, "another long password")
    assert crypto.dek == key and access.match(db, PW) is None


def test_password_is_asked_only_when_needed(tmp_path):
    db, crypto = DatabaseManager(str(tmp_path / "a.db")), Cryptography()
    access.create(db, crypto, PW)
    manual, auto = str(tmp_path / "m.tbbackup"), str(tmp_path / "a.tbbackup")
    backup.create(db.conn, manual, PW)
    backup.create_auto(db.conn, auto, crypto.dek)
    asked = []
    ask = lambda automatic: asked.append(automatic) or PW
    assert backup.password_for(manual, ask) == PW
    assert backup.password_for(auto, ask) == PW
    assert asked == [False, True]
