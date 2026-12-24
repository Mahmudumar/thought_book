"""Startup check for a damaged database, before anything else opens it."""
import os
import sqlite3
from datetime import datetime

from PySide6.QtWidgets import QFileDialog, QInputDialog, QLineEdit, QMessageBox

from scripts import backup
from scripts.constants import NOTES_DB
from scripts.database_manager import DatabaseManager
from scripts.extras import BACKUPS


def damaged(path):
    if not os.path.exists(path):
        return False
    if os.path.getsize(path) == 0:  # truncated, if there was something to back up
        return os.path.isdir(BACKUPS) and any(
            n.endswith(".tbbackup") for n in os.listdir(BACKUPS))
    conn = sqlite3.connect(path)
    try:
        return conn.execute("PRAGMA quick_check").fetchone()[0] != "ok"
    except sqlite3.OperationalError:
        return False  # busy or unavailable is not damage
    except sqlite3.DatabaseError:
        return True
    finally:
        conn.close()


def recover(source, password, path=str(NOTES_DB)):
    """Restore into a new file, then swap. The damaged file is kept. Nothing
    moves unless the restore worked."""
    new = path + ".restoring"
    if os.path.exists(new):
        os.remove(new)
    db = DatabaseManager(new)
    try:
        backup.restore(db.conn, source, password)
    except BaseException:
        db.close()
        os.remove(new)
        raise
    db.close()
    aside = f"{path}.damaged-{datetime.now():%Y%m%d-%H%M%S}"
    for suffix in ("-journal", "-wal", "-shm", ""):
        if os.path.exists(path + suffix):
            os.replace(path + suffix, aside + suffix)
    os.replace(new, path)


def ensure_healthy():
    """True when the app can go on."""
    while damaged(str(NOTES_DB)):
        box = QMessageBox(QMessageBox.Critical, "Notes database is damaged",
                          "Your notes database cannot be read. It will be kept, "
                          "not deleted.\\n\\nRestore a backup to continue.")
        restore = box.addButton("Restore a backup", QMessageBox.AcceptRole)
        box.addButton("Quit", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is not restore:
            return False
        source, _ = QFileDialog.getOpenFileName(
            None, "Restore backup", BACKUPS, "Backup (*.tbbackup)")
        if not source:
            continue
        def ask(_automatic):
            password, ok = QInputDialog.getText(
                None, "Restore backup", "Backup or app password:",
                QLineEdit.Password)
            return password if ok else ""

        try:
            password = backup.password_for(source, ask)
            if password:
                recover(source, password)
        except Exception as e:
            print(type(e).__name__)
            QMessageBox.warning(None, "Restore failed",
                                "Wrong password or damaged backup. Nothing was changed.")
    return True
