"""The note service works with no window at all."""
import subprocess
import sys

from cryptography.fernet import Fernet

from scripts.database_manager import DatabaseManager
from scripts.notes import NoteService


def test_round_trip_is_encrypted_and_exact(tmp_path):
    key = Fernet.generate_key()
    service = NoteService(DatabaseManager(str(tmp_path / "n.db")), lambda: key)
    note = service.create("Title", "  body\n")
    assert "Title" not in note.stored[0] and "body" not in note.stored[1]
    loaded = service.load(note.note_id)
    assert (loaded.title, loaded.body, loaded.readable) == ("Title", "  body\n", True)
    assert [n["id"] for n in service.search("body", service.list())] == [note.note_id]


def test_needs_no_user_interface():
    code = "import sys, scripts.notes; assert not [m for m in sys.modules if 'QtWidgets' in m]"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
