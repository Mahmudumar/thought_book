"""The damaged-database prompt, with the dialogs answered by the test."""
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from scripts import backup, rescue
from scripts.constants import NOTES_DB
from test_vault_safety import PW, add_note, make


def test_quit_leaves_the_damaged_file(monkeypatch):
    NOTES_DB.write_bytes(b"garbage" * 500)
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda self: None)
    assert rescue.ensure_healthy() is False
    assert NOTES_DB.read_bytes() == b"garbage" * 500


def test_restore_from_the_prompt(monkeypatch, tmp_path):
    db, d = make()
    add_note(db, d.crypto.dek)
    good = str(tmp_path / "good.tbbackup")
    backup.create(db.conn, good, PW)
    db.close()
    NOTES_DB.write_bytes(b"garbage" * 500)
    monkeypatch.setattr(QMessageBox, "clickedButton",
                        lambda self: self.buttons()[[b.text() for b in self.buttons()]
                                                    .index("Restore a backup")])
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (good, ""))
    monkeypatch.setattr(QInputDialog, "getText", lambda *a: (PW, True))
    assert rescue.ensure_healthy() is True
    assert not rescue.damaged(str(NOTES_DB))
    for f in NOTES_DB.parent.glob(NOTES_DB.name + ".damaged-*"):
        f.unlink()
