import os
import sys
import tempfile
from pathlib import Path

# Set before anything imports scripts.constants: tests never touch real data.
# THOUGHT_BOOK_DATA also keeps preferences in a file: on Windows they would
# otherwise be the installed app's registry entries, which HOME cannot redirect.
_home = tempfile.mkdtemp()
os.environ.update(THOUGHT_BOOK_DATA=_home, HOME=_home, APPDATA=_home, XDG_DATA_HOME=_home + "/data",
                  XDG_CONFIG_HOME=_home + "/config", QT_QPA_PLATFORM="offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QMessageBox

QSettings.setDefaultFormat(QSettings.IniFormat)


@pytest.fixture(scope="session")
def qt():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def clean(qt, monkeypatch):
    from scripts import Settings, device_key
    from scripts.constants import NOTES_DB
    assert str(NOTES_DB).startswith(_home), "refusing to run on real data"
    for suffix in ("", "-wal", "-shm", "-journal"):
        NOTES_DB.with_name(NOTES_DB.name + suffix).unlink(missing_ok=True)
    device_key.KEY_FILE.unlink(missing_ok=True)
    settings = Settings()
    assert Path(settings.fileName()).is_relative_to(_home), \
        "refusing to clear real preferences"
    settings.clear()
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    monkeypatch.setattr(QMessageBox, "question",
                        staticmethod(lambda *a, **k: QMessageBox.No))
    for name in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, name, staticmethod(lambda *a, **k: 0))
