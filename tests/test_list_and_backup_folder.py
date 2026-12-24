"""ARC-02 and the second backup folder (DB-13)."""
import os

from PySide6.QtCore import QSettings

from scripts import extras
from scripts.password_manager import PasswordManager
from test_vault_safety import add_note, app, make  # noqa: F401


def start(app, count=5):
    db, d = make()
    for i in range(count):
        add_note(db, d.crypto.dek, f"body {i}")
    window, _ = app()
    return db, window


def test_a_save_decrypts_only_what_changed(app, monkeypatch):
    db, window = start(app)
    window.handle_note_selection(window.notes_list_widget.item(0))
    calls, real = [], window.service.decrypt
    monkeypatch.setattr(window.service, "decrypt",
                        lambda t: calls.append(t) or real(t))
    window.editor.setPlainText("changed")
    window.auto_save_note()
    assert 1 <= len(calls) <= 2  # the new title and the new preview
    assert "changed" in window.notes_list_widget.currentItem().text()


def test_locking_forgets_decrypted_text(app, monkeypatch):
    db, window = start(app)
    window.notes_list_search.setText("body")
    assert window.service.bodies and window.service.previews
    held = []
    monkeypatch.setattr(PasswordManager, "exec", lambda self: held.append(
        (window.notes, window.service.titles, window.service.previews,
         window.service.bodies)) or setattr(self, "correct", False))
    monkeypatch.setattr("sys.exit", lambda *a: None)
    monkeypatch.setattr(window.master, "exit", lambda *a: None)
    window.lock_app()
    assert held == [([], {}, {}, {})]


def test_backups_are_copied_to_the_second_folder(app, tmp_path):
    db, window = start(app, 1)
    settings = QSettings("BM", "BMTB")
    settings.setValue(extras.SECOND_FOLDER, str(tmp_path))
    extras.auto_backup(window)
    assert len(os.listdir(tmp_path / "Thought Book backups")) == 1
    settings.setValue(extras.SECOND_FOLDER, str(tmp_path / "unplugged"))
    extras.auto_backup(window)
    assert not (tmp_path / "unplugged").exists()
    assert "Second backup failed" in window.statusArea.currentMessage()
    extras.stop_second_folder(window)
    assert not settings.value(extras.SECOND_FOLDER, "", type=str)
