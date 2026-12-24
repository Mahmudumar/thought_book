from PySide6.QtWidgets import QCheckBox, QLineEdit

from scripts import Settings, extras, recovery
from scripts.password_manager import PasswordManager
from test_vault_safety import PW, make, unlock  # noqa: F401


def test_errors_show_in_the_window(qt):
    db, _ = make()
    d = unlock(db, "wrong password")
    assert not d.correct and "Wrong password" in d.error.text()
    d.findChild(QCheckBox).setChecked(True)
    assert d.password_input.echoMode() == QLineEdit.Normal
    d.forgot_password()
    assert "No recovery key" in d.error.text()


def test_recovery_window(qt):
    db, first = make()
    key = recovery.create(db, first.crypto.dek)
    lock = PasswordManager(db, Settings(db))
    box = extras.RecoveryDialog(lock)
    box.new.setText("a new long password")
    box.again.setText("a new long password")
    box.key.setText("WRONG")
    box.reset()
    assert "did not work" in box.error.text() and unlock(db, PW).correct
    box.key.setText(key)
    box.reset()
    assert unlock(db, "a new long password").correct
