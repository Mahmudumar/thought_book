"""List of automatic backups, with a check that changes nothing."""
import os
from datetime import datetime

from cryptography.fernet import InvalidToken
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QInputDialog, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QVBoxLayout)

from scripts import backup
from scripts.store import STORE

EVERY = ((1, "Every day"), (7, "Every week"), (30, "Every 30 days"))
KEEPS = (3, 7, 14, 30)


def schedule():
    """(days between automatic backups, how many to keep)."""
    settings = QSettings(*STORE)
    every = settings.value("backup/every_days", 1, type=int)
    keep = settings.value("backup/keep", backup.KEEP, type=int)
    return (every if every in dict(EVERY) else 1,
            keep if keep in KEEPS else backup.KEEP)


def listing(folders):
    """(path, modified, bytes) of every backup file, newest first."""
    found = []
    for folder in folders:
        try:
            with os.scandir(folder) as entries:
                for e in entries:
                    if e.name.endswith(".tbbackup") and e.is_file():
                        info = e.stat()
                        found.append((e.path, info.st_mtime, info.st_size))
        except OSError:
            pass  # not made yet, or the drive is unplugged
    return sorted(found, key=lambda f: f[1], reverse=True)


class History(QDialog):
    def __init__(self, parent, folders):
        super().__init__(parent)
        self.setWindowTitle("Backup History")
        self.resize(520, 420)
        layout = QVBoxLayout(self)
        self.files = QListWidget()
        self.result_label = QLabel("Choose a backup to verify it.")
        self.result_label.setWordWrap(True)
        verify = QPushButton("Verify")
        verify.clicked.connect(lambda *_: self.verify())
        other = QPushButton("Verify Another File…")
        other.clicked.connect(lambda *_: self.verify_other())
        for widget in (self.files, self.result_label, verify, other):
            layout.addWidget(widget)
        every, keep = schedule()
        self.every = QComboBox()
        for days, label in EVERY:
            self.every.addItem(label, days)
        self.keep = QComboBox()
        for count in KEEPS:
            self.keep.addItem(f"Keep the newest {count}", count)
        self.every.setCurrentIndex(self.every.findData(every))
        self.keep.setCurrentIndex(self.keep.findData(keep))
        save = QPushButton("Save Schedule")
        save.clicked.connect(lambda *_: self.save_schedule())
        note = QLabel("Keeping fewer permanently deletes older automatic "
                      "backups at the next backup check.")
        note.setWordWrap(True)
        for widget in (self.every, self.keep, note, save):
            layout.addWidget(widget)
        for path, modified, size in listing(folders):
            when = datetime.fromtimestamp(modified).strftime("%d %b %Y, %H:%M")
            item = QListWidgetItem(
                f"{when} · {max(1, size // 1024)} KB\n{path}")
            item.setData(Qt.UserRole, path)
            self.files.addItem(item)
        if not self.files.count():
            self.result_label.setText("No automatic backups yet.")

    def save_schedule(self):
        settings = QSettings(*STORE)
        settings.setValue("backup/every_days", self.every.currentData())
        settings.setValue("backup/keep", self.keep.currentData())
        self.result_label.setText("Schedule saved.")

    def ask(self, automatic):
        text, ok = QInputDialog.getText(
            self, "Verify Backup",
            "App password at the time of this backup:" if automatic
            else "Backup password:", QLineEdit.Password)
        return text if ok else None

    def verify(self, path=None):
        if path is None:
            item = self.files.currentItem()
            if item is None:
                return
            path = item.data(Qt.UserRole)
        try:
            password = backup.password_for(path, self.ask)
            if password is None:
                return
            count = backup.verify(path, password)
            message = f"✓ This backup opens. Notes in it (including Trash): {count}."
        except InvalidToken:
            message = "✗ Wrong password, or the file is damaged."
        except Exception as e:
            message = f"✗ This backup cannot be used ({type(e).__name__}: {e})."
        self.result_label.setText(message)

    def verify_other(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Verify Backup", "", "Thought Book backup (*.tbbackup);;All files (*)")
        if path:
            self.verify(path)
