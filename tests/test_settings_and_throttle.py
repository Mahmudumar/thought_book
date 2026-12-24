import time

from PySide6.QtWidgets import QPushButton, QTabWidget

from scripts import access
from scripts.password_manager import PasswordManager
from scripts.settings_manager import SettingsDialog
from test_vault_safety import PW, app, make, unlock  # noqa: F401


def test_wrong_passwords_slow_down_and_reset():
    db, _ = make()
    for _ in range(4):
        unlock(db, "wrong password")
    assert access.wait_seconds(db) == 0
    unlock(db, "wrong password")
    assert 0 < access.wait_seconds(db) <= 5
    blocked = unlock(db, PW)  # even the right one waits
    assert not blocked.correct and "Try again in" in blocked.error.text()
    assert access.wait_seconds(db, now=time.time() - 10**6) == access.MAX_WAIT
    db.set_config("unlock_after", "0")
    assert unlock(db, PW).correct and db.get_config("unlock_failures") == ""


def test_settings_has_working_sections(app):
    make()
    window, _ = app()
    dialog = SettingsDialog(window.db, PasswordManager, parent=window)
    tabs = dialog.findChild(QTabWidget)
    assert [tabs.tabText(i) for i in range(tabs.count())] == [
        "Security", "Backup", "Appearance", "Data", "General", "Editor",
        "Privacy", "Storage", "Search", "Shortcuts", "Updates", "Licensing",
        "About"]
    buttons = {b.text() for b in dialog.findChildren(QPushButton)}
    assert {"Back up now", "Restore a backup", "Create recovery key"} <= buttons
