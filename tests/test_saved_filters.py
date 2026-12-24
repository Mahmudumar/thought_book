from types import SimpleNamespace

from cryptography.fernet import Fernet

from scripts import saved_filters
from scripts.database_manager import DatabaseManager


def test_filters_are_stored_encrypted_replaced_and_deleted(tmp_path):
    cipher = Fernet(Fernet.generate_key())
    app = SimpleNamespace(
        db=DatabaseManager(str(tmp_path / "notes.db")),
        lock=SimpleNamespace(crypto=SimpleNamespace(dek=b"unlocked")),
        service=SimpleNamespace(
            encrypt=lambda t: cipher.encrypt(t.encode()).decode(),
            decrypt=lambda t: cipher.decrypt(t.encode()).decode()))
    saved_filters.put(app, "Money", "salary")
    saved_filters.put(app, "Money", "invoice")
    assert saved_filters.load(app) == {"Money": "invoice"}
    assert "invoice" not in app.db.get_config("saved_filters")
    saved_filters.put(app, "Money", None)
    assert saved_filters.load(app) == {}
