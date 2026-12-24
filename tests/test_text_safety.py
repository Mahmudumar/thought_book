"""DB-07, DB-08, DB-09, ARC-01, ARC-03."""
import pytest

import note_app
from scripts import Settings, vault
from scripts.license_manager import LicenseManager
from test_vault_safety import app, make  # noqa: F401  (fixture)

TEXT = "    indented code\n\ntrailing lines\n\n"


def start(app):
    make()
    return app()[0]


def reopen(window):
    window.refresh_notes_list()
    window.handle_note_selection(window.notes_list_widget.item(0))
    return window.editor.toPlainText()


def test_autosave_keeps_whitespace(app):
    window = start(app)
    window.create_new_note()
    window.editor.setPlainText(TEXT)
    window.flush_autosave()
    assert reopen(window) == TEXT


def test_whitespace_only_note_is_still_encrypted(app):
    window = start(app)
    window.editor.setPlainText("\n\n   ")
    window.create_new_note()
    stored = window.db.conn.execute("SELECT content FROM notes").fetchone()[0]
    assert isinstance(stored, str) and stored.startswith("gAAAA")


def test_quick_capture_keeps_whitespace(app):
    window = start(app)
    window.quick_capture.text.setPlainText(TEXT)
    window.quick_capture.save()
    assert reopen(window) == TEXT


def fill(window, count):
    for _ in range(count):
        window.db.create_note("", "")
    window.refresh_notes_list()


def test_blank_editor_is_read_only_at_the_free_limit(app):
    window = start(app)
    fill(window, note_app.MAX_NOTE_AMOUNT)
    assert window.editor.isReadOnly() and window.title_entry.isReadOnly()
    window.handle_note_selection(window.notes_list_widget.item(0))
    assert not window.editor.isReadOnly()
    window.delete_current_note()  # 99 notes: room again
    assert not window.editor.isReadOnly()


def test_premium_has_no_limit(app, monkeypatch):
    monkeypatch.setattr(LicenseManager, "is_premium_user", lambda self: True)
    window = start(app)
    fill(window, note_app.MAX_NOTE_AMOUNT + 1)
    assert not window.editor.isReadOnly()


def test_quick_capture_survives_lock_and_restart(app):
    window = start(app)
    window.quick_capture.text.setPlainText(TEXT)
    window.lock_app()
    assert window.quick_capture.text.toPlainText() == TEXT
    assert "indented" not in window.db.get_config("capture_draft")
    second = app()[0]  # restart, without saving
    assert second.quick_capture.text.toPlainText() == TEXT
    second.quick_capture.save()
    assert not second.db.get_config("capture_draft")


def test_quick_capture_survives_quit(app):
    window = start(app)
    window.quick_capture.text.setPlainText("idea")
    window.abouttoquit()
    assert app()[0].quick_capture.text.toPlainText() == "idea"


def test_full_vault_keeps_quick_capture(app):
    window = start(app)
    fill(window, note_app.MAX_NOTE_AMOUNT)
    window.quick_capture.text.setPlainText("idea")
    window.quick_capture.save()
    window.lock_app()
    assert window.quick_capture.text.toPlainText() == "idea"


def test_no_idle_timer_without_autolock(app):
    window = start(app)
    assert not window.autolock_timer.isActive()


def test_autolock_locks_once_and_can_be_switched_off(app, monkeypatch):
    monkeypatch.setattr(LicenseManager, "is_premium_user", lambda self: True)
    window = start(app)
    timer = window.autolock_timer
    assert timer.isActive() and timer.isSingleShot()
    assert timer.interval() == 5 * 60 * 1000
    for _ in range(3):
        window.after_settings_exit()
    locks = []
    monkeypatch.setattr(window.lock, "lock_DEK", lambda: locks.append(1))
    monkeypatch.setattr(note_app.PasswordManager, "exec",
                        lambda self: setattr(self, "correct", True))
    monkeypatch.setattr(window, "unlock_app", lambda: None)
    timer.timeout.emit()
    assert len(locks) == 1
    Settings(window.db).autolock_enabled = False
    window.after_settings_exit()
    assert not timer.isActive()
