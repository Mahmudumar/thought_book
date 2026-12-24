"""Tools > Restore Backup, with the dialogs answered by the test."""
import pytest
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QApplication, QFileDialog, QInputDialog,
                               QMessageBox)

from scripts import backup
from test_vault_safety import PW, add_note, app, make  # noqa: F401


@pytest.mark.parametrize("typed, restored", [("wrong password", False), (PW, True)])
def test_restore_from_the_menu(app, monkeypatch, tmp_path, typed, restored):
    db, d = make()
    add_note(db, d.crypto.dek)
    path = str(tmp_path / "b.tbbackup")
    backup.create(db.conn, path, PW)
    add_note(db, d.crypto.dek, "added later")
    window, _ = app()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (path, ""))
    monkeypatch.setattr(QInputDialog, "getText", lambda *a: (typed, True))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a: QMessageBox.Yes))
    monkeypatch.setattr(QApplication, "quit", lambda *a: None)
    next(a for a in window.findChildren(QAction)
         if a.text() == "Restore Backup…").trigger()
    assert len(db.get_all_notes()) == (1 if restored else 2)
