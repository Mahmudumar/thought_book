from types import SimpleNamespace

from cryptography.fernet import Fernet

from scripts import search_history
from scripts.database_manager import DatabaseManager


def test_searches_are_stored_encrypted_and_can_be_cleared(tmp_path):
    cipher = Fernet(Fernet.generate_key())
    box = SimpleNamespace(value="")
    app = SimpleNamespace(
        db=DatabaseManager(str(tmp_path / "notes.db")),
        lock=SimpleNamespace(crypto=SimpleNamespace(dek=b"unlocked")),
        service=SimpleNamespace(
            encrypt=lambda t: cipher.encrypt(t.encode()).decode(),
            decrypt=lambda t: cipher.decrypt(t.encode()).decode()),
        notes_list_search=SimpleNamespace(text=lambda: box.value))
    for box.value in ("salary", "bank", "Salary", "  "):
        search_history.remember(app)
    assert search_history.load(app) == ["Salary", "bank"]
    assert "bank" not in app.db.get_config("search_history")
    search_history.clear(app)
    assert search_history.load(app) == []
