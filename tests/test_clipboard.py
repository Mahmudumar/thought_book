from PySide6.QtCore import QSettings
from PySide6.QtGui import QGuiApplication

from scripts import writing
from scripts.store import STORE


def test_own_copy_is_cleared_unless_switched_off(qt):
    board = QGuiApplication.clipboard()
    board.setText("secret")
    QSettings(*STORE).setValue("privacy/clear_clipboard", False)
    writing.clear_clipboard()
    assert board.text() == "secret"
    QSettings(*STORE).setValue("privacy/clear_clipboard", True)
    writing.clear_clipboard()
    assert board.text() == ""
