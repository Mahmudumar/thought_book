import json

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QInputDialog, QLineEdit, QPushButton

import note_app
from scripts import license_manager, onboarding, vault
from scripts.password_manager import PasswordManager
from test_vault_safety import PW, app, make  # noqa: F401


def test_first_run_sets_a_password_then_welcomes(qt, monkeypatch):
    monkeypatch.setattr(note_app.NoteApp, "background_update_check", lambda self: None)
    seen = []

    def choose(self):
        assert self.set_new
        self.new_password_input.setText(PW)
        self.confirm_password_input.setText(PW)
        self.okay_new()

    def walk(self):
        self.go(1)
        self.create_key()
        seen.append(self.key_box.text())
        self.go(1)
        self.go(1)
        seen.append(self.result())
    monkeypatch.setattr(PasswordManager, "exec", choose)
    monkeypatch.setattr(onboarding.Welcome, "exec", walk)
    window = note_app.NoteApp(qt)
    assert vault.mode(window.db) == vault.PASSWORD and window.lock.crypto.dek
    assert len(seen[0]) == 39 and seen[1] == 1 and window.db.get_config("recovery_DEK")
    assert not window.settings_manager.is_first_run and window.editor.isEnabled()
    window.title_entry.setText("first")
    window.editor.setPlainText("hello")
    window.flush_autosave()
    assert [n["title"] for n in window.service.list()] == ["first"]


def license_window(window, act):
    seen = {}

    def run():
        dialog = window.license_man.license_window
        try:
            act(dialog, seen)
        finally:
            dialog.reject()
    QTimer.singleShot(0, run)
    window.open_license_buy()
    return seen


def button(dialog, text):
    return next(b for b in dialog.findChildren(QPushButton) if b.text() == text)


def test_wrong_license_stays_open_with_a_message(app):
    make()
    window, _ = app()

    def act(dialog, seen):
        button(dialog, "Activate").click()
        seen["empty"] = window.license_man.status.text(), dialog.isVisible()
        data, key = dialog.findChildren(QLineEdit)
        data.setText(json.dumps({"device_id": "x"}))
        key.setText("bm9wZQ==")
        button(dialog, "Activate").click()
        seen["wrong"] = window.license_man.status.text(), dialog.isVisible()
    seen = license_window(window, act)
    assert "both" in seen["empty"][0] and seen["empty"][1]
    assert "not valid" in seen["wrong"][0] and seen["wrong"][1]
    assert not window.is_premium_user()


def test_email_prompt_can_be_cancelled(app, monkeypatch):
    make()
    window, _ = app()
    license_manager.EMAIL_ID_FILE.unlink(missing_ok=True)
    asked, posted = [], []
    monkeypatch.setattr(QInputDialog, "getText",
                        lambda *a, **k: asked.append(1) or ("", False))
    monkeypatch.setattr(license_manager.requests, "post", lambda *a, **k: posted.append(1))
    license_window(window, lambda d, s: button(d, "Purchase a license").click())
    assert asked == [1] and posted == []


def test_payment_failure_is_reported_and_can_be_retried(app, monkeypatch):
    make()
    window, _ = app()
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("a@b.co", True))

    def offline(*a, **k):
        assert k["timeout"]
        raise OSError("offline")
    monkeypatch.setattr(license_manager.requests, "post", offline)

    def act(dialog, seen):
        button(dialog, "Purchase a license").click()
        seen["result"] = (window.license_man.status.text(),
                          button(dialog, "Purchase a license").isEnabled())
    seen = license_window(window, act)
    assert "could not be started" in seen["result"][0] and seen["result"][1]
    license_manager.EMAIL_ID_FILE.unlink(missing_ok=True)
